"""Bounded, private Listening dialogue synthesis. No generation or persistence."""
import asyncio
from dataclasses import dataclass
from fractions import Fraction
from io import BytesIO
import re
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
SUSPECT = re.compile(r"(?m)^[ \t]*[A-Za-z][A-Za-z0-9 _'\-]{0,40}:(?=[ \t\r\n]|$)")
INLINE = re.compile(r"[ \t]+[A-Z][A-Za-z '\-]{0,24}:[ \t]+")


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
        if suspects:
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


async def synthesize(script: str, level: str, narrator) -> bytes:
    observe.stage('LISTENING_TTS_PARSE')
    turns = parse_turns(script)
    observe.stage('LISTENING_TTS_PARSE', turn_count=len(turns))
    chunks = narration_chunks(script) if not turns else ()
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
    try: client = provider._get_client(max_retries=0, timeout=60.0)
    except Exception: raise AudioFailure('CONFIG') from None
    pcm = bytearray()
    try:
        # Serial calls preserve source ordering and stop immediately on failure.
        for index, (text, voice, pause_ms) in enumerate(plan):
            observe.stage('LISTENING_TTS_PROVIDER', turn_index=index)
            response = await client.audio.speech.create(
                voice=voice, input=text, **arguments,
            )
            observe.stage('LISTENING_TTS_MEDIA')
            headers = getattr(response, 'headers', None)
            if headers is None:
                headers = getattr(getattr(response, 'response', None), 'headers', {})
            content_type = headers.get('content-type', '').split(';')[0].lower()
            if content_type and content_type not in {'audio/mpeg', 'audio/mp3', 'application/octet-stream'}:
                raise AudioFailure('MEDIA')
            body = response.read()
            # HTTPX has already decoded Content-Encoding. Content-Length is a
            # wire-byte count and is comparable only for an identity body.
            identity = headers.get('content-encoding', 'identity').strip().lower() in {'', 'identity'}
            if identity and headers.get('content-length') is not None and int(headers['content-length']) != len(body):
                raise AudioFailure('MEDIA')
            segment = await asyncio.to_thread(decode_mp3, body)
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


async def generate_listening_audio(script: str, level: str, narrator) -> bytes:
    token = observe.begin()
    try:
        # Whole-operation limit, in addition to bounded turns and per-call timeout.
        audio = await asyncio.wait_for(synthesize(script, level, narrator), timeout=180)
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
