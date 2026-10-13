"""Bounded local container/decode integrity checks, never acoustic grading."""
from fractions import Fraction
from io import BytesIO
from fastapi import HTTPException

MAX_BYTES = 20 * 1024 * 1024
MIN_SECONDS = 2
MAX_SECONDS = 120
TOLERANCE = .15
READ_CHUNK = 64 * 1024
FORMATS = {
    'audio/webm': ('webm', '.webm'),
    'audio/mp4': ('mp4', '.m4a'), 'audio/m4a': ('mp4', '.m4a'),
    'audio/mpeg': ('mp3', '.mp3'), 'audio/mp3': ('mp3', '.mp3'),
    'audio/wav': ('wav', '.wav'), 'audio/x-wav': ('wav', '.wav'),
}
CODECS = {'webm': {'opus','vorbis'}, 'mp4': {'aac','alac','mp3','opus'},
          'mp3': {'mp3','mp3float'},
          'wav': {'pcm_s16le','pcm_s24le','pcm_s32le','pcm_f32le','pcm_f64le','pcm_u8'}}


async def bounded_read(upload):
    body=bytearray()
    while True:
        # At most MAX_BYTES+1 bytes accumulated, regardless of Content-Length.
        part=await upload.read(min(READ_CHUNK,MAX_BYTES-len(body)+1))
        if not part: break
        body.extend(part)
        if len(body)>MAX_BYTES: raise HTTPException(413,'Speaking audio is too large.')
    return bytes(body)


def _webm_bounds(body):
    def vint(pos, identifier=False):
        if pos>=len(body) or not body[pos]: raise ValueError()
        size=1
        while size<=8 and not body[pos] & (1 << (8-size)): size+=1
        if size>8 or pos+size>len(body): raise ValueError()
        value=int.from_bytes(body[pos:pos+size],'big')
        if identifier: return value,pos+size,False
        value &= (1 << (7*size))-1
        return value,pos+size,value==(1 << (7*size))-1
    masters={0x18538067,0x1F43B675,0xA0}
    count=0
    def walk(start,end,depth=0):
        nonlocal count
        if depth>6: raise ValueError()
        while start<end:
            count+=1
            if count>30000: raise ValueError()
            tag,pos,_=vint(start,True); size,pos,unknown=vint(pos)
            stop=end if unknown else pos+size
            if stop>end or unknown and tag not in {0x18538067,0x1F43B675}: raise ValueError()
            if tag in masters: walk(pos,stop,depth+1)
            start=stop
    walk(0,len(body))


def validate_media(body, content_type):
    """Returns canonical MIME/filename and decoded duration; original bytes unchanged."""
    if not body: raise ValueError('Recording is empty. Please record again.')
    if len(body)>MAX_BYTES: raise ValueError('Speaking audio is too large.')
    mime=content_type.split(';')[0].strip().lower()
    if mime not in FORMATS: raise ValueError('This recording format is not supported.')
    kind,extension=FORMATS[mime]
    try:
        if kind=='wav':
            if body[:4]!=b'RIFF' or body[8:12]!=b'WAVE' or int.from_bytes(body[4:8],'little')+8!=len(body): raise ValueError()
        elif kind=='mp4':
            if len(body)<12 or body[4:8]!=b'ftyp': raise ValueError()
            pos=0; count=0
            while pos<len(body):
                count+=1
                if count>10000 or len(body)-pos<8: raise ValueError()
                size=int.from_bytes(body[pos:pos+4],'big'); header=8
                if size==1:
                    if len(body)-pos<16: raise ValueError()
                    size=int.from_bytes(body[pos+8:pos+16],'big'); header=16
                if size==0: size=len(body)-pos
                if size<header or pos+size>len(body): raise ValueError()
                pos+=size
        elif kind=='webm':
            if body[:4]!=b'\x1aE\xdf\xa3': raise ValueError()
            _webm_bounds(body)
        else:
            from app.services.listening_mp3 import inspect_mp3
            structure=inspect_mp3(body)
        import av
        with av.open(BytesIO(body)) as container:
            expected={'wav':'wav','mp4':'mov','webm':'matroska','mp3':'mp3'}[kind]
            if expected not in container.format.name or len(container.streams.audio)!=1 or container.streams.video:
                raise ValueError()
            stream=container.streams.audio[0]
            if stream.codec_context.name not in CODECS[kind]: raise ValueError()
            duration=Fraction(0); samples=0; packets=0; first=None; last=None
            for packet in container.demux(stream):
                packets+=1
                if packets>20000 or packet.is_corrupt: raise ValueError()
                for frame in packet.decode():
                    if frame.is_corrupt or not 8000<=frame.sample_rate<=192000 or not 1<=len(frame.layout.channels)<=2: raise ValueError()
                    span=Fraction(frame.samples,frame.sample_rate)
                    duration+=span; samples+=frame.samples
                    if duration>MAX_SECONDS+TOLERANCE: raise ValueError('long')
                    if frame.pts is not None and frame.time_base:
                        timestamp=frame.pts*frame.time_base
                        if last is not None and abs(float(timestamp-last))>.25: raise ValueError()
                        if first is None: first=timestamp
                        last=timestamp+span
            if not samples: raise ValueError()
            if kind=='mp3' and samples!=structure.coded_samples-structure.gapless_samples: raise ValueError()
            # Seekable declared duration can establish truncation; live WebM
            # often omits it. Never derive duration from this field alone.
            declared=float(stream.duration*stream.time_base) if stream.duration is not None and stream.time_base else None
            if declared is not None and declared-float(duration)>.5: raise ValueError()
            if duration<MIN_SECONDS-TOLERANCE: raise ValueError('short')
            return ({'mp4':'audio/mp4','wav':'audio/wav','mp3':'audio/mpeg','webm':'audio/webm'}[kind], 'recording'+extension, float(duration))
    except Exception as error:
        if isinstance(error,ValueError) and error.args==('short',):
            raise ValueError('Recording is too short. Record at least 2 seconds.') from None
        if isinstance(error,ValueError) and error.args==('long',):
            raise ValueError('Recording exceeds the 120-second limit.') from None
        raise ValueError('Recording media is invalid or incomplete. Please record again.') from None
