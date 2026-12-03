Scriptname SandboxRoom:SpawnTerminalScript extends Terminal
{A spawn terminal menu (or submenu). Kinds of menu:
- a "how many" menu (CountSpawn set): menu item N spawns N of CountSpawn (the menus offer 1, 2, 5 and 10);
- a modded "how many" menu (ModdedList set, since 1.3): the same for entry ModdedSlot (1 = first) of ModdedList, a
  form list that is empty in the Sandbox Room for mod authors to fill (FO4Edit);
- a list menu (Spawns set): menu item N spawns one Spawns[N - 1].
The two utility items remove or kill everything this family of terminals has spawned.
The same terminals stand in the arena lobby and in the island's building (1.3): a spawn goes to the island's zone
when the player is on the island (IslandLocation), else to the arena's. In a zone each spawn lands at a random one
of its spawn points and the zone tracks it, so it only has AI while the player is in the zone. Without a Zone,
spawns land around SBR_ArenaMarker.}

Form[] Property Spawns Auto Const
{Leveled actor lists or actors, in menu order (item ID 1 = first entry).}
Form Property CountSpawn Auto Const
{"How many" menus: the leveled actor list or actor that items 1 to MaxCount spawn that many of.}
Form Property MixedMelee Auto Const
{Mixed weapons menus of groups the game has no mixed list for (1.3): one spawn in MixedEvery is this melee version
instead of CountSpawn. (A leveled list cannot hold it: it takes its looks from a leveled list itself.)}
int Property MixedEvery = 3 Auto Const
FormList Property ModdedList Auto Const
{Modded "how many" menus: the list whose entry ModdedSlot is spawned.}
int Property ModdedSlot = 0 Auto Const
ObjectReference Property SBR_ArenaMarker Auto Const Mandatory
SandboxRoom:SpawnTrackerScript Property SBR_Main Auto Const Mandatory
ObjectReference[] Property SpawnPoints Auto Const
{Arena: where spawns may land (one picked at random for each spawn).}
SandboxRoom:ArenaZoneScript Property Zone Auto Const
{Arena: the zone that freezes and wakes the spawns.}
ObjectReference[] Property IslandSpawnPoints Auto Const
SandboxRoom:ArenaZoneScript Property IslandZone Auto Const
Location Property IslandLocation Auto Const
Faction Property ForceFaction Auto Const
{Spawns leave all their factions for this one (the hostile Brotherhood and Institute: always the player's enemies).}

int Property MaxCount = 10 AutoReadOnly
int Property MenuRemoveAll = 900 AutoReadOnly
int Property MenuKillAll = 901 AutoReadOnly

bool Function OnIsland()
	Return IslandZone && IslandLocation && Game.GetPlayer().IsInLocation(IslandLocation)
EndFunction

SandboxRoom:ArenaZoneScript Function TheZone()
	If OnIsland()
		Return IslandZone
	EndIf
	Return Zone
EndFunction

Event OnMenuItemRun(int auiMenuItemID, ObjectReference akTerminalRef)
	SandboxRoom:ArenaZoneScript z = TheZone()
	If auiMenuItemID == MenuRemoveAll
		If z
			z.RemoveAll()
		Else
			SBR_Main.RemoveAll()
		EndIf
	ElseIf auiMenuItemID == MenuKillAll
		If z
			z.KillAll()
		Else
			SBR_Main.KillAll()
		EndIf
	ElseIf (CountSpawn || ModdedList) && auiMenuItemID >= 1 && auiMenuItemID <= MaxCount
		Form what = CountSpawn
		If ModdedList
			If ModdedSlot < 1 || ModdedSlot > ModdedList.GetSize()
				Debug.Notification("Modded slot " + ModdedSlot + " is empty. Mod authors: add an NPC or leveled list to SBR_ModdedEnemies (FO4Edit).")
				Return
			EndIf
			what = ModdedList.GetAt(ModdedSlot - 1)
		EndIf
		int i = 0
		While i < auiMenuItemID
			Form one = what
			If MixedMelee && Utility.RandomInt(1, MixedEvery) == 1
				one = MixedMelee
			EndIf
			SpawnOne(one, z)
			i += 1
		EndWhile
	ElseIf Spawns && auiMenuItemID >= 1 && auiMenuItemID <= Spawns.Length
		SpawnOne(Spawns[auiMenuItemID - 1], z)
	EndIf
EndEvent

Function SpawnOne(Form akSpawn, SandboxRoom:ArenaZoneScript akZone)
	ObjectReference point = SBR_ArenaMarker
	ObjectReference[] points = SpawnPoints
	If akZone && akZone == IslandZone
		points = IslandSpawnPoints
	EndIf
	float spread = 300.0
	If points && points.Length > 0
		point = points[Utility.RandomInt(0, points.Length - 1)]
		spread = 150.0
	EndIf
	; Spread spawns out a little so a group does not stack on one point. Placed disabled and enabled only once its zone
	; has it (1.3 test: a batch of 10 assaultrons fought each other: the later ones were awake, very aggressive and in
	; their own faction while the zone was still noting their factions, and the earlier ones were already neutral)
	ObjectReference spawned = point.PlaceAtMe(akSpawn, 1, abForcePersist = true, abInitiallyDisabled = true)
	spawned.MoveTo(point, Utility.RandomFloat(-spread, spread), Utility.RandomFloat(-spread, spread), 0.0)
	If ForceFaction
		Actor a = spawned as Actor
		a.RemoveFromAllFactions()
		a.AddToFaction(ForceFaction)
	EndIf
	Debug.Trace(self + " SandboxRoom spawn: placed " + spawned + " at " + point + " (zone " + akZone + ")")
	If akZone
		akZone.Track(spawned)
	Else
		SBR_Main.Track(spawned)
	EndIf
	spawned.Enable()
	; Round 11 test: assaultrons' claws hit each other and the one hit turned on the hitter. The game drops this on an
	; actor with no 3D (Track runs before Enable), so here, once it is in the world; and again in the zone's MakeHostile.
	Actor sa = spawned as Actor
	If sa
		sa.IgnoreFriendlyHits(true)
	EndIf
EndFunction
