"""Make the island building's glass (1.3, test round 3: "transparent walls and roof, custom railings with metal on
each side and glass in the middle") into data/, and install it into the game's Data folder. build.py runs it.
Also the freeze sign's box (round 8) and the doorways' blocks and door (round 10), further down.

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


# The freeze button's sign box (round 8: "make one yourself"): a closed box, white with the Institute swap, around
# the button's two back-to-back wall panels, so no edge of them shows. Made from the kit's wall piece
# (HitLgRmMid02Wall01.nif): its face shape (MetalPanelFull02, 4 vertices) becomes the box, the edge trim shape
# and the collision are dropped (the panels inside keep theirs: shots go through the box to the button).
BOX_NIF = r'Meshes\Interiors\HighTech\LgRooms\HitLgRmMid02Wall01.nif'
BOX_HALF_X, BOX_HALF_Y, BOX_TOP = 260, 66, 516  # just past the panels: their ends at 256, faces at 64, top at 512
BOX_STEP = 256  # the face texture repeats every 256 (u 0..1, v 0.125..0.875 down a 256 panel)


def box_quads() -> list:
    """(corner, U, V, normal) per quad: u runs along U, v along V, with U x V = -normal (the kit's texture
    handedness); faces cut in 256 panels so each shows the texture once."""
    hx, hy, top = BOX_HALF_X, BOX_HALF_Y, BOX_TOP
    quads = []
    rows = [(top, top / 2), (top / 2, top / 2)]  # (z of the panel's top, its height)
    for n, start, u in (((0, 1, 0), (hx, hy), (-1, 0)), ((0, -1, 0), (-hx, -hy), (1, 0)),
                        ((1, 0, 0), (hx, -hy), (0, 1)), ((-1, 0, 0), (-hx, hy), (0, -1))):
        length = 2 * (hx if n[0] == 0 else hy)
        pieces = [(k * length / 2, length / 2) for k in range(2)] if n[0] == 0 else [(0, length)]
        for off, width in pieces:
            for ztop, h in rows:
                corner = (start[0] + u[0] * off, start[1] + u[1] * off, ztop)
                quads.append((corner, (u[0] * width, u[1] * width, 0), (0, 0, -h), n))
    for k in range(2):  # the top: u along +x, v along -y
        quads.append(((-hx + k * hx, hy, top), (hx, 0, 0), (0, -2 * hy, 0), (0, 0, 1)))
    return quads


def box_shape_data(quads=None, uv0=None, colour: bool = False) -> tuple[bytes, bytes, int, int]:
    """Vertex data (the kit's 20-byte format: half position + bitangent x, half uv, byte normal + bitangent y,
    byte tangent + bitangent z; its 'tangent' runs with v, 'bitangent' with u; colour: 4 more bytes, white, the
    doors' 24-byte format) and triangles. uv0(corner, normal): the uv at a quad's corner (default: 0, 0.125)."""
    def b(c):
        return int(round((c + 1) / 2 * 255))
    verts, tris = bytearray(), bytearray()
    quads = box_quads() if quads is None else quads
    for k, (p, U, V, n) in enumerate(quads):
        lu, lv = np.linalg.norm(U), np.linalg.norm(V)
        bu, tv = np.array(U) / lu, np.array(V) / lv
        u0, v0 = uv0(p, n) if uv0 else (0.0, 0.125)
        u1, v1 = u0 + lu / BOX_STEP, v0 + 0.75 * lv / BOX_STEP
        for (su, sv), (tu, tvv) in (((0, 0), (u0, v0)), ((1, 0), (u1, v0)), ((1, 1), (u1, v1)), ((0, 1), (u0, v1))):
            pos = np.array(p) + su * np.array(U) + sv * np.array(V)
            verts += np.array([*pos, bu[0]], dtype='<f2').tobytes()
            verts += np.array([tu, tvv], dtype='<f2').tobytes()
            verts += bytes([b(n[0]), b(n[1]), b(n[2]), b(bu[1]), b(tv[0]), b(tv[1]), b(tv[2]), b(bu[2])])
            if colour:
                verts += b'\xff\xff\xff\xff'
        o = 4 * k
        tris += struct.pack('<6H', o, o + 3, o + 2, o + 2, o + 1, o)  # front faces along the normal
    return bytes(verts), bytes(tris), 4 * len(quads), 2 * len(quads)


def rect_quad(axis: int, at: float, sign: int, a0: float, a1: float, b0: float, b1: float) -> tuple:
    """A quad on the plane coordinate[axis] = at, facing sign along that axis, over a0..a1 and b0..b1 of the other
    two axes (in x, y, z order), with U and V picked so that U x V = -normal, V down the face (or for a horizontal
    face, along -y / +y)."""
    n = [0, 0, 0]
    n[axis] = sign
    if axis == 0:    # a: y, b: z; U along +y facing +x (the kit's face), -y facing -x; V down
        u = (0, a1 - a0, 0) if sign > 0 else (0, a0 - a1, 0)
        corner = (at, a0 if sign > 0 else a1, b1)
        return corner, u, (0, 0, b0 - b1), tuple(n)
    if axis == 1:    # a: x, b: z; U along -x facing +y, +x facing -y; V down
        u = (a0 - a1, 0, 0) if sign > 0 else (a1 - a0, 0, 0)
        corner = (a1 if sign > 0 else a0, at, b1)
        return corner, u, (0, 0, b0 - b1), tuple(n)
    # axis 2, a: x, b: y; U along +x; V along -y facing up, +y facing down
    if sign > 0:
        return (a0, b1, at), (a1 - a0, 0, 0), (0, b0 - b1, 0), tuple(n)
    return (a0, b0, at), (a1 - a0, 0, 0), (0, b1 - b0, 0), tuple(n)


def shape_bytes(d: bytes, start: int, end: int, verts: bytes, tris: bytes, nv: int, nt: int, vsize: int,
                desc: int) -> bytes:
    """A BSTriShape block (start..end in d) with new vertices and triangles, and a bounding sphere around them."""
    p = start
    _, ne = struct.unpack_from('<iI', d, p)
    p += 8 + 4 * ne + 4 + 4 + 52 + 4
    pos = np.frombuffer(verts, dtype=np.uint8).reshape(nv, vsize)[:, :8].copy().view('<f2')[:, :3].astype(float)
    centre = (pos.min(0) + pos.max(0)) / 2
    radius = float(np.linalg.norm(pos - centre, axis=1).max())
    head = bytearray(d[start:p]) + struct.pack('<4f', *centre, radius)
    p += 16
    head += d[p:p + 12]
    p += 12
    got, = struct.unpack_from('<Q', d, p)
    assert got == desc, hex(got)
    _, nv0, _ = struct.unpack_from('<IHI', d, p + 8)
    nt0, = struct.unpack_from('<I', d, p + 8)
    assert end == p + 18 + nv0 * vsize + nt0 * 6, 'expected nothing after the triangles'
    return bytes(head) + d[p:p + 8] + struct.pack('<IHI', nt, nv, len(verts) + len(tris)) + verts + tris


def splice(nif, d: bytearray, blocks: dict) -> bytes:
    """d with the blocks given (index -> new bytes) put in, and the header's block size table updated."""
    ranges = {i: (start, end) for i, _, start, end in nif.block_ranges()}
    for i in sorted(blocks, reverse=True):
        start, end = ranges[i]
        d[start:end] = blocks[i]
        struct.pack_into('<I', d, nif.sizes_offset + 4 * i, len(blocks[i]))
    return bytes(d)


# The island building's doorways (round 10: "custom models for those doors, with no gaps, just as you have done
# for the signs"): the kit's door wall and wall pieces left their ends and tops open (the glass showed through
# beside the doorway, into the hollow wall), and the vanilla door's leaves slid out past the wall into the glass.
# Now each doorway is a closed block, made of half blocks (from the wall line to one face, 36 thick, a 256 cell
# wide) on the kit's pieces: each keeps its template's collision (the door wall's has the opening) and gets a new
# face shape (MetalPanelFull02: white with the Institute swap) closed on every side that shows. The front door's
# block is three cells wide (round 11: the leaves slide along its outer face); the door from the room's is one
# cell, closed both sides (it never opens: its leaves stand on the inner block).
FRAME_NIF = r'Meshes\Interiors\HighTech\LgRooms\HitLgRmMid02WallExLg01.nif'
DOOR_NIF = r'Meshes\Interiors\HighTech\Animated\Doors\HitDoorLg01.nif'
LINE, FACE, TOP = -128, -92, 256    # a half block: the wall line, its face (x), its top (z)
OPEN_HALF, OPEN_TOP = 108, 180      # the opening: the door wall's (its collision's)
# name -> (template, opening, end cap at -y, end cap at +y)
HALF_BLOCKS = {'DoorFrame': ('frame', True, False, False),
               'DoorWallEnds': ('wall', False, True, True), 'DoorWallEndNeg': ('wall', False, True, False),
               'DoorWallEndPos': ('wall', False, False, True)}


def half_block_quads(opening: bool, cap_neg: bool, cap_pos: bool) -> list:
    if opening:
        quads = [rect_quad(0, FACE, 1, -128, -OPEN_HALF, 0, TOP), rect_quad(0, FACE, 1, OPEN_HALF, 128, 0, TOP),
                 rect_quad(0, FACE, 1, -OPEN_HALF, OPEN_HALF, OPEN_TOP, TOP),
                 rect_quad(1, -OPEN_HALF, 1, LINE, FACE, 0, OPEN_TOP),    # the jambs, facing into the opening
                 rect_quad(1, OPEN_HALF, -1, LINE, FACE, 0, OPEN_TOP),
                 rect_quad(2, OPEN_TOP, -1, LINE, FACE, -OPEN_HALF, OPEN_HALF)]  # the head, facing down
    else:
        quads = [rect_quad(0, FACE, 1, -128, 128, 0, TOP)]
    quads.append(rect_quad(2, TOP, 1, LINE, FACE, -128, 128))
    if cap_neg:
        quads.append(rect_quad(1, -128, -1, LINE, FACE, 0, TOP))
    if cap_pos:
        quads.append(rect_quad(1, 128, 1, LINE, FACE, 0, TOP))
    return quads


def wall_uv(corner, n) -> tuple:
    """The face continues from cell to cell as the kit's walls do (one panel a cell); the rest starts afresh."""
    if n[0]:
        return (corner[1] + 128) / BOX_STEP, 0.125 + 0.75 * (TOP - corner[2]) / BOX_STEP
    return 0.0, 0.125


def make_half_block(template: bytes, kind: str, opening: bool, cap_neg: bool, cap_pos: bool, ack) -> bytes:
    nif = ack.Nif(template)
    d = bytearray(nif.data)
    ranges = list(nif.block_ranges())
    root = ranges[0][2]
    children, face = {'frame': ((4, 7, 10, 13, 17), 17), 'wall': ((4, 7), 7)}[kind]
    assert struct.unpack_from(f'<iI{len(children)}i', d, root + 72) == (2, len(children), *children)
    struct.pack_into(f'<{len(children)}i', d, root + 80, *[c if c == face else -1 for c in children])
    _, typ, start, end = ranges[face]
    assert typ == 'BSTriShape' and any('MetalPanelFull02' in x for x in nif.strings), nif.strings
    verts, tris, nv, nt = box_shape_data(half_block_quads(opening, cap_neg, cap_pos), wall_uv)
    return splice(nif, d, {face: shape_bytes(d, start, end, verts, tris, nv, nt, 20, 0x0001b00000430205)})


# The doors (round 11: the vanilla door's Open and Close sequences never played on the island, in its own mesh or
# this one, while the same door works in the room; and the leaves clipped in the opening: "push the doors stick
# out"): leaves standing out from the block's face, slid along it by a script (SlidingDoorScript, TranslateTo) instead
# of an animation. A leaf is the vanilla door with only its leaf node Door02 (its collision: x -120..-2, y 0..8,
# z 0..172 from the node, keyframed, so it moves with the reference) and a new closed slab over it; no controller.
# The load door back to the room (it never opens) is the same with Door04 too, the pair side by side, closed, on a
# closed block (round 11: an opening behind them showed the sky past their edges). Each leaf node is moved (not only
# its slab) so its collision, which the player activates, stands with the slab.
# model name -> {leaf node: (x0, x1, y0, y1) of the slab from the node, the node's y}: the node goes to x 0; the
# vanilla collision is y 0..8 from Door02, -8..0 from Door04
LEAF_W, LEAF_T, LEAF_TOP = 122, 8, OPEN_TOP + 10   # past the opening's sides (108 from the middle) and top
DOOR_MODELS = {'DoorLeaf': {'Door02': (-LEAF_W, 0, 0, LEAF_T, 0)},
               'LoadDoor': {'Door02': (-LEAF_W, 0, 0, LEAF_T, 37), 'Door04': (0, LEAF_W, -LEAF_T, 0, 37 + LEAF_T)}}


def leaf_quads(x0, x1, y0, y1) -> list:
    z0, z1 = 0, LEAF_TOP
    return [rect_quad(1, y1, 1, x0, x1, z0, z1), rect_quad(1, y0, -1, x0, x1, z0, z1),
            rect_quad(0, x1, 1, y0, y1, z0, z1), rect_quad(0, x0, -1, y0, y1, z0, z1),
            rect_quad(2, z1, 1, x0, x1, y0, y1), rect_quad(2, z0, -1, x0, x1, y0, y1)]


def leaf_uv(corner, n) -> tuple:
    if n[1]:
        return corner[0] / BOX_STEP, 0.125 + 0.75 * (LEAF_TOP - corner[2]) / BOX_STEP
    return 0.0, 0.125


def make_door_model(template: bytes, leaves: dict, ack) -> bytes:
    nif = ack.Nif(template)
    d = bytearray(nif.data)
    ranges = list(nif.block_ranges())
    root = ranges[0][2]
    struct.pack_into('<i', d, root + 12, -1)  # no controller manager: nothing animates
    names = {}
    for i, typ, start, end in ranges:
        if typ == 'NiNode' and i:
            names[nif.strings[struct.unpack_from('<i', d, start)[0]]] = (i, start)
    children = struct.unpack_from('<I4i', d, root + 76)
    assert children[0] == 4 and set(children[1:]) == {i for i, _ in names.values()}, children
    struct.pack_into('<4i', d, root + 80, *[c if any(names[n][0] == c for n in leaves) else -1 for c in children[1:]])
    blocks = {}
    for name, (x0, x1, y0, y1, node_y) in leaves.items():
        i, start = names[name]
        struct.pack_into('<2f', d, start + 16, 0.0, node_y)  # the node at x 0 (the vanilla had it slid)
        kids = struct.unpack_from('<5i', d, start + 76)
        struct.pack_into('<5i', d, start + 76, kids[0], -1, -1, -1, -1)
        _, _, cs, ce = ranges[kids[0]]
        verts, tris, nv, nt = box_shape_data(leaf_quads(x0, x1, y0, y1), leaf_uv, colour=True)
        blocks[kids[0]] = shape_bytes(d, cs, ce, verts, tris, nv, nt, 24, 0x0003b00005430206)
    return splice(nif, d, blocks)


def make_box(template: bytes, ack) -> bytes:
    nif = ack.Nif(template)
    d = bytearray(nif.data)
    ranges = list(nif.block_ranges())
    types = [t for _, t, _, _ in ranges]
    assert types == ['NiNode', 'BSXFlags', 'bhkNPCollisionObject', 'bhkPhysicsSystem', 'BSTriShape',
                     'BSLightingShaderProperty', 'BSShaderTextureSet', 'BSTriShape', 'BSLightingShaderProperty',
                     'BSShaderTextureSet'], types
    root, bsx, face = ranges[0][2], ranges[1][2], ranges[7]
    # the root: no collision, only the face shape (its children: the trim shape, 4, and the face, 7)
    assert struct.unpack_from('<iI2i', d, root + 72) == (2, 2, 4, 7)
    struct.pack_into('<iI2i', d, root + 72, -1, 2, -1, 7)
    struct.pack_into('<I', d, bsx + 4, 0)  # no Havok
    # the face shape, rewritten as the box
    _, start, end = face[0], face[2], face[3]
    p = start
    _, ne = struct.unpack_from('<iI', d, p)
    p += 8 + 4 * ne + 4 + 4 + 52 + 4
    struct.pack_into('<4f', d, p, 0.0, 0.0, BOX_TOP / 2, float(np.linalg.norm([BOX_HALF_X, BOX_HALF_Y, BOX_TOP / 2])))
    p += 16 + 12
    desc, = struct.unpack_from('<Q', d, p)
    assert desc == 0x0001b00000430205, hex(desc)
    p += 8
    verts, tris, nv, nt = box_shape_data()
    shape = bytes(d[start:p]) + struct.pack('<IHI', nt, nv, len(verts) + len(tris)) + verts + tris
    assert end - (p + 10 + 4 * 20 + 2 * 6) == 0, 'expected the face: 4 vertices, 2 triangles, nothing after'
    sizes = nif.sizes_offset
    struct.pack_into('<I', d, sizes + 4 * 7, len(shape))
    return bytes(d[:start]) + shape + bytes(d[end:])


def build(ack_dir: str, game: Path) -> list[Path]:
    sys.path.insert(0, ack_dir)
    import ack.nif as ack_nif
    from ack.archive import extract_general
    data = game / 'Data'
    with tempfile.TemporaryDirectory() as tmp:
        extract_general(str(data / 'Fallout4 - Meshes.ba2'), [PANE_NIF, BOX_NIF, FRAME_NIF, DOOR_NIF], tmp)
        extract_general(str(data / 'Fallout4 - Materials.ba2'), [GLASS_BGEM], tmp)
        nif_t = Path(tmp, *PANE_NIF.split('\\')).read_bytes()
        box_t = Path(tmp, *BOX_NIF.split('\\')).read_bytes()
        frame_t = Path(tmp, *FRAME_NIF.split('\\')).read_bytes()
        door_t = Path(tmp, *DOOR_NIF.split('\\')).read_bytes()
        bgem_t = Path(tmp, *GLASS_BGEM.split('\\')).read_bytes()
    meshes, mats = OUT / 'Meshes' / FOLDER.replace('\\', '/'), OUT / 'Materials' / FOLDER.replace('\\', '/')
    for folder in (meshes, mats):
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True)
    for name, (w, h, bottom) in PIECES.items():
        (meshes / f'{name}.nif').write_bytes(make_model(nif_t, name, w, h, bottom, ack_nif))
    (mats / 'Glass.BGEM').write_bytes(material(bgem_t))
    (meshes / 'SignBox.nif').write_bytes(make_box(box_t, ack_nif))
    for name, (kind, opening, cap_neg, cap_pos) in HALF_BLOCKS.items():
        t = frame_t if kind == 'frame' else box_t
        (meshes / f'{name}.nif').write_bytes(make_half_block(t, kind, opening, cap_neg, cap_pos, ack_nif))
    for name, leaves in DOOR_MODELS.items():
        (meshes / f'{name}.nif').write_bytes(make_door_model(door_t, leaves, ack_nif))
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
    print(f'{len(PIECES)} glass models, the sign box, {len(HALF_BLOCKS)} doorway half blocks and the doors made '
          'and installed')


if __name__ == '__main__':
    main()
