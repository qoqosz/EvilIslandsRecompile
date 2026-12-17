"""The original game's tagged element trees (chunk reader game.exe
0x409070 / 0x409EA0): a sequence of elements, each

    u8 tag, size, payload[size]

where size is one byte (size << 1) or, when that byte's low bit is set,
four bytes (size << 1 | 1). A payload is either a value or itself a
sequence of elements; the format does not say which, so parse() guesses
(a payload that parses exactly as elements, recursively) and keeps the
bytes either way, which makes write() exact.
"""
import struct


def elements(b, p=0, end=None):
    """[(tag, payload)] covering b[p:end] exactly, or None."""
    end = len(b) if end is None else end
    out = []
    while p < end:
        if p + 2 > end:
            return None
        tag, s = b[p], b[p + 1]
        if s & 1:
            if p + 5 > end:
                return None
            s = struct.unpack_from("<I", b, p + 1)[0]
            p += 5
        else:
            p += 2
        n = s >> 1
        if p + n > end:
            return None
        out.append((tag, b[p:p + n]))
        p += n
    return out


def size_bytes(n):
    return bytes([n << 1]) if n < 0x80 else struct.pack("<I", n << 1 | 1)


def write(items):
    """items: [(tag, bytes or list)] -> bytes."""
    out = bytearray()
    for tag, v in items:
        body = write(v) if isinstance(v, list) else v
        out += bytes([tag]) + size_bytes(len(body)) + body
    return bytes(out)


def parse(b, depth=0, max_depth=12):
    """Elements with nested lists where a payload looks like elements."""
    items = elements(b)
    if items is None:
        return None
    out = []
    for tag, v in items:
        sub = parse(v, depth + 1) if depth < max_depth and len(v) >= 2 else None
        out.append((tag, sub if sub is not None and _plausible(sub) else v))
    return out


def _plausible(items):
    # Tags are small ids; a value that happens to parse would show big ones.
    return all(t < 0x40 for t, _ in items)


def dump(items, indent=0, out=None, limit=48):
    out = [] if out is None else out
    for tag, v in items:
        if isinstance(v, list):
            out.append(f"{'  ' * indent}{tag}: [{len(v)}]")
            dump(v, indent + 1, out, limit)
        else:
            txt = v[:limit].hex(" ")
            s = ""
            if len(v) == 4:
                i, = struct.unpack("<i", v)
                f, = struct.unpack("<f", v)
                s = f"  i={i} f={f:.4g}"
            elif v and v[-1] == 0 and all(32 <= c < 127 or c >= 0xA0 for c in v[:-1]):
                s = f"  '{v[:-1].decode('cp1250')}'"
            out.append(f"{'  ' * indent}{tag}: ({len(v)}) {txt}{s}")
    return out
