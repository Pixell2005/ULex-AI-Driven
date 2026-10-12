"""Bounded MPEG Layer III frame integrity; never infer completeness from time."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Structure:
    frames: int
    metadata_frames: int
    rate: int
    samples_per_frame: int
    gapless_samples: int = 0

    @property
    def coded_samples(self):
        return (self.frames - self.metadata_frames) * self.samples_per_frame


def inspect_mp3(data: bytes) -> Structure:
    if not isinstance(data, bytes) or not 10 <= len(data) <= 8_000_000:
        raise ValueError('Invalid MP3 structure.')
    offset = 0
    if data[:3] == b'ID3':
        if data[3] not in {2, 3, 4} or any(n >= 128 for n in data[6:10]):
            raise ValueError('Invalid MP3 tag.')
        size = 0
        for n in data[6:10]: size = (size << 7) | n
        offset = 10 + size + (10 if data[3] == 4 and data[5] & 16 else 0)
        if offset > len(data): raise ValueError('Truncated MP3 tag.')
    end = len(data) - 128 if len(data) >= 128 and data[-128:-125] == b'TAG' else len(data)
    count = 0; metadata = 0; declared = None; expected = None; gapless = 0
    rates = (44100, 48000, 32000)
    mpeg1 = (0,32,40,48,56,64,80,96,112,128,160,192,224,256,320)
    mpeg2 = (0,8,16,24,32,40,48,56,64,80,96,112,128,144,160)
    while offset < end:
        if offset + 4 > end: raise ValueError('Truncated MP3 frame.')
        header = int.from_bytes(data[offset:offset+4], 'big')
        version = (header >> 19) & 3; layer = (header >> 17) & 3
        bitrate_index = (header >> 12) & 15; rate_index = (header >> 10) & 3
        if header >> 21 != 0x7ff or version == 1 or layer != 1 or bitrate_index in {0,15} or rate_index == 3:
            raise ValueError('Invalid MP3 frame header.')
        rate = rates[rate_index] // (1 if version == 3 else 2 if version == 2 else 4)
        samples = 1152 if version == 3 else 576
        bitrate = (mpeg1 if version == 3 else mpeg2)[bitrate_index]
        size = (144000 if version == 3 else 72000) * bitrate // rate + ((header >> 9) & 1)
        if size < 4 or offset + size > end: raise ValueError('Truncated MP3 frame.')
        if expected is None: expected = (version, rate, samples)
        if expected != (version, rate, samples): raise ValueError('Inconsistent MP3 stream.')
        if count == 0:
            mono = (header >> 6) & 3 == 3
            side = (17 if mono else 32) if version == 3 else (9 if mono else 17)
            tag = offset + 4 + (0 if header & (1 << 16) else 2) + side
            if data[tag:tag+4] in {b'Xing', b'Info'}:
                metadata = 1
                if tag + 8 > offset + size: raise ValueError('Invalid MP3 frame metadata.')
                flags = int.from_bytes(data[tag+4:tag+8], 'big')
                if flags & 1:
                    if tag + 12 > offset + size: raise ValueError('Invalid MP3 frame metadata.')
                    declared = int.from_bytes(data[tag+8:tag+12], 'big')
                cursor = tag + 8 + (4 if flags & 1 else 0) + (4 if flags & 2 else 0) + (100 if flags & 4 else 0) + (4 if flags & 8 else 0)
                if data[cursor:cursor+4] in {b'LAME', b'Lavc', b'Lavf'}:
                    if cursor + 24 > offset + size: raise ValueError('Truncated gapless metadata.')
                    trim = int.from_bytes(data[cursor+21:cursor+24], 'big')
                    gapless = (trim >> 12) + (trim & 0xfff)
        count += 1; offset += size
    if expected is None or count - metadata < 1:
        raise ValueError('Empty MP3 stream.')
    # Xing/Info counts encoded audio frames; its own tag frame is excluded.
    if declared is not None and declared != count - metadata:
        raise ValueError('Incomplete MP3 frame sequence.')
    result = Structure(count, metadata, expected[1], expected[2], gapless)
    if gapless >= result.coded_samples: raise ValueError('Invalid gapless sample count.')
    return result
