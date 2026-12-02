"""Give the plugin's own records whose object IDs are past a light plugin's 0xFFF free IDs inside the range, by
replacing the 4-byte form IDs in the file itself (1.3).

The Creation Kit numbers the navmeshes it generates past 0xFFF. build.pas renumbers such records through xEdit, which
re-encodes them; island (exterior) navmeshes renumbered that way crashed the Creation Kit as soon as the plugin
loaded. This does the same renumbering without decoding anything: every little-endian occurrence of the old form ID
(record headers, the navmesh index, navmesh edge links, door links) becomes the new one. Run it on the plugin the
Creation Kit saved, before build.py.

    python tools/build/renumber.py "<Data>/Sandbox Room.esp" [--dry-run]

Free IDs are taken like build.pas does: 0x800 up to 0xFFF, then 0x001 up.
"""
from __future__ import annotations

import argparse
import struct
import sys
import zlib
from pathlib import Path

COMPRESSED = 0x00040000


def masters(header_data: bytes) -> int:
    n, p = 0, 0
    while p < len(header_data):
        sig, size = struct.unpack_from('<4sH', header_data, p)
        if sig == b'MAST':
            n += 1
        p += 6 + size
    return n


def records(b: bytes, off: int, end: int, out: list) -> None:
    """(offset, signature, form ID, flags) of every record, recursively."""
    while off < end:
        sig = b[off:off + 4]
        size = struct.unpack_from('<I', b, off + 4)[0]
        if sig == b'GRUP':
            records(b, off + 24, off + size, out)
            off += size
        else:
            flags, fid = struct.unpack_from('<II', b, off + 8)
            out.append((off, sig.decode(), fid, flags))
            off += 24 + size


def rewrite(b: bytes, off: int, end: int, swap) -> bytes:
    """The file from off to end with every record's data passed through swap (groups resized to fit)."""
    parts = []
    while off < end:
        sig = b[off:off + 4]
        size = struct.unpack_from('<I', b, off + 4)[0]
        if sig == b'GRUP':
            inner = rewrite(b, off + 24, off + size, swap)
            head = bytearray(b[off:off + 24])
            struct.pack_into('<I', head, 4, 24 + len(inner))
            head[8:12] = swap(bytes(head[8:12]))  # the label: a cell's or world's form ID for child groups
            parts.append(bytes(head) + inner)
            off += size
        else:
            head = bytearray(b[off:off + 24])
            flags = struct.unpack_from('<I', head, 8)[0]
            data = b[off + 24:off + 24 + size]
            head[12:16] = swap(bytes(head[12:16]))
            if flags & COMPRESSED:
                raw = zlib.decompress(data[4:])
                new = swap(raw)
                data = data if new == raw else struct.pack('<I', len(new)) + zlib.compress(new)
            else:
                data = swap(data)
            struct.pack_into('<I', head, 4, len(data))
            parts.append(bytes(head) + data)
            off += 24 + size
    return b''.join(parts)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('plugin', type=Path)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args(argv)
    b = a.plugin.read_bytes()
    hsize = struct.unpack_from('<I', b, 4)[0]
    own = masters(b[24:24 + hsize]) << 24
    recs: list = []
    records(b, 24 + hsize, len(b), recs)
    mine = {fid & 0xFFFFFF for _, _, fid, _ in recs if fid >> 24 == own >> 24}
    out_of_range = sorted((fid, sig) for _, sig, fid, _ in recs if fid >> 24 == own >> 24 and fid & 0xFFFFFF > 0xFFF)
    if not out_of_range:
        print('nothing past 0xFFF')
        return 0
    free = [i for i in range(0x800, 0x1000) if i not in mine] + [i for i in range(0x001, 0x800) if i not in mine]
    if len(free) < len(out_of_range):
        print('not enough free IDs', file=sys.stderr)
        return 1
    mapping = {}
    for (fid, sig), new in zip(out_of_range, free):
        mapping[struct.pack('<I', fid)] = struct.pack('<I', own | new)
    counts = {k: 0 for k in mapping}

    def swap(data: bytes) -> bytes:
        for old, new in mapping.items():
            n = data.count(old)
            if n:
                counts[old] += n
                data = data.replace(old, new)
        return data

    body = rewrite(b, 24 + hsize, len(b), swap)
    for (fid, sig), new in zip(out_of_range, free):
        print(f'{sig} {fid & 0xFFFFFF:X} -> {new:X}  ({counts[struct.pack("<I", fid)]} occurrences)')
    if a.dry_run:
        return 0
    a.plugin.write_bytes(b[:24 + hsize] + body)
    print('written', a.plugin)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
