"""Paint the island's landscape (1.3): over its grass, the beach's sand and, as the water deepens, the sea floor,
as per-vertex alpha layers of every island cell's LAND record. xEdit cannot write those layers (build.pas sets the
grass base textures only), so this rewrites the built plugin's LAND records directly. build.py runs it after the
xEdit build; by hand:

    python tools/build/land_layers.py "<Data>/Sandbox Room.esp"

A LAND record has 33 x 33 vertices, 128 apart, rows from the south edge up, in four quadrants of 17 x 17 (they
share their middle row and column): 0 south-west, 1 south-east, 2 north-west, 3 north-east. Each quadrant has a
base texture (BTXT) and alpha layers (ATXT: texture, quadrant, layer number; VTXT: vertex position in the
quadrant's 17 x 17 grid, row-major from its south-west corner, and opacity).
"""
from __future__ import annotations

import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import make_spec as m  # noqa: E402

COMPRESSED = 0x00040000
GAME = Path('D:/Steam/steamapps/common/Fallout 4')


def subrecords(data: bytes) -> list[tuple[bytes, bytes]]:
    out, p = [], 0
    while p < len(data):
        sig, n = struct.unpack_from('<4sH', data, p)
        out.append((sig, data[p + 6:p + 6 + n]))
        p += 6 + n
    return out


def pack(subs: list[tuple[bytes, bytes]]) -> bytes:
    return b''.join(sig + struct.pack('<H', len(d)) + d for sig, d in subs)


def record_data(b: bytes, off: int) -> tuple[int, bytes]:
    size, flags = struct.unpack_from('<II', b, off + 4)
    data = b[off + 24:off + 24 + size]
    return flags, zlib.decompress(data[4:]) if flags & COMPRESSED else data


def ltex_ids(names: list[str]) -> dict[str, int]:
    """Form IDs of landscape textures in Fallout4.esm (the plugin's first master: its IDs stay as they are)."""
    f = (GAME / 'Data' / 'Fallout4.esm').read_bytes()
    want = {n.encode() + b'\0': n for n in names}
    found, i = {}, f.find(b'LTEX')
    while i >= 0 and len(found) < len(names):
        size, flags, fid = struct.unpack_from('<III', f, i + 4)
        if size < 4096 and not flags & COMPRESSED and f[i + 24:i + 28] == b'EDID':
            n = struct.unpack_from('<H', f, i + 28)[0]
            ed = f[i + 30:i + 30 + n]
            if ed in want:
                found[want[ed]] = fid
        i = f.find(b'LTEX', i + 4)
    missing = set(names) - set(found)
    if missing:
        raise SystemExit(f'landscape textures not found in Fallout4.esm: {missing}')
    return found


def layers(cx: int, cy: int, tex: dict[str, int]) -> list[tuple[bytes, bytes]]:
    """BTXT, ATXT and VTXT subrecords of island cell cx, cy."""
    step = m.CELL_SIZE / 32
    out = []
    for q in range(4):
        i0, j0 = (q % 2) * 16, (q // 2) * 16
        out.append((b'BTXT', struct.pack('<IBBh', tex[m.ISLAND_LAND_TEX], q, 0, -1)))
        sand, seabed = [], []
        for j in range(17):
            for i in range(17):
                x, y = cx * m.CELL_SIZE + (i0 + i) * step, cy * m.CELL_SIZE + (j0 + j) * step
                pos = j * 17 + i
                a = m.sand_opacity(x, y)
                if a > 0.004:
                    sand.append((pos, a))
                a = m.seabed_opacity(m.island_height(x, y))
                if a > 0.004:
                    seabed.append((pos, a))
        layer = 0
        for name, points in ((m.ISLAND_SAND_TEX, sand), (m.ISLAND_SEABED_TEX, seabed)):
            if points:
                out.append((b'ATXT', struct.pack('<IBBH', tex[name], q, 0, layer)))
                out.append((b'VTXT', b''.join(struct.pack('<HHf', pos, 0, a) for pos, a in points)))
                layer += 1
    return out


def rewrite(b: bytes, off: int, end: int, cell: int, grid: dict, edit) -> bytes:
    parts = []
    while off < end:
        sig = b[off:off + 4]
        size = struct.unpack_from('<I', b, off + 4)[0]
        if sig == b'GRUP':
            label, kind = struct.unpack_from('<Ii', b, off + 8)
            inner = rewrite(b, off + 24, off + size, label if kind in (6, 8, 9) else cell, grid, edit)
            head = bytearray(b[off:off + 24])
            struct.pack_into('<I', head, 4, 24 + len(inner))
            parts.append(bytes(head) + inner)
            off += size
        else:
            if sig == b'LAND' and cell in grid:
                flags, data = record_data(b, off)
                data = edit(grid[cell], data)
                if flags & COMPRESSED:
                    data = struct.pack('<I', len(data)) + zlib.compress(data)
                head = bytearray(b[off:off + 24])
                struct.pack_into('<I', head, 4, len(data))
                parts.append(bytes(head) + data)
            else:
                parts.append(b[off:off + 24 + size])
            off += 24 + size
    return b''.join(parts)


def apply(plugin: Path) -> int:
    b = plugin.read_bytes()
    hsize = struct.unpack_from('<I', b, 4)[0]
    tex = ltex_ids([m.ISLAND_LAND_TEX, m.ISLAND_SAND_TEX, m.ISLAND_SEABED_TEX])
    # the island's cells by form ID -> grid coordinates (XCLC), found by their editor IDs
    names = {m.island_cell(x, y).encode() + b'\0': (x, y) for x in m.ISLAND_CELLS for y in m.ISLAND_CELLS}
    grid, i = {}, b.find(b'CELL')
    while i >= 0:
        fid = struct.unpack_from('<I', b, i + 12)[0]
        try:
            _, data = record_data(b, i)
            subs = dict(subrecords(data))
        except (struct.error, zlib.error):
            subs = {}
        if subs.get(b'EDID') in names:
            grid[fid] = names[subs[b'EDID']]
        i = b.find(b'CELL', i + 4)
    done = []

    def edit(xy, data):
        kept = [(s, d) for s, d in subrecords(data) if s not in (b'BTXT', b'ATXT', b'VTXT')]
        done.append(xy)
        return pack(kept + layers(*xy, tex))

    body = rewrite(b, 24 + hsize, len(b), 0, grid, edit)
    plugin.write_bytes(b[:24 + hsize] + body)
    print(f'land layers: {len(done)} island cells painted')
    return len(done)


if __name__ == '__main__':
    apply(Path(sys.argv[1]))
