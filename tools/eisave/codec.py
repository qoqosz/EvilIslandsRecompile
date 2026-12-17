"""The original game's save file container and its LZ codec.

A save file (scenario.sav, mission.sav, the zones' *.sav) is
    u32 magic, u32 version (0x74), u32 checksum, u8 compressed, data
(written by game.exe 0x579B80, read by 0x579830). With compressed = 1 the
data is the LZ stream below and the checksum covers the uncompressed bytes;
with compressed = 0 the data is stored as is and the loader skips the
checksum. The game itself stores raw data when its compressor's output
does not decompress back to the input.

LZ stream (decoder: game.exe 0x430960): u32 uncompressed size, then items
until that many bytes are out. Flags and numbers come from an LSB-first bit
buffer refilled a byte at a time from the stream; a literal is the next
whole byte of the stream itself. History is a 1024-byte ring.
"""
import struct


class _Bits:
    def __init__(self, data, pos):
        self.d, self.p, self.v, self.n = data, pos, 0, 0

    def bit(self):
        if self.n < 1:
            self.v, self.n = self.d[self.p], 8
            self.p += 1
        b = self.v & 1
        self.v >>= 1
        self.n -= 1
        return b

    def bits(self, k):
        while self.n < k:
            self.v += self.d[self.p] << self.n
            self.p += 1
            self.n += 8
        r = self.v & ((1 << k) - 1)
        self.v >>= k
        self.n -= k
        return r

    def byte(self):
        b = self.d[self.p]
        self.p += 1
        return b


def _length(r):
    if not r.bit():
        return 4 if r.bit() else 2
    if not r.bit():
        if r.bit():
            return r.bits(2) + 7
        return r.bits(3) + 0xB if r.bit() else 3
    if not r.bit():
        return r.bits(6) + 0x23 if r.bit() else 5
    if not r.bit():
        return 6
    return r.bits(7) + 0x63 if r.bit() else r.bits(4) + 0x13


def _distance(r):
    if r.bit():
        return r.bits(10) + 0x162 if r.bit() else r.bits(12) + 0x562
    if r.bit():
        return r.bits(8) + 0x62 if r.bit() else r.bits(6) + 0x22
    if r.bit():
        if not r.bit():
            return r.bits(2) + 6
        return r.bits(1) if r.bit() else r.bits(4) + 0x12
    return r.bits(2) + 2 if r.bit() else r.bits(3) + 0xA


def lz_decompress(data):
    size = struct.unpack_from("<I", data, 0)[0]
    r = _Bits(data, 4)
    ring = bytearray(1024)
    pos = 0
    out = bytearray()
    while len(out) < size:
        if not r.bit():
            b = r.byte()
            out.append(b)
            ring[pos] = b
            pos = (pos + 1) & 0x3FF
            continue
        n = min(_length(r), size - len(out))
        d = _distance(r)
        for _ in range(n):
            b = ring[(pos - d - 1) & 0x3FF]
            out.append(b)
            ring[pos] = b
            pos = (pos + 1) & 0x3FF
    return bytes(out)


def checksum(data):
    h = 0
    for (w,) in struct.iter_unpack("<I", data[: len(data) // 4 * 4]):
        h ^= w
        h = (h * ((h & 0xFC) | 3)) & 0xFFFFFFFF
    return h


def read_container(blob):
    magic, version, csum, comp = struct.unpack_from("<IIIB", blob, 0)
    body = blob[13:]
    data = lz_decompress(body) if comp else body
    if comp and checksum(data) != csum:
        raise ValueError("checksum mismatch")
    return magic, version, data


def write_container(magic, data, version=0x74):
    """Uncompressed container (the loader accepts it without a checksum
    check; the checksum is still written for tools that verify it)."""
    return struct.pack("<IIIB", magic, version, checksum(data), 0) + data
