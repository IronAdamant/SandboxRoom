SANDBOX ROOM - by Deadmansprice
A clean, up-to-date testing facility for Fallout 4, reached by holotape.

GETTING THERE
A few seconds after you get the Pip-Boy (in Vault 111, with an alternative-start mod, or shortly after loading an
existing save), the (Sandbox Room) Holotape is added to your inventory. Play it from the Pip-Boy:
  Teleport In   remembers exactly where you are and takes you to the Sandbox Room
  Teleport Out  takes you back to exactly where you were, with everything you are carrying
  Safety net    turn on or off (off to begin with; new in 1.1). While it is on you cannot die anywhere: going
                down brings you to the Sandbox Room (on the island: to its building), healed (health, limbs,
                radiation), once you are back on your feet. Teleport Out then takes you back to where you fell.
Your companions, Dogmeat included, come with you on Teleport In, Teleport Out and the safety net (the game brings
along one told to wait, too).
Console: coc SandboxRoom (no return point that way).

WHAT'S INSIDE
- Main hall: crafting stations (weapons, armour, chemistry, cooking, robot workbench, Nuka-Mixer, power armour with
  three empty frames) and signed storage cabinets that never run out (Weapons & Ammo, Apparel, Mods, Power Armor,
  Aid, Miscellaneous), with every DLC's items.
- Lighting terminal (new in 1.2; west wall, beside the Hack and Lock Practice door, behind you on arrival): sets
  every light in the room to 20, 40, 60, 80 or 100%. It starts at 60%; 100% is the lighting of earlier versions.
- Target range: four walled bays of holographic targets that stand still, never fight back and give no XP.
  Each bay's terminal sets the target, its health and its armour. Shooting galleries at two heights.
- Arena: pick an enemy (base game, Automatron, Far Harbor, Nuka-World, Modded), its weapons if it carries any
  (new in 1.3: Mixed, Ranged only or Melee only), then how many (1, 2, 5 or 10). Enemies stay frozen until you
  walk in, and freeze again when you leave. They cannot follow you out of the arena. Balconies at two heights.
  Kill or remove everything spawned from the terminals.
  Rounds (new in 1.1): you cannot die in the arena. Going down ends the round: the enemies still standing freeze,
  healed, back at their spawn points, and you are healed. Once you are up, the next round starts in 13 seconds
  (a message tells you which knockout it was and how long you lasted); walk out into the lobby to stop.
  Freeze button (new in 1.3): the red sign on the wall facing the doors. Shoot or use it to freeze the enemies;
  it then reads UNFREEZE.
  Out of the arena they are not enemies (new in 1.3): crafting, waiting and sleeping work in the lobby and the
  hall. You can still shoot them, with no crime.
- The Island (new in 1.3, through the door under THE ISLAND sign in the arena lobby): an outdoor arena on an
  island of low hills and sandy beaches in an endless sea, a sunny afternoon by default. The glass building holds
  the spawn terminals, Weather and Time terminals, crafting stations (weapons, armour, chemistry, a power armour
  rig) and the door back; enemies freeze while you are inside it. Stairs lead to the
  roof. The island's freeze button stands on a tower south of the building. Leaving the island puts the weather
  and the clock back.
- For mod authors (new in 1.3): the Modded enemies terminal (lobby and island) spawns what you add to the form list
  SBR_ModdedEnemies, and the Weather terminal's modded slots use SBR_ModdedWeathers. Add to them in FO4Edit from
  your own plugin (overriding the list).
- The holotape can be made, free, at a chemistry station (new in 1.3).
- Perks & Stats (new in 1.1, through the door under its sign on the north wall): six terminals.
    S.P.E.C.I.A.L.   raise or lower each attribute, or set all seven at once
    Perks            add or remove any perk chart perk a rank at a time or all ranks at once, remove all perks,
                     or reset them and get the perk points back
    Perk Points      add unspent perk points
    Level            level up by 1 to 50 (each level brings its perk point); levels can't be lowered
    Factions         Minutemen, Brotherhood of Steel, Railroad, Institute: friendly, neutral or hostile; the
                     menu shows where each one stands
    Hostile Groups   raiders, gunners, super mutants, Children of Atom, Triggermen, the Forged, synths,
                     Rust Devils, the Mechanist's robots, trappers and the Nuka-World gangs: friendly or
                     hostile, one at a time or all at once (they attack neutrals on sight, so no neutral)
  Story quests can change faction relations again, and turning a story faction friendly or hostile can break its
  quests: save first.
- Hack and Lock Practice (new in 1.1, through the door under its sign on the west wall, behind you on arrival):
  footlockers locked Novice, Advanced, Expert and Master, and terminals locked the same. Pick or hack one and it
  locks itself again a few seconds after you step away, ready for the next try. A footlocker of bobby pins that
  never runs out. Advanced and above need the Locksmith or Hacker perk, as anywhere else: the Perks terminal can
  add it.

PLAYING FAIR
Everything in the room is free. Save before you teleport in, and load that save if you don't want to keep what
you took.

INSTALLATION
Mod manager (Vortex, Mod Organizer 2): install the archive. The installer asks which game you have:
  Packed (Next-Gen)       the current game (next-gen update, 1.10.980 or later). Recommended.
  Loose Files (Old-Gen)   the old-gen game (1.10.163), which cannot read the packed archives.
Then enable Sandbox Room.esp.
Manual: copy the contents of ONE folder, "00 Packed (Next-Gen)" or "01 Loose Files (Old-Gen)", into
Fallout 4\Data and enable the plugin.

REQUIREMENTS
Fallout 4, next-gen or old-gen, with all the DLC: Automatron, Far Harbor, Nuka-World, Contraptions Workshop
and Vault-Tec Workshop (Game of the Year / Anniversary editions include them). No F4SE. A regular plugin
(since 1.3 no longer ESL-flagged: the island's landscape needs it).

VERSION HISTORY
1.3.0  New: weapon choice for armed enemies (Mixed, Ranged only, Melee only); counts 1, 2, 5 or 10.
       New: arena freeze button. Spawns are not hostile outside the arena (crafting works; no crime).
       New: The Island (outdoor arena; weather and time terminals, crafting stations). Modded enemies and
       weather slots.
       Fix: enemies of the same kind no longer fight each other after hitting each other by accident.
       The holotape can be crafted for free at a chemistry station.
       No longer a light plugin (ESL): it now uses a load order slot, as the island's landscape needs.
       Updating from 1.2 or earlier: Teleport Out and save first. Sandbox Room starts over in that save, and a
       save made inside the room loads somewhere else.
1.2.0  New: Lighting terminal (room lights 20, 40, 60, 80 or 100%; 60% by default, 100% is the old lighting).
       No more fog in the room: the far end of the hall and of the arena are now clear.
1.1.0  New: Perks & Stats room (S.P.E.C.I.A.L., perks, perk points, level, faction relations; the faction menus
       show where each faction stands).
       New: Hack and Lock Practice room (locks and terminals, Novice to Master, that lock again after each try).
       New: arena rounds (you cannot die in the arena; a knockout resets the round).
       New: safety net on the holotape (off by default): going down anywhere brings you to the room, healed.
       Companions come with you when you teleport.
       Xbox: the signs no longer show pink.
       Characters are lit properly in the room (it was lit evenly from every side, which flattened faces).
       Arena: the hostile Brotherhood of Steel and Institute now spawn, and always fight you.
       Weapon cabinets no longer hold stray ammo; all ammo, the DLC's included, is in the Ammo cabinet.
       Removed a few NPC and quest weapons from the cabinets (firework mortar shells, a quest nuke, the
       Suicider's mini nuke, a turret's alien blaster, placeholders).
1.0.0  First release.

UNINSTALLING
Turn the safety net off (holotape), teleport out and use "Remove everything spawned"
on the arena terminals. Keep a save from before you installed the mod.
