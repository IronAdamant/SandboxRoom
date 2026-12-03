# Sandbox Room changelog

## 1.3.0

New
- **Weapon choice** for armed enemies (raiders, gunners, super mutants, synths, the Nuka-World gangs and more):
  Mixed weapons, Ranged only or Melee only. Spawn counts are now 1, 2, 5 or 10.
- **Freeze button** in the arena, on the wall facing the doors: shoot it (or use it) to freeze the enemies where
  they stand, and again to wake them. It reads FREEZE or UNFREEZE.
- **Enemies out of the arena are not enemies**: once you walk out, the frozen spawns no longer count as hostile, so
  crafting stations, waiting and sleeping work. You can still shoot them, without any crime.
- **The Island**: a door in the arena lobby leads outdoors, to an island of low hills and sandy beaches in an
  endless sea, on a sunny afternoon unless you change it. A glass building holds every spawn terminal, crafting
  stations (weapons, armour, chemistry and a power armour rig) and the door back; its front door slides open as you
  come near. Enemies land out on the island and freeze whenever you step inside. Stairs lead up to its glass roof. A
  freeze button on a tower south of the building, empty shacks, barricades, trees and rocks for cover. With the
  safety net on, going down on the island brings you back to its building.
- **Weather terminal** (island): the game's weathers, and empty slots for modded ones.
- **Time terminal** (island, by the door from the room): set the island's time of day, any hour; it stays
  there until you change it. 15:00 by default.
- **Modded enemies terminal** (lobby and island): empty slots for mod authors. Add enemies to the form list
  `SBR_ModdedEnemies` (weathers: `SBR_ModdedWeathers`) in FO4Edit to test them here.
- The holotape can be made, for free, at a chemistry station (in case it never arrived).

Changes
- **No longer a light plugin (ESL)**: Sandbox Room.esp now uses a load order slot. The game doesn't load the
  landscape of a light plugin, and the island needs its own. **Updating from 1.2 or earlier: Teleport Out and save
  before you update.** The game cannot carry the light plugin's objects over, so Sandbox Room starts over in that
  save (the holotape is given again, the Teleport Out spot is forgotten), and a save made inside the room loads
  somewhere else.

Fixes
- Arena: enemies of the same kind no longer turn on each other when one hits another by accident (a claw swipe or a
  stray shot meant for you): spawns now ignore hits from their own side.

## 1.2.0

New
- **Lighting terminal** (hall, west wall, by the Hack and Lock Practice door): sets every light in the room to
  20%, 40%, 60%, 80% or 100% brightness. 60% is the new default; 100% is the lighting of 1.0 and 1.1. Without an
  ENB the room was too bright, and the strong lights drowned out face-lighting mods. The menu offers the levels
  you are not at.

Fixes
- No more fog in the room: the far end of the hall and of the arena were hazed over.

## 1.1.0

New
- **Perks & Stats room** (north wall): S.P.E.C.I.A.L., perks (add, remove, reset with the points back), perk
  points, level, and faction relations for the story factions and the hostile groups. The faction menus show where
  each faction stands and offer only the other relations.
- **Hack and Lock Practice room** (west wall): footlockers and terminals locked Novice, Advanced, Expert and Master
  that lock themselves again after every try, and a bobby pin footlocker that never runs out.
- **Arena rounds**: you cannot die in the arena. Going down ends the round: the enemies still standing freeze,
  healed, back at their spawn points, and you are healed. Once you are up, a message says which knockout it was and
  how long you lasted, and the next round starts 13 seconds later. Walk out into the lobby to stop.
- **Safety net** (holotape, off by default): while it is on you cannot die anywhere. Going down brings you to the
  Sandbox Room, healed, once you are back on your feet, and Teleport Out takes you back to where you fell.
- **Companions** (Dogmeat too) come with you on Teleport In, Teleport Out and the safety net, straight away.

Fixes
- Xbox: the signs no longer show pink (the Xbox archives now come from the Creation Kit, which tiles the textures
  for the console).
- Lighting: characters are lit properly in the room. Its ambient light came equally from every side, which
  flattened faces and hid face-lighting mods.
- Arena: "Brotherhood of Steel (hostile)" and "Institute (hostile)" now spawn (the game's lists spawn nothing until
  the story turns those factions hostile) and always fight you, whatever the Factions terminal says.
- Weapon cabinets: no more stray ammo (the game slips a few rounds in with every weapon in a container). All ammo,
  the DLC's included, is in the Ammo cabinet, and the DLC weapon cabinets are now just "Weapons".
- Removed NPC and quest weapons from the cabinets: the Contraptions firework mortar's shells, a quest nuke, the
  Suicider's mini nuke, Nuka-World's turret alien blaster, and Creation Club VR placeholders.

## 1.0.0

First release.
