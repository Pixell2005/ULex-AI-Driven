"""Bounded, private Listening dialogue synthesis. No generation or persistence."""
import asyncio
from collections import OrderedDict
from dataclasses import dataclass, replace
from fractions import Fraction
from io import BytesIO
import re
import time
import hashlib
import json
from threading import Lock
from app.core import listening_tts_diagnostics as observe
from app.services.listening_mp3 import inspect_mp3
from app.services.listening_delivery import configuration, speech_arguments
from app.services.listening_narration import narration_chunks, SENTENCE_PAUSE_MS, PARAGRAPH_PAUSE_MS

from app.services import openai_service as provider

MAX_TURNS = 24
RATE = 24000
MAX_SECONDS = 300
PAUSE_SAMPLES = RATE // 5
VOICES = ('nova', 'onyx', 'alloy', 'echo', 'shimmer', 'fable')
LABEL = re.compile(r"(?m)^[ \t]*([A-Z][A-Za-z'\-]{0,24}(?:[ \t]+[A-Z][A-Za-z'\-]{0,24}){0,2}|Speaker [0-9]{1,2}):(?=[ \t\r\n]|$)[ \t]*")
# Potential labels follow the same bounded 1--3 name-token shape as LABEL,
# including malformed casing/identifier punctuation. A whole prose clause is
# not a speaker merely because it ends in a colon. Explicit Speaker markers
# and overlong title-cased names remain suspicious even outside that shape.
SUSPECT = re.compile(r"(?m)^[ \t]*(?:[A-Za-z][A-Za-z0-9_'\.\-]{0,24}(?:[ \t]+[A-Za-z0-9_'\.\-]{1,25}){0,2}|[Ss]peaker[^:\r\n]*|[A-Z][A-Za-z'\-]*(?:[ \t]+[A-Z][A-Za-z'\-]*){3,})[ \t]*:(?=[ \t\r\n]|$)")
INLINE = re.compile(r"[ \t]+[A-Z][A-Za-z '\-]{0,24}:[ \t]+")


class SegmentCache:
    """Private, successful decoded PCM only; absolute TTL and byte-bounded LRU."""
    def __init__(self, *, max_entries=128, max_bytes=32*1024*1024, ttl=900, clock=time.monotonic):
        self.max_entries, self.max_bytes, self.ttl = max_entries, max_bytes, ttl
        self.clock = clock
        self._entries = OrderedDict()
        self._bytes = 0
        self._lock = Lock()

    def _expire(self, now):
        for key, (expires, value) in list(self._entries.items()):
            if expires <= now:
                self._entries.pop(key)
                self._bytes -= len(value)

    def get(self, key):
        with self._lock:
            self._expire(self.clock())
            entry = self._entries.get(key)
            if entry is None: return None
            self._entries.move_to_end(key)
            return entry[1]

    def put(self, key, pcm):
        # This boundary also rejects unusable data if a future caller misuses it.
        if not isinstance(pcm, bytes) or not pcm or len(pcm) % 2 or len(pcm) > RATE*2*MAX_SECONDS:
            return
        with self._lock:
            now = self.clock()
            self._expire(now)
            if self.max_entries <= 0 or self.ttl <= 0 or len(pcm) > self.max_bytes: return
            old = self._entries.pop(key, None)
            if old is not None: self._bytes -= len(old[1])
            while self._entries and (len(self._entries) >= self.max_entries or self._bytes+len(pcm) > self.max_bytes):
                _, (_, value) = self._entries.popitem(last=False)
                self._bytes -= len(value)
            self._entries[key] = (now+self.ttl, pcm)
            self._bytes += len(pcm)


SEGMENT_CACHE = SegmentCache()


def segment_key(text, voice, arguments):
    # Hash the entire provider argument contract; no text or digest is logged.
    contract = {'version':'listening-validated-pcm-v1', 'rate':RATE, 'layout':'mono-s16',
                'input':text, 'voice':voice, 'arguments':arguments}
    return hashlib.sha256(json.dumps(contract, sort_keys=True, ensure_ascii=False,
                                    separators=(',', ':'), allow_nan=False).encode('utf-8')).digest()


async def validated_segment(response):
    """Validate response media and complete decoded samples before cache admission."""
    observe.stage('LISTENING_TTS_MEDIA')
    try:
        headers = getattr(response, 'headers', None)
        if headers is None:
            headers = getattr(getattr(response, 'response', None), 'headers', {})
        content_type = headers.get('content-type', '').split(';')[0].lower()
        if content_type and content_type not in {'audio/mpeg', 'audio/mp3', 'application/octet-stream'}:
            raise AudioFailure('MEDIA')
        body = response.read()
        identity = headers.get('content-encoding', 'identity').strip().lower() in {'', 'identity'}
        if identity and headers.get('content-length') is not None and int(headers['content-length']) != len(body):
            raise AudioFailure('MEDIA')
    except AudioFailure:
        raise
    except Exception:
        raise AudioFailure('MEDIA') from None
    segment = await asyncio.to_thread(decode_mp3, body)
    if not isinstance(segment, bytes) or not segment or len(segment) % 2 or len(segment) > RATE*2*MAX_SECONDS:
        raise AudioFailure('SAMPLE_COUNT')
    return segment


class AudioFailure(RuntimeError):
    def __init__(self, category):
        self.category = category
        super().__init__('Listening audio could not be generated.')


@dataclass(frozen=True)
class Turn:
    speaker: str
    text: str
    voice: str


def parse_turns(script: str) -> tuple[Turn, ...]:
    """Explicit line labels only; slice source verbatim except boundary whitespace."""
    if not isinstance(script, str) or not script.strip() or len(script) > provider.TTS_MAX_CHARS:
        raise ValueError('Invalid Listening script.')
    labels = list(LABEL.finditer(script))
    suspects = list(SUSPECT.finditer(script))
    if not labels:
        # With no valid turns, a mixed-case prose prefix is narration, not a
        # malformed multi-word name. In dialogue mode EVERY suspect still has
        # to be a valid label below; lowercase/numbered/empty turns stay closed.
        narrative_prefix = re.compile(r"[A-Z][a-z]+(?:[ \t]+[a-z][A-Za-z'\-]*){1,2}\Z")
        if any(not narrative_prefix.fullmatch(s.group().strip().rstrip(':').strip()) for s in suspects):
            raise ValueError('Ambiguous speaker labels.')
        return ()
    if len(labels) > MAX_TURNS or script[:labels[0].start()].strip() or len(suspects) != len(labels):
        raise ValueError('Ambiguous or excessive speaker turns.')
    mapping = {}
    turns = []
    for index, label in enumerate(labels):
        speaker = label.group(1).strip()
        key = ' '.join(speaker.casefold().split())
        text = script[label.end():labels[index + 1].start() if index + 1 < len(labels) else len(script)].strip()
        if not text or INLINE.search(text):
            raise ValueError('Empty or ambiguous speaker turn.')
        voice = mapping.setdefault(key, VOICES[len(mapping) % len(VOICES)])
        turns.append(Turn(speaker, text, voice))
    return tuple(turns)


def decode_mp3(audio: bytes, *, final=False) -> bytes:
    """Decode actual MP3 frames to bounded mono PCM; a header alone is insufficient."""
    import av
    phase = 'LISTENING_TTS_FINAL_VALIDATE' if final else 'LISTENING_TTS_SEGMENT_DECODE'
    observe.stage(phase)
    try: structure = inspect_mp3(audio)
    except ValueError: raise AudioFailure('FRAME_INTEGRITY') from None
    try:
        with av.open(BytesIO(audio), format='mp3') as container:
            if len(container.streams.audio) != 1:
                raise AudioFailure('FRAME_INTEGRITY')
            resampler = av.AudioResampler(format='s16', layout='mono', rate=RATE)
            pcm = bytearray()
            decoded_samples = 0
            for packet in container.demux(audio=0):
                observe.stage(phase)
                if packet.is_corrupt: raise AudioFailure('DECODE')
                for frame in packet.decode():
                    if frame.is_corrupt or frame.sample_rate != structure.rate:
                        raise AudioFailure('DECODE')
                    decoded_samples += frame.samples
                    frame.pts = None
                    observe.stage('LISTENING_TTS_FINAL_VALIDATE' if final else 'LISTENING_TTS_RESAMPLE')
                    for converted in resampler.resample(frame):
                        pcm.extend(bytes(converted.planes[0])[:converted.samples * 2])
                        if len(pcm) > RATE * 2 * MAX_SECONDS: raise AudioFailure('SAMPLE_COUNT')
            for converted in resampler.resample(None):
                pcm.extend(bytes(converted.planes[0])[:converted.samples * 2])
            if not pcm or len(pcm) > RATE * 2 * MAX_SECONDS:
                raise AudioFailure('SAMPLE_COUNT')
            observe.stage('LISTENING_TTS_FINAL_VALIDATE' if final else 'LISTENING_TTS_DURATION_CHECK')
            # Frame/sample conservation, accounting for decoder-applied gapless
            # skip metadata; container duration may only be a VBR estimate.
            if decoded_samples != structure.coded_samples - structure.gapless_samples:
                raise AudioFailure('SAMPLE_COUNT')
            target_samples = round(decoded_samples * RATE / structure.rate)
            if abs(len(pcm)//2 - target_samples) > 1:
                raise AudioFailure('RESAMPLE')
            return bytes(pcm)
    except AudioFailure:
        raise
    except Exception:
        category = 'RESAMPLE' if observe.current.get() and observe.current.get().stage == 'LISTENING_TTS_RESAMPLE' else 'DECODE'
        raise AudioFailure(category) from None


def encode_mp3(pcm: bytes) -> bytes:
    """One seekable MP3 container with continuous timestamps and duration metadata."""
    import av
    observe.stage('LISTENING_TTS_FINAL_ENCODE')
    if not pcm or len(pcm) % 2 or len(pcm) > RATE * 2 * MAX_SECONDS:
        raise AudioFailure('COMBINE')
    try:
        output = BytesIO()
        with av.open(output, mode='w', format='mp3') as container:
            stream = container.add_stream('libmp3lame', rate=RATE)
            stream.layout = 'mono'
            stream.bit_rate = 96000
            for offset in range(0, len(pcm), 2304):
                chunk = pcm[offset:offset + 2304]
                frame = av.AudioFrame(format='s16', layout='mono', samples=len(chunk) // 2)
                frame.planes[0].update(chunk)
                frame.sample_rate = RATE
                frame.time_base = Fraction(1, RATE)
                frame.pts = offset // 2
                for packet in stream.encode(frame):
                    container.mux(packet)
            for packet in stream.encode(None):
                container.mux(packet)
        audio = output.getvalue()
        # Validate the final container, including expected duration, before returning.
        observe.stage('LISTENING_TTS_FINAL_VALIDATE')
        decoded = decode_mp3(audio, final=True)
        if len(decoded) != len(pcm):
            raise AudioFailure('FINAL_VALIDATE')
        return audio
    except AudioFailure:
        raise
    except Exception:
        raise AudioFailure('ENCODE') from None


async def close_client(client):
    """Listening-local best effort; bound cleanup even during cancellation."""
    try:
        await asyncio.wait_for(client.close(), timeout=1.0)
    except asyncio.CancelledError:
        # Preserve caller cancellation, but not a cleanup task's own failure.
        if asyncio.current_task().cancelling():
            raise
    except Exception:
        pass


async def dialogue_responses(plan, arguments, cache_counts):
    """Two workers, validated indexed PCM, one retry and immediate successful reuse."""
    client = None
    responses = [None] * len(plan)
    next_index = 0
    transient_retry_remaining = 1
    active = 0
    ready = asyncio.Event(); ready.set()
    drained = asyncio.Event(); drained.set()
    terminal = None
    cancelled_indices = []
    parent_trace = observe.current.get()

    async def fetch(index):
        nonlocal active, client, transient_retry_remaining
        text, voice, _ = plan[index]
        retrying = False
        while True:
            await ready.wait()
            if terminal is not None:
                raise asyncio.CancelledError()
            if client is None:
                try: client = provider._get_client(max_retries=0, timeout=60.0)
                except Exception: raise AudioFailure('CONFIG') from None
            # No await between the gate, lease acquisition and retry claim.
            active += 1; drained.clear()
            provider_started = time.monotonic()
            observe.stage('LISTENING_TTS_PROVIDER', turn_index=index)
            try:
                response = await client.audio.speech.create(voice=voice, input=text, **arguments)
            except Exception as error:
                try: observe.provider_failure(error, time.monotonic() - provider_started)
                except Exception: pass
                if not transient_retry_remaining or observe.classify_provider_failure(error)[0] != 'READ_TIMEOUT':
                    raise
                transient_retry_remaining = 0
                ready.clear()
                retrying = True
                observe.retry(False)
            else:
                if retrying: observe.retry(True)
                return response
            finally:
                active -= 1
                if not active: drained.set()
            # A sibling may still be using this client. Stop new leases and
            # drain it before replacement; never close under an active request.
            await drained.wait()
            failed_client, client = client, None
            await close_client(failed_client)
            try: client = provider._get_client(max_retries=0, timeout=60.0)
            except Exception: raise AudioFailure('CONFIG') from None
            ready.set()

    async def worker():
        nonlocal next_index, terminal
        # ContextVar copies otherwise share the same mutable Trace object.
        token = observe.current.set(replace(parent_trace) if parent_trace else None)
        try:
            while next_index < len(plan) and terminal is None:
                index = next_index; next_index += 1
                try:
                    text, voice, _ = plan[index]
                    observe.stage('LISTENING_TTS_PROVIDER', turn_index=index)
                    key = segment_key(text, voice, arguments)
                    segment = SEGMENT_CACHE.get(key)
                    cache_counts['hits' if segment is not None else 'misses'] += 1
                    if segment is None:
                        response = await fetch(index)
                        segment = await validated_segment(response)
                        SEGMENT_CACHE.put(key, segment)
                    responses[index] = segment
                except asyncio.CancelledError:
                    cancelled_indices.append(index)
                    raise
                except Exception as error:
                    if terminal is None:
                        trace = observe.current.get()
                        terminal = (error, index, trace.stage if trace else 'LISTENING_TTS_PROVIDER')
                    raise
        finally:
            observe.current.reset(token)

    tasks = [asyncio.create_task(worker()) for _ in range(2)]
    try:
        await asyncio.gather(*tasks)
        return responses
    except Exception:
        # The first terminal failure observed by the event loop wins. Cleanup
        # cancellations/secondary failures cannot replace it.
        raise terminal[0] if terminal is not None else AudioFailure('PROVIDER')
    finally:
        for task in tasks:
            if not task.done(): task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        if terminal is not None:
            observe.stage(terminal[2], turn_index=terminal[1])
        elif cancelled_indices:
            observe.stage('LISTENING_TTS_PROVIDER', turn_index=min(cancelled_indices))
        if client is not None:
            await close_client(client)


async def synthesize(script: str, level: str, narrator, *, legacy_language=True) -> bytes:
    observe.stage('LISTENING_TTS_PARSE')
    turns = parse_turns(script)
    observe.stage('LISTENING_TTS_PARSE', turn_count=len(turns))
    chunks = narration_chunks(script, legacy_language=legacy_language) if not turns else ()
    # Local codec readiness is checked before incurring any provider call.
    observe.stage('LISTENING_TTS_SETUP')
    try:
        import av
        av.Codec('libmp3lame', 'w')
    except Exception:
        raise AudioFailure('CODEC') from None
    try: config=configuration()
    except ValueError: raise AudioFailure('CONFIG') from None
    mode='DIALOGUE' if turns else 'NARRATOR'
    if turns:
        plan=[(t.text,config.dialogue_voices[VOICES.index(t.voice)%len(config.dialogue_voices)],0 if i==0 else 200) for i,t in enumerate(turns)]
    else:
        plan=[(c.text,config.narrator_voice,c.pause_ms) for c in chunks]
    observe.delivery(mode,len(chunks),sum(c.pause_ms==SENTENCE_PAUSE_MS for c in chunks),sum(c.pause_ms==PARAGRAPH_PAUSE_MS for c in chunks))
    arguments=speech_arguments(config,level,mode)
    client = None
    cache_counts = {'hits':0, 'misses':0}
    pcm = bytearray()
    transient_retry_remaining = 1
    try:
        responses = await dialogue_responses(plan, arguments, cache_counts) if turns else None
        # Acquisition/validation may finish out of order; final assembly never does.
        for index, (text, voice, pause_ms) in enumerate(plan):
            observe.stage('LISTENING_TTS_PROVIDER', turn_index=index)
            if turns:
                segment = responses[index]
            else:
                key = segment_key(text, voice, arguments)
                segment = SEGMENT_CACHE.get(key)
                cache_counts['hits' if segment is not None else 'misses'] += 1
                if segment is None:
                    if client is None:
                        try: client = provider._get_client(max_retries=0, timeout=60.0)
                        except Exception: raise AudioFailure('CONFIG') from None
                    observe.stage('LISTENING_TTS_PROVIDER', turn_index=index)
                    retrying = False
                    while True:
                        provider_started = time.monotonic()
                        try:
                            response = await client.audio.speech.create(
                                voice=voice, input=text, **arguments,
                            )
                        except Exception as error:
                            try:
                                observe.provider_failure(error, time.monotonic() - provider_started)
                            except Exception:
                                pass  # Observability must not replace the original failure.
                            if not transient_retry_remaining or observe.classify_provider_failure(error)[0] != 'READ_TIMEOUT':
                                raise
                            transient_retry_remaining = 0
                            retrying = True
                            observe.retry(False)
                            failed_client, client = client, None
                            await close_client(failed_client)
                            try: client = provider._get_client(max_retries=0, timeout=60.0)
                            except Exception: raise AudioFailure('CONFIG') from None
                            continue
                        if retrying:
                            observe.retry(True)
                        break
                    segment = await validated_segment(response)
                    SEGMENT_CACHE.put(key, segment)
            observe.stage('LISTENING_TTS_COMBINE')
            if index:
                pcm.extend(b'\0' * (RATE * pause_ms // 1000 * 2))
            pcm.extend(segment)
            if len(pcm) > RATE * 2 * MAX_SECONDS:
                raise AudioFailure('COMBINE')
        return await asyncio.to_thread(encode_mp3, bytes(pcm))
    except AudioFailure:
        raise
    except Exception:
        # Never disclose provider details, source text or return partial audio.
        trace = observe.current.get()
        category = 'MEDIA' if trace and trace.stage == 'LISTENING_TTS_MEDIA' else 'PROVIDER'
        raise AudioFailure(category) from None
    finally:
        try:
            observe.logger.info('listening_tts_cache cache_hit_count=%d cache_miss_count=%d',
                                min(MAX_TURNS, cache_counts['hits']), min(MAX_TURNS, cache_counts['misses']))
        except Exception:
            pass
        if client is not None:
            await close_client(client)


async def generate_listening_audio(script: str, level: str, narrator, *, legacy_language=True) -> bytes:
    token = observe.begin()
    try:
        # Whole-operation limit, in addition to bounded turns and per-call timeout.
        audio = await asyncio.wait_for(synthesize(script, level, narrator, legacy_language=legacy_language), timeout=180)
        observe.result('SUCCESS')
        return audio
    except ValueError:
        observe.result('SOURCE')
        raise
    except TimeoutError:
        observe.result('TIMEOUT')
        raise AudioFailure('TIMEOUT') from None
    except Exception as error:
        category = error.category if isinstance(error, AudioFailure) else 'PROVIDER' if observe.current.get().stage == 'LISTENING_TTS_PROVIDER' else 'INTERNAL'
        observe.result(category)
        raise AudioFailure(category) from None
    finally:
        observe.current.reset(token)
