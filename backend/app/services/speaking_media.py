"""Bounded local container/decode integrity checks, never acoustic grading."""
from fractions import Fraction
from io import BytesIO
from fastapi import HTTPException
from app.core import transcription_diagnostics as diagnostics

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
        if len(body)>MAX_BYTES:
            diagnostics.observe(media_category='MEDIA_TOO_LARGE',byte_bucket='GT_20M')
            raise HTTPException(413,'Speaking audio is too large.')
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
    segment_children={0x114D9B74,0x1549A966,0x1F43B675,0x1654AE6B,0x1C53BB6B,0x1941A469,0x1043A770,0x1254C367}
    count=0
    def walk(start,end,depth=0,parent=None,unknown_parent=False):
        nonlocal count
        if depth>6: raise ValueError()
        while start<end:
            tag,pos,_=vint(start,True)
            # Peek at an element boundary, never scan inside block payloads.
            # A Segment-level sibling closes an unknown Cluster, not a child.
            if parent==0x1F43B675 and tag in segment_children:
                if unknown_parent:return start
                raise ValueError()
            if ((tag==0x18538067 and parent is not None) or
                (tag==0x1F43B675 and parent!=0x18538067) or
                (tag==0xA0 and parent!=0x1F43B675) or
                (parent==0xA0 and tag in segment_children)):raise ValueError()
            count+=1
            if count>30000: raise ValueError()
            size,pos,unknown=vint(pos)
            stop=end if unknown else pos+size
            if stop>end or unknown and tag not in {0x18538067,0x1F43B675}: raise ValueError()
            if tag in masters:
                actual=walk(pos,stop,depth+1,tag,unknown)
                if not unknown and actual!=stop:raise ValueError()
                start=actual
            else:start=stop
        return start
    walk(0,len(body))


class MediaValidationError(ValueError):
    def __init__(self,category,message):
        self.category=category
        super().__init__(message)


def reject(category,message='Recording media is invalid or incomplete. Please record again.'):
    diagnostics.observe(media_category=category)
    raise MediaValidationError(category,message)


def validate_media(body, content_type):
    """Returns canonical MIME/filename and decoded duration; original bytes unchanged."""
    diagnostics.observe(stage='MEDIA_VALIDATE',byte_bucket=diagnostics.byte_bucket(len(body)))
    if not body: reject('MEDIA_EMPTY','Recording is empty. Please record again.')
    if len(body)>MAX_BYTES: reject('MEDIA_TOO_LARGE','Speaking audio is too large.')
    mime=content_type.split(';')[0].strip().lower()
    diagnostics.observe(mime=mime if mime in FORMATS else 'UNSUPPORTED')
    if mime not in FORMATS: reject('MEDIA_MIME_UNSUPPORTED','This recording format is not supported.')
    kind,extension=FORMATS[mime]
    diagnostics.observe(container=kind)
    category='MEDIA_CONTAINER_STRUCTURE_INVALID'
    try:
        if kind=='wav':
            if body[:4]!=b'RIFF' or body[8:12]!=b'WAVE':reject('MEDIA_CONTAINER_HEADER_INVALID')
            if int.from_bytes(body[4:8],'little')+8!=len(body):reject('MEDIA_CONTAINER_STRUCTURE_INVALID')
        elif kind=='mp4':
            if len(body)<12 or body[4:8]!=b'ftyp': reject('MEDIA_CONTAINER_HEADER_INVALID')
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
            if body[:4]!=b'\x1aE\xdf\xa3': reject('MEDIA_CONTAINER_HEADER_INVALID')
            _webm_bounds(body)
        else:
            from app.services.listening_mp3 import inspect_mp3
            structure=inspect_mp3(body)
        category='MEDIA_DECODE_FAILED'
        import av
        with av.open(BytesIO(body)) as container:
            expected={'wav':'wav','mp4':'mov','webm':'matroska','mp3':'mp3'}[kind]
            if expected not in container.format.name:reject('MEDIA_FORMAT_MISMATCH')
            if len(container.streams.audio)!=1:reject('MEDIA_STREAM_COUNT_INVALID')
            if container.streams.video:reject('MEDIA_VIDEO_PRESENT')
            stream=container.streams.audio[0]
            diagnostics.observe(codec=stream.codec_context.name if stream.codec_context.name in CODECS[kind] else 'UNKNOWN')
            if stream.codec_context.name not in CODECS[kind]: reject('MEDIA_CODEC_UNSUPPORTED')
            duration=Fraction(0); samples=0; packets=0; first=None; last=None
            frames=0;max_gap=0;discontinuities=0
            diagnostics.observe(discontinuity_direction='NONE',discontinuity_bucket='ZERO',discontinuity_count_bucket='ZERO')
            for packet in container.demux(stream):
                packets+=1
                diagnostics.observe(packet_count=packets)
                if packets>20000:reject('MEDIA_PACKET_LIMIT_EXCEEDED')
                if packet.is_corrupt:reject('MEDIA_PACKET_CORRUPT')
                for frame in packet.decode():
                    frames+=1
                    diagnostics.observe(frame_count=frames,channel_count=len(frame.layout.channels),
                        rate_bucket='LOW' if frame.sample_rate<8000 else 'LE_48K' if frame.sample_rate<=48000 else 'LE_192K' if frame.sample_rate<=192000 else 'HIGH')
                    if frame.is_corrupt:reject('MEDIA_FRAME_INVALID')
                    if not 8000<=frame.sample_rate<=192000:reject('MEDIA_SAMPLE_RATE_INVALID')
                    if not 1<=len(frame.layout.channels)<=2:reject('MEDIA_CHANNEL_COUNT_INVALID')
                    span=Fraction(frame.samples,frame.sample_rate)
                    duration+=span; samples+=frame.samples
                    diagnostics.observe(duration_bucket=diagnostics.duration_bucket(float(duration)))
                    if duration>MAX_SECONDS+TOLERANCE: reject('MEDIA_TOO_LONG','Recording exceeds the 120-second limit.')
                    if frame.pts is not None and frame.time_base:
                        timestamp=frame.pts*frame.time_base
                        if last is not None:
                            gap=float(timestamp-last);max_gap=max(max_gap,abs(gap))
                            diagnostics.observe(discontinuity_bucket=diagnostics.gap_bucket(max_gap))
                            if abs(gap)>.25:
                                discontinuities+=1
                                diagnostics.observe(discontinuity_direction='FORWARD_GAP' if gap>0 else 'BACKWARD_RESET',
                                    discontinuity_count_bucket='ONE' if discontinuities==1 else 'TWO_TO_FIVE' if discontinuities<=5 else 'MORE_THAN_FIVE')
                                reject('MEDIA_TIMESTAMP_DISCONTINUITY')
                        if first is None: first=timestamp
                        last=timestamp+span
            if not samples: reject('MEDIA_FRAME_INVALID')
            if kind=='mp3' and samples!=structure.coded_samples-structure.gapless_samples: reject('MEDIA_CONTAINER_STRUCTURE_INVALID')
            # Seekable declared duration can establish truncation; live WebM
            # often omits it. Never derive duration from this field alone.
            declared=float(stream.duration*stream.time_base) if stream.duration is not None and stream.time_base else None
            if declared is not None and declared-float(duration)>.5: reject('MEDIA_DECLARED_DURATION_MISMATCH')
            if duration<MIN_SECONDS-TOLERANCE: reject('MEDIA_TOO_SHORT','Recording is too short. Record at least 2 seconds.')
            diagnostics.observe(stage='MEDIA_VALID',media_valid=True)
            return ({'mp4':'audio/mp4','wav':'audio/wav','mp3':'audio/mpeg','webm':'audio/webm'}[kind], 'recording'+extension, float(duration))
    except MediaValidationError:raise
    except Exception:
        reject(category)
