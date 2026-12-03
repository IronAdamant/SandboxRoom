# Sandbox Room

A Fallout 4 mod by Deadmansprice: a clinical testing facility reached by holotape. One interior cell built from
the game's high-tech (Mass Fusion) kit in the Institute's clean white finish, three storeys high, with Institute
ceiling lights.

**Main hall**
- **Crafting stations** along the north wall: weapons, armor, chemistry, cooking, the Automatron robot workbench,
  the Nuka-World Nuka-Mixer, and power armor with **three empty power armor frames** beside it.
- The **holotape** can also be crafted, free, at a chemistry station (1.3, `SBR_co_Holotape`).
- **Storage**: signed sections of lab filing cabinets along the walls, each with a header sign, an Institute
  shelf and a label on every cabinet. The cabinets never run out: whatever you take is put straight back.
  - Weapons & Ammo: Ballistic Guns, Energy Weapons, Heavy Weapons, Melee Weapons, Explosives, Ammo (all of it,
    the DLC's included: the DLC cabinets in this section hold weapons only)
  - Apparel: Armor, Clothing, Headwear, Dogmeat Gear
  - Mods: Weapon Mods, Armor Mods
  - Power Armor (by the power armor station): Power Armor, Power Armor Mods
  - Aid: Medicine and Chems, Food, Drinks
  - Miscellaneous: Junk (with caps), Magazines, Bobbleheads
  - Each DLC (Automatron, Far Harbor, Nuka-World, Contraptions, Vault-Tec) has a labelled cabinet in every
    section it has items for.
- **Target range** at the east end: a firing lane facing four bays walled off from each other, floor to ceiling,
  to contain blasts, with TARGET RANGE on the lane floor. Targets are holograms (the game's hologram effect),
  stand still (AI off) and come back 3 seconds after dying. Each bay's terminal picks the enemy (hologram human,
  super mutant or deathclaw: the room's own loot-free copies) and its health (game default, 100, 1,000, 10,000,
  100,000), or clears the bay.
  - Single target
  - Group of five, for area damage
  - Legendary target (Fallout 4's legendary enemies, which have one tier)
  - Target practice stands (the base game has no bullseye-circle model; these are its target cutouts)
- **Shooting galleries** over the firing lane at storeys 1 and 2, railed, looking down into the bays and the open
  hall. Stairs up from the hall side.

**Arena** (through the door under the ARENA sign in the hall's south wall)
- A lobby with the arena terminals in a labelled row (base game, Automatron, Far Harbor, Nuka-World; the DLC
  ones with an Enemies and a Legendaries submenu), and a door on each side of them into the arena. The doors open as you
  walk up to them.
- The arena: dirt ground, mounds, rock outcrops, boulders and dead trees; no buildings. Railed balconies at
  storeys 1 and 2 along its north wall.
- The hostile Brotherhood of Steel and Institute entries spawn from the room's copies of the game's lists, which
  spawn nothing until the story turns those factions hostile; the room's spawns are moved into their own faction,
  an enemy of the player, so they stay hostile whatever the Factions terminal says.
- Pick an enemy on a lobby terminal, then how many. Each one lands at a random spot across the arena with full AI, but stays frozen while you
  are outside the arena and wakes up as soon as you step through a door (and freezes again when you leave).
- Enemies can't leave the arena: its navmesh (arena floor, balconies and stairs) is not connected to the lobby's,
  so they have no path through the doors.
- Weapons (1.3): armed enemies get a weapons menu (Mixed, Ranged only, Melee only) before the count (1, 2, 5,
  10). The game's own lists where it has them (raider and super mutant melee/ranged lists); otherwise the room's
  melee and ranged NPCs (`SBR_Enc<Group>Melee/Ranged`: a group's look from its leveled list as template, every
  template flag but Inventory, and a melee or ranged weapon list as inventory). Mixed without a game list spawns the
  ranged list with one in three the melee NPC (SpawnTerminalScript `MixedMelee`): a leveled list may not hold an
  actor templated on a leveled list (the Creation Kit warns and drops it).
- Freeze button (1.3): `SBR_FreezeButtonPanel` on the south wall, facing the doors, with FREEZE/UNFREEZE signs the
  zone swaps. Shooting it (hit event) or activating it toggles the freeze (ArenaZoneScript `PressButton`).
- Peace (1.3): leaving the zone strips the spawns of their factions (remembered as bit masks over the
  `SBR_TeamFactions` list), puts them in `SBR_PeaceFaction` with aggression 0 and stops combat, so crafting,
  waiting and sleeping work nearby; a hit sends a spawn back to its factions, entering the zone restores all.
- Modded enemies (1.3): a fifth lobby terminal spawning the ten slots of the form list `SBR_ModdedEnemies`,
  empty, for mod authors to fill from their own plugin in FO4Edit.

**The Island** (1.3; worldspace `SBRIsland`, through the load door under THE ISLAND sign in the lobby's north wall)
- An island (made in xEdit: 4x4 cells of LAND, at z 128 out to an irregular shore, 4300-5800 units out, with a
  headland in the south; `make_spec.shore_radius`; low hills of up to about 200 on top, `make_spec.hills`, flat
  around the building and the tower, flat at the hills' height under every prop but the trees
  (`PROP_PADS`, `flat_pads`), and towards the beach), sand beaches down to just under the water line, then the
  sea floor. The beach sand and the sea floor are per-vertex alpha layers over the grass, which xEdit cannot write:
  `tools/build/land_layers.py` paints them into the built plugin (build.py runs it). Ocean water, a clear climate, and the location
  `SBR_IslandLocation` (child of `SBR_Location`, which the holotape menus check).
- A glass building with the spawn terminals (the same ones as the lobby: their script
  sends spawns to the island's points when the player is on the island), a Time terminal (TimeTerminalScript: any hour, kept in `SBR_IslandHour`, which IslandScript
  holds the clock at), a Weather terminal (game weathers plus
  `SBR_ModdedWeathers`) and the load door back. Stairs inside to a deck and up to the roof. Walls and roof are
  glass panes made by `tools/build/island_meshes.py` (build.py runs it): copies of the vanilla pane
  BldGlassTransExt02.nif resized, its Havok compressed-mesh collision included (bounding boxes and the vertex
  codec scaled), with a copy of the game's clean window glass material; Institute posts
  (InsBioChamberIncompletePost01) between the panes and, small, at the ends and corners of the glass railings. A ring of
  floor slabs outside the glass walls (`glass_foot`); a white band inside the walls' tops hides the roof's edge trim (`glass_band`). Two wall lights outside the front door, always at 20%
  (`DOOR_LIGHTS`), otherwise none: the sun comes in. The doorways are closed white blocks (`doorway_blocks`: half
  blocks `DoorFrame.nif` / `DoorWall*.nif` by `island_meshes.py`, each on the kit's door wall or wall piece for its
  collision, every showing face closed); the front door's block is three panes wide. The front door is two leaves
  standing just out from the block's outer face (`SBR_IslandDoorLeaf`, `DoorLeaf.nif`: a closed slab on the vanilla
  leaf's keyframed collision), slid apart along the face by `SlidingDoorScript` (TranslateTo) as the player comes within
  320 (the vanilla door's Open animation never played on the island). The load door back to the room
  (`SBR_IslandLoadDoor`) is the vanilla load door with `LoadDoor.nif`, two closed leaves on its doorway, which is closed both sides. Crafting stations along the south wall, west of the front door
  (`ISLAND_STATIONS`): weapons, armor, the narrow chemistry bench and the small power armor rig (PARig01), the
  game's compact ones where it has them; no frames or gear, the room has those. The island's zone is everything outside the building (an inverted box), so
  spawns freeze while you are inside. With the safety net on, going down in the building brings the player to
  `SBR_IslandEntryMarker` by the door (SafetyNetScript), not the room.
- Cover: empty shacks, barricades, maples and rocks (on their flat pads, by `ground_z`; the shacks and barricades
  `PROP_LIFT` over the ground). The freeze button stands
  on a small two-storey Institute tower (walls finished inside and out; the sign a closed white box (`SignBox.nif`, made by `island_meshes.py` from the kit's wall piece; no collision, so shots reach the button panels inside)) south of the building, a third of the way in from the southern headland
  (`tower_centre`).
- `SBR_Island` quest (IslandScript): on arrival time scale 1 and 15:00 (reset every ten minutes); on leaving, the
  time scale back and any forced weather released.

**Perks & Stats** (new in 1.1; through the door under the PERKS & STATS sign in the hall's north wall): a small
room with six terminals in a labelled row, facing the door. All scripted, no F4SE.
- **S.P.E.C.I.A.L.**: raise or lower an attribute by one, set it to 1, 5 or 10, or set all seven at once (the base
  value, which is what the perk chart raises).
- **Perks**: a submenu per S.P.E.C.I.A.L., then per perk (the 70 chart perks; Lady Killer / Black Widow and the
  other male/female pairs pick the player's version): add or remove a rank, add all ranks, remove all ranks.
  "Remove all perks", or "Reset", which also gives back a perk point per rank removed. Requirements are ignored.
  The chart comes from the game data (`tools/xedit/scan_perks.pas` -> `work/scan/perks.tsv`); ranks follow the
  next-perk links, which include the DLC ranks (Strong Back 5, Steady Aim 3, Night Person 3).
- **Perk Points**: add 1, 5, 10 or 25 unspent points. Taking points away was dropped after 1.1 testing: the game
  ignored negative amounts, and it has no way to read or set the count.
- **Level**: +1, 5, 10, 25 or 50 levels, by awarding exactly the XP needed (direct XP, so Intelligence does not
  inflate it). Levels cannot be lowered without F4SE.
- **Factions** (Minutemen, Brotherhood of Steel, Railroad, Institute) and **Hostile Groups** (raiders, gunners,
  super mutants, Children of Atom, Triggermen, the Forged, synths, Rust Devils, the Mechanist's robots, trappers,
  Disciples, Operators, the Pack, or all of them), set the way the game's own quests do it. The menu shows each
  one's current relation ("Raiders [Hostile]"), read from the game whenever the terminal loads or is used; its
  submenu shows it on top and offers the others. Story factions: friendly, neutral or hostile. Hostile groups:
  friendly or hostile only, because all their people are Very Aggressive (they attack neutrals on sight, so neutral
  plays out as hostile); friendly ones still fight back if attacked.

**Hack and Lock Practice** (through the door under the HACK AND LOCK PRACTICE sign in the hall's west wall, behind
the arrival point): a small room for practising lockpicking and hacking.
- A row of tables along the north wall with footlockers on it. The one at the door end is unlocked and holds 100
  bobby pins, refilled like the cabinets; the others are empty and locked Novice, Advanced, Expert and Master, going
  away from the door, each with a label.
- Four standing terminals against the south wall, locked (hacking) Novice to Master, each with a label. Nothing is
  on them.
- Lock levels are XLOC values 25 Novice, 50 Advanced, 75 Expert, 100 Master (as the game reads them).
- Picked or hacked, each one locks again at its level as soon as you close the chest or step away from the
  terminal (or, if it is left unopened, 15 seconds later), ready for the next try. Advanced and above need the
  Locksmith or Hacker perk ranks, as anywhere in the game: the Perks & Stats room can add them.

**Lighting terminal** (new in 1.2; in the hall's west wall, between the Miscellaneous cabinets and the Hack and Lock
Practice door): sets every light in the room to 20, 40, 60, 80 or 100% brightness; 60% at first, 100% is the
lighting of 1.0 and 1.1. Each light is placed once per level, with a copy of its light whose fade is that share of
the original's, under an enable-parent marker per level (`SBR_LightLevel<N>Marker`); the terminal enables one marker
and disables the rest (Papyrus cannot dim a light without F4SE). The menu lists the levels other than the current
one. The cell's ambient light and the imagespace are unchanged; since 1.2 the cell has no fog (it keeps the
Institute lighting template's but sets its own fog distances and a fog max of 0).

**(Sandbox Room) Holotape**, added to your inventory a few seconds after you get the Pip-Boy (in Vault 111,
with an alternative-start mod, or right away on an existing save): *Teleport In* saves your exact position and
takes you to the room; inside, it offers *Teleport Out* instead, which returns you there with everything you
carry. Everything in the room is free; playing fair is up
to you (save before teleporting in, and load that save if you don't want to keep what you took). Console:
`coc SandboxRoom`.

## Plugin

One plugin, `Sandbox Room.esp`. Up to 1.2 it was ESL-flagged (a light plugin, no load-order slot); since 1.3 it is
a regular plugin (`esl | 0` in the spec), because the game does not load the landscape of a light plugin: with the
flag, the island's ground was missing in game (the player fell into the sea), while the Creation Kit showed it. It requires Fallout 4 and five DLC: Automatron,
Far Harbor, Nuka-World, Contraptions Workshop and Vault-Tec Workshop (not Wasteland Workshop). Until 1.0 each DLC
had its own add-on plugin; the DLC content is now part of the main plugin (`make_spec.DLC_MASTERS`).

Also ships, packed in `Sandbox Room - Main.ba2` / `- Textures.ba2`: the scripts (no F4SE needed) and the signs.

## Layout

- `data/` - what ships, laid out like the game's `Data` folder.
- `source/User/SandboxRoom/` - Papyrus sources.
- `tools/xedit/scan.pas` - read-only scan of the official masters (items, workbenches, creature lists).
- `tools/xedit/scan_perks.pas` - read-only scan of the perk chart (`work/scan/perks.tsv`), for Perks & Stats:
  `python -m ack xedit run "<repo>/tools/xedit/scan_perks.pas" "Sandbox Room.esp"`, then copy `perks.tsv`.
- `tools/build/make_spec.py` - **the design**: room layout, chest contents, spawn lists, DLC content. Generates
  `work/spec.txt`.
- `tools/xedit/build.pas` - applies the spec with FO4Edit. Re-runnable: records and placed objects are found by
  editor ID and only created when missing. The spec is the source of truth for the layout: every build puts each
  object where the spec says and deletes placed objects and records the spec no longer has (so a move made by
  hand in the Creation Kit must be copied into the spec).
- `tools/build/signs.py` - makes the signs make_spec lists (`work/signs.json`): a vanilla poster model resized
  and remapped to a texture rendered with the sign's text, and its material. Installs them into `Data`.
- `tools/build/build.py` - spec + signs + FO4Edit run + copy to `data/`.
- `tools/build/package.py --version X.Y.Z` - a release in `dist/`: the PC BA2 archives (the Xbox ones come from
  the Creation Kit's Generate at upload: `tools/build/check_xbox.py` checks them), and the Nexus zip: a FOMOD installer offering packed (next-gen) or loose
  files (old-gen: Archive2 writes BA2 version 8, which the old-gen game cannot read). Release texts and the upload steps
  (`BETHESDA_NET.md`, `NEXUS.md`) are in `docs/release/`.
- `tools/build/compile.py` - compiles the scripts with the Creation Kit's Papyrus compiler (`--debug` keeps
  `Debug.Trace` lines, which release builds strip).
- `tools/build/papyrus_log.py on|off` - switches the game's Papyrus log on or off in `Fallout4Custom.ini`.
  Debugging in-game: `papyrus_log.py on`, `compile.py --debug`, play, read
  `Documents/My Games/Fallout4/Logs/Script/Papyrus.0.log`; afterwards `papyrus_log.py off` and a release
  `compile.py`. The door, arena, spawn terminal and target bay scripts log what they do.

## Building

Needs [AgentCreationKit](../AgentCreationKit) (runs FO4Edit unattended) and the Creation Kit (Papyrus compiler).

```
python tools/build/compile.py --game "D:/Steam/steamapps/common/Fallout 4"
python tools/build/build.py --ack "D:/Coding Projects/AgentCreationKit"
```

**Only save `Sandbox Room.esp` in the Creation Kit with nothing but it loaded** (its masters load on their own),
and close the Creation Kit before building: `build.py` refuses to run while it is open, and refuses to finish if
the plugin has masters other than Fallout 4 and the five DLC.

The navmesh is made in the Creation Kit (NavMesh > Generation > Recast, then Finalize Cell NavMeshes) with
`Sandbox Room.esp` as the active file. The arena's navmesh must stay cut off from the lobby's, so generate it on
a build with walls over the arena doorways:

1. `SBR_NAVCUT=1 python tools/build/build.py ...` (adds the walls)
2. In the Creation Kit: load `Sandbox Room.esp` as the active file, open the SandboxRoom cell, generate,
   finalize, save, close.
3. `python tools/build/build.py ...` (removes the walls; the cut navmesh stays).

The island (1.3, worldspace `SBRIsland`) is navmeshed the same way, a cell at a time, with a wall over the
building's doorway (`SBR_NAVCUT=1` adds it) so its enemies stay outside:

1. `SBR_NAVCUT=1 python tools/build/build.py ...`. To start the island's navmesh over, add
   `SBR_DROPNAVM=83A-FFF` (deletes this plugin's navmeshes from 0x83A up, the room's being 0x821-0x839, their
   navmesh index entries and the island load door's navmesh link).
2. For each of the twelve cells with land (x -2..1, y -2..1 without the corners), in a Creation Kit session of
   its own (it crashed doing several in one): launch, load the plugin as the active file, then from the
   AgentCreationKit folder `PYTHONPATH=. python tools/build/ck_island.py navmesh X Y` (opens the cell, Recast,
   Finalize), `python -m ack ck save`, close. Do not build between cells.
3. `python tools/build/build.py ...` (removes the wall).

`tools/build/renumber.py` is for a light plugin only (1.3 test builds were): the Creation Kit numbers new
navmeshes past 0xFFF, and island navmeshes renumbered through xEdit (build.pas FixOutOfRangeIDs, which now runs
for ESL-flagged plugins only) crashed the Creation Kit on load; the script renumbers them byte for byte.

After any Creation Kit save, re-run `build.py`: it also resets the header's next object ID past the highest ID in
use. (While the plugin was light, new forms took free IDs from 0x800 to 0xFFF, then from 0x001.)

**Regenerate the navmesh whenever the plugin's masters change.** Adding the DLC masters in 1.0 left the navmesh
index out of step with the navmesh (the Creation Kit warns "Did not find matching NavMeshInfo" when the cell is
opened), and the game crashed loading the room.
