"""Deterministic invented PCM/container fixtures; no private recording/provider."""
from io import BytesIO
import wave
def wav(seconds=2.25,rate=8000):
    output=BytesIO()
    with wave.open(output,'wb') as stream:
        stream.setnchannels(1);stream.setsampwidth(2);stream.setframerate(rate)
        stream.writeframes(b'\x10\x00'*int(seconds*rate))
    return output.getvalue()

def encoded(kind,codec,seconds=2.25):
    import av
    from fractions import Fraction
    output=BytesIO();rate=48000
    with av.open(output,mode='w',format=kind) as container:
        stream=container.add_stream(codec,rate=rate);stream.layout='mono'
        samples=int(rate*seconds)
        for offset in range(0,samples,960):
            count=min(960,samples-offset)
            frame=av.AudioFrame(format='s16',layout='mono',samples=count)
            frame.planes[0].update(b'\x10\x00'*count);frame.sample_rate=rate
            frame.pts=offset;frame.time_base=Fraction(1,rate)
            for packet in stream.encode(frame):container.mux(packet)
        for packet in stream.encode(None):container.mux(packet)
    return output.getvalue()
