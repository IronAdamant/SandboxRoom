"""Generate the build spec (work/spec.txt) for tools/xedit/build.pas from the game data scan (work/scan/*.tsv).

    python tools/build/make_spec.py

Everything about the room lives here: layout, chest contents, spawn lists and the DLC add-ons.
Coordinates are game units (about 1.4 cm each); +X is east, +Y north. One interior cell:

    main hall (X0..X1, Y0..Y1), three storeys:  west: stations (north wall), entry point, and the storage
                                                sections (signed rows of filing cabinets along the walls); then
                                                the firing lane with galleries at storeys 1 and 2; east: four
                                                walled target bays with holographic targets
    lobby (south of the hall, through a door):  the arena terminals
    arena (south of the lobby, two doors):      terrain; spawns wake up while the player is inside
    Perks & Stats (north of the hall, a door):  terminals for S.P.E.C.I.A.L., perks, perk points, level and faction
                                                relations (since 1.1)
    Hack and Lock Practice (west of the hall,   locked chests on a table and locked terminals, Novice to Master,
    a door):                                    and a chest of bobby pins

Signs are generated models (tools/build/signs.py renders their textures): make_spec records every sign it places
in work/signs.json.
"""
from __future__ import annotations

import csv
import functools
import json
import os
from dataclasses import dataclass, field
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCAN = REPO / 'work' / 'scan'
SPEC = REPO / 'work' / 'spec.txt'
SIGNS_JSON = REPO / 'work' / 'signs.json'

MAIN = 'Sandbox Room.esp'
AUTHOR = 'Deadmansprice'
DESCRIPTION = ('Sandbox Room: a testing facility reached by holotape. Refilling storage, crafting stations, a target '
               'range with holographic targets, an arena whose enemies wake when you walk in, a Perks & Stats '
               'room for S.P.E.C.I.A.L., perks, level and faction relations, a Hack and Lock Practice room, and an '
               'outdoor island. Requires all DLC.')
# One plugin for everything (since 1.0): the DLC content is part of Sandbox Room.esp, so it needs these masters, in
# load order. (Before, each DLC had its own add-on plugin; most copies of the game now include all the DLC.)
DLC_MASTERS = ['DLCRobot.esm', 'DLCCoast.esm', 'DLCworkshop02.esm', 'DLCworkshop03.esm', 'DLCNukaWorld.esm']
CELL = 'SandboxRoom'  # the CK drops underscores from cell editor IDs; also the coc name

# The kit: Fallout 4's high-tech interior pieces (Mass Fusion) in the Institute's clean white finish. Everything sits
# on a 256 grid; a wall piece fills the -X edge of its cell, one storey per tier (Mid02 0-256, Mid 256-512,
# Top 512-752). Floors are slabs with their top at the placed height; seen from below they make the ceiling.
G = 256
WALL_TIERS = ('Mid02', 'Mid', 'Top')
WALL_TOP, H1, H2 = 752, 256, 512           # ceiling height, gallery decks at storeys 1 and 2
STAIRS_TOP_END = 64                        # HitExtIntStairs1Story01: its top platform (z 256) ends at local y 64
SWAP = 'swap=@HitInstituteThemeSwap01'
FLOOR_BASE = '@HitFloorSolidFull01'
LIGHT_BASE, LIGHT_RADIUS = '@InstituteLightWhite01NS', 1100
# The cell's directional ambient light (from each of the six sides), copied from the Institute lighting template as the
# game's Institute cells do: a cell never inherits it. The cell's default, full white from every side, lit everything
# evenly, flattening faces and drowning out face lights (a player report after 1.1).
DIRECTIONAL_AMBIENT = {'X+': (20, 23, 27), 'X-': (23, 28, 32), 'Y+': (24, 28, 31), 'Y-': (22, 27, 31),
                       'Z+': (19, 19, 23), 'Z-': (27, 32, 37)}
# Everything else from the template (XCLL\Inherits, bit 0 first: ambient colour, directional colour, fog colour, fog
# near, fog far, directional rotation, directional fade, clip distance, fog power, fog max, light fade distances)
# except the fog's distances and strength: no fog (1.2). The template's fog (from 2500 to full at 6000, bluish
# white) hazed the far end of the hall and the arena, both about 6100 long.
CELL_INHERITS = '11100111101'
CELL_FOG = {'Fog Near': 100000, 'Fog Far': 200000, 'Fog Max': 0}
# Lighting terminal (1.2): the room's lights dim in steps (a player report: too bright without an ENB). Each light
# is placed once per level, with a copy of LIGHT_BASE whose fade (its brightness, 4.0 for LIGHT_BASE) is that
# percentage of it, all of a level under one enable-parent marker; the terminal enables one marker and disables the
# rest. Papyrus cannot change a light's brightness, so this is how a light dims without F4SE. 100 keeps
# LIGHT_BASE itself, the lighting of 1.0 and 1.1 (those references keep their editor IDs).
LIGHT_FADE = 4.0
LIGHT_LEVELS = [20, 40, 60, 80, 100]       # menu items 1-5 (LightingTerminalScript: item N is level N)
LIGHT_DEFAULT = 60
LIGHT_GLOBAL = 'SBR_LightLevel'            # the current level in percent, for the terminal's text

# Main hall bounds. West to east: crafting and chests, the open arena (ARENA_X to LANE_X), the firing lane under
# the galleries (LANE_X to BAY_X) and the target bays (BAY_X to X1).
X0, X1, Y0, Y1 = -1536, 4608, -1024, 1024
ARENA_X, LANE_X, BAY_X = 1024, 2560, 3072
HALL_DOOR_X = 640                          # the door in the hall's south wall, to the lobby
DOOR_SILL_LIFT = 1                         # doorway wall pieces sit this far up, see wall_ring()
# Navmesh generation: build with SBR_NAVCUT=1 (adds walls over the arena doorways), generate the navmesh in the
# Creation Kit, save, then build normally (the walls go; the navmesh stays cut, the arena an island).
NAVCUT = os.environ.get('SBR_NAVCUT') == '1'
DROP_NAVM = os.environ.get('SBR_DROPNAVM', '')
# SBR_NAVSKIP=PREFIX,PREFIX: leave out the references whose editor IDs start with these (finding what crashes the
# Creation Kit's Recast in a cell; a normal build puts them back)
NAV_SKIP = tuple(p for p in os.environ.get('SBR_NAVSKIP', '').split(',') if p)

# The wing: lobby (terminals), then the AI arena through a door on each side of them.
LX0, LX1, LY0, LY1 = -256, 1536, -1536, -1024
AX0, AX1, AY0, AY1 = -1536, 4608, -5632, -1536
WING_DOORS_X = [128, 1152]
AI_TERMINAL_Y = LY0 + 106                  # against the lobby's south wall, facing the hall door
AI_TERMINAL_X, AI_TERMINAL_PITCH = 260, 190  # base game's; the add-ons' follow (Dlc.ai_terminal_x), then the Modded
                                           # one (1.3): the row centred on the hall door between the two arena doors
MODDED_TERMINAL_X = AI_TERMINAL_X + 4 * AI_TERMINAL_PITCH
# Arena rounds (ArenaZoneScript): the player cannot die in the arena; going down ends the round, the enemies freeze
# back at their spawn points, healed, and the next round starts ROUND_COUNTDOWN seconds after the player is up. The
# holotape's safety net (SafetyNetScript, off by default) does the same anywhere: going down brings the player to the
# room, healed.
ROUND_COUNTDOWN = 13
SAFETY_NET = 'SBR_SafetyNet'
BALCONY_X0, BALCONY_X1 = -1024, 3072       # arena balconies along its north wall, two cells deep

# Perks & Stats (1.1): a small room north of the hall, through a door in the hall's north wall (between the power
# armor cabinets, which end at x 1440, and the gallery stairs). Six terminals stand in a row against its north wall,
# facing the door, each with a label. The room is centred on the door.
PX0, PX1, PY0, PY1 = 1024, 2304, Y1, Y1 + 3 * G
PERKS_DOOR_X = 1664
PERKS_SIGN_Z = 420                         # over the door; at the ARENA sign's 330 it would touch the end of the
                                           # POWER ARMOR header (z 300, up to x 1474)
PERKS_TERMINAL_Y, PERKS_TERMINAL_PITCH = PY1 - 106, 160
SPECIAL = ['Strength', 'Perception', 'Endurance', 'Charisma', 'Intelligence', 'Agility', 'Luck']
SPECIAL_MAX = 15                           # SpecialTerminalScript.MaxValue
PERK_POINTS_ADD = [1, 5, 10, 25]           # item N adds N (taking points away does not work: 1.1 testing)
LEVELS_UP = [1, 5, 10, 25, 50]
# (menu text, faction editor IDs): story factions on one terminal, hostile groups on another. Each faction submenu
# offers the relations it is not in now, and the terminal shows the current one (a global per group, SBR_PSState_*,
# kept by FactionTerminalScript and read back from the game by FactionStatusScript). The hostile groups get no
# Neutral: all their people are Very Aggressive, which attacks neutrals on sight, so neutral plays out as hostile.
MAJOR_FACTIONS = [('Minutemen', ['MinutemenFaction']), ('Brotherhood of Steel', ['BrotherhoodofSteelFaction']),
                  ('Railroad', ['RailroadFaction']), ('Institute', ['InstituteFaction'])]
HOSTILE_GROUPS = [('Raiders', ['RaiderFaction']), ('Gunners', ['GunnerFaction']),
                  ('Super Mutants', ['SuperMutantFaction', 'MutantHoundFaction']),
                  ('Children of Atom', ['ChildrenOfAtomFaction']), ('Triggermen', ['TriggermanFaction']),
                  ('The Forged', ['TheForgedFaction']), ('Synths', ['SynthFaction']),
                  ('Rust Devils', ['DLC01RaiderFaction']), ('Mechanist robots', ['DLC01MechanistFaction', 'DLC01MechBotFaction']),
                  ('Trappers', ['DLC03TrapperFaction', 'DLC03TrapperFactionCoast', 'DLC03TrapperFactionWoods']),
                  ('Disciples', ['DLC04GangDisciplesFaction']), ('Operators', ['DLC04GangOperatorsFaction']),
                  ('The Pack', ['DLC04GangPackFaction'])]
# Hack and Lock Practice: a room west of the hall, through a door in the hall's west wall between the Misc cabinets
# (up to y -124) and the Aid cabinets (from y 302), behind the arrival point. Footlockers stand on a row of Institute
# tables along its north wall and standing terminals against its south wall, each row running Novice to Master away
# from the door, all empty. The chest at the door end of the table is unlocked and holds bobby pins (refilled like the
# cabinets). Picked or hacked, each locks again at its level (RelockScript).
HX0, HX1, HY0, HY1 = X0 - 4 * G, X0, -G, 2 * G
HACK_DOOR_Y = (HY0 + HY1) // 2
HACK_TITLE = 'Hack and Lock Practice'
# the lock levels in XLOC, as the game reads them (xEdit names them right; 0/25/50/75 showed a tier low in 1.1 testing)
LOCK_LEVELS = [('Novice', 25), ('Advanced', 50), ('Expert', 75), ('Master', 100)]
TABLE, TABLE_LEN, TABLE_DEPTH, TABLE_TOP = '@InstituteTable01', 152, 71, 56     # long side on local X
TABLES = 3
# the game's footlocker (Props\FootLocker01.nif, 54 x 22 x 23, long side on local X) is only in a QA container
FOOTLOCKER, CHEST_PITCH = '@QAMiscComponentChest', 88
FOOTLOCKER_SOUNDS = ('@DRScTrunkIndustrialOpen', '@DRScTrunkIndustrialClose')  # DN116MilitaryBotChest's
BOBBY_PIN_COUNT = 100
HACK_TERMINAL_Y, HACK_TERMINAL_PITCH = HY0 + 106, 160

ARENA_SPAWNS = [(0, -2700), (1500, -2550), (3000, -2700), (600, -3700), (2300, -3700), (3700, -3600),
                (-700, -3500), (1500, -4500), (2900, -4800)]
# (base, x, y, z, rotation): mounds, outcrops, boulders and dead trees; the spawn points stay in the open
TERRAIN = [
    ('RockCliff07', -1300, -5300, -300, 45), ('QryMoundRocksTall03dirtyALL', 4100, -5200, -40, 200),
    ('QryMoundLargeGravel01dirtyALL', 2500, -5300, -60, 10), ('QryMoundRocksTall01dirtyALL', -200, -4600, -40, 0),
    ('QryMoundRocksTall03dirtyALL', 4000, -3000, -40, 90), ('QryMoundRocksMed01dirtyALL', 800, -3000, 0, 30),
    ('QryMoundRocksMed03dirtyALL', 2600, -3100, 0, 120), ('QryMoundRocksLow01dirtyALL', -1000, -2500, 0, 0),
    ('QryMoundRocksLow04dirtyALL', 2200, -4300, 0, 60), ('CaveMoundDirtHill02', 3000, -4300, 0, 0),
    ('RockBlastedForestBoulder01', 1900, -2900, 40, 15), ('RockBlastedForestBoulder02', 300, -4300, 50, 70),
    ('RockBlastedForestBoulder03', 3600, -2400, 40, 160),
    ('TreeBlastedForestDestroyedUpright03', 1000, -4100, -120, 0),
    ('TreeBlastedForestDestroyedStump01', 2700, -2500, 0, 0), ('TreeBlastedForestDestroyedStump02', -800, -3900, 0, 0),
    ('TreeBlastedForestDestroyedFallen01', 3500, -4000, 0, 70),
    ('TreeBlastedForestDestroyedFallen03', 500, -2300, 0, 30), ('TreeBlastedForestDestroyedStump03', 4300, -2400, 0, 0),
    ('QryRockM01dirtyALL', 1200, -3600, 0, 0), ('QryRockM03dirtyALL', 2900, -3800, 0, 50),
    ('QryRockM04dirtyALL', -300, -3200, 0, 100), ('RockBoulder02_GS', 2000, -2400, 0, 0),
    ('RockBoulder03_GS', 4200, -4400, 0, 0), ('QryMoundRocksSmall04dirtyALL', 1700, -3300, 0, 0),
    ('QryMoundRocksSmall02dirtyALL', 4300, -3500, 0, 0), ('CaveMoundRocksMed01', -1100, -3000, 0, 0),
]

# Target bays, south to north, each BAY_WIDTH wide. Targets stand BAY_TARGET_DEPTH into the bay. Every target
# shows the game's hologram effect (Shaun's, in the Institute). The single and group bays use the room's own
# hologram targets (HOLO_TARGETS: copies of the game's enemy templates, without loot); the legendary bay uses the
# game's legendary enemies.
BAY_WIDTH, BAY_TARGET_DEPTH = 512, 700
HOLOGRAM_SHADER = '@SBR_HologramFXS'
# The hologram: a copy of the power armor targeting highlight (an additive glow over the solid model, with scan
# lines scrolling across it) without its orange gradient, coloured blue and kept on. Shaun's hologram shader
# subtracts instead, which washes models out to white or erases them.
HOLOGRAM_FIELDS = {
    'Fill/Texture Effect - Color Key 1': (40, 120, 255), 'Fill/Texture Effect - Color Key 2': (80, 170, 255),
    'Fill/Texture Effect - Color Key 3': (40, 120, 255), 'Edge Effect - Color': (120, 210, 255),
}
HOLOGRAM_VALUES = {
    'Fill/Texture Effect - Presistent Alpha Ratio': 0.45, 'Fill/Texture Effect - Full Alpha Ratio': 0.45,
    'Edge Effect - Persistent Alpha Ratio': 0.9, 'Edge Effect - Full Alpha Ratio': 1.0, 'Edge Effect - Fall Off': 1.5,
    'Fill/Texture Effect - Alpha Pulse Amplitude': 0.1,
    # flags: the targeting highlight's, without "Membrane Grayscale Color/Alpha" (they take the gradient's colour)
    'Flags': '000100010001000111',
}
HOLO_XP_OFFSET = -100                      # target kills give no XP
HOLO_TARGETS = [('SBR_HoloHuman', 'EncRaider01Template', 'Hologram Human'),
                ('SBR_HoloSuperMutant', 'EncSuperMutantTemplate', 'Hologram Super Mutant'),
                ('SBR_HoloDeathclaw', 'EncDeathclaw01Template', 'Hologram Deathclaw')]
BAYS = [
    {'key': 'Single', 'title': 'Single target', 'count': 1,
     'types': [('Human', 'SBR_HoloHuman'), ('Super mutant', 'SBR_HoloSuperMutant'),
               ('Deathclaw', 'SBR_HoloDeathclaw')]},
    {'key': 'Group', 'title': 'Group of five (area damage)', 'count': 5,
     'types': [('Humans', 'SBR_HoloHuman'), ('Super mutants', 'SBR_HoloSuperMutant'),
               ('Deathclaws', 'SBR_HoloDeathclaw')]},
    {'key': 'Legendary', 'title': 'Legendary target', 'count': 1,
     'types': [('Legendary human', 'LCharRaiderLegendary'),
               ('Legendary super mutant', 'LCharSuperMutantAllLegendary'),
               ('Legendary deathclaw', 'LCharDeathclawLegendary')]},
    {'key': 'Circles', 'title': 'Target circles', 'count': 0, 'types': []},
]
HEALTH_LABELS = ['game default', '100', '1,000', '10,000', '100,000']  # menu items 10-14
PA_FRAMES_X = [620, 760, 900]              # beside the power armor station

# Z rotations that turn furniture and containers so their front (the side the player uses, local -Y) faces a
# direction. Checked in the Creation Kit: at 0 the player marker is on the south side. Heading markers are
# different: their arrow is local +Y, so a marker at 90 points east.
FACE_SOUTH, FACE_WEST, FACE_NORTH, FACE_EAST = 0, 90, 180, 270
FACE_WEST_MARKER = 270  # for things whose front is local +Y (heading markers, the target stands)
FACE = {'S': FACE_SOUTH, 'W': FACE_WEST, 'N': FACE_NORTH, 'E': FACE_EAST}
# Signs show their text on local +X; the Institute wall shelf sticks out towards local +Y.
SIGN_RZ = {'E': 0, 'S': 90, 'W': 180, 'N': 270}
SHELF_RZ = {'N': 0, 'E': 90, 'S': 180, 'W': 270}

# Storage: each section is a row of cabinets against a wall, read left to right by a player facing the wall:
# base game categories first, then one cabinet per add-on that has items of the section. Over the row: a header
# sign on the wall, an Institute shelf under it, and a label on top of each cabinet.
# Walls: (direction the row faces, axis the row runs along, step direction along that axis, wall coordinate).
WALLS = {'S': ('N', 'x', -1, Y0), 'N': ('S', 'x', 1, Y1), 'W': ('E', 'y', 1, X0)}
WALL_FACE = 32                             # the kit's wall pieces are 32 deep (36 at the top tier)
CABINET = '@HighTechFilingCabinet01ACleanTall'  # 56 x 56 x 125, drawers at the front (local -Y)
CABINET_DEPTH, CABINET_TOP, SLOT_PITCH = 56, 125, 76
LABEL_W, LABEL_H = 64, 16                  # cabinet labels; textures 512 x 128
HEADER_W, HEADER_H, HEADER_Z = 448, 112, 300  # section headers; textures 1024 x 256
SHELF_W, SHELF_Z = 130, 190                # InstituteShelfA01
AI_SIGN_Z = 330                            # over the hall's door to the lobby (the door frame tops out near 250)

# (key, header text, wall, centre along the wall, base game cabinets in order)
SECTIONS = [
    ('Weapons', 'WEAPONS & AMMO', 'S', -880,
     ['Ballistic Guns', 'Energy Weapons', 'Heavy Weapons', 'Melee Weapons', 'Explosives', 'Ammo']),
    ('Apparel', 'APPAREL', 'S', -6, ['Armor', 'Clothing', 'Headwear', 'Dogmeat Gear']),
    ('Mods', 'MODS', 'S', 1100, ['Weapon Mods', 'Armor Mods']),
    ('PowerArmor', 'POWER ARMOR', 'N', 1250, ['Power Armor', 'Power Armor Mods']),
    ('Aid', 'AID', 'W', 520, ['Medicine and Chems', 'Food', 'Drinks']),
    ('Misc', 'MISCELLANEOUS', 'W', -380, ['Junk', 'Magazines', 'Bobbleheads']),
]
# Add-on cabinet names per section ("Far Harbor Weapons").
# The add-ons' ammo goes in the base game Ammo cabinet, so their Weapons cabinets hold weapons only.
DLC_SECTION_NAMES = {'Weapons': 'Weapons', 'Apparel': 'Apparel', 'Mods': 'Mods',
                     'PowerArmor': 'Power Armor', 'Aid': 'Aid', 'Misc': 'Miscellaneous'}


@dataclass
class Item:
    file: str
    oid: str          # object ID without the load-order byte
    sig: str
    edid: str
    name: str
    flags: int
    model: str
    keywords: set
    components: int

    @property
    def token(self) -> str:
        return f'{self.file}:{self.oid}'


def load_items() -> list[Item]:
    out = []
    with open(SCAN / 'items.tsv', encoding='utf8', errors='replace') as f:
        for r in csv.reader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
            r += [''] * (13 - len(r))
            out.append(Item(r[0], r[1][2:], r[2], r[3], r[4].strip(), int(r[5] or '0', 16), r[8],
                            set(filter(None, r[9].split(','))), int(r[10] or 0)))
    return out


BOBBY_PIN = Item('Fallout4.esm', '00000A', 'MISC', 'BobbyPin', 'Bobby Pin', 0, '', set(), 0)

# NPC and quest weapons that look like player ones: a quest's nuke on the Broadsider model, the mini nuke a Suicider
# super mutant carries, Nuka-World's fake alien blaster turret
SKIP_WEAPONS = {'MS02NukeMissileFar', 'FatManBomb', 'DLC04FakeAlienBlasterTurret'}
SKIP_WORDS = ('test', 'dummy', 'donotuse', 'do not use', 'unused', 'debug', 'zzz', 'cut ')


def usable(i: Item) -> bool:
    text = (i.edid + ' ' + i.name).lower()
    return bool(i.name) and not i.flags & 0x4 and not any(w in text for w in SKIP_WORDS)


AMMO_LIST = 'SBR_AmmoList'
AMMO_COUNTS = {'AmmoFusionCore': 10, 'AmmoFatManMiniNuke': 25, 'AmmoMissile': 50, 'AmmoCannonBall': 25,
               'AmmoAlienBlaster': 500, 'AmmoFlamerFuel': 2000}


EXPLOSIVE_TYPES = {'WeaponTypeGrenade', 'WeaponTypeMine', 'WeaponTypeThrown', 'WeaponTypePulseGrenade',
                   'WeaponTypePulseMine'}
MELEE_TYPES = {'WeaponTypeMelee1H', 'WeaponTypeMelee2H', 'WeaponTypeUnarmed', 'WeaponTypeHandToHand'}
ENERGY_TYPES = {'WeaponTypeLaser', 'WeaponTypePlasma', 'WeaponTypeAlienBlaster', 'WeaponTypeGammaGun',
                'WeaponTypeGaussRifle', 'WeaponTypeCryolator', 'modskill_EnergyGuns', 'dn_weap_EnergyGun'}
CHEM_TYPES = {'ObjectTypeChem', 'ObjectTypeStimpak', 'ObjectTypeSyringerAmmo', 'ChemTypeStealthBoy'}
DRINK_TYPES = {'ObjectTypeDrink', 'ObjectTypeNukaCola', 'ObjectTypeAlcohol', 'ObjectTypeWater',
               'ObjectTypeCaffeinated'}
HEAD_TYPES = {'ArmorTypeHat', 'ArmorTypeHelmet', 'ArmorBodyPartHead', 'ArmorBodyPartEyes'}


def chest_of(i: Item) -> tuple[str, int] | None:
    """Which cabinet category an item goes in (see SECTIONS), and how many of it."""
    kw = i.keywords
    if i.sig == 'WEAP':
        # workshop-internal and placeholder weapons: e.g. the Contraptions firework mortar's shells (DLC05Workshop...
        # "Mortar"), the Creation Club VR workshop's VRWorkshopShared_..._NonPlayable
        if (not i.model or i.edid.startswith(('Unarmed', 'Turret')) or i.edid in SKIP_WEAPONS
                or any(w in i.edid.lower() for w in ('workshop', 'nonplayable'))):
            return None
        if kw & EXPLOSIVE_TYPES or any(w in i.name for w in ('Grenade', 'Mine')):
            return 'Explosives', 1
        if kw & MELEE_TYPES:
            return 'Melee Weapons', 1
        if 'WeaponTypeHeavyGun' in kw:
            return 'Heavy Weapons', 1
        if kw & ENERGY_TYPES:
            return 'Energy Weapons', 1
        return 'Ballistic Guns', 1
    if i.sig == 'AMMO':
        return 'Ammo', AMMO_COUNTS.get(i.edid, 500)
    if i.sig == 'ARMO':
        if i.edid.lower().startswith(('skin', 'naked')):
            return None
        if 'ArmorTypePower' in kw:
            return 'Power Armor', 1
        if 'ClothingDogmeat' in kw:
            return 'Dogmeat Gear', 1
        if kw & HEAD_TYPES:
            return 'Headwear', 1
        if {'ObjectTypeArmor', 'ObjectTypeArmorLeg'} & kw or any(k.startswith('ma_armor') and 'lining' not in k.lower()
                                                                  for k in kw):
            return 'Armor', 1
        return 'Clothing', 1
    if i.sig == 'ALCH':
        if not i.model:
            return None
        if kw & CHEM_TYPES:
            return 'Medicine and Chems', 10
        return ('Drinks', 10) if kw & DRINK_TYPES else ('Food', 10)
    if i.sig == 'BOOK':
        return ('Magazines', 1) if 'PerkMagKeyword' in kw else None
    if i.sig == 'MISC':
        if 'ObjectTypeLooseMod' in kw:
            e = i.edid.lower()
            if e.startswith('miscmod_pa_'):
                return 'Power Armor Mods', 5
            if e.startswith(('miscmod_mod_armor', 'miscmod_mod_clothes')) or 'Armor' in i.name:
                return 'Armor Mods', 5
            return 'Weapon Mods', 5
        if i.edid.lower().startswith('bobblehead'):
            return 'Bobbleheads', 1
        if i.edid == 'Caps001':
            return 'Junk', 25000
        if i.components:
            return 'Junk', 25
    return None


SECTION_OF = {cat: key for key, _, _, _, cats in SECTIONS for cat in cats}


def key_of(name: str) -> str:
    return ''.join(c for c in name if c.isalnum())


@dataclass
class Dlc:
    key: str           # short name used in editor IDs
    title: str         # player-facing name, also the plugin suffix
    master: str
    ai_terminal_x: int  # slot in the lobby's row of AI arena terminals (0: no spawns)
    stations: list = field(default_factory=list)   # (base token, x, rotation) along the north wall
    spawns: list = field(default_factory=list)     # (menu text, leveled list editor ID)


DLCS = [
    Dlc('Automatron', 'Automatron', 'DLCRobot.esm', AI_TERMINAL_X + AI_TERMINAL_PITCH,
        stations=[('@WorkbenchRobot', 100, FACE_SOUTH)],
        spawns=[('Rust Devil robot', 'DLC01LCharBotRaiderBot_Random'),
                ('Rust Devil assaultron', 'DLC01LCharBotRaiderAssaultron'),
                ('Rust Devil sentry bot', 'DLC01LCharBotRaiderSentry'),
                ('Rust Devil protectron', 'DLC01LCharBotRaiderProtectron'),
                ('Mechanist robobrain', 'DLC01LCharMechRoboBrain'),
                ('Mechanist assaultron', 'DLC01LCharMechAssaultron'),
                ('Mechanist sentry bot', 'DLC01LCharMechSentry'),
                ('Mechanist eyebot', 'DLC01LCharMechEyebot'),
                ('Mechanist protectron', 'DLC01LCharMechProtectron'),
                ('Mechanist Mr. Handy', 'DLC01LCharMechMrHandy'),
                ('Legendary robobrain', 'DLC01LCharMechRoboBrainLegendary'),
                ('Legendary sentry bot', 'DLC01LCharMechSentryLegendary'),
                ('Legendary Rust Devil', 'DLC01_LCharRaiderLegendary')]),
    Dlc('FarHarbor', 'Far Harbor', 'DLCCoast.esm', AI_TERMINAL_X + 2 * AI_TERMINAL_PITCH,
        spawns=[('Fog crawler', 'DLC03_LCharFogCrawler'),
                ('Gulper', 'DLC03_LCharGulper'),
                ('Angler', 'DLC03_LCharAngler'),
                ('Hermit crab', 'DLC03_LCharHermitCrab'),
                ('Trapper', 'DLC03_LCharTrapper'),
                ('Wolf', 'DLC03_LCharWolf'),
                ('Island feral ghoul', 'DLC03_LCharFeralGhoul'),
                ('Island yao guai', 'DLC03_LCharYaoGuai'),
                ('Island radstag', 'DLC03_LCharRadStag'),
                ('Island mirelurk', 'DLC03_LCharMirelurkCrab'),
                ('Legendary fog crawler', 'DLC03_LCharFogCrawlerLegendary'),
                ('Legendary gulper', 'DLC03_LCharGulperLegendary'),
                ('Legendary angler', 'DLC03_LCharAnglerLegendary'),
                ('Legendary trapper', 'DLC03_LCharTrapperLegendary')]),
    Dlc('NukaWorld', 'Nuka-World', 'DLCNukaWorld.esm', AI_TERMINAL_X + 3 * AI_TERMINAL_PITCH,
        stations=[('@DLC04_WorkbenchSodaMachine_Freestanding_Quantum', -1380, FACE_SOUTH)],
        spawns=[('Disciple', 'DLC04_LCharRaiderDisciple'),
                ('Operator', 'DLC04_LCharRaiderOperator'),
                ('Pack member', 'DLC04_LCharRaiderPack'),
                ('Nukalurk', 'DLC04_LCharNukalurkAll'),
                ('Cave cricket', 'DLC04_LCharCaveCricket'),
                ('Bloodworm', 'DLC04_LCharBloodworm'),
                ('Rad ant', 'DLC04_LCharRadAnt'),
                ('Rad rat', 'DLC04_LCharRadRat'),
                ('Bloatfly swarm', 'DLC04_LCharSwarm'),
                ('Nukatron', 'DLC04_LCharNukatron'),
                ('Galactic Zone assaultron', 'DLC04LCharSpaceAssaultron'),
                ('Galactic Zone sentry bot', 'DLC04LCharSpaceSentryBot'),
                ('Legendary Disciple', 'DLC04_LCharGangDiscipleLegendary'),
                ('Legendary Operator', 'DLC04_LCharGangOperatorLegendary'),
                ('Legendary Pack member', 'DLC04_LCharGangPackLegendary'),
                ('Legendary cave cricket', 'DLC04_LCharCaveCricketLegendary')]),
    Dlc('Contraptions', 'Contraptions Workshop', 'DLCworkshop02.esm', 0),
    Dlc('VaultTec', 'Vault-Tec Workshop', 'DLCworkshop03.esm', 0),
]

# Base game spawn menus: submenu title -> [(menu text, leveled list)]
SPAWN_MENUS = {
    'Humans': [('Raider', 'LCharRaiderMixedEquipment'), ('Gunner', 'LCharGunnerMixedWeapons'),
               ('Triggerman', 'LCharTriggerman'), ('Children of Atom', 'LCharChildrenofAtom'),
               ('Scavenger', 'LCharScavenger'), ('Brotherhood of Steel (hostile)', 'SBR_LCharHostileBOS'),
               ('Institute (hostile)', 'SBR_LCharHostileINST')],
    'Synths and Robots': [('Synth', 'LCharSynth'), ('Synth courser', 'LCharSynthCourser'),
                          ('Protectron', 'LCharProtectron'), ('Assaultron', 'LCharAssaultron'),
                          ('Sentry bot', 'LCharSentryBot'), ('Mr. Gutsy', 'LCharMrGutsy'),
                          ('Mr. Handy', 'LCharMrHandy_Random')],
    'Super Mutants': [('Super mutant', 'LCharSupermutantMixedWeapons'), ('Behemoth', 'LCharSMBehemoth'),
                      ('Mutant hound', 'LCharMutantHound')],
    'Creatures': [('Deathclaw', 'LCharDeathclaw'), ('Feral ghoul', 'LCharFeralGhoul'),
                  ('Glowing one', 'LCharFeralGhoulGlowingOne'), ('Mirelurk', 'LCharMirelurkAll'),
                  ('Mirelurk king', 'LCharMirelurkKing'), ('Mirelurk queen', 'LCharMirelurkQueen'),
                  ('Radscorpion', 'LCharRadScorpion'), ('Yao guai', 'LCharYaoGuai'),
                  ('Mole rat', 'LCharMolerat'), ('Bloatfly', 'LCharBloatfly'), ('Bloodbug', 'LCharBloodbug'),
                  ('Stingwing', 'LCharStingwing'), ('Radroach', 'LCharRadroach'), ('Radstag', 'LCharRadStag'),
                  ('Vicious dog', 'LCharViciousDog')],
    'Legendaries': [('Legendary raider', 'LCharRaiderLegendary'), ('Legendary gunner', 'LCharGunnerLegendary'),
                    ('Legendary synth', 'LCharSynthLegendary'),
                    ('Legendary super mutant', 'LCharSuperMutantAllLegendary'),
                    ('Legendary deathclaw', 'LCharDeathclawLegendary'),
                    ('Legendary feral ghoul', 'LCharFeralGhoulLegendary'),
                    ('Legendary mirelurk', 'LCharMirelurkAllLegendary'),
                    ('Legendary radscorpion', 'LCharRadScorpionLegendary'),
                    ('Legendary yao guai', 'LCharYaoGuaiLegendary')],
}

# Base game crafting stations along the north wall, facing into the room: (base, x, rotation). The Automatron
# robot workbench (add-on) goes at 100, the power armor frames beside the power armor station. The power armor
# station's working side is its local +Y, so it turns the other way from the rest (checked in game).
STATIONS = [('@workbenchWeaponsA', -1150, FACE_SOUTH), ('@WorkbenchArmorA', -850, FACE_SOUTH),
            ('@WorkbenchChemistryA', -550, FACE_SOUTH), ('@WorkbenchCookingStove', -250, FACE_SOUTH),
            ('@WorkbenchPowerArmor', 450, FACE_NORTH)]

# The game's hostile Brotherhood and Institute lists spawn nothing until the story turns those factions hostile (100%
# chance none, lifted by a global). The room spawns from copies without the gate, and its spawns leave their own
# factions for HOSTILE_FACTION (enemy of the player), so they stay hostile whatever the Factions terminal says.
HOSTILE_SPAWNS = {'SBR_LCharHostileBOS': 'LCharHostileBOS', 'SBR_LCharHostileINST': 'LCharHostileINST'}
HOSTILE_FACTION = 'SBR_HostileFaction'

MENU_REMOVE_ALL, MENU_KILL_ALL = 900, 901
SPAWN_COUNTS = [1, 2, 5, 10]               # "how many" menus (1.3; item ID = count, at most SpawnTerminalScript.MaxCount)

# Weapons (1.3): an armed enemy's spawn menu offers Mixed weapons, Ranged only and Melee only. The game's own lists
# where it has them (raiders, gunners' mixed, super mutants); the rest are made: a melee (or ranged) version is a copy
# of a "shell" actor of that group (for its outfit), templated on the group's list for everything but its inventory,
# which is the game's melee (or ranged) weapon list; a mixed list is two of the group's list to one melee version.
RAIDER_MELEE, GUNNER_MELEE, MUTANT_MELEE = 'LLI_Raider_Melee', 'LLI_Gunner_Melee', 'LLI_Supermutant_Melee'
ACTOR_TEMPLATE_FLAGS = '1111111101111'     # Use Template Actors: everything but Inventory


@dataclass
class Armed:
    base: str                    # the group's list the made versions are templated on
    shell: str = ''              # actor copied for a made version
    melee_lli: str = ''
    mixed: str = ''              # the game's lists, if it has them ('': made)
    ranged: str = ''
    melee: str = ''
    ranged_lli: str = ''


# keyed by the leveled list in the spawn menus
ARMED = {
    'LCharRaiderMixedEquipment': Armed('LCharRaider', mixed='LCharRaiderMixedEquipment', ranged='LCharRaider',
                                       melee='LCharRaiderMelee'),
    'LCharGunnerMixedWeapons': Armed('LCharGunner', 'EncGunner01MeleeTemplate', GUNNER_MELEE,
                                     mixed='LCharGunnerMixedWeapons', ranged='LCharGunner'),
    'LCharTriggerman': Armed('LCharTriggerman', 'EncTriggerman01', RAIDER_MELEE, ranged='LCharTriggerman'),
    'LCharChildrenofAtom': Armed('LCharChildrenofAtom', 'EncChildrenOfAtom01Template', RAIDER_MELEE,
                                 ranged='LCharChildrenofAtom'),
    'LCharScavenger': Armed('LCharScavenger', 'EncWorkshopNPCMaleGuard01Template', RAIDER_MELEE,
                            ranged='LCharScavenger'),
    'SBR_LCharHostileBOS': Armed('SBR_LCharHostileBOS', 'EncBoSSoldier02', GUNNER_MELEE, ranged='SBR_LCharHostileBOS'),
    'SBR_LCharHostileINST': Armed('SBR_LCharHostileINST', 'EncSynth02Template', GUNNER_MELEE,
                                  ranged='SBR_LCharHostileINST'),
    'LCharSynth': Armed('LCharSynth', 'EncSynth02Template', GUNNER_MELEE, ranged='LCharSynth'),
    'LCharSynthCourser': Armed('LCharSynthCourser', 'EncSynthCourser01Template', GUNNER_MELEE,
                               ranged='LCharSynthCourser'),
    'LCharSupermutantMixedWeapons': Armed('LCharSuperMutantAllRanged', mixed='LCharSupermutantMixedWeapons',
                                          ranged='LCharSuperMutantAllRanged', melee='LCharSuperMutantMelee'),
    'LCharRaiderLegendary': Armed('LCharRaiderLegendary', 'EncRaider01Template', RAIDER_MELEE,
                                  mixed='LCharRaiderLegendary', ranged_lli='LLI_Raider_Weapons'),
    'LCharGunnerLegendary': Armed('LCharGunnerLegendary', 'EncGunner01MeleeTemplate', GUNNER_MELEE,
                                  ranged='LCharGunnerLegendary'),
    'LCharSynthLegendary': Armed('LCharSynthLegendary', 'EncSynth02Template', GUNNER_MELEE,
                                 ranged='LCharSynthLegendary'),
    'LCharSuperMutantAllLegendary': Armed('LCharSuperMutantAllLegendary', 'EncSuperMutant01Melee', MUTANT_MELEE,
                                          ranged='LCharSuperMutantAllLegendary'),
    'DLC01_LCharRaiderLegendary': Armed('DLC01_LCharRaiderLegendary', 'DLC01_EncRaider01Template', RAIDER_MELEE,
                                        ranged='DLC01_LCharRaiderLegendary'),
    'DLC03_LCharTrapper': Armed('DLC03_LCharTrapper', 'DLC03EncTrapper01Template', RAIDER_MELEE,
                                ranged='DLC03_LCharTrapper'),
    'DLC03_LCharTrapperLegendary': Armed('DLC03_LCharTrapperLegendary', 'DLC03EncTrapper01Template', RAIDER_MELEE,
                                         ranged='DLC03_LCharTrapperLegendary'),
}
for _gang in ('Disciple', 'Operator', 'Pack'):
    ARMED[f'DLC04_LCharRaider{_gang}'] = Armed(f'DLC04_LCharRaider{_gang}', f'DLC04_EncRaider03{_gang}', RAIDER_MELEE,
                                               ranged=f'DLC04_LCharRaider{_gang}')
    ARMED[f'DLC04_LCharGang{_gang}Legendary'] = Armed(f'DLC04_LCharGang{_gang}Legendary', f'DLC04_EncRaider03{_gang}',
                                                      RAIDER_MELEE, ranged=f'DLC04_LCharGang{_gang}Legendary')
WEAPON_VARIANTS = [('Mixed', 'Mixed weapons'), ('Ranged', 'Ranged only'), ('Melee', 'Melee only')]

# Modded enemies (1.3): a terminal in the lobby and in the island's building whose slots spawn the entries of an empty
# form list, for mod authors to fill in FO4Edit (SpawnTerminalScript: ModdedList, ModdedSlot)
MODDED_LIST, MODDED_SLOTS = 'SBR_ModdedEnemies', 10
MODDED_TEXT = ('For mod authors: add your modded enemies (actors or leveled lists) to the form list '
               f'{MODDED_LIST} in FO4Edit to test them here. Slot 1 spawns the first entry of the list, and so on.')

# Peace (1.3): out of a fighting zone the spawns are no one's enemy (crafting stations, waiting and sleeping see no
# enemies nearby). ArenaZoneScript remembers each spawn's memberships of TEAM_FACTIONS (the factions the spawn lists'
# actors are in: work/scan/factions.tsv from tools/xedit/scan_factions.pas) and gives them back in the zone.
PEACE_FACTION, TEAM_FACTIONS = 'SBR_PeaceFaction', 'SBR_TeamFactions'
LOCATION = 'SBR_Location'                  # the room (and, a child location, the island)
HOLOTAPE_RECIPE = 'SBR_co_Holotape'        # chemistry station recipe (1.3), free
ARENA_WELCOME = ('Spawns wake up when you enter the arena and freeze when you leave; out of the arena they are '
                 "nobody's enemy, so crafting and waiting work. The red button in the arena freezes them too.")
# The island outdoors (1.3, built only with ISLAND on)
ISLAND = True
ISLAND_LOCATION = 'SBR_IslandLocation'

# Freeze button (1.3): a wall panel (twice the size of the kit's wall piece) with a red sign, on the arena's south
# wall facing its doors. Shot or used, it freezes or wakes the arena's enemies; FREEZE shows while they are awake,
# UNFREEZE while they are frozen (ArenaZoneScript.UpdateSigns).
BUTTON, BUTTON_W, BUTTON_H = 'SBR_FreezeButton', 448, 224
BUTTON_X = 1536

# The holotape's header: what it does, and the honour system for whatever is taken from the room.
HOLOTAPE_WELCOME = (
    'SANDBOX ROOM\n'
    'TELEPORT IN: saves where you are and takes you to the Sandbox Room.\n'
    'TELEPORT OUT: takes you back to exactly where you were, with everything you are carrying.\n'
    'SAFETY NET (off unless you turn it on): you cannot die, anywhere. Going down brings you to the Sandbox Room, '
    'healed (on the island: to its building); Teleport Out then goes back to where you fell.\n'
    'Everything in the room is free and never runs out. Playing fair is up to you: save before you teleport in, '
    'and load that save if you do not want to keep what you took.')

SIGNS: dict = {}  # model name -> text, kind and size; written to work/signs.json for signs.py


class Spec:
    def __init__(self):
        self.lines: list[str] = []
        self.file = ''
        self.made: set = set()
        self.outdoors = False   # placing on the island (1.3): cells by position, heights over the ground
        self.z0 = 0

    def op(self, *fields):
        self.lines.append(' | '.join(str(f) for f in fields))

    def comment(self, text):
        self.lines += ['', '# ' + text]

    def ref(self, edid, base, x, y, z=0, rz=0, persistent=False, opts='', rx=0, ry=0):
        if NAV_SKIP and edid.startswith(NAV_SKIP):
            return
        opts = ' '.join(filter(None, ['persistent' if persistent else '', opts]))
        self.op('ref', edid, self.where(x, y, persistent), base, f'{x} {y} {z + self.z0}', f'{rx} {ry} {rz}',
                opts or '-')

    def where(self, x, y, persistent):
        """The cell a reference goes in: the room's, or on the island the exterior cell under it (a persistent one:
        the worldspace's persistent cell)."""
        if not self.outdoors:
            return CELL
        return ISLAND_PERSISTENT if persistent else island_cell(int(x // CELL_SIZE), int(y // CELL_SIZE))

    def chest(self, edid, name, items, base=CABINET):
        """An infinite chest (a filing cabinet unless told otherwise): whatever is taken is put back."""
        self.op('copy', base, edid)
        self.op('set', edid, 'FULL', name)
        self.op('items', edid, ' ; '.join(f'{i.token}*{n}' for i, n in items))
        self.op('set', edid, r'DATA\Flags', '0')  # no respawn
        self.op('script', edid, 'SandboxRoom:InfiniteChestScript')
        if any(i.sig == 'WEAP' for i, _ in items):
            # the game puts a few rounds of ammo in with every weapon in a container: clear them out (the Ammo
            # cabinet has it all)
            self.op('prop', edid, 'SandboxRoom:InfiniteChestScript', 'Purge', 'Object', '@' + AMMO_LIST)

    def sign(self, text: str, kind: str) -> str:
        """The static for a sign showing text, made once per plugin; returns its token. Kinds: 'Label', 'Header'
        and 'Button' (red, 1.3) stand upright facing local +X; 'Floor' (header-sized) lies flat, read from local -X.
        The model and texture are generated by signs.py from work/signs.json."""
        w, h = {'Label': (LABEL_W, LABEL_H), 'Button': (BUTTON_W, BUTTON_H)}.get(kind, (HEADER_W, HEADER_H))
        name = kind + key_of(text)
        edid = 'SBR_Sign' + name
        SIGNS[name] = {'text': text, 'kind': kind, 'width': w, 'height': h}
        if (self.file, edid) not in self.made:
            self.made.add((self.file, edid))
            self.op('new', 'STAT', edid)
            self.op('set', edid, r'Model\MODL', f'SandboxRoom\\Signs\\{name}.nif')
            bounds = (-h // 2, -w // 2, -1, h // 2, w // 2, 1) if kind == 'Floor' else (-1, -w // 2, -h // 2, 1, w // 2, h // 2)
            for axis, v in zip(('X1', 'Y1', 'Z1', 'X2', 'Y2', 'Z2'), bounds):
                self.op('set', edid, f'OBND\\{axis}', v)
        return '@' + edid

    def file_op(self, name):
        self.file = name
        self.op('file', name)

    def terminal(self, edid, name, welcome):
        self.op('copy', '@VRWorkshopShared_VRTerminalConsoleTallOn', edid)
        for path in ('VMAD', 'Body Text', 'BSIZ'):
            self.op('remove', edid, path)
        self.op('set', edid, r'Record Header\Record Flags', '0')  # the template's flags are unexplained
        self.op('menuclear', edid)
        self.op('set', edid, 'FULL', name)
        self.op('set', edid, 'WNAM', welcome.replace('\n', '\\n'))  # one spec line per operation

    def spawn_script(self, edid, spawns=(), ai_arena=False, count_spawn='', modded_slot=0):
        """count_spawn: a "how many" menu for this leveled list (item N of SPAWN_COUNTS spawns N); modded_slot: the
        same for that entry of MODDED_LIST."""
        sc = 'SandboxRoom:SpawnTerminalScript'
        self.op('script', edid, sc)
        self.op('prop', edid, sc, 'SBR_ArenaMarker', 'Object', '@SBR_ArenaMarker')
        self.op('prop', edid, sc, 'SBR_Main', 'Object', '@SBR_Main')
        if ai_arena:
            self.op('prop', edid, sc, 'SpawnPoints', 'Array of Object',
                    ','.join(f'@SBR_ArenaSpawn{k}' for k in range(len(ARENA_SPAWNS))))
            self.op('prop', edid, sc, 'Zone', 'Object', '@SBR_ArenaZone')
            if ISLAND:
                self.op('prop', edid, sc, 'IslandSpawnPoints', 'Array of Object',
                        ','.join(f'@SBR_IslandSpawn{k}' for k in range(len(ISLAND_SPAWNS))))
                self.op('prop', edid, sc, 'IslandZone', 'Object', '@SBR_IslandZone')
                self.op('prop', edid, sc, 'IslandLocation', 'Object', '@' + ISLAND_LOCATION)
        if count_spawn:
            self.op('prop', edid, sc, 'CountSpawn', 'Object', '@' + count_spawn)
        if modded_slot:
            self.op('prop', edid, sc, 'ModdedList', 'Object', '@' + MODDED_LIST)
            self.op('prop', edid, sc, 'ModdedSlot', 'Int32', modded_slot)
        if count_spawn or modded_slot:
            for n in SPAWN_COUNTS:
                self.op('menu', edid, n, f'Spawn {n}', '-', '-')
        if spawns:
            self.op('prop', edid, sc, 'Spawns', 'Array of Object',
                    ','.join('@' + lvln for _, lvln in spawns))
        for n, (text, _) in enumerate(spawns, 1):
            self.op('menu', edid, n, text, '-', '-')


def wall_ring(s: Spec, prefix: str, x0: int, x1: int, y0: int, y1: int, doors: dict | None = None,
              tiers=WALL_TIERS):
    """Three storeys of high-tech wall around the room x0..x1, y0..y1 (multiples of 256), facing inwards, with
    rounded inner corners. doors: side ('N', 'S', 'E', 'W') -> x or y centres of cells whose ground storey gets
    the large door opening (the door itself is placed separately, see door())."""
    doors = doors or {}
    xs = range(x0 + G // 2, x1, G)
    ys = range(y0 + G // 2, y1, G)
    sides = {'W': [(x0 + G // 2, y, 0) for y in ys[1:-1]], 'E': [(x1 - G // 2, y, 180) for y in ys[1:-1]],
             'N': [(x, y1 - G // 2, 90) for x in xs[1:-1]], 'S': [(x, y0 + G // 2, 270) for x in xs[1:-1]]}
    for side, cells in sides.items():
        for k, (x, y, rz) in enumerate(cells):
            opening = (x if side in 'NS' else y) in doors.get(side, ())
            for tier in tiers:
                piece = 'WallExLg01' if opening and tier == 'Mid02' else 'Wall01'
                # the door opening's sill lies at floor height and flickers against the floor (z-fighting): lift
                # the piece a unit; its top tucks into the storey above
                z = DOOR_SILL_LIFT if piece == 'WallExLg01' else 0
                s.ref(f'{prefix}{side}{k}_{tier}', f'@HitLgRm{tier}{piece}', x, y, z, rz=rz, opts=SWAP)
    corners = {'NW': (xs[0], ys[-1], 0), 'NE': (xs[-1], ys[-1], 90), 'SE': (xs[-1], ys[0], 180),
               'SW': (xs[0], ys[0], 270)}
    for name, (x, y, rz) in corners.items():
        for tier in tiers:
            s.ref(f'{prefix}{name}_{tier}', f'@HitLgRm{tier}CorIn01', x, y, rz=rz, opts=SWAP)


def divider(s: Spec, prefix: str, y: int, x0: int, x1: int):
    """A full-height wall along the X axis at y, finished on both faces (the kit's walls are one-sided). Its x0 end
    is open to the room, so outer-corner blocks (32 square, finished on two faces) close the hollow edge: they sit
    in the cells just past the end, in the corner touching the wall's back line. The x1 end runs into a wall."""
    for k, x in enumerate(range(x0 + G // 2, x1, G)):
        for tier in WALL_TIERS:
            s.ref(f'{prefix}_{k}N_{tier}', f'@HitLgRm{tier}Wall01', x, y + G // 2, rz=270, opts=SWAP)
            s.ref(f'{prefix}_{k}S_{tier}', f'@HitLgRm{tier}Wall01', x, y - G // 2, rz=90, opts=SWAP)
    for tier in WALL_TIERS:
        s.ref(f'{prefix}_EndN_{tier}', f'@HitLgRm{tier}CorOut01', x0 - G // 2, y + G // 2, rz=180, opts=SWAP)
        s.ref(f'{prefix}_EndS_{tier}', f'@HitLgRm{tier}CorOut01', x0 - G // 2, y - G // 2, rz=90, opts=SWAP)


def door(s: Spec, edid: str, x: int, y: int, along_x: bool, base: str = '@HitDoorLg01'):
    """A sliding high-tech door in a large wall opening on the line between two rooms' walls. AutoDoorScript opens
    it as the player approaches from either side; it can also be opened by hand (and by NPCs)."""
    s.ref(edid, base, x, y, rz=0 if along_x else 90, opts=SWAP)
    s.op('script', edid, 'SandboxRoom:AutoDoorScript')


def slab_grid(s: Spec, prefix: str, x0: int, x1: int, y0: int, y1: int, z: int, big: bool, base=FLOOR_BASE,
              opts=SWAP):
    """Floor (or, seen from below, ceiling) slabs covering x0..x1, y0..y1 with their top at z. big: 512 tiles
    (the 256 slab at scale 2, a quarter of the references)."""
    step = 2 * G if big else G
    for i, x in enumerate(range(x0 + step // 2, x1, step)):
        for j, y in enumerate(range(y0 + step // 2, y1, step)):
            s.ref(f'{prefix}_{i}_{j}', base, x, y, z, opts=(opts + ' scale=2') if big else opts)


def ceiling(s: Spec, prefix: str, x0: int, x1: int, y0: int, y1: int, lights: list):
    """Ceiling slabs over the top storey, and Institute ceiling lights at the given (x, y) points."""
    big = (x1 - x0) % (2 * G) == 0 and (y1 - y0) % (2 * G) == 0
    slab_grid(s, prefix + 'Ceiling', x0, x1, y0, y1, WALL_TOP + (2 * 32 if big else 32), big)
    for k, (x, y) in enumerate(lights):
        s.ref(f'{prefix}Lamp_{k}', '@InsLightFixture02', x, y, WALL_TOP)
        room_light(s, f'{prefix}Light_{k}', x, y, WALL_TOP - 60, LIGHT_RADIUS)


def light(s: Spec, edid: str, x: int, y: int, z: int, radius: int = LIGHT_RADIUS):
    """A light under a gallery deck, with its fixture on the deck's underside."""
    s.ref(edid + 'Lamp', '@InsLightFixture02', x, y, z)
    room_light(s, edid, x, y, z - 40, radius)


def light_marker(level: int, prefix: str = 'SBR_LightLevel') -> str:
    return f'{prefix}{level}Marker'


def light_levels(s: Spec):
    """What the lighting terminal switches between: a light base and an enable-parent marker per level (only the
    default's marker starts enabled), and the global holding the current level. Before any room light is placed."""
    s.comment(f'light levels (Lighting terminal): {LIGHT_LEVELS}% of the lights\' brightness, {LIGHT_DEFAULT}% at first')
    for level in LIGHT_LEVELS:
        if level != 100:
            s.op('copy', LIGHT_BASE, f'SBR_Light{level}')
            s.op('set', f'SBR_Light{level}', 'FNAM', f'{LIGHT_FADE * level / 100:.6f}')
        s.ref(light_marker(level), '@XMarker', X0 + 200, -48, persistent=True,
              opts='' if level == LIGHT_DEFAULT else 'disabled')
    glob(s, LIGHT_GLOBAL)
    s.op('set', LIGHT_GLOBAL, 'FLTV', LIGHT_DEFAULT)


def room_light(s: Spec, edid: str, x: int, y: int, z: int, radius: int, markers: str = 'SBR_LightLevel'):
    """A room light, once per light level, each under its level's marker (markers: their editor ID prefix, see
    light_marker). The 100% one keeps the plain editor ID and LIGHT_BASE (the light of 1.0 and 1.1)."""
    for level in LIGHT_LEVELS:
        full = level == 100
        s.ref(edid if full else f'{edid}_L{level}', LIGHT_BASE if full else f'@SBR_Light{level}', x, y, z,
              opts=f'radius={radius} parent={light_marker(level, markers)}')


EDGE_RZ = {'S': 0, 'W': 90, 'N': 180, 'E': 270}  # turns a deck edge piece (made for the cell's south edge)


def deck(s: Spec, prefix: str, cells: list, z: int, rails: list, glass: bool = False):
    """A gallery deck: slabs on 256 cells (centre points) with their top at z, and an edge trim and handrail
    on each (cell, side) in rails; glass: the island building's glass railings (1.3) instead of the kit's (a rail
    may give its own distance out, glass_rails)."""
    for k, (x, y) in enumerate(cells):
        s.ref(f'{prefix}_{k}', FLOOR_BASE, x, y, z, opts=SWAP)
    for k, ((x, y), side, *_) in enumerate(rails):
        s.ref(f'{prefix}Edge_{k}', '@HitFloorEdgeStraight01', x, y, z, rz=EDGE_RZ[side], opts=SWAP)
        if not glass:
            s.ref(f'{prefix}Rail_{k}', '@HitFloorRailStraight01', x, y, z, rz=EDGE_RZ[side], opts=SWAP)
    if glass:
        glass_rails(s, prefix + 'Rail', rails, z)


def stairs(s: Spec, edid: str, top_x: int, top_y: int, z: int, climbs: str):
    """One storey of lobby stairs whose top meets a deck edge at (top_x, top_y), height z; climbs: the compass
    direction of the climb (the piece climbs towards its local +Y). Measured from its model: steps of about 23
    up and 28 along, the last one at local y 5..32 and z 233, then the top platform at z 256 from y 33 to
    STAIRS_TOP_END. So the piece goes STAIRS_TOP_END back from the edge: its platform ends flush with the deck."""
    rz = {'N': 0, 'E': 90, 'S': 180, 'W': 270}[climbs]
    dx, dy = {'N': (0, 1), 'E': (1, 0), 'S': (0, -1), 'W': (-1, 0)}[climbs]
    s.ref(edid, '@HitExtIntStairs1Story01', top_x - dx * STAIRS_TOP_END, top_y - dy * STAIRS_TOP_END, z, rz=rz)


def cells(x0: int, x1: int, y0: int, y1: int) -> list:
    return [(x, y) for x in range(x0 + G // 2, x1, G) for y in range(y0 + G // 2, y1, G)]


def hall(s: Spec):
    s.comment('the main hall: an interior cell (no sky), high-tech walls in the Institute finish, three storeys')
    s.op('new', 'CELL', CELL)  # xEdit cannot copy a cell as new, so build it from scratch
    s.op('set', CELL, 'FULL', 'Sandbox Room')
    # its location (1.3): the holotape's menu and the safety net tell "in the room" by it (the island is a child)
    s.op('new', 'LCTN', LOCATION)
    s.op('set', LOCATION, 'FULL', 'Sandbox Room')
    s.op('set', CELL, 'XLCN', '@' + LOCATION)
    s.op('set', CELL, 'DATA', '1')  # Is Interior (the sky and sky lighting of the first versions are gone)
    s.op('set', CELL, 'XCIM', '@InstituteImageSpaceF4New')
    s.op('set', CELL, 'LTMP', '@InstituteLightingTemplateNew')
    s.op('set', CELL, r'XCLL\Inherits', CELL_INHERITS)
    for path, v in CELL_FOG.items():
        s.op('set', CELL, rf'XCLL\{path}', f'{v:.6f}')
    for side, rgb in DIRECTIONAL_AMBIENT.items():
        for channel, v in zip(('Red', 'Green', 'Blue'), rgb):
            s.op('set', CELL, rf'XCLL\Directional Ambient Lighting Colors\Directional\{side}\{channel}', v)
    light_levels(s)
    slab_grid(s, 'SBR_Floor', X0, X1, Y0, Y1, 0, big=True)
    wall_ring(s, 'SBR_Hall', X0, X1, Y0, Y1, doors={'S': [HALL_DOOR_X], 'N': [PERKS_DOOR_X], 'W': [HACK_DOOR_Y]})
    door(s, 'SBR_WingDoor', HALL_DOOR_X, Y0, along_x=True)
    door(s, 'SBR_PerksDoor', PERKS_DOOR_X, Y1, along_x=True)
    door(s, 'SBR_HackDoor', X0, HACK_DOOR_Y, along_x=False)
    lights = [(x, y) for x in range(X0 + 384, LANE_X, 768) for y in (-512, 512)]
    lights += [(LANE_X + G, -512), (LANE_X + G, 512)]
    lights += [(BAY_X + 768, Y0 + BAY_WIDTH * n + BAY_WIDTH // 2) for n in range(len(BAYS))]
    ceiling(s, 'SBR_Hall', X0, X1, Y0, Y1, lights)
    s.comment('markers: arrival point, return point (moved by the holotape), arena spawn point, coc target')
    s.ref('SBR_EntryMarker', '@XMarkerHeading', X0 + 450, 0, rz=90, persistent=True)
    s.ref('SBR_ReturnMarker', '@XMarkerHeading', X0 + 450, 200, persistent=True)
    s.ref('SBR_ArenaMarker', '@XMarkerHeading', (ARENA_X + LANE_X) // 2, -200, rz=270, persistent=True)
    s.ref('SBR_COCMarker', '@COCMarkerHeading', X0 + 450, -100, rz=90)


def hall_galleries(s: Spec):
    s.comment('shooting galleries over the firing lane at storeys 1 and 2, railed towards the bays (east) and '
              'the open arena (west). Stairs from the arena: ground -> storey 1 lands on a landing by the north '
              'wall, storey 1 -> 2 climbs from that landing')
    lane = cells(LANE_X, BAY_X, Y0, Y1)
    landing = cells(LANE_X - 2 * G, LANE_X, Y1 - 2 * G, Y1)
    east = [((x, y), 'E') for x, y in lane if x > LANE_X + G]
    west = [((x, y), 'W') for x, y in lane if x < LANE_X + G]
    stair1_y, stair2_y = Y1 - 2 * G + 128 + 2, Y1 - 154
    deck(s, 'SBR_Gallery1', lane + landing, H1,
         east + [c for c in west if c[0][1] < Y1 - 2 * G] +
         [((x, y), 'S') for x, y in landing if y < Y1 - G] + [((x, y), 'W') for x, y in landing
                                                               if x < LANE_X - G and y > Y1 - G])
    deck(s, 'SBR_Gallery2', lane, H2, east + [c for c in west if c[0][1] < Y1 - G])
    stairs(s, 'SBR_GalleryStairs1', LANE_X - 2 * G, stair1_y, 0, 'E')
    stairs(s, 'SBR_GalleryStairs2', LANE_X, stair2_y, H1, 'E')
    for n, y in enumerate((-640, 0, 640)):
        light(s, f'SBR_LaneLight{n}', LANE_X + G, y, H1 - 32, 700)
        light(s, f'SBR_Gallery1Light{n}', LANE_X + G, y, H2 - 32, 700)


def target_range(s: Spec):
    s.comment('target range: four bays walled off from each other, floor to ceiling, to contain blasts')
    for k, y in enumerate(range(Y0 + BAY_WIDTH, Y1, BAY_WIDTH)):
        divider(s, f'SBR_BayWall{k}', y, BAY_X, X1)
    for t in (1, 2, 3):
        stand = f'SBR_TargetStand0{t}'
        s.op('new', 'STAT', stand)  # static copies of the target stands, so they never fall over
        s.op('set', stand, 'Model\\MODL', f'Props\\TargetPractice\\50sTargetPractice0{t}.nif')
        for axis, v in zip(('X1', 'Y1', 'Z1', 'X2', 'Y2', 'Z2'), (-36, -31, 0, 30, 2, 129)):
            s.op('set', stand, f'OBND\\{axis}', v)
    s.op('copy', '@DetectLifePATargetFXS', HOLOGRAM_SHADER[1:])
    s.op('remove', HOLOGRAM_SHADER[1:], 'NAM8')  # the orange gradient
    for name, rgb in HOLOGRAM_FIELDS.items():
        for channel, v in zip(('Red', 'Green', 'Blue'), rgb):
            s.op('set', HOLOGRAM_SHADER[1:], f'DNAM\\Data\\{name}\\{channel}', v)
    for name, v in HOLOGRAM_VALUES.items():
        s.op('set', HOLOGRAM_SHADER[1:], f'DNAM\\Data\\{name}', v)
    for edid, template, name in HOLO_TARGETS:
        s.op('copy', '@' + template, edid)
        s.op('set', edid, 'FULL', name)
        s.op('remove', edid, 'INAM')  # no death loot
        s.op('set', edid, r'ACBS\XP Value Offset', HOLO_XP_OFFSET)
    s.comment('a TARGET RANGE sign on the floor of the firing lane, read walking towards the bay terminals')
    s.ref('SBR_FloorTargetRange', s.sign('TARGET RANGE', 'Floor'), (LANE_X + BAY_X) // 2 - 40, 0, 1)
    for n, bay in enumerate(BAYS):
        y0 = Y0 + BAY_WIDTH * n
        cy = y0 + BAY_WIDTH // 2
        key = bay['key']
        if not bay['types']:
            # target stands at three distances, three across
            for d, depth in enumerate((400, 800, 1250)):
                for c, dy in enumerate((-150, 0, 150)):
                    s.ref(f'SBR_Bay{key}Stand_{d}_{c}', f'@SBR_TargetStand0{c + 1}', BAY_X + depth, cy + dy,
                          rz=FACE_WEST_MARKER)
            continue
        ctl, sc = f'SBR_Bay{key}Marker', 'SandboxRoom:TargetBayScript'
        s.ref(ctl, '@XMarkerHeading', BAY_X + BAY_TARGET_DEPTH, cy, rz=FACE_WEST_MARKER, persistent=True)
        s.op('script', ctl, sc)
        s.op('prop', ctl, sc, 'TargetTypes', 'Array of Object', ','.join('@' + l for _, l in bay['types']))
        s.op('prop', ctl, sc, 'TargetCount', 'Int32', bay['count'])
        s.op('prop', ctl, sc, 'Health', 'Object', '@Health')
        s.op('prop', ctl, sc, 'Aggression', 'Object', '@Aggression')
        s.op('prop', ctl, sc, 'Confidence', 'Object', '@Confidence')
        s.op('prop', ctl, sc, 'DamageResist', 'Object', '@DamageResist')
        s.op('prop', ctl, sc, 'EnergyResist', 'Object', '@EnergyResist')
        s.op('prop', ctl, sc, 'Hologram', 'Object', HOLOGRAM_SHADER)
        term = f'SBR_Bay{key}Terminal'
        s.terminal(term, f'Target Bay: {bay["title"]}', f'SANDBOX ROOM TARGET RANGE\n{bay["title"]}\n'
                   'Targets stand still and come back a few seconds after dying.')
        for i, (text, _) in enumerate(bay['types'], 1):
            s.op('menu', term, i, f'Target: {text}', '-', '-')
        for i, text in enumerate(HEALTH_LABELS, 10):
            s.op('menu', term, i, f'Health: {text}', '-', '-')
        s.op('menu', term, 15, 'Armor: game default', '-', '-')
        s.op('menu', term, 16, 'Armor: none (health = damage taken)', '-', '-')
        s.op('menu', term, 20, 'Clear the bay', '-', '-')
        s.op('script', term, 'SandboxRoom:TargetTerminalScript')
        s.op('prop', term, 'SandboxRoom:TargetTerminalScript', 'SBR_Bay', 'Object', '@' + ctl)
        s.ref(term + 'Ref', '@' + term, BAY_X - 70, y0 + 90, rz=FACE_WEST)
        label(s, term + 'Label', bay['title'].split(' (')[0], BAY_X - 70, y0 + 90, 'W', 127, 34)


def wing(s: Spec):
    s.comment('the wing south of the hall: a lobby with the arena terminals, then the AI arena through a door on '
              'each side of them. Mobs there have AI only while the player is inside the arena')
    wall_ring(s, 'SBR_Lobby', LX0, LX1, LY0, LY1,
              doors={'N': [HALL_DOOR_X] + ([LOBBY_ISLAND_DOOR_X] if ISLAND else []), 'S': WING_DOORS_X})
    slab_grid(s, 'SBR_LobbyFloor', LX0, LX1, LY0, LY1, 0, big=False)
    ceiling(s, 'SBR_Lobby', LX0, LX1, LY0, LY1, [(x, (LY0 + LY1) // 2) for x in range(LX0 + 384, LX1, 512)])

    wall_ring(s, 'SBR_Arena', AX0, AX1, AY0, AY1, doors={'N': WING_DOORS_X})
    for n, x in enumerate(WING_DOORS_X):
        door(s, f'SBR_ArenaDoor{n}', x, AY1, along_x=True)
        if NAVCUT:
            # a solid wall over the doorway, only while the navmesh is generated: the arena's navmesh then has no
            # way into the lobby, so its enemies cannot follow the player out (the next normal build removes it)
            s.ref(f'SBR_NavCut_{n}', '@HitLgRmMid02Wall01', x, AY1 - G // 2, rz=90)
    slab_grid(s, 'SBR_ArenaBase', AX0, AX1, AY0, AY1, 0, big=True)
    for i, x in enumerate(range(AX0 + 256, AX1, 512)):
        for j, y in enumerate(range(AY0 + 256, AY1, 512)):
            s.ref(f'SBR_ArenaDirt_{i}_{j}', '@QryFloor01dirtyALL', x, y, 1)
    ceiling(s, 'SBR_Arena', AX0, AX1, AY0, AY1,
            [(x, y) for x in range(AX0 + 512, AX1, 1024) for y in range(AY0 + 512, AY1, 1024)])

    s.comment('arena balconies along the north wall at storeys 1 and 2; storey 1 has a landing at the east end '
              'for the stairs up to storey 2')
    b0, b1, depth = BALCONY_X0, BALCONY_X1, AY1 - 2 * G
    span = cells(b0, b1, depth, AY1)
    landing = cells(b1, b1 + 2 * G, depth, AY1)
    stair_y = AY1 - 154
    south = [((x, y), 'S') for x, y in span + landing if y < depth + G]
    deck(s, 'SBR_Balcony1', span + landing, H1,
         south + [((x, y), 'W') for x, y in span if x < b0 + G and y < AY1 - G] +
         [((x, y), 'E') for x, y in landing if x > b1 + G])
    deck(s, 'SBR_Balcony2', span, H2,
         [c for c in south if c[0][0] < b1] + [((x, y), 'W') for x, y in span if x < b0 + G] +
         [((x, y), 'E') for x, y in span if x > b1 - G and y < AY1 - G])
    stairs(s, 'SBR_BalconyStairs1', b0, stair_y, 0, 'E')
    stairs(s, 'SBR_BalconyStairs2', b1, stair_y, H1, 'W')
    for n, x in enumerate(range(b0 + 512, b1, 1024)):
        light(s, f'SBR_BalconyLight{n}', x, depth + G, H1 - 32, 700)
        light(s, f'SBR_Balcony1Light{n}', x, depth + G, H2 - 32, 700)

    s.comment('the arena floor: dirt, mounds, rock outcrops and dead trees around open ground (no buildings)')
    for k, (base, x, y, z, rz) in enumerate(TERRAIN):
        s.ref(f'SBR_Terrain_{k}', '@' + base, x, y, z, rz=rz)

    s.comment('arena spawn points and the zone that switches the spawns\' AI on while the player is inside')
    for k, (x, y) in enumerate(ARENA_SPAWNS):
        s.ref(f'SBR_ArenaSpawn{k}', '@XMarkerHeading', x, y, 16, rz=k * 40 % 360, persistent=True)
    zone, zs = 'SBR_ArenaZone', 'SandboxRoom:ArenaZoneScript'
    s.ref(zone, '@XMarkerHeading', (AX0 + AX1) // 2, (AY0 + AY1) // 2, 16, persistent=True)
    # its script data is written fresh on every build: removing a property in place (1.1, RescueMarker) left the
    # data corrupt (xEdit's Check for Errors: propertyName "Expected 25699 bytes of data, found 366")
    s.op('remove', zone, 'VMAD')
    s.op('script', zone, zs)
    for prop, v in (('MinX', AX0), ('MaxX', AX1), ('MinY', AY0), ('MaxY', AY1)):
        s.op('prop', zone, zs, prop, 'Float', v)


@dataclass
class ChartPerk:
    key: str            # for editor IDs
    name: str           # menu text ("Lady Killer / Black Widow" for a male/female pair)
    special: str
    column: int         # its place in the S.P.E.C.I.A.L.'s row of the perk chart (the attribute it needs)
    ranks: list         # editor IDs of its ranks, in order (the male version of a pair)
    female: list        # the female version's ranks, if any


def load_perks() -> dict:
    """The perk chart from work/scan/perks.tsv (tools/xedit/scan_perks.pas): S.P.E.C.I.A.L. -> its perks by column.
    A perk's first rank needs level 0 and an attribute (GetBaseValue); its ranks follow the next-perk links (NNAM),
    because the Num Ranks field is wrong for some (Aquaboy says 1). The Training perks (raising an attribute in
    the chart) and the Courser's Gunslinger copies are not chart perks."""
    rows = {}
    with open(SCAN / 'perks.tsv', encoding='utf8', errors='replace') as f:
        for r in csv.reader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
            r += [''] * (10 - len(r))
            rows[r[2]] = {'name': r[3], 'special': r[4].split(' ')[0], 'column': r[5], 'level': r[6],
                          'next': r[8], 'sex': r[9]}

    def chain(edid):
        out = [edid]
        while rows[out[-1]]['next'] in rows and rows[out[-1]]['next'] not in out:
            out.append(rows[out[-1]]['next'])
        return out

    firsts = [e for e, r in rows.items() if r['level'] == '0' and r['special'] in SPECIAL
              and not e.startswith(('Training', 'Courser'))]
    chart: dict = {sp: [] for sp in SPECIAL}
    for e in sorted(firsts, key=lambda e: rows[e]['sex'] == 'Female'):  # male (or only) version first
        r = rows[e]
        column = round(float(r['column']))
        pair = next((p for p in chart[r['special']] if p.column == column), None)
        if pair and r['sex'] == 'Female':
            pair.female = chain(e)
            pair.name += ' / ' + r['name']
            pair.key += key_of(r['name'])
            continue
        chart[r['special']].append(ChartPerk(key_of(r['name']), r['name'], r['special'], column, chain(e), []))
    for sp in SPECIAL:
        chart[sp].sort(key=lambda p: p.column)
        if [p.column for p in chart[sp]] != list(range(1, 11)):
            raise SystemExit(f'perk chart: {sp} has columns {[p.column for p in chart[sp]]}, expected 1 to 10')
    return chart


INWARD = {'N': (0, 1), 'S': (0, -1), 'E': (1, 0), 'W': (-1, 0)}  # unit vector of a facing


def along_wall(wall: str, along: float, out: float) -> tuple[int, int]:
    """A point `along` the wall's run axis and `out` units into the room from the wall line."""
    facing, axis, _, line = WALLS[wall]
    dx, dy = INWARD[facing]
    return (round(line + dx * out), round(along)) if axis == 'y' else (round(along), round(line + dy * out))


def label(s: Spec, edid: str, text: str, x: int, y: int, facing: str, top: int, front: int):
    """A label sign standing on top of a cabinet or terminal (top: its height; front: centre to front edge)."""
    dx, dy = INWARD[facing]
    s.ref(edid, s.sign(text, 'Label'), x + dx * (front - 6), y + dy * (front - 6), top + LABEL_H // 2 + 1,
          rz=SIGN_RZ[facing])


def header(s: Spec, edid: str, text: str, wall: str, centre: int, length: int, shelf=True):
    """A section header on the wall, with an Institute shelf under it as long as the section."""
    facing = WALLS[wall][0]
    x, y = along_wall(wall, centre, WALL_FACE + 1)
    s.ref(edid, s.sign(text, 'Header'), x, y, HEADER_Z, rz=SIGN_RZ[facing])
    if shelf:
        n = max(1, -(-length // SHELF_W))
        for k in range(n):
            sx, sy = along_wall(wall, centre + (k - (n - 1) / 2) * SHELF_W, WALL_FACE)
            s.ref(f'{edid}Shelf_{k}', '@InstituteShelfA01', sx, sy, SHELF_Z, rz=SHELF_RZ[facing])


PS_TITLE = 'Perks & Stats'


def ps_terminal(s: Spec, edid: str, title: str, text: str):
    """A Perks & Stats terminal or submenu: the room's name and the menu's title over its text."""
    s.terminal(edid, f'{PS_TITLE}: {title}', f'{PS_TITLE.upper()}\n{title.upper()}\n{text}')


RELATIONS = {1: 'Friendly', 2: 'Neutral', 3: 'Hostile'}  # menu item ID = state value (FactionTerminalScript)
RELATION_TEXT = {1: 'they leave you alone', 2: 'they ignore you unless provoked', 3: 'they attack on sight'}


def faction_terminal(s: Spec, prefix: str, title: str, text: str, groups: list, states: list,
                     all_name: str = '') -> str:
    """A terminal with a submenu per faction (or group of factions), setting its relation to the player: one of
    states (RELATIONS keys). The top menu shows each group's relation ("Raiders [Hostile]"), its submenu shows it
    over the menu and offers the others, all through conditions on the group's state global (0 until
    FactionStatusScript has read it from the game: then everything shows). all_name: a last submenu that sets
    every group at once, without a state of its own."""
    top, sc, ss = prefix + 'Terminal', 'SandboxRoom:FactionTerminalScript', 'SandboxRoom:FactionStatusScript'
    ps_terminal(s, top, title, text)
    explain = ' '.join(f'{RELATIONS[v]}: {RELATION_TEXT[v]}.' for v in states)
    globs = []
    for name, _ in groups:
        glob = f'SBR_PSState_{key_of(name)}'
        globs.append(glob)
        s.op('new', 'GLOB', glob)
        s.op('set', glob, 'FNAM', 'Short')
        s.op('set', glob, 'FLTV', '0')
    entries = [(name, factions, [glob]) for (name, factions), glob in zip(groups, globs)]
    if all_name:
        entries.append((all_name, [f for _, fs in groups for f in fs], globs))
    for n, (name, factions, own) in enumerate(entries, 1):
        sub = prefix + '_' + key_of(name)
        ps_terminal(s, sub, name, explain)
        if len(own) == 1:
            cond = lambda v: f'GetGlobalValue:@{own[0]}:{v}'
            for v, state in RELATIONS.items():
                s.op('body', sub, f'{name}: {state.upper()}', cond(v))
                s.op('menu', top, n, f'{name} [{state}]', '@' + sub, cond(v))
            s.op('menu', top, n, name, '@' + sub, cond(0))
            for v in [0] + list(RELATIONS):
                for item in states:
                    if item != v:
                        s.op('menu', sub, item, RELATIONS[item], '-', cond(v))
        else:
            s.op('menu', top, n, name, '@' + sub, '-')
            for item in states:
                s.op('menu', sub, item, RELATIONS[item], '-', '-')
        s.op('script', sub, sc)
        s.op('prop', sub, sc, 'Factions', 'Array of Object', ','.join('@' + f for f in factions))
        s.op('prop', sub, sc, 'States', 'Array of Object', ','.join('@' + g for g in own))
        s.op('prop', sub, sc, 'PlayerFaction', 'Object', '@PlayerFaction')
        s.op('prop', sub, sc, 'GroupName', 'String', name)
    s.op('script', top, ss)
    s.op('prop', top, ss, 'Factions', 'Array of Object', ','.join('@' + fs[0] for _, fs in groups))
    s.op('prop', top, ss, 'States', 'Array of Object', ','.join('@' + g for g in globs))
    return top


def perks_room(s: Spec, chart: dict):
    s.comment('Perks & Stats (1.1): a small room north of the hall with six terminals against its north wall, '
              'each with a label: S.P.E.C.I.A.L., perks, perk points, level, factions and hostile groups')
    wall_ring(s, 'SBR_Perks', PX0, PX1, PY0, PY1, doors={'S': [PERKS_DOOR_X]})
    slab_grid(s, 'SBR_PerksFloor', PX0, PX1, PY0, PY1, 0, big=False)
    ceiling(s, 'SBR_Perks', PX0, PX1, PY0, PY1, [(PERKS_DOOR_X + dx, (PY0 + PY1) // 2) for dx in (-256, 256)])
    s.ref('SBR_HeaderPerksStats', s.sign('PERKS & STATS', 'Header'), PERKS_DOOR_X, Y1 - WALL_FACE - 1,
          PERKS_SIGN_Z, rz=SIGN_RZ['S'])

    s.comment('S.P.E.C.I.A.L.: a submenu per attribute, or all seven at once')
    top, sc = 'SBR_PSSpecialTerminal', 'SandboxRoom:SpecialTerminalScript'
    specials = ','.join('@' + a for a in SPECIAL)
    ps_terminal(s, top, 'S.P.E.C.I.A.L.', 'Pick an attribute, or set all seven at once. This sets the base value, '
                                          'as the perk chart does: bobbleheads and apparel still add on top.')
    for n, attr in enumerate(SPECIAL):
        sub = f'SBR_PSSpecial_{attr}'
        ps_terminal(s, sub, attr, f'Raise or lower it by one, or set it (1 to {SPECIAL_MAX}).')
        for item, text in ((1, '+1'), (2, '-1'), (3, 'Set to 1'), (4, 'Set to 5'), (5, 'Set to 10')):
            s.op('menu', sub, item, text, '-', '-')
        s.op('script', sub, sc)
        s.op('prop', sub, sc, 'Specials', 'Array of Object', specials)
        s.op('prop', sub, sc, 'Stat', 'Int32', n)
        s.op('prop', sub, sc, 'StatName', 'String', attr)
        s.op('menu', top, n + 1, attr, '@' + sub, '-')
    for item, v in ((11, 1), (12, 5), (13, 10)):
        s.op('menu', top, item, f'Set all to {v}', '-', '-')
    s.op('script', top, sc)
    s.op('prop', top, sc, 'Specials', 'Array of Object', specials)

    s.comment('perks: S.P.E.C.I.A.L. -> perk -> add or remove ranks; remove all, or reset with the points back')
    top, rs = 'SBR_PSPerksTerminal', 'SandboxRoom:PerkResetScript'
    ps_terminal(s, top, 'Perks', 'Pick a S.P.E.C.I.A.L., then a perk. Level and attribute requirements are '
                                 'ignored. Removing a rank does not give its point back; Reset does, for every rank.')
    for n, attr in enumerate(SPECIAL, 1):
        sub = f'SBR_PSPerks_{attr}'
        ps_terminal(s, sub, f'{attr} perks', 'Pick a perk.')
        for k, p in enumerate(chart[attr], 1):
            pt, ps = f'SBR_PSPerk_{p.key}', 'SandboxRoom:PerkTerminalScript'
            ranks = f'{len(p.ranks)} rank' + ('s' if len(p.ranks) > 1 else '')
            ps_terminal(s, pt, p.name, f'{ranks}. A rank at a time, or all of them.')
            for item, text in ((1, 'Add a rank'), (2, 'Remove a rank'), (3, f'Add all ({ranks})'),
                               (4, 'Remove all ranks')):
                s.op('menu', pt, item, text, '-', '-')
            s.op('script', pt, ps)
            s.op('prop', pt, ps, 'Ranks', 'Array of Object', ','.join('@' + e for e in p.ranks))
            if p.female:
                s.op('prop', pt, ps, 'FemaleRanks', 'Array of Object', ','.join('@' + e for e in p.female))
            s.op('prop', pt, ps, 'PerkName', 'String', p.name)
            s.op('menu', sub, k, f'{p.name} ({ranks})', '@' + pt, '-')
        s.op('menu', top, n, attr, '@' + sub, '-')
    s.op('menu', top, 901, 'Remove all perks', '-', '-')
    s.op('menu', top, 902, 'Reset: remove all perks, get the points back', '-', '-')
    s.op('script', top, rs)
    for attr in SPECIAL:
        s.op('prop', top, rs, f'{attr}Perks', 'Array of Object',
             ','.join('@' + e for p in chart[attr] for e in p.ranks + p.female))

    s.comment('perk points and level')
    points = 'SBR_PSPointsTerminal'
    ps_terminal(s, points, 'Perk Points', 'Add unspent perk points. They cannot be taken away again: spend them, or '
                                          'load a save.')
    for n in PERK_POINTS_ADD:
        s.op('menu', points, n, f'Add {n}', '-', '-')
    s.op('script', points, 'SandboxRoom:PerkPointsTerminalScript')
    level = 'SBR_PSLevelTerminal'
    ps_terminal(s, level, 'Level', 'Level up by awarding the XP it takes; each level brings its perk point. Levels '
                                   'cannot be lowered.')
    for n in LEVELS_UP:
        s.op('menu', level, n, f'+{n} level' + ('s' if n > 1 else ''), '-', '-')
    s.op('script', level, 'SandboxRoom:LevelTerminalScript')

    s.comment('faction relations: the story factions, and the hostile groups (plus all of them at once)')
    factions = faction_terminal(s, 'SBR_PSFactions', 'Factions',
                                'Story quests can change these again, and turning a story faction friendly or '
                                'hostile can break its quests: save first.', MAJOR_FACTIONS, [1, 2, 3])
    groups = faction_terminal(s, 'SBR_PSGroups', 'Hostile Groups',
                              'Some places give their people a faction of their own, which keeps its attitude. '
                              'Friendly ones still fight back if you attack them. There is no neutral: these groups '
                              'attack neutrals on sight.', HOSTILE_GROUPS, [1, 3], 'All hostile groups')

    terminals = [('SBR_PSSpecialTerminal', 'S.P.E.C.I.A.L.'), (top, 'Perks'), (points, 'Perk Points'),
                 (level, 'Level'), (factions, 'Factions'), (groups, 'Hostile Groups')]
    for k, (term, text) in enumerate(terminals):
        x = round(PERKS_DOOR_X + (k - (len(terminals) - 1) / 2) * PERKS_TERMINAL_PITCH)
        s.ref(term + 'Ref', '@' + term, x, PERKS_TERMINAL_Y, rz=FACE_SOUTH)
        label(s, term + 'Label', text, x, PERKS_TERMINAL_Y, 'S', 127, 34)


def practice_room(s: Spec):
    s.comment('Hack and Lock Practice: footlockers on a row of tables (bobby pins, then Novice to Master) and standing '
              'terminals (Novice to Master), all empty; picked or hacked, each locks again (RelockScript)')
    wall_ring(s, 'SBR_Practice', HX0, HX1, HY0, HY1, doors={'E': [HACK_DOOR_Y]})
    slab_grid(s, 'SBR_PracticeFloor', HX0, HX1, HY0, HY1, 0, big=False)
    cx = (HX0 + HX1) // 2
    ceiling(s, 'SBR_Practice', HX0, HX1, HY0, HY1, [(cx + dx, HACK_DOOR_Y) for dx in (-256, 256)])
    sign = s.sign(HACK_TITLE.upper(), 'Header')
    s.ref('SBR_HeaderHackLock', sign, X0 + WALL_FACE + 1, HACK_DOOR_Y, PERKS_SIGN_Z, rz=SIGN_RZ['E'])
    s.ref('SBR_HeaderHackLockInside', sign, HX0 + WALL_FACE + 1, HACK_DOOR_Y, HEADER_Z, rz=SIGN_RZ['E'])

    table_y = HY1 - WALL_FACE - TABLE_DEPTH // 2 - 8
    for k in range(TABLES):
        s.ref(f'SBR_PracticeTable_{k}', TABLE, round(cx + (k - (TABLES - 1) / 2) * TABLE_LEN), table_y)
    rs = 'SandboxRoom:RelockScript'
    chests = [('SBR_BobbyPinChest', 'Bobby Pins', 'Bobby Pins', None)] + \
             [(f'SBR_LockChest{lvl}', f'{HACK_TITLE}: {lvl}', lvl, n) for lvl, n in LOCK_LEVELS]
    for k, (edid, name, text, level) in enumerate(chests):
        x = round(cx + ((len(chests) - 1) / 2 - k) * CHEST_PITCH)  # from the door (east) end
        if level is None:
            s.chest(edid, name, [(BOBBY_PIN, BOBBY_PIN_COUNT)], base=FOOTLOCKER)
        else:
            s.op('copy', FOOTLOCKER, edid)
            s.op('set', edid, 'FULL', name)
            s.op('remove', edid, 'Items')
            s.op('remove', edid, 'COCT')
            s.op('set', edid, r'DATA\Flags', '0')
            s.op('script', edid, rs)
            s.op('prop', edid, rs, 'LockLevel', 'Int32', level)
        s.op('set', edid, 'SNAM', FOOTLOCKER_SOUNDS[0])
        s.op('set', edid, 'QNAM', FOOTLOCKER_SOUNDS[1])
        s.ref(edid + 'Ref', '@' + edid, x, table_y + 8, TABLE_TOP, rz=FACE_SOUTH,
              opts='' if level is None else f'lock={level}')
        # the label stands at the table's front edge, clear of the lid
        label(s, edid + 'Label', text, x, table_y + 8, 'S', TABLE_TOP, TABLE_DEPTH // 2 + 8)

    for k, (lvl, n) in enumerate(LOCK_LEVELS):
        term = f'SBR_HackTerminal{lvl}'
        s.terminal(term, f'{HACK_TITLE}: {lvl}', f'{HACK_TITLE.upper()}\n{lvl.upper()} TERMINAL\nHacked. There is '
                   'nothing on this terminal: it locks again when you step away, ready for the next try.')
        s.op('script', term, rs)
        s.op('prop', term, rs, 'LockLevel', 'Int32', n)
        x = round(cx + ((len(LOCK_LEVELS) - 1) / 2 - k) * HACK_TERMINAL_PITCH)
        s.ref(term + 'Ref', '@' + term, x, HACK_TERMINAL_Y, rz=FACE_NORTH, opts=f'lock={n}')
        label(s, term + 'Label', lvl, x, HACK_TERMINAL_Y, 'N', 127, 34)


def dlc_items(chests: dict, d: Dlc, section: str) -> list:
    cats = next(c for k, _, _, _, c in SECTIONS if k == section)
    return [x for cat in cats for x in chests.get((d.master, cat), [])]


def section_slots(key: str, chests: dict) -> list:
    """The cabinets of a section, left to right: ('base', category), then ('dlc', Dlc)."""
    cats = next(c for k, _, _, _, c in SECTIONS if k == key)
    return ([('base', c) for c in cats if chests.get(('Fallout4.esm', c))] +
            [('dlc', d) for d in DLCS if dlc_items(chests, d, key)])


def slot_place(key: str, chests: dict, slot) -> tuple[int, int, str]:
    """Where a slot's cabinet stands: x, y and the facing of its front."""
    _, _, wall, centre, _ = next(sec for sec in SECTIONS if sec[0] == key)
    slots = section_slots(key, chests)
    k = slots.index(slot)
    facing, _, step, _ = WALLS[wall]
    x, y = along_wall(wall, centre + step * (k - (len(slots) - 1) / 2) * SLOT_PITCH,
                      WALL_FACE + CABINET_DEPTH // 2 + 2)
    return x, y, facing


def cabinet(s: Spec, edid: str, name: str, items: list, place, text: str):
    x, y, facing = place
    s.chest(edid, name, items)
    s.ref(edid + 'Ref', '@' + edid, x, y, rz=FACE[facing])
    label(s, edid + 'Label', text, x, y, facing, CABINET_TOP, CABINET_DEPTH // 2)


WHERE = 'Each lands at a random spot in the arena (on the island, from the island\'s terminals).'


def weapon_versions(s: Spec, key: str, a: Armed) -> dict:
    """The Mixed, Ranged and Melee lists or actors of an armed enemy (see ARMED), made where the game has none."""
    def made(variant, lli):
        npc = f'SBR_Enc{key}{variant}'
        s.op('copy', '@' + a.shell, npc)
        s.op('set', npc, 'TPLT', '@' + a.base)
        s.op('remove', npc, 'TPTA')
        s.op('set', npc, r'ACBS\Use Template Actors', ACTOR_TEMPLATE_FLAGS)
        s.op('items', npc, f'@{lli}*1')
        return npc
    out = {'Ranged': (a.ranged or made('Ranged', a.ranged_lli), ''),
           'Melee': (a.melee or made('Melee', a.melee_lli), '')}
    # mixed: the game's list, or the ranged one with one spawn in three the melee version (SpawnTerminalScript. A
    # leveled list cannot hold an actor templated on a leveled list: the Creation Kit warns and drops it)
    out['Mixed'] = (a.mixed, '') if a.mixed else (out['Ranged'][0], out['Melee'][0])
    return out


def count_terminal(s: Spec, edid: str, title: str, enemy: str, spawn: str = '', slot: int = 0, force=False,
                   mixed_melee: str = ''):
    """A "how many" menu for one spawn (or one modded slot)."""
    s.terminal(edid, title, f'{title.upper()}\n{enemy}: how many? {WHERE}')
    s.spawn_script(edid, (), True, spawn, slot)
    if mixed_melee:
        s.op('prop', edid, 'SandboxRoom:SpawnTerminalScript', 'MixedMelee', 'Object', '@' + mixed_melee)
    if force:
        s.op('prop', edid, 'SandboxRoom:SpawnTerminalScript', 'ForceFaction', 'Object', '@' + HOSTILE_FACTION)


def spawn_terminal(s: Spec, prefix: str, title: str, welcome: str, menus: dict, x: int, y: int, text: str):
    """An arena spawn terminal in the lobby (and the same one in the island's building): a submenu per group, a
    weapons submenu for an armed enemy, then how many; plus kill/remove everything it spawned."""
    top = prefix + 'Terminal'
    s.terminal(top, title, f'{title.upper()}\n{welcome}')
    for n, (group, spawns) in enumerate(menus.items(), 1):
        sub = prefix + 'Menu_' + key_of(group)
        s.terminal(sub, title, f'{title.upper()}\n{group}: pick an enemy, then its weapons (if it has any) and how '
                               'many.')
        for i, (enemy, lvln) in enumerate(spawns, 1):
            key = key_of(enemy)
            force = lvln in HOSTILE_SPAWNS
            if lvln in ARMED:
                versions = weapon_versions(s, key, ARMED[lvln])
                weapons = prefix + 'Weapons_' + key
                s.terminal(weapons, title, f'{title.upper()}\n{enemy}: which weapons?')
                for v, (variant, vtext) in enumerate(WEAPON_VARIANTS, 1):
                    count = prefix + 'Count_' + key + variant
                    spawn, melee = versions[variant]
                    count_terminal(s, count, title, f'{enemy} ({vtext.lower()})', spawn, force=force,
                                   mixed_melee=melee)
                    s.op('menu', weapons, v, vtext, '@' + count, '-')
                s.op('menu', sub, i, enemy, '@' + weapons, '-')
            else:
                count = prefix + 'Count_' + key
                count_terminal(s, count, title, enemy, lvln, force=force)
                s.op('menu', sub, i, enemy, '@' + count, '-')
        s.op('menu', top, n, group, '@' + sub, '-')
    s.op('menu', top, MENU_KILL_ALL, 'Kill everything spawned', '-', '-')
    s.op('menu', top, MENU_REMOVE_ALL, 'Remove everything spawned', '-', '-')
    s.spawn_script(top, (), True)
    place_terminal(s, top, text, x, y)


# spawn terminals placed in the lobby, placed again in the island's building: (terminal, label)
PLACED_TERMINALS: list = []


def place_terminal(s: Spec, top: str, text: str, x: int, y: int):
    s.ref(top + 'Ref', '@' + top, x, y, rz=FACE_NORTH)
    label(s, top + 'Label', text, x, y, 'N', 127, 34)
    PLACED_TERMINALS.append((x, top, text))


def modded_terminal(s: Spec):
    s.comment(f'the Modded enemies terminal (1.3): its slots spawn the entries of {MODDED_LIST}, empty for mod '
              'authors to fill')
    s.op('new', 'FLST', MODDED_LIST)
    title = 'Sandbox Room Arena: Modded enemies'
    top = 'SBR_ModdedAISpawnTerminal'
    s.terminal(top, title, f'{title.upper()}\n{MODDED_TEXT}')
    for k in range(1, MODDED_SLOTS + 1):
        count = f'SBR_ModdedAISpawnCount_{k}'
        count_terminal(s, count, title, f'Modded slot {k} (entry {k} of {MODDED_LIST})', slot=k)
        s.op('menu', top, k, f'Modded slot {k}', '@' + count, '-')
    s.op('menu', top, MENU_KILL_ALL, 'Kill everything spawned', '-', '-')
    s.op('menu', top, MENU_REMOVE_ALL, 'Remove everything spawned', '-', '-')
    s.spawn_script(top, (), True)
    place_terminal(s, top, 'Modded', MODDED_TERMINAL_X, AI_TERMINAL_Y)


def peace(s: Spec):
    s.comment('peace (1.3): the faction spawns are in while the player is out of their zone (no relations: nobody\'s '
              'enemy), and the factions they are given back in it')
    s.op('new', 'FACT', PEACE_FACTION)
    s.op('set', PEACE_FACTION, 'FULL', 'Sandbox Room Spawns')
    s.op('new', 'FLST', TEAM_FACTIONS)
    with open(SCAN / 'factions.tsv', encoding='utf8') as f:
        factions = [line.split('\t')[0] for line in f if line.strip()]
    s.op('formlist', TEAM_FACTIONS, ','.join('@' + f for f in factions + [HOSTILE_FACTION]))


def zone_props(s: Spec, zone: str, name: str, points: list, button: str):
    """The script properties of a fighting zone's marker (ArenaZoneScript) other than its box."""
    zs = 'SandboxRoom:ArenaZoneScript'
    s.op('prop', zone, zs, 'SafetyNet', 'Object', '@SBR_Main')
    s.op('prop', zone, zs, 'SpawnPoints', 'Array of Object', ','.join('@' + p for p in points))
    s.op('prop', zone, zs, 'CountdownSeconds', 'Float', ROUND_COUNTDOWN)
    for prop, value in [('Health', '@Health'), ('Rads', '@Rads'), ('Aggression', '@Aggression'),
                        ('TeamFactions', '@' + TEAM_FACTIONS), ('HostileFaction', '@' + HOSTILE_FACTION),
                        ('PeaceFaction', '@' + PEACE_FACTION)]:
        s.op('prop', zone, zs, prop, 'Object', value)
    s.op('prop', zone, zs, 'ZoneName', 'String', name)
    for which in ('Freeze', 'Unfreeze'):
        s.op('prop', zone, zs, f'{which}Signs', 'Array of Object',
             ','.join(f'@{button}{which}{side}' for side in BUTTON_FACES[button]))


BUTTON_FACES: dict = {}  # button -> the faces with signs


def freeze_button(s: Spec, edid: str, zone: str, x: int, y: int, z: int, faces: list):
    """A freeze button: a wall panel (the kit's wall piece at twice its size, collision and all) with the FREEZE and
    UNFREEZE signs on each face in faces. The wall piece fills the -X edge of its cell: placed at rz, its face is
    32 units in from the cell edge; faces: (rz of the piece, x, y of the piece, sign x, sign y, sign facing)."""
    if not s.made.issuperset({(s.file, 'SBR_FreezeButtonPanel')}):
        s.made.add((s.file, 'SBR_FreezeButtonPanel'))
        s.op('new', 'ACTI', 'SBR_FreezeButtonPanel')
        s.op('set', 'SBR_FreezeButtonPanel', 'FULL', 'Freeze button')
        s.op('set', 'SBR_FreezeButtonPanel', r'Model\MODL', r'Interiors\HighTech\LgRooms\HitLgRmMid02Wall01.nif')
        for axis, v in zip(('X1', 'Y1', 'Z1', 'X2', 'Y2', 'Z2'), (-128, -128, 0, -96, 128, 256)):
            s.op('set', 'SBR_FreezeButtonPanel', f'OBND\\{axis}', v)
    BUTTON_FACES[edid] = []
    for k, (rz, px, py, sx, sy, facing) in enumerate(faces):
        panel = f'{edid}Panel{k}'
        s.ref(panel, '@SBR_FreezeButtonPanel', px, py, z, rz=rz, persistent=True, opts=SWAP + ' scale=2')
        s.op('remove', panel, 'VMAD')
        s.op('script', panel, 'SandboxRoom:FreezeButtonScript')
        s.op('prop', panel, 'SandboxRoom:FreezeButtonScript', 'Zone', 'Object', '@' + zone)
        side = 'NSEW'[k] if len(faces) > 1 else ''
        BUTTON_FACES[edid].append(side)
        for which, text in (('Freeze', 'FREEZE'), ('Unfreeze', 'UNFREEZE')):
            # out of the zone at first: the enemies are frozen, UNFREEZE shows
            s.ref(f'{edid}{which}{side}', s.sign(text, 'Button'), sx, sy, z + 256, rz=SIGN_RZ[facing],
                  persistent=True, opts='disabled' if which == 'Freeze' else '')


def glob(s: Spec, edid: str):
    """A whole-number global, starting at 0."""
    s.op('new', 'GLOB', edid)
    s.op('set', edid, 'FNAM', 'Short')
    s.op('set', edid, 'FLTV', '0')


def arena_rounds(s: Spec):
    s.comment('arena rounds: the player cannot die in the arena (SafetyNetScript); a knockout resets the round')
    s.op('remove', 'SBR_Main', 'Text Display Globals')  # a scoreboard's, in 1.1 test builds only
    s.comment('the freeze button (1.3) on the arena\'s south wall, facing its doors')
    # the piece at rz 270 fills the south edge of its cell, its face 32 in: at scale 2, from the wall's face (AY0 + 32)
    freeze_button(s, BUTTON, 'SBR_ArenaZone', 0, 0, 0,
                  [(270, BUTTON_X, AY0 + 32 + 256 + 1, BUTTON_X, AY0 + 32 + 64 + 3, 'N')])
    zone_props(s, 'SBR_ArenaZone', 'arena', [f'SBR_ArenaSpawn{k}' for k in range(len(ARENA_SPAWNS))], BUTTON)


def hostile_spawns(s: Spec):
    s.comment("hostile Brotherhood and Institute spawns: the game's lists without their story gate, and the faction "
              'the spawns are moved to (an enemy of the player and nobody else)')
    s.op('new', 'FACT', HOSTILE_FACTION)
    s.op('set', HOSTILE_FACTION, 'FULL', 'Sandbox Room Hostiles')
    s.op('remove', HOSTILE_FACTION, 'Relations')  # one relation, set by index (by name, each set adds one)
    s.op('set', HOSTILE_FACTION, r'Relations\[0]\Faction', '@PlayerFaction')
    s.op('set', HOSTILE_FACTION, r'Relations\[0]\Group Combat Reaction', 'Enemy')
    for edid, source in HOSTILE_SPAWNS.items():
        s.op('copy', '@' + source, edid)
        s.op('set', edid, 'LVLD', '0')
        s.op('remove', edid, 'LVLG')


def storage(s: Spec, chests: dict):
    s.comment('storage: signed sections of filing cabinets along the walls (see SECTIONS); whatever is taken from '
              'a cabinet is put straight back. The add-on plugins fill their own slots')
    s.op('new', 'FLST', AMMO_LIST)  # every ammo type, cleared out of the weapon cabinets
    s.op('formlist', AMMO_LIST, ','.join(i.token for i in load_items() if i.sig == 'AMMO'))
    for key, text, wall, centre, _ in SECTIONS:
        slots = section_slots(key, chests)
        header(s, f'SBR_Header{key}', text, wall, centre, len(slots) * SLOT_PITCH)
        for slot in slots:
            kind, what = slot
            if kind == 'base':
                cabinet(s, 'SBR_Cab_' + key_of(what), what, chests[('Fallout4.esm', what)],
                        slot_place(key, chests, slot), what)


LIGHTING_TERMINAL_Y = -48                  # hall west wall, between the Misc cabinets (to y -124) and the Hack and
                                           # Lock door (its frame from y 28): a few steps behind the arrival point


def lighting_terminal(s: Spec, term: str = 'SBR_LightingTerminal', title: str = 'Sandbox Room: Lighting',
                      text: str = '', markers: str = 'SBR_LightLevel', level_global: str = LIGHT_GLOBAL,
                      place: tuple = (X0 + 106, LIGHTING_TERMINAL_Y, 'E')):
    """A Lighting terminal: dims the lights placed under markers' level markers (the room's, by default)."""
    sc = 'SandboxRoom:LightingTerminalScript'
    text = text or ('SANDBOX ROOM\nLIGHTING\nSets how bright the lights are, everywhere in the Sandbox Room. '
                    f'{LIGHT_DEFAULT}% is the default; 100% is the lighting of earlier versions. With an ENB, its own '
                    'settings decide how much of this shows.')
    s.terminal(term, title, text)
    for level in LIGHT_LEVELS:
        s.op('body', term, f'Lights: {level}%', f'GetGlobalValue:@{level_global}:{level}')
    # the menu offers the levels it is not at now (conditions only test "equals": one copy per current level)
    notes = {LIGHT_DEFAULT: ' (default)', 100: ' (earlier versions)' if markers == 'SBR_LightLevel' else ''}
    for current in LIGHT_LEVELS:
        for n, level in enumerate(LIGHT_LEVELS, 1):
            if level != current:
                s.op('menu', term, n, f'{level}%{notes.get(level, "")}', '-',
                     f'GetGlobalValue:@{level_global}:{current}')
    s.op('script', term, sc)
    s.op('prop', term, sc, 'Markers', 'Array of Object',
         ','.join('@' + light_marker(lv, markers) for lv in LIGHT_LEVELS))
    step = LIGHT_LEVELS[0]
    assert LIGHT_LEVELS == [step * n for n in range(1, len(LIGHT_LEVELS) + 1)], 'the script takes item N as N * Step'
    s.op('prop', term, sc, 'Step', 'Int32', step)
    s.op('prop', term, sc, 'Current', 'Object', '@' + level_global)
    x, y, face = place
    s.ref(term + 'Ref', '@' + term, x, y, rz={'E': FACE_EAST, 'W': FACE_WEST, 'N': FACE_NORTH, 'S': FACE_SOUTH}[face])
    label(s, term + 'Label', 'Lighting', x, y, face, 127, 34)


def main_plugin(s: Spec, chests: dict):
    s.file_op(MAIN)
    s.op('master', 'Fallout4.esm')
    for m in DLC_MASTERS:
        s.op('master', m)
    s.op('header', 'CNAM', AUTHOR)
    s.op('header', 'SNAM', DESCRIPTION)
    # a full plugin since 1.3: the game does not load a light (ESL) plugin's landscape, and the island needs its own
    s.op('esl', '0')
    hall(s)
    hall_galleries(s)
    target_range(s)
    wing(s)

    s.comment('crafting stations (north wall, facing into the room), the power armor frames by their station')
    for n, (base, x, rz) in enumerate(STATIONS):
        s.ref(f'SBR_Station_{n}', base, x, Y1 - 200, rz=rz)
    for n, x in enumerate(PA_FRAMES_X):
        s.ref(f'SBR_PowerArmorFrame_{n}', '@PowerArmorFrameFurnitureNoCore', x, Y1 - 190, rz=FACE_SOUTH)

    storage(s, chests)
    s.comment('the Lighting terminal (1.2), by the Hack and Lock Practice door: dims every light in the room')
    lighting_terminal(s)

    s.comment('globals, holotape and the quest that hands it out once the player has a Pip-Boy')
    s.op('new', 'GLOB', 'SBR_ReturnSaved')
    s.op('set', 'SBR_ReturnSaved', 'FNAM', 'Short')
    s.op('set', 'SBR_ReturnSaved', 'FLTV', '0')

    s.comment('the holotape: teleport in (remembering where the player was) and back out')
    s.terminal('SBR_HolotapeTerminal', 'Sandbox Room', HOLOTAPE_WELCOME)
    s.op('menu', 'SBR_HolotapeTerminal', 1, 'Teleport In', '-', f'GetInCurrentLocation:@{LOCATION}:0')
    s.op('menu', 'SBR_HolotapeTerminal', 2, 'Teleport Out', '-', f'GetInCurrentLocation:@{LOCATION}:1')
    glob(s, SAFETY_NET)
    s.op('menu', 'SBR_HolotapeTerminal', 3, 'Safety net: turn on', '-', f'GetGlobalValue:@{SAFETY_NET}:0')
    s.op('menu', 'SBR_HolotapeTerminal', 4, 'Safety net: turn off', '-', f'GetGlobalValue:@{SAFETY_NET}:1')

    s.op('new', 'NOTE', 'SBR_Holotape')
    for path, value in (('OBND\\X1', '-3'), ('OBND\\Y1', '-3'), ('OBND\\X2', '3'), ('OBND\\Y2', '3'),
                        ('OBND\\Z2', '1'), ('PTRN', '@MiscHolotape'), ('FULL', '(Sandbox Room) Holotape'),
                        ('Model\\MODL', 'Props\\Holotape_Prop.nif'), ('YNAM', '@ITMHolotapeUp'),
                        ('ZNAM', '@ITMHolotapeDown'), ('DNAM', 'Terminal'), ('SNAM\\Terminal', '@SBR_HolotapeTerminal')):
        s.op('set', 'SBR_Holotape', path, value)
    s.op('script', 'SBR_HolotapeTerminal', 'SandboxRoom:HolotapeScript')
    for prop, value in (('SBR_EntryMarker', '@SBR_EntryMarker'), ('SBR_ReturnMarker', '@SBR_ReturnMarker'),
                        ('SBR_ReturnSaved', '@SBR_ReturnSaved')):
        s.op('prop', 'SBR_HolotapeTerminal', 'SandboxRoom:HolotapeScript', prop, 'Object', value)

    s.op('new', 'QUST', 'SBR_Main')
    s.op('set', 'SBR_Main', 'FULL', 'Sandbox Room')
    s.op('set', 'SBR_Main', 'DNAM\\Flags', '1')  # Start Game Enabled
    # its script data is written fresh on every build (as the arena zone's): removing properties in place (1.3: the
    # safety net's Zone and SandboxRoom) leaves it corrupt
    s.op('remove', 'SBR_Main', 'VMAD')
    s.op('script', 'SBR_Main', 'SandboxRoom:GiveHolotapeScript')
    s.op('prop', 'SBR_Main', 'SandboxRoom:GiveHolotapeScript', 'SBR_Holotape', 'Object', '@SBR_Holotape')
    s.op('prop', 'SBR_Main', 'SandboxRoom:GiveHolotapeScript', 'PipBoys', 'Array of Object',
         '@Pipboy,@PipboyDusty,@PipboyVault81')  # handed out once the player has a Pip-Boy
    s.op('script', 'SBR_Main', 'SandboxRoom:SpawnTrackerScript')
    sn = 'SandboxRoom:SafetyNetScript'  # keeps the player from dying in the arena, or anywhere with the safety net
    s.op('script', 'SBR_Main', sn)
    for prop, value in (('SBR_SafetyNet', '@' + SAFETY_NET), ('SBR_Location', '@' + LOCATION),
                        ('SBR_EntryMarker', '@SBR_EntryMarker'), ('SBR_ReturnMarker', '@SBR_ReturnMarker'),
                        ('SBR_ReturnSaved', '@SBR_ReturnSaved'), ('Health', '@Health'), ('Rads', '@Rads')):
        s.op('prop', 'SBR_Main', sn, prop, 'Object', value)
    s.op('prop', 'SBR_HolotapeTerminal', 'SandboxRoom:HolotapeScript', 'SafetyNet', 'Object', '@SBR_Main')

    s.comment('the holotape can be made at a chemistry station, for nothing (1.3: for a player who never got it)')
    s.op('copy', '@co_food_CuttingFluid', HOLOTAPE_RECIPE)
    s.op('set', HOLOTAPE_RECIPE, 'CNAM', '@SBR_Holotape')
    for path in ('FVPA', 'Conditions'):
        s.op('remove', HOLOTAPE_RECIPE, path)

    s.comment('arena: an "ARENA" sign over the hall\'s door to the lobby; in the lobby the terminals stand in a '
              'row against its south wall, base game first, then one per add-on (placed by the add-on plugins)')
    s.ref('SBR_HeaderAIArena', s.sign('ARENA', 'Header'), HALL_DOOR_X, Y0 + WALL_FACE + 1, AI_SIGN_Z,
          rz=SIGN_RZ['N'])
    hostile_spawns(s)
    peace(s)
    if ISLAND:
        island_markers(s)
    spawn_terminal(s, 'SBR_AISpawn', 'Sandbox Room Arena', ARENA_WELCOME, SPAWN_MENUS,
                   AI_TERMINAL_X, AI_TERMINAL_Y, 'Base Game')
    modded_terminal(s)
    arena_rounds(s)
    perks_room(s, load_perks())
    practice_room(s)


def dlc_content(s: Spec, d: Dlc, chests: dict):
    """A DLC's part of the room, in the main plugin: its cabinets, crafting station and arena terminal."""
    short = d.title.replace(' Workshop', '')
    s.comment(f'{d.title}: a cabinet in each storage section it has items for, its crafting station and spawns')
    for key, *_ in SECTIONS:
        if dlc_items(chests, d, key):
            name = DLC_SECTION_NAMES[key]
            cabinet(s, f'SBR_{d.key}_Cab_{key}', f'{short} {name}', dlc_items(chests, d, key),
                    slot_place(key, chests, ('dlc', d)), short)
    for n, (base, x, rz) in enumerate(d.stations):
        s.ref(f'SBR_{d.key}_Station_{n}', base, x, Y1 - 200, rz=rz)
    if d.spawns:
        menus = {'Enemies': [sp for sp in d.spawns if not sp[0].startswith('Legendary')],
                 'Legendaries': [sp for sp in d.spawns if sp[0].startswith('Legendary')]}
        spawn_terminal(s, f'SBR_{d.key}_AISpawn', f'Sandbox Room Arena: {d.title}', d.title,
                       {g: sp for g, sp in menus.items() if sp}, d.ai_terminal_x, AI_TERMINAL_Y, short)


# ---- The island (1.3) ------------------------------------------------------------------------------------------
# An outdoor space through a door in the lobby's north wall: a worldspace of its own, a round island with low hills
# in a sea that goes on to the horizon, always a sunny afternoon (IslandScript). A glass building near its north
# shore holds the spawn terminals (the lobby's, placed again), a Weather terminal and the door back; the building's
# ground floor is out of the island's fighting zone (the enemies freeze when the player walks in), its roof (stairs
# from a deck inside) is in it. The rest of the island is open ground with empty buildings, barricades, trees and
# rocks for cover, and the freeze button on a tower. Coordinates: the island's centre is 0, 0; the ground is at
# ISLAND_Z, the hills rise from it.
CELL_SIZE = 4096
ISLAND_WORLD = 'SBRIsland'                  # no underscores: the Creation Kit drops them from worldspace and cell IDs
ISLAND_PERSISTENT = 'SBRIslandPersistent'
ISLAND_CELLS = range(-2, 2)                 # exterior cells -2..1 on both axes: x and y -8192..8192
ISLAND_CLIMATE = 'SBR_IslandClimate'
ISLAND_WEATHER = 'CommonwealthClearestSkies'
ISLAND_Z = 128                              # the island's flat top; the sea is at 0
# The coastline (1.3.0 test feedback: "irregular, as is natural, with beaches"): the flat top reaches shore_radius(a)
# at angle a (a few overlapping waves, and a headland in the south for the freeze button's tower), then a sand
# beach beach_width(a) wide slopes down to just under the water line, then the sea floor falls away.
SHORE_R0, SHORE_WAVES = 4750, [(200, 3, 0.7), (150, 5, 2.1), (90, 7, 4.0)]  # (amplitude, frequency, phase)
HEADLAND = (-90, 900, 9.0)                  # angle (degrees), how far out, half-width (degrees)
BEACH_W0, BEACH_WAVE = 650, (150, 2, 1.3)
ISLAND_LAND_TEX, ISLAND_SAND_TEX, ISLAND_SEABED_TEX = 'LPreWarGreenLawn01NoGrass', 'LCoastSandDry01', 'LOceanFloor01'
# the building: inside x BX0..BX1, y BY0..BY1, two storeys high; a deck at storey 1 in its north-east corner, stairs
# from the ground up to the deck and from the deck to the roof (an opening in the roof over the deck's east side)
BX0, BX1, BY0, BY1 = -1280, 1280, 2304, 3328
BUILDING_TIERS = ('Mid02', 'Mid')
ROOF_Z = 516                                # slab tops, just over the wall tops (512)
DECK_X0, DECK_Y0 = 768, 2816
ROOF_HOLE = (1024, BX1, 2816, BY1)          # x0, x1, y0, y1
BUILDING_DOOR_X = 128                       # south wall: out to the island
ISLAND_DOOR_Y = 2688                        # west wall: the load door back to the room
LOBBY_ISLAND_DOOR_X = 1152                  # the room's side: in the lobby's north wall
ISLAND_TERMINAL_Y = BY1 - 106
# Crafting stations on the island (1.3 test round 9: "to save players time from waiting on loading screens"): the
# game's compact ones where it has them (the small power armor rig, PARig01; the narrow chemistry bench B), along the
# south wall west of the front door, facing in. No power armor frames, weapons or gear: the room has those.
# (base, x, rotation); the power armor station's working side is its local +Y, so it turns the other way.
ISLAND_STATIONS = [('@workbenchWeaponsA', -1100, 'N'), ('@WorkbenchArmorA', -850, 'N'),
                   ('@WorkbenchChemistryB', -610, 'N'), ('@WorkbenchPowerArmorSmall', -380, 'S')]
ISLAND_STATION_Y = BY0 + 110
ISLAND_TERMINAL_X0, ISLAND_TERMINAL_PITCH = -1000, 200
ISLAND_ZONE_TOP = 500                       # the building's ground floor and deck are out of the zone, its roof in it
# the freeze button: on top of a small Institute-style tower south of the building (round 2 had it on the southern
# headland, right at the beach; round 3: "bring it closer by 1/3", so a third of the way in towards the centre)
TOWER_HALF = 384                            # the tower and its walls' cells: x and y -384..384 around its centre
TOWER_PULL = 1 / 3
# The building is glass (round 3: "transparent walls and roof"; it has no lights of its own, the sun comes in):
# panes made by island_meshes.py (name: OBND of the model, unrotated), between metal columns, and glass railings
# with a metal post at each end and at the corners.
GLASS = {'GlassWall': (-1, -128, 0, 1, 128, 256), 'GlassRoof': (-1, -128, -128, 1, 128, 128),
         'GlassRail': (-1, -122, 10, 1, 122, 94)}
GLASS_TOP = ROOF_Z - 2                      # the roof panes, just under where the roof slabs' tops were
# the metal: one Institute post (30 square, z -16..240), two high between panes, at twice its size at the
# building's corners, at under half its size for the railings (the high-tech columns tried first were rusty)
POST = '@InsBioChamberIncompletePost01'
RAIL_POST_SCALE, RAIL_POST_Z = 0.45, 7
RAIL_LIFT = 0                               # round 4 had them 10 up, on the edge trim's lip
# the rail line: on the floor just inside the deck's edge trim (round 6: on the trim, the trim showed through the
# glass from inside)
RAIL_OUT = G // 2 - 16
# Hills (round 3: "vary the terrain so it's not completely flat, just enough to test"): gentle swells over the flat
# top, only ever up (the sea is at 0), (amplitude, wavelength x, wavelength y, phase x, phase y); flat around the
# building, the tower and the stand-in shacks, and towards the beach.
HILL_WAVES = [(55, 2900, 3300, 0.4, 1.9), (35, 1700, 2100, 2.2, 0.7), (20, 1000, 1200, 4.1, 3.3)]
HILL_SHORE = (1200, 350)                    # full height up to this far inside the shore radius, none from here
# Round 4 ("some buildings clip the ground, gaps under rocks"): the ground is flat under every prop but the trees,
# at the hills' height at its middle (in steps of 8, the landscape's own): (margin, ramp) by editor ID prefix, as
# flat_pads takes them. On it: the shacks PROP_LIFT over it (round 3: grass through their floors; round 4, 8 over:
# they floated), everything else PROP_SINK into it (round 4: gaps under the barricades and platforms).
PROP_PADS = {'ShackMetalPrefabCompleteLg': (500, 450), 'ShackMetalPrefabCompleteSm': (380, 400),
             'BOSBarricadeWallPlatform': (420, 400), 'BarricadeWall': (320, 350), 'BOSBarricadePlatform': (480, 400),
             'Rock': (260, 350), 'QryMound': (420, 400)}
PROP_LIFT, PROP_SINK = 2, 6
ISLAND_ENTRY = (BX0 + 160, ISLAND_DOOR_Y)   # the safety net's arrival point on the island: inside, by the door
# The Time terminal (round 3, in the Lighting terminal's place: west wall, by the door from the room): any hour,
# grouped in four menus; IslandScript keeps the clock at it
ISLAND_HOUR, ISLAND_HOUR_DEFAULT = 'SBR_IslandHour', 15
TIME_TERMINAL = (BX0 + 106, ISLAND_DOOR_Y + 300, 'E')
# round 5: two lights by the building's front door, outside (at night the glass building is dark): wall lights on
# the columns either side of the door, facing out; always at 20% (round 6: "permanently at 20%"), not on the
# Lighting terminal's levels
DOOR_LIGHTS = [(BUILDING_DOOR_X - G // 2, BY0), (BUILDING_DOOR_X + G // 2, BY0)]
DOOR_LAMP = ('@HighTechLightWallFixture01', 45, 250)    # base, out from the wall line, height (round 10: on the
                                                        # doorway block's face, 36 out; on the columns it was 24)
DOOR_LIGHT_RADIUS = 700
# round 5 ("small solid cover or floor around the glass, so the glitches are covered"): a ring of the floor's slabs
# outside the glass walls, flush with the floor (the kit's floor trims are rusty, whatever the material swap)
TIME_GROUPS = [('Night', range(0, 6)), ('Morning', range(6, 12)), ('Afternoon', range(12, 18)),
               ('Evening', range(18, 24))]
TIME_DEFAULT_ITEM = 100                     # TimeTerminalScript: item N is hour N - 1, this one the default
ISLAND_SPAWNS = [(-2600, 1200), (2600, 1200), (-3400, -200), (0, 300), (3400, -200), (-1800, -1400), (1800, -1400),
                 (-3000, -2400), (0, -2200), (3000, -2400), (-1200, -3600), (1200, -3600)]
# (base, x, y, z, rotation): stand-in buildings (empty), barricades, trees and rocks, away from the spawn points
# (1.3 navmesh: BOSBarricadeWallPlatform01 at 1000,600 crashed Recast on cell 0,0 every time - found by deleting refs
# in the CK - and ShackPrefabCompleteLg01 / BOSBarricadeWallGate02 in cell 0,-1 likely did too: keep those out)
ISLAND_PROPS = [
    ('ShackMetalPrefabCompleteLg01', -2400, -400, 0, 30), ('ShackMetalPrefabCompleteLg01', 2300, -500, 0, 300),
    ('ShackMetalPrefabCompleteSm01', -900, -2600, 0, 0), ('ShackMetalPrefabCompleteSm02', 1000, -2700, 0, 90),
    ('ShackMetalPrefabCompleteSm01', 3600, 1600, 0, 200), ('ShackMetalPrefabCompleteSm02', -3600, 1500, 0, 160),
    ('BOSBarricadeWallPlatform01', -1000, 600, 0, 0), ('BarricadeWall01', 1000, 600, 0, 0),
    ('BarricadeWall01', 0, -900, 0, 90), ('BarricadeWall01', -1700, -2200, 0, 45), ('BarricadeWall01', 1700, -2200, 0, 135),
    ('BOSBarricadePlatform04', -2900, -1500, 0, 20), ('BOSBarricadePlatform04', 2900, -1400, 0, 340),
    ('TreeMapleInstitute01Green', -3300, 2700, 0, 0), ('TreeMapleInstitute02Green', 3300, 2700, 0, 0),
    ('TreeMapleInstitute01Green', -4000, -1000, 0, 120), ('TreeMapleInstitute02Green', 4000, -900, 0, 60),
    ('TreeMapleInstitute01Green', -2000, -3700, 0, 200), ('TreeMapleInstitute02Green', 2100, -3700, 0, 10),
    # None: taken out, its place in the list kept (the props' editor IDs are their positions in it). The boulder at
    # 1600, 1900 crashed Recast on cell 0,0 every time once the hills had lifted it (round 3)
    ('RockBlastedForestBoulder01', -1500, 2000, 10, 15), None,
    ('RockBlastedForestBoulder03', -600, -1500, 10, 160), ('RockBlastedForestBoulder01', 3900, 500, 10, 220),
    ('RockBlastedForestBoulder02', -3900, 400, 10, 300), ('QryMoundRocksMed01dirtyALL', 2400, -3000, 0, 30),
    ('QryMoundRocksMed03dirtyALL', -2500, -3000, 0, 120), ('QryMoundRocksLow01dirtyALL', 600, -1100, 0, 0),
]
# The weather terminal: the game's outdoor weathers (menu text, weather), the add-ons' after
WEATHERS = [
    ('Commonwealth', [('Clear', 'CommonwealthClear'), ('Clearest skies', 'CommonwealthClearestSkies'),
                      ('Overcast', 'CommonwealthOvercast'), ('Misty', 'CommonwealthMisty'),
                      ('Misty rain', 'CommonwealthMistyRainy'), ('Foggy', 'CommonwealthFoggy'),
                      ('Rain', 'CommonwealthRain'), ('Dusty', 'CommonwealthDusty'),
                      ('Dark skies', 'CommonwealthDarkSkies'), ('Polluted', 'CommonwealthPolluted'),
                      ('Sanctuary clear', 'CommonwealthSanctuaryClear'),
                      ('Glowing Sea overcast', 'CommonwealthGSOvercast'), ('Glowing Sea fog', 'CommonwealthGSFoggy'),
                      ('Radstorm', 'CommonwealthGSRadstorm')]),
    ('Far Harbor and Nuka-World', [('Far Harbor clear', 'DLC03_ClearWeather'), ('Far Harbor fog', 'DLC03_RadFogWeather'),
                                   ('Far Harbor rain', 'DLC03_RainWeather'), ('Far Harbor radstorm', 'DLC03_RadStorm'),
                                   ('Nuka-World clear', 'DLC04NukaWorldClear'), ('Nuka-World dust', 'DLC04NukaWorldDust'),
                                   ('Nuka-World rain', 'DLC04NukaWorldRain')]),
]
MODDED_WEATHERS, MODDED_WEATHER_SLOTS = 'SBR_ModdedWeathers', 10
WEATHER_FORCED = 'SBR_WeatherForced'
WEATHER_SUNNY, WEATHER_MODDED_BASE = 100, 200  # WeatherTerminalScript


def island_cell(x: int, y: int) -> str:
    def n(v):
        return f'm{-v}' if v < 0 else f'p{v}'
    return f'SBRIsland{n(x)}{n(y)}'


def shore_radius(a: float) -> float:
    """How far the island's flat top reaches at angle a (radians, from +X towards +Y)."""
    import math
    r = SHORE_R0 + sum(amp * math.sin(k * a + ph) for amp, k, ph in SHORE_WAVES)
    d = math.degrees(a) - HEADLAND[0]
    d = (d + 180) % 360 - 180
    return r + HEADLAND[1] * math.exp(-(d / HEADLAND[2]) ** 2)


def beach_width(a: float) -> float:
    import math
    amp, k, ph = BEACH_WAVE
    return BEACH_W0 + amp * math.sin(k * a + ph)


def eased(points: list, r: float) -> float:
    for (r0, h0), (r1, h1) in zip(points, points[1:]):
        if r <= r1:
            t = (r - r0) / (r1 - r0)
            t = t * t * (3 - 2 * t)  # eased, no creases
            return h0 + (h1 - h0) * t
    return points[-1][1]


def island_height(x: float, y: float) -> float:
    """The ground's height at a point: ISLAND_Z inside the shore radius, with hills; a sand beach down to just
    under the water line, then the sea floor falling away to the worldspace's default land height."""
    import math
    r, a = math.hypot(x, y), math.atan2(y, x)
    f, w = shore_radius(a), beach_width(a)
    return eased([(0, ISLAND_Z), (f, ISLAND_Z), (f + w, -64), (f + w + 1300, -1100), (f + w + 2600, -2048),
                  (1e9, -2048)], r) + hill_height(x, y, r, f)


def hills(x: float, y: float) -> float:
    """0 up to the sum of the amplitudes."""
    import math
    t = sum(amp * math.sin(2 * math.pi * x / lx + px) * math.cos(2 * math.pi * y / ly + py)
            for amp, lx, ly, px, py in HILL_WAVES)
    return t + sum(w[0] for w in HILL_WAVES)


def shore_mask(r: float, f: float) -> float:
    return eased([(0, 1.0), (f - HILL_SHORE[0], 1.0), (f - HILL_SHORE[1], 0.0), (1e9, 0.0)], r)


def prop_pad(base: str):
    return next((pad for prefix, pad in PROP_PADS.items() if base.startswith(prefix)), None)


@functools.cache
def flat_pads() -> list:
    """Where the ground is flat: (x0, x1, y0, y1, margin, ramp, level): at level (over ISLAND_Z) to margin past
    the box, the hills back to their own height ramp further out. The building and the tower at ISLAND_Z, the
    props at the hills' height at their middle; props whose pads (with their ramps) meet share one level, their
    mean, so that the ground between them is flat too."""
    import math
    tx, ty = tower_centre()
    pads = [(BX0, BX1, BY0, BY1, 300, 700, 0),
            (tx - TOWER_HALF, tx + TOWER_HALF, ty - TOWER_HALF, ty + TOWER_HALF, 200, 600, 0)]
    props = []
    for prop in filter(None, ISLAND_PROPS):
        base, x, y = prop[:3]
        pad = prop_pad(base)
        if pad:
            level = hills(x, y) * shore_mask(math.hypot(x, y), shore_radius(math.atan2(y, x)))
            # round 5: one near the building raised the ground over its corner: near the building or the tower,
            # a prop's pad is at their level
            for x0, x1, y0, y1, margin, ramp, _ in pads:
                d = (max(x0 - x, 0, x - x1) ** 2 + max(y0 - y, 0, y - y1) ** 2) ** 0.5
                if d < margin + ramp + pad[0] + pad[1]:
                    level = 0
            props.append([x, y, *pad, level])
    group = list(range(len(props)))

    def root(i):
        while group[i] != i:
            i = group[i]
        return i
    for i, (x, y, m, r, _) in enumerate(props):
        for j, (x2, y2, m2, r2, _) in enumerate(props[:i]):
            if math.hypot(x - x2, y - y2) < m + m2 + max(r, r2):
                group[root(i)] = root(j)
    for i, (x, y, m, r, _) in enumerate(props):
        levels = [p[4] for j, p in enumerate(props) if root(j) == root(i)]
        pads.append((x, x, y, y, m, r, 8 * round(sum(levels) / len(levels) / 8)))
    return pads


def hill_height(x: float, y: float, r: float, f: float) -> float:
    h = hills(x, y) * shore_mask(r, f)
    for x0, x1, y0, y1, margin, ramp, level in flat_pads():
        d = (max(x0 - x, 0, x - x1) ** 2 + max(y0 - y, 0, y - y1) ** 2) ** 0.5  # from the box
        w = eased([(0, 0.0), (margin, 0.0), (margin + ramp, 1.0), (1e9, 1.0)], d)
        h = h * w + level * (1 - w)
    return h


def ground_z(x: float, y: float, reach: float = 0) -> float:
    """How far over ISLAND_Z to place something standing at x, y: the lowest ground within reach of it (so that
    a long piece on a slope does not hang over the low end)."""
    pts = [(x + dx * reach, y + dy * reach) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
    return round(min(island_height(px, py) for px, py in pts) - ISLAND_Z)


def sand_opacity(x: float, y: float) -> float:
    """The beach's sand over the grass: from a little inside the shore radius outwards."""
    import math
    r, a = math.hypot(x, y), math.atan2(y, x)
    return eased([(0, 0.0), (shore_radius(a) - 350, 0.0), (shore_radius(a) - 50, 1.0), (1e9, 1.0)], r)


def seabed_opacity(h: float) -> float:
    """The sea floor over the sand, as the water deepens."""
    return eased([(0, 0.0), (250, 0.0), (650, 1.0), (1e9, 1.0)], -h)


def tower_centre() -> tuple[int, int]:
    """The freeze button's tower: TOWER_PULL of the way in from where round 2 had it (on the headland, its seaward
    side at the start of the beach) towards the island's centre."""
    import math
    a = math.radians(HEADLAND[0])
    r = round((shore_radius(a) - TOWER_HALF - 100) * (1 - TOWER_PULL))
    return round(r * math.cos(a)), round(r * math.sin(a))


def land_data(cx: int, cy: int) -> tuple[str, str, str]:
    """VHGT, VNML and VCLR of one exterior cell's landscape as hex bytes (33 x 33 vertices, 128 apart, rows from
    the south edge up)."""
    import struct
    step = CELL_SIZE / 32
    pts = [[(cx * CELL_SIZE + i * step, cy * CELL_SIZE + j * step) for i in range(33)] for j in range(33)]
    h = [[round(island_height(x, y) / 8) for x, y in row] for row in pts]
    data = bytearray(struct.pack('<f', float(h[0][0])))
    for j in range(33):
        for i in range(33):
            d = (h[j][0] - (h[j - 1][0] if j else h[0][0])) if i == 0 else h[j][i] - h[j][i - 1]
            assert -128 <= d <= 127
            data += struct.pack('<b', d)
    data += b'\0\0\0'
    normals = bytearray()
    for x, y in (p for row in pts for p in row):
        dx = (island_height(x + step, y) - island_height(x - step, y)) / (2 * step)
        dy = (island_height(x, y + step) - island_height(x, y - step)) / (2 * step)
        n = (-dx, -dy, 1.0)
        length = sum(c * c for c in n) ** 0.5
        normals += struct.pack('<3b', *(round(127 * c / length) for c in n))
    colours = b'\xff' * (33 * 33 * 3)

    def hexs(b):
        return ' '.join(f'{v:02X}' for v in b)
    return hexs(data), hexs(normals), hexs(colours)


def quadrant_textures(cx: int, cy: int) -> str:
    """Base textures for a cell's quadrants: grass. The beach's sand and the sea floor are alpha layers over it,
    painted per vertex after the build (land_layers.py: xEdit cannot write them)."""
    return ','.join(['@' + ISLAND_LAND_TEX] * 4)


def island_world(s: Spec):
    s.comment('the island (1.3): its location, climate (always clear) and worldspace, with the sea at 0')
    s.op('new', 'LCTN', ISLAND_LOCATION)
    s.op('set', ISLAND_LOCATION, 'FULL', 'Sandbox Room Island')
    s.op('set', ISLAND_LOCATION, 'PNAM', '@' + LOCATION)
    s.op('copy', '@ClearClimate', ISLAND_CLIMATE)
    s.op('remove', ISLAND_CLIMATE, 'WLST')
    s.op('set', ISLAND_CLIMATE, r'WLST\[0]\Weather', '@' + ISLAND_WEATHER)
    s.op('set', ISLAND_CLIMATE, r'WLST\[0]\Chance', 100)
    w = ISLAND_WORLD
    s.op('new', 'WRLD', w)
    for path, v in (('FULL', 'Sandbox Room Island'), ('XLCN', '@' + ISLAND_LOCATION), ('CNAM', '@' + ISLAND_CLIMATE),
                    ('NAM2', '@ExtOceanWater'), ('NAM3', '@ExtOceanWater'), ('NAM4', '0.000000'),
                    (r'DNAM\Default Land Height', '-2048.000000'), (r'DNAM\Default Water Height', '0.000000'),
                    ('NAMA', '1.000000'), ('DATA', '01'),  # can't fast travel (the holotape goes back)
                    ('XWEM', r'data\Textures\Shared\Cubemaps\mipblur_DefaultOutside1.dds'),
                    (r'MNAM\Cell Coordinates\NW Cell\X', -2), (r'MNAM\Cell Coordinates\NW Cell\Y', 1),
                    (r'MNAM\Cell Coordinates\SE Cell\X', 1), (r'MNAM\Cell Coordinates\SE Cell\Y', -2)):
        s.op('set', w, path, v)
    s.op('wcell', ISLAND_PERSISTENT, w, 'P', '-')
    for cx in ISLAND_CELLS:
        for cy in ISLAND_CELLS:
            c = island_cell(cx, cy)
            s.op('wcell', c, w, cx, cy)
            s.op('set', c, 'DATA', '01')  # has water
            s.op('set', c, 'XLCN', '@' + ISLAND_LOCATION)
            s.op('land', c, quadrant_textures(cx, cy), *land_data(cx, cy))


def outer_ring(s: Spec, prefix: str, x0: int, x1: int, y0: int, y1: int, doors: dict, tiers):
    """The outside of a building's walls (the kit's walls are finished on one face): pieces facing out in the cells
    just outside the inner ring's, and outer corner blocks at the corners."""
    xs, ys = range(x0 + G // 2, x1, G), range(y0 + G // 2, y1, G)
    sides = {'N': [(x, y1 + G // 2, 270) for x in xs], 'S': [(x, y0 - G // 2, 90) for x in xs],
             'W': [(x0 - G // 2, y, 180) for y in ys], 'E': [(x1 + G // 2, y, 0) for y in ys]}
    for side, places in sides.items():
        for k, (x, y, rz) in enumerate(places):
            opening = (x if side in 'NS' else y) in doors.get(side, ())
            for tier in tiers:
                piece = 'WallExLg01' if opening and tier == 'Mid02' else 'Wall01'
                z = DOOR_SILL_LIFT if piece == 'WallExLg01' else 0
                s.ref(f'{prefix}Out{side}{k}_{tier}', f'@HitLgRm{tier}{piece}', x, y, z, rz=rz, opts=SWAP)
    corners = {'NW': (x0 - G // 2, y1 + G // 2, 180), 'NE': (x1 + G // 2, y1 + G // 2, 270),
               'SE': (x1 + G // 2, y0 - G // 2, 0), 'SW': (x0 - G // 2, y0 - G // 2, 90)}
    for name, (x, y, rz) in corners.items():
        for tier in tiers:
            s.ref(f'{prefix}Out{name}_{tier}', f'@HitLgRm{tier}CorOut01', x, y, rz=rz, opts=SWAP)


def glass_statics(s: Spec):
    """The statics of the glass models island_meshes.py makes."""
    for name, bounds in GLASS.items():
        edid = 'SBR_' + name
        s.op('new', 'STAT', edid)
        s.op('set', edid, r'Model\MODL', f'SandboxRoom\\Island\\{name}.nif')
        for axis, v in zip(('X1', 'Y1', 'Z1', 'X2', 'Y2', 'Z2'), bounds):
            s.op('set', edid, f'OBND\\{axis}', v)


# Round 10 ("custom models for those doors, with no gaps, just as you have done for the signs"): each doorway is a
# closed block of half blocks (island_meshes.py: wall line to face, 36 thick, a cell wide, on the kit's door wall or
# wall piece for its collision), one each side of the wall line. The front door's is three cells wide (the door's
# leaves slide 106 each way, into it: the vanilla door's slid out past the kit's wall into the glass); the glass and
# columns of its side cells stay, inside it (the panes' collision). The door from the room's is one cell, its
# opening on the inside only (round 11: closed). Round 11: the vanilla door's Open animation never played on the island (its own mesh or
# ours) and the leaves clipped in the opening, so the front door is two leaves (SBR_IslandDoorLeaf, an activator with
# DoorLeaf.nif) standing just out from the block's outer face, slid along it by SlidingDoorScript (TranslateTo); the
# load door back to the room (it never opens) is the vanilla one with LoadDoor.nif, its leaves on the inner face.
DOOR_BLOCKS = {name: (-128, -128, 0, -92, 128, 256) for name in
               ('DoorFrame', 'DoorWallEnds', 'DoorWallEndNeg', 'DoorWallEndPos')}
LEAF_BOUNDS = (-122, 0, 0, 0, 8, 190)            # DoorLeaf.nif (island_meshes.py LEAF_W, LEAF_T, LEAF_TOP)
LOAD_DOOR_BOUNDS = (-122, -8, 0, 122, 45, 190)   # LoadDoor.nif, with the vanilla collision behind the leaves
LEAF_OUT = 37                                    # a leaf's back: 1 off the block's face (36 from the wall line)
LEAF_SLIDE = -124                                # the left leaf's slide when open (the right one's: the opposite)


def door_statics(s: Spec):
    """The doorway blocks' statics and the doors (copies of the vanilla doors with the island's door model)."""
    for name, bounds in DOOR_BLOCKS.items():
        edid = 'SBR_' + name
        s.op('new', 'STAT', edid)
        s.op('set', edid, r'Model\MODL', f'SandboxRoom\\Island\\{name}.nif')
        for axis, v in zip(('X1', 'Y1', 'Z1', 'X2', 'Y2', 'Z2'), bounds):
            s.op('set', edid, f'OBND\\{axis}', v)
    s.op('copy', '@HitDoorLg01Load', 'SBR_IslandLoadDoor')
    s.op('set', 'SBR_IslandLoadDoor', r'Model\MODL', 'SandboxRoom\\Island\\LoadDoor.nif')
    for axis, v in zip(('X1', 'Y1', 'Z1', 'X2', 'Y2', 'Z2'), LOAD_DOOR_BOUNDS):
        s.op('set', 'SBR_IslandLoadDoor', f'OBND\\{axis}', v)
    s.op('new', 'ACTI', 'SBR_IslandDoorLeaf')
    s.op('set', 'SBR_IslandDoorLeaf', r'Model\MODL', 'SandboxRoom\\Island\\DoorLeaf.nif')
    for axis, v in zip(('X1', 'Y1', 'Z1', 'X2', 'Y2', 'Z2'), LEAF_BOUNDS):
        s.op('set', 'SBR_IslandDoorLeaf', f'OBND\\{axis}', v)


def front_door(s: Spec):
    """The front door's two leaves, closed, on the doorway block's outer (south) face, meeting at the door's middle:
    the left one turned 0 (it lies -x of its origin), the right one 180; SlidingDoorScript on the left one moves both."""
    out = BY0 - LEAF_OUT
    s.ref('SBR_IslandDoorLeafL', '@SBR_IslandDoorLeaf', BUILDING_DOOR_X, out - 8, rz=0, persistent=True, opts=SWAP)
    s.ref('SBR_IslandDoorLeafR', '@SBR_IslandDoorLeaf', BUILDING_DOOR_X, out, rz=180, persistent=True, opts=SWAP)
    sc = 'SandboxRoom:SlidingDoorScript'
    s.op('script', 'SBR_IslandDoorLeafL', sc)
    s.op('prop', 'SBR_IslandDoorLeafL', sc, 'Partner', 'Object', '@SBR_IslandDoorLeafR')
    s.op('prop', 'SBR_IslandDoorLeafL', sc, 'SlideX', 'Float', LEAF_SLIDE)


def doorway_blocks(s: Spec, prefix: str, x0: int, y0: int):
    """The half blocks of the two doorways: inside (In) and outside (Out) the wall line. A half block's local -y
    end is world +x inside the south wall (turned 270), -x outside it (90)."""
    left, right = BUILDING_DOOR_X - G, BUILDING_DOOR_X + G
    for side, y, rz, ends in (('In', y0 + G // 2, 270, ('Pos', 'Neg')), ('Out', y0 - G // 2, 90, ('Neg', 'Pos'))):
        s.ref(f'{prefix}DoorS{side}', '@SBR_DoorFrame', BUILDING_DOOR_X, y, rz=rz, opts=SWAP)
        s.ref(f'{prefix}DoorS{side}L', f'@SBR_DoorWallEnd{ends[0]}', left, y, rz=rz, opts=SWAP)
        s.ref(f'{prefix}DoorS{side}R', f'@SBR_DoorWallEnd{ends[1]}', right, y, rz=rz, opts=SWAP)
    # the door from the room never opens: closed both sides, its leaves on the inner block (round 11: an opening
    # behind them showed the sky past their edges)
    s.ref(f'{prefix}DoorWIn', '@SBR_DoorWallEnds', x0 + G // 2, ISLAND_DOOR_Y, rz=0, opts=SWAP)
    s.ref(f'{prefix}DoorWOut', '@SBR_DoorWallEnds', x0 - G // 2, ISLAND_DOOR_Y, rz=180, opts=SWAP)


def glass_walls(s: Spec, prefix: str, x0: int, x1: int, y0: int, y1: int):
    """Two storeys of glass on the lines x0, x1, y0, y1, a metal column at every joint and at the corners. The
    doorways keep the kit's door wall pieces on the ground storey (inside and out, as wall_ring and outer_ring
    placed them), glass over them."""
    doors = {('S', BUILDING_DOOR_X), ('W', ISLAND_DOOR_Y)}
    xs, ys = range(x0 + G // 2, x1, G), range(y0 + G // 2, y1, G)
    sides = {'S': [(x, y0, 90) for x in xs], 'N': [(x, y1, 90) for x in xs],
             'W': [(x0, y, 0) for y in ys], 'E': [(x1, y, 0) for y in ys]}
    for side, places in sides.items():
        for k, (x, y, rz) in enumerate(places):
            for tier, z in enumerate((0, G)):
                if tier == 0 and (side, x if side in 'NS' else y) in doors:
                    continue
                s.ref(f'{prefix}Glass{side}{k}_{tier}', '@SBR_GlassWall', x, y, z, rz=rz)
    doorway_blocks(s, prefix, x0, y0)
    joints = [(x, y) for x in range(x0 + G, x1, G) for y in (y0, y1)] + \
             [(x, y) for y in range(y0 + G, y1, G) for x in (x0, x1)]
    for k, (x, y) in enumerate(joints):
        for tier, z in enumerate((16, 16 + G)):
            s.ref(f'{prefix}Column{k}_{tier}', POST, x, y, z)
    for k, (x, y) in enumerate([(x0, y0), (x1, y0), (x0, y1), (x1, y1)]):
        s.ref(f'{prefix}Corner{k}', POST, x, y, 32, opts='scale=2')


BAND = 64  # the white band's height, under the roof's edge


def glass_band(s: Spec, prefix: str, x0: int, x1: int, y0: int, y1: int):
    """Round 7 ("I still see the glitch in the inside"): the roof's edge trim stands just outside the glass, and
    from inside its back showed over the top of the glass walls. A white band hides it: the Institute wall piece at
    a quarter of its size (a 64 square, its face 8 thick at the cell's -X edge, facing +X) all round the walls'
    tops, just inside the glass and the columns, its top at the roof."""
    k = 0
    for side, (nx, ny), rz in (('S', (0, 1), 270), ('N', (0, -1), 90), ('W', (1, 0), 0), ('E', (-1, 0), 180)):
        line = {'S': y0, 'N': y1, 'W': x0, 'E': x1}[side]
        along = range(x0 + BAND // 2, x1, BAND) if side in 'NS' else range(y0 + BAND // 2, y1, BAND)
        for a in along:
            # the plate is local x -32..-24 at this scale: its face 16 in from the glass (the columns are 15 each side)
            x, y = (a, line + ny * 40) if side in 'NS' else (line + nx * 40, a)
            s.ref(f'{prefix}_{k}', '@HitLgRmMid02Wall01', x, y, ROOF_Z - BAND, rz=rz, opts=SWAP + ' scale=0.25')
            k += 1


def glass_foot(s: Spec, prefix: str, x0: int, x1: int, y0: int, y1: int):
    """A ring of floor slabs one cell wide around x0..x1, y0..y1, its top flush with the building's floor."""
    ring = [(x, y) for x in range(x0 - G // 2, x1 + G, G) for y in range(y0 - G // 2, y1 + G, G)
            if not (x0 < x < x1 and y0 < y < y1)]
    for k, (x, y) in enumerate(ring):
        s.ref(f'{prefix}_{k}', FLOOR_BASE, x, y, 1, opts=SWAP)


def glass_rails(s: Spec, prefix: str, rails: list, z: int):
    """Glass railings on deck edges ((cell, side) as deck() takes them, or (cell, side, out): out from the cell's
    middle, RAIL_OUT if not given): a pane on the line of the deck's edge trim, a metal post at each end of it, and
    one where two railings meet at a corner. No post on the building's walls (round 4: they clipped its columns),
    the wall's column is the railing's metal there."""
    posts, sides_of = {}, {}
    for k, ((x, y), side, *out) in enumerate(rails):
        dx, dy = INWARD[side]
        out = out[0] if out else RAIL_OUT
        cx, cy = x + dx * out, y + dy * out
        s.ref(f'{prefix}Glass_{k}', '@SBR_GlassRail', cx, cy, z + RAIL_LIFT, rz=90 if side in 'NS' else 0)
        ax, ay = abs(dy), abs(dx)  # along the railing
        for t in (-1, 1):
            posts[(cx + t * ax * G // 2, cy + t * ay * G // 2)] = None
        sides_of.setdefault((x, y), []).append(side)
    corners = [(x + INWARD[b][0] * RAIL_OUT, y + INWARD[a][1] * RAIL_OUT) for (x, y), sides in sides_of.items()
               for a in sides for b in sides if a in 'NS' and b in 'EW']
    # at a corner one post: the two railings' end posts there go
    posts = [p for p in posts if all(abs(p[0] - c[0]) + abs(p[1] - c[1]) > 40 for c in corners)] + corners
    if z < ROOF_Z:
        posts = [(x, y) for x, y in posts if min(abs(x - BX0), abs(x - BX1), abs(y - BY0), abs(y - BY1)) > 30]
    for k, (x, y) in enumerate(sorted(posts)):
        s.ref(f'{prefix}Post_{k}', POST, x, y, z + RAIL_LIFT + RAIL_POST_Z, opts=f'scale={RAIL_POST_SCALE}')


def island_building(s: Spec):
    s.comment('the island\'s building: glass walls and roof between metal columns, a deck and stairs up, glass '
              'railings')
    glass_statics(s)
    door_statics(s)
    glass_walls(s, 'SBR_IslBld', BX0, BX1, BY0, BY1)
    front_door(s)
    if NAVCUT:
        # a wall over the doorway while the navmesh is generated: the island's enemies cannot path into the building
        s.ref('SBR_NavCut_Isl', '@HitLgRmMid02Wall01', BUILDING_DOOR_X, BY0 - G // 2, rz=90)
    slab_grid(s, 'SBR_IslFloor', BX0, BX1, BY0, BY1, 1, big=True)
    hx0, hx1, hy0, hy1 = ROOF_HOLE
    roof = [c for c in cells(BX0, BX1, BY0, BY1) if not (hx0 < c[0] < hx1 and hy0 < c[1] < hy1)]
    edge = [((x, y), side) for x, y in roof for side, (dx, dy) in INWARD.items()
            if not (BX0 < x + dx * G < BX1 and BY0 < y + dy * G < BY1)]
    # around the hole, except its south side, where the stairs come up; its railing on the roof's side of the edge
    # (round 4: on the trim, it stood in the top of the stairs)
    edge += [((x, y), 'E') for x, y in roof if hx0 - G < x < hx0 and hy0 < y < hy1]
    for k, (x, y) in enumerate(roof):
        s.ref(f'SBR_IslRoofGlass_{k}', '@SBR_GlassRoof', x, y, GLASS_TOP, ry=90)
    deck(s, 'SBR_IslRoof', [], ROOF_Z, edge, glass=True)
    landing = cells(DECK_X0, BX1, DECK_Y0, BY1)
    stair1_y = BY1 - 154
    deck(s, 'SBR_IslDeck', landing, H1,
         [((x, y), 'W') for x, y in landing if x < DECK_X0 + G and y < stair1_y - G // 2] +
         [((x, y), 'S') for x, y in landing if y < DECK_Y0 + G], glass=True)
    stairs(s, 'SBR_IslStairs1', DECK_X0, stair1_y, 0, 'E')
    stairs(s, 'SBR_IslStairs2', 1126, hy0, H1, 'S')
    base, out, z = DOOR_LAMP
    for k, (x, y) in enumerate(DOOR_LIGHTS):
        s.ref(f'SBR_IslDoorLamp_{k}', base, x, y - out, z, rz=180)
        s.ref(f'SBR_IslDoorLight_{k}', '@SBR_Light20', x, y - out - 60, z - 20,
              opts=f'radius={DOOR_LIGHT_RADIUS}')
    glass_foot(s, 'SBR_IslBldFoot', BX0, BX1, BY0, BY1)
    glass_band(s, 'SBR_IslBldBand', BX0, BX1, BY0, BY1)
    for n, (base, x, face) in enumerate(ISLAND_STATIONS):
        s.ref(f'SBR_IslStation_{n}', base, x, ISLAND_STATION_Y, rz=FACE_NORTH if face == 'N' else FACE_SOUTH)
    time_terminal(s)


def time_terminal(s: Spec):
    s.comment('the Time terminal (1.3): the hour on the island, in four menus of six')
    glob(s, ISLAND_HOUR)
    s.op('set', ISLAND_HOUR, 'FLTV', ISLAND_HOUR_DEFAULT)
    title = 'Sandbox Room Island: Time'
    head = f'{title.upper()}\n'
    top = 'SBR_TimeTerminal'
    sc = 'SandboxRoom:TimeTerminalScript'
    s.terminal(top, title, head + 'Sets the time of day on the island. The clock stays at the hour you pick. '
               f'{ISLAND_HOUR_DEFAULT}:00 is the default.')
    for h in range(24):
        s.op('body', top, f'Island time now: {h:02}:00', f'GetGlobalValue:@{ISLAND_HOUR}:{h}')
    for n, (group, hours) in enumerate(TIME_GROUPS, 1):
        sub = f'SBR_TimeMenu_{group}'
        s.terminal(sub, title, head + f'{group}: pick the hour.')
        for h in hours:
            s.op('menu', sub, h + 1, f'{h:02}:00' + (' (default)' if h == ISLAND_HOUR_DEFAULT else ''), '-', '-')
        s.op('menu', top, n, f'{group} ({hours[0]:02}:00 - {hours[-1]:02}:00)', '@' + sub, '-')
    s.op('menu', top, TIME_DEFAULT_ITEM, f'Back to the default ({ISLAND_HOUR_DEFAULT}:00)', '-', '-')
    for term in [top] + [f'SBR_TimeMenu_{g}' for g, _ in TIME_GROUPS]:
        s.op('script', term, sc)
        for prop, v in (('SBR_IslandHour', '@' + ISLAND_HOUR), ('GameHour', '@GameHour'),
                        ('IslandLocation', '@' + ISLAND_LOCATION)):
            s.op('prop', term, sc, prop, 'Object', v)
        s.op('prop', term, sc, 'DefaultHour', 'Float', ISLAND_HOUR_DEFAULT)
    x, y, face = TIME_TERMINAL
    s.ref(top + 'Ref', '@' + top, x, y, rz=FACE_EAST)
    label(s, top + 'Label', 'Time', x, y, face, 127, 34)


def island_tower(s: Spec, tx: int, ty: int):
    """The freeze button's tower: two storeys of Institute wall around a 512 square, a roof with railings."""
    h = TOWER_HALF - G // 2  # the inner square's half width: the outer walls stand in the ring of cells around it
    outer_ring(s, 'SBR_IslTower', tx - h, tx + h, ty - h, ty + h, {}, BUILDING_TIERS)
    # round 5: the walls' inner faces too, as the room's (the kit's walls are one-sided: from the roof the tower's
    # walls showed through)
    wall_ring(s, 'SBR_IslTowerIn', tx - h, tx + h, ty - h, ty + h, {}, BUILDING_TIERS)
    roof = cells(tx - h, tx + h, ty - h, ty + h)  # like the building's: the outer walls' faces are 32 further out
    edge = [((x, y), side) for x, y in roof for side, (dx, dy) in INWARD.items()
            if not (tx - h < x + dx * G < tx + h and ty - h < y + dy * G < ty + h)]
    deck(s, 'SBR_IslTowerRoof', roof, ROOF_Z, edge)


def weather_terminal(s: Spec, x: int, y: int):
    s.comment('the Weather terminal (1.3): the game\'s weathers, and slots for modded ones (an empty form list)')
    glob(s, WEATHER_FORCED)
    s.op('new', 'FLST', MODDED_WEATHERS)
    title = 'Sandbox Room Island: Weather'
    head = f'{title.upper()}\n'
    top = 'SBR_WeatherTerminal'
    s.terminal(top, title, head + 'Changes the weather while you are on the island. It goes back to the island\'s '
               'sunny afternoon when you pick it here, or when you leave.')
    subs = [(group, list(ws)) for group, ws in WEATHERS]
    subs.append(('Modded weathers', [(f'Modded slot {k}', '') for k in range(1, MODDED_WEATHER_SLOTS + 1)]))
    for n, (group, ws) in enumerate(subs, 1):
        sub = f'SBR_WeatherMenu_{key_of(group)}'
        text = (f'For mod authors: add your weathers to the form list {MODDED_WEATHERS} in FO4Edit to try them '
                'here. Slot 1 is the first entry of the list, and so on.') if not ws[0][1] else 'Pick a weather.'
        s.terminal(sub, title, head + f'{group}: {text}')
        sc = 'SandboxRoom:WeatherTerminalScript'
        s.op('script', sub, sc)
        s.op('prop', sub, sc, 'Weathers', 'Array of Object', ','.join('@' + w for _, w in subs[0][1] + subs[1][1]))
        s.op('prop', sub, sc, 'ModdedWeathers', 'Object', '@' + MODDED_WEATHERS)
        s.op('prop', sub, sc, 'SBR_WeatherForced', 'Object', '@' + WEATHER_FORCED)
        s.op('prop', sub, sc, 'IslandLocation', 'Object', '@' + ISLAND_LOCATION)
        first = 1 + (len(subs[0][1]) if n == 2 else 0)
        for k, (text, w) in enumerate(ws):
            s.op('menu', sub, (first + k) if w else WEATHER_MODDED_BASE + 1 + k, text, '-', '-')
        s.op('menu', sub, WEATHER_SUNNY, 'Back to the sunny default', '-', '-')
        s.op('menu', top, n, group, '@' + sub, '-')
    sc = 'SandboxRoom:WeatherTerminalScript'
    s.op('script', top, sc)
    s.op('prop', top, sc, 'Weathers', 'Array of Object', '@' + ISLAND_WEATHER)
    s.op('prop', top, sc, 'ModdedWeathers', 'Object', '@' + MODDED_WEATHERS)
    s.op('prop', top, sc, 'SBR_WeatherForced', 'Object', '@' + WEATHER_FORCED)
    s.op('prop', top, sc, 'IslandLocation', 'Object', '@' + ISLAND_LOCATION)
    s.op('menu', top, WEATHER_SUNNY, 'Back to the sunny default', '-', '-')
    s.ref(top + 'Ref', '@' + top, x, y, rz=FACE_SOUTH)
    label(s, top + 'Label', 'Weather', x, y, 'S', 127, 34)


def island_doors(s: Spec):
    s.comment('the doors between the lobby and the island: load doors, each arriving in front of the other')
    # lobby side: in an opening of the lobby's north wall (the hall's wall stays solid behind it)
    s.outdoors, s.z0 = False, 0
    s.ref('SBR_LobbyIslandDoor', '@HitDoorLg01Load', LOBBY_ISLAND_DOOR_X, LY1 - 8, rz=0, persistent=True, opts=SWAP)
    s.ref('SBR_HeaderOutdoors', s.sign('THE ISLAND', 'Header'), LOBBY_ISLAND_DOOR_X, LY1 - WALL_FACE - 1, AI_SIGN_Z,
          rz=SIGN_RZ['S'])
    s.outdoors, s.z0 = True, ISLAND_Z
    s.ref('SBR_IslandRoomDoor', '@SBR_IslandLoadDoor', BX0, ISLAND_DOOR_Y, rz=90, persistent=True, opts=SWAP)
    s.ref('SBR_IslHeaderRoom', s.sign('SANDBOX ROOM', 'Header'), BX0 + WALL_FACE + 1, ISLAND_DOOR_Y, 330,
          rz=SIGN_RZ['E'])
    s.op('teleport', 'SBR_LobbyIslandDoor', 'SBR_IslandRoomDoor', f'{BX0 + 160} {ISLAND_DOOR_Y} {ISLAND_Z + 4}', 90)
    s.op('teleport', 'SBR_IslandRoomDoor', 'SBR_LobbyIslandDoor', f'{LOBBY_ISLAND_DOOR_X} {LY1 - 160} 4', 180)


def island_markers(s: Spec):
    """The island's worldspace and the markers the spawn terminals point to (before the terminals are made)."""
    island_world(s)
    s.outdoors, s.z0 = True, ISLAND_Z
    s.comment('the island spawn points, and the marker of its zone (polling the player while the island is loaded)')
    for k, (x, y) in enumerate(ISLAND_SPAWNS):
        s.ref(f'SBR_IslandSpawn{k}', '@XMarkerHeading', x, y, ground_z(x, y) + 16, rz=k * 40 % 360, persistent=True)
    s.ref('SBR_IslandZone', '@XMarkerHeading', 0, 0, ground_z(0, 0) + 16, persistent=True)
    # the safety net's arrival point here (SafetyNetScript): inside the building, by the door from the room
    s.ref('SBR_IslandEntryMarker', '@XMarkerHeading', *ISLAND_ENTRY, 4, rz=90, persistent=True)
    sn = 'SandboxRoom:SafetyNetScript'
    s.op('prop', 'SBR_Main', sn, 'IslandLocation', 'Object', '@' + ISLAND_LOCATION)
    s.op('prop', 'SBR_Main', sn, 'IslandEntryMarker', 'Object', '@SBR_IslandEntryMarker')
    s.outdoors, s.z0 = False, 0


def island(s: Spec):
    s.outdoors, s.z0 = True, ISLAND_Z
    island_building(s)
    s.comment('the terminals, against the building\'s north wall: the lobby\'s spawn terminals, then the weather')
    for k, (_, top, text) in enumerate(sorted(PLACED_TERMINALS)):
        x = ISLAND_TERMINAL_X0 + k * ISLAND_TERMINAL_PITCH
        s.ref(top + 'IslandRef', '@' + top, x, ISLAND_TERMINAL_Y, rz=FACE_SOUTH)
        label(s, top + 'IslandLabel', text, x, ISLAND_TERMINAL_Y, 'S', 127, 34)
    weather_terminal(s, ISLAND_TERMINAL_X0 + len(PLACED_TERMINALS) * ISLAND_TERMINAL_PITCH, ISLAND_TERMINAL_Y)
    s.comment('the open ground: stand-in buildings, barricades, trees and rocks; spawn points; the zone and button')
    for k, prop in enumerate(ISLAND_PROPS):
        if prop is None:
            continue
        base, x, y, z, rz = prop
        # on the hills: trees and rocks at the ground under their middle, sunk a little; the rest on their flat pad
        # (the lowest ground under them, should it not reach), a little over it
        sunk = base.startswith(('Tree', 'Rock', 'Qry'))
        s.ref(f'SBR_IslProp_{k}', '@' + base, x, y,
              z + (ground_z(x, y) - 8 if sunk else ground_z(x, y, 160) +
                   (PROP_LIFT if base.startswith('Shack') else -PROP_SINK)), rz=rz)
    zone, zs = 'SBR_IslandZone', 'SandboxRoom:ArenaZoneScript'
    s.op('remove', zone, 'VMAD')
    s.op('script', zone, zs)
    for prop, v in (('MinX', BX0), ('MaxX', BX1), ('MinY', BY0), ('MaxY', BY1), ('MaxZ', ISLAND_Z + ISLAND_ZONE_TOP)):
        s.op('prop', zone, zs, prop, 'Float', v)
    s.op('prop', zone, zs, 'Invert', 'Bool', 'True')
    s.op('prop', zone, zs, 'World', 'Object', '@' + ISLAND_WORLD)
    # on its tower at the southern beach (1.3.0 test: it floated), finished on both faces: two pieces back to back
    # on the line y = L
    tx, L = tower_centre()
    island_tower(s, tx, L)
    freeze_button(s, 'SBR_IslandButton', zone, 0, 0, ROOF_Z,
                  [(270, tx, L + 256, tx, L + 64 + 3, 'N'), (90, tx, L - 256, tx, L - 64 - 3, 'S')])
    # round 5 ("still invisible in the middle, the top wall"): the sign is two one-sided panels back to back, open at
    # its ends and top. Round 8 ("make one yourself"): a closed white box over them, made by island_meshes.py
    # (SignBox.nif, no collision: shots go through it to the panels, the button)
    s.op('new', 'STAT', 'SBR_SignBox')
    s.op('set', 'SBR_SignBox', r'Model\MODL', 'SandboxRoom\\Island\\SignBox.nif')
    for axis, v in zip(('X1', 'Y1', 'Z1', 'X2', 'Y2', 'Z2'), (-260, -66, 0, 260, 66, 516)):
        s.op('set', 'SBR_SignBox', f'OBND\\{axis}', v)
    s.ref('SBR_IslandButtonBox', '@SBR_SignBox', tx, L, ROOF_Z, opts=SWAP)
    zone_props(s, zone, 'island', [f'SBR_IslandSpawn{k}' for k in range(len(ISLAND_SPAWNS))], 'SBR_IslandButton')
    island_doors(s)
    s.outdoors, s.z0 = False, 0

    s.comment('the island\'s quest: a sunny afternoon while the player is there (IslandScript)')
    s.op('new', 'QUST', 'SBR_Island')
    s.op('set', 'SBR_Island', 'FULL', 'Sandbox Room Island')
    s.op('set', 'SBR_Island', 'DNAM\\Flags', '1')  # Start Game Enabled
    sc = 'SandboxRoom:IslandScript'
    s.op('script', 'SBR_Island', sc)
    for prop, v in (('IslandLocation', '@' + ISLAND_LOCATION), ('GameHour', '@GameHour'), ('TimeScale', '@TimeScale'),
                    ('SBR_WeatherForced', '@' + WEATHER_FORCED), ('SBR_IslandHour', '@' + ISLAND_HOUR)):
        s.op('prop', 'SBR_Island', sc, prop, 'Object', v)


def island_prunes(s: Spec):
    for cx in ISLAND_CELLS:
        for cy in ISLAND_CELLS:
            s.op('prune', island_cell(cx, cy), 'SBR_')
    s.op('prune', ISLAND_PERSISTENT, 'SBR_')


def main():
    chests: dict = {}
    for i in load_items():
        if usable(i) and (where := chest_of(i)):
            # all ammo, add-ons' included, goes in the one Ammo cabinet
            chests.setdefault(('Fallout4.esm' if where[0] == 'Ammo' else i.file, where[0]), []).append((i, where[1]))
    s = Spec()
    s.lines.append('# Generated by tools/build/make_spec.py - do not edit by hand')
    main_plugin(s, chests)
    for d in DLCS:
        dlc_content(s, d, chests)
    if ISLAND:
        island(s)
    s.op('prune', CELL, 'SBR_')
    if ISLAND:
        island_prunes(s)
    s.op('prunerecords', 'SBR_')
    if DROP_NAVM:
        # SBR_DROPNAVM=LO-HI (hex object IDs): delete those navmeshes and their navmesh index entries, to start a
        # navmesh over (the island's are past the room's 0x821-0x839)
        s.op('dropnavm', *DROP_NAVM.split('-'))
        s.op('remove', 'SBR_IslandRoomDoor', 'XNDP')  # the load door's link to its navmesh triangle
    SPEC.write_text('\n'.join(s.lines) + '\n', encoding='utf8')
    SIGNS_JSON.write_text(json.dumps(SIGNS, indent=1), encoding='utf8')
    for (f, name), items in sorted(chests.items()):
        print(f'{f:20} {name:28} {len(items)}')
    print(f'{SPEC.relative_to(REPO)}: {len(s.lines)} lines, {len(SIGNS)} signs')


if __name__ == '__main__':
    main()
