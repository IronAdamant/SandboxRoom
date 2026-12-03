"""Make the island building's glass (1.3, test round 3: "transparent walls and roof, custom railings with metal on
each side and glass in the middle") into data/, and install it into the game's Data folder. build.py runs it.

Every piece is a copy of one vanilla glass pane, BldGlassTransExt02.nif: a 256 x 256 quad standing in the local
Y-Z plane (y -128..128, z 0..256, facing +X), with collision (a Havok compressed mesh). A piece is that pane
resized and moved along Y and Z: the quad's vertices, and in the collision the two bounding boxes and the
quantization codec (offset and scale per axis) that the compressed vertices are decoded with, so the collision
keeps matching the glass. It points at its own material, a copy of the game's clean window glass
(GlassCleanUnbroken.BGEM: two-sided, the outdoor reflection cubemap). The Institute's glass (InsGlass02) showed
yellow streaks outdoors.

    python tools/build/island_meshes.py --ack "D:/Coding Projects/AgentCreationKit"
"""
from __future__ import annotations

import argparse
import shutil
import struct
import sys
import tempfile
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / 'data'
PANE_NIF = r'Meshes\Interiors\Building\Glass\BldGlassTransExt02.nif'
PANE_MATERIAL = r'materials\Interiors\Building\GlassGlowExt01.BGEM'
GLASS_BGEM = r'Materials\Shared\GlassCleanUnbroken.BGEM'
FOLDER = 'SandboxRoom\\Island'
MATERIAL = f'Materials\\{FOLDER}\\Glass.BGEM'
HAVOK = 0.0142875  # Havok units per game unit (1 / 69.99125)
BGEM_TWO_SIDED = 48  # byte offset of the two-sided flag in a version 2 BGEM

# name -> (width, height, bottom): the pane's size and the height of its bottom edge, all in game units. Model
# origin: the middle of the pane's width, on its face; z as given (the roof pane is centred on z, so that it lies
# flat around its origin when the reference is turned 90 degrees about Y).
PIECES = {
    'GlassWall': (256, 256, 0),
    'GlassRoof': (256, 256, -128),
    'GlassRail': (228, 84, 10),
}


def material(template: bytes) -> bytes:
    """The game's clean window glass as it is (a copy of its own, to tune here if need be)."""
    assert template[BGEM_TWO_SIDED] == 1
    return template


def floats_at(b: bytes, value: float) -> list[int]:
    pat = struct.pack('<f', value)
    out, k = [], b.find(pat)
    while k >= 0:
        out.append(k)
        k = b.find(pat, k + 1)
    return out


def resize_physics(block: bytearray, sy: float, sz: float, dz: float) -> None:
    """The pane's collision: y scaled by sy, z by sz then moved dz (game units). Its compressed mesh has a shape
    AABB and a section AABB (min x y z 1, max x y z 1) and the section's codec (offset x y z, scale x y z)."""
    half_w, height = 128 * HAVOK, 256 * HAVOK
    mins = floats_at(block, -half_w)  # AABB min y (twice) and the codec's y offset
    maxs = floats_at(block, half_w)   # AABB max y (twice)
    assert len(mins) == 3 and len(maxs) == 2, (mins, maxs)
    for k in mins:
        y, z = struct.unpack_from('<ff', block, k)
        assert z == 0.0
        struct.pack_into('<ff', block, k, y * sy, dz * HAVOK)
    codec = mins[2]
    sx_, qy, qz = struct.unpack_from('<3f', block, codec + 8)
    assert abs(qy - 2 * half_w / 2047) < 1e-6 and abs(qz - height / 1023) < 1e-6, (qy, qz)
    struct.pack_into('<ff', block, codec + 12, qy * sy, qz * sz)
    for k in maxs:
        y, z = struct.unpack_from('<ff', block, k)
        assert abs(z - height) < 1e-5
        struct.pack_into('<ff', block, k, y * sy, z * sz + dz * HAVOK)


def make_model(template: bytes, name: str, width: float, height: float, bottom: float, ack) -> bytes:
    nif = ack.Nif(template)
    d = nif.data
    sy, sz = width / 256, height / 256
    for i, typ, start, end in nif.block_ranges():
        if typ == 'bhkPhysicsSystem':
            block = bytearray(d[start:end])
            resize_physics(block, sy, sz, bottom)
            d[start:end] = block
        if typ == 'BSTriShape':
            p = start
            _, ne = struct.unpack_from('<iI', d, p)
            p += 8 + 4 * ne + 4 + 4 + 52 + 4
            struct.pack_into('<4f', d, p, 0.0, 0.0, bottom + height / 2, float(np.hypot(width, height) / 2))
            p += 16 + 12
            desc, = struct.unpack_from('<Q', d, p)
            p += 8
            _, nv, _ = struct.unpack_from('<IHI', d, p)
            p += 10
            vsize = (desc & 0xF) * 4
            assert nv == 4 and not (desc >> 44) & (1 << 10), 'expected the pane: 4 half-precision vertices'
            for v in range(nv):
                b = p + v * vsize
                x, y, z, bt = np.frombuffer(bytes(d[b:b + 8]), dtype='<f2')
                pos = np.array([x, y * sy, z * sz + bottom, bt], dtype='<f2')
                d[b:b + 8] = pos.tobytes()
    # header strings: the material, and the root node's name
    p = nif.sizes_offset + 4 * nif.num_blocks
    ns, _ = struct.unpack_from('<II', d, p)
    q = p + 8
    for _ in range(ns):
        q += 4 + struct.unpack_from('<I', d, q)[0]
    strings = []
    for s in nif.strings:
        if s == PANE_MATERIAL:
            s = MATERIAL
        elif s == 'BldGlassTransExt02':
            s = 'SBR' + name
        strings.append(s.encode('latin1'))
    assert MATERIAL.encode('latin1') in strings
    table = struct.pack('<II', ns, max(len(s) for s in strings)) + b''.join(
        struct.pack('<I', len(s)) + s for s in strings)
    return bytes(d[:p]) + table + bytes(d[q:])


def build(ack_dir: str, game: Path) -> list[Path]:
    sys.path.insert(0, ack_dir)
    import ack.nif as ack_nif
    from ack.archive import extract_general
    data = game / 'Data'
    with tempfile.TemporaryDirectory() as tmp:
        extract_general(str(data / 'Fallout4 - Meshes.ba2'), [PANE_NIF], tmp)
        extract_general(str(data / 'Fallout4 - Materials.ba2'), [GLASS_BGEM], tmp)
        nif_t = Path(tmp, *PANE_NIF.split('\\')).read_bytes()
        bgem_t = Path(tmp, *GLASS_BGEM.split('\\')).read_bytes()
    meshes, mats = OUT / 'Meshes' / FOLDER.replace('\\', '/'), OUT / 'Materials' / FOLDER.replace('\\', '/')
    for folder in (meshes, mats):
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
    for name, (w, h, bottom) in PIECES.items():
        (meshes / f'{name}.nif').write_bytes(make_model(nif_t, name, w, h, bottom, ack_nif))
    (mats / 'Glass.BGEM').write_bytes(material(bgem_t))
    return [meshes, mats]


def install(folders: list[Path], game: Path) -> None:
    for folder in folders:
        dest = game / 'Data' / folder.relative_to(OUT)
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(folder, dest)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ack', required=True, help='AgentCreationKit checkout')
    ap.add_argument('--game', default='D:/Steam/steamapps/common/Fallout 4')
    a = ap.parse_args()
    install(build(a.ack, Path(a.game)), Path(a.game))
    print(f'{len(PIECES)} glass models made and installed')


if __name__ == '__main__':
    main()
