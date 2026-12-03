Scriptname SandboxRoomDebug:SpawnLogScript extends Quest
{Sandbox Room debug recorder, for testing only (Sandbox Room - Debug.esp; not part of the release). Writes
Documents\My Games\Fallout4\Logs\Script\User\SandboxRoomDebug.0.log about the spawns of the arena's and the
island's zones: each spawn's state (peace or fight, aggression, AI on or off, combat target and the reaction to it)
whenever it changes, and its factions (those in SBR_TeamFactions) when it is new and when it goes between peace and
fight; every hit a spawn lands on another spawn, with both sides' targets and their reaction to each other; the
player going in and out of each zone. Needs Papyrus logging on (Fallout4Custom.ini, [Papyrus] bEnableLogging=1).}

ObjectReference[] Property Zones Auto Const Mandatory
{The zone markers (SandboxRoom:ArenaZoneScript).}
FormList Property TeamFactions Auto Const Mandatory
Faction Property PeaceFaction Auto Const Mandatory
Faction Property HostileFaction Auto Const Mandatory
ActorValue Property Aggression Auto Const Mandatory
float Property PollInterval = 0.5 Auto Const

string Property LogName = "SandboxRoomDebug" AutoReadOnly
int Property MaxKnown = 120 AutoReadOnly

ObjectReference[] known      ; spawns seen, and the state last logged for each
string[] states
bool[] zoneInside

Event OnInit()
	Debug.OpenUserLog(LogName)
	Debug.TraceUser(LogName, "Sandbox Room debug recorder started")
	StartTimer(PollInterval)
EndEvent

Event OnTimer(int aiTimerID)
	Debug.OpenUserLog(LogName)  ; a new game session closes it; opening an open log does nothing
	If known == None
		known = new ObjectReference[0]
		states = new string[0]
	EndIf
	If zoneInside == None || zoneInside.Length != Zones.Length
		zoneInside = new bool[Zones.Length]
	EndIf
	int z = 0
	While z < Zones.Length
		SandboxRoom:ArenaZoneScript zone = Zones[z] as SandboxRoom:ArenaZoneScript
		If zone
			bool inNow = zone.IsPlayerInside()
			If inNow != zoneInside[z]
				zoneInside[z] = inNow
				Debug.TraceUser(LogName, "zone " + z + " " + zone + ": player inside = " + inNow + ", peaceful = " + zone.IsPeaceful())
			EndIf
			ObjectReference[] list = zone.GetSpawned()
			int i = 0
			While list && i < list.Length
				Actor a = list[i] as Actor
				If a
					Check(a, z, i)
				EndIf
				i += 1
			EndWhile
		EndIf
		z += 1
	EndWhile
	StartTimer(PollInterval)
EndEvent

Function Check(Actor akActor, int aiZone, int aiIndex)
	int k = known.Find(akActor)
	If k < 0
		If known.Length >= MaxKnown
			known.Remove(0)
			states.Remove(0)
		EndIf
		known.Add(akActor)
		states.Add("")
		k = known.Length - 1
		RegisterForHitEvent(akActor)
		Debug.TraceUser(LogName, "new spawn z" + aiZone + "#" + aiIndex + " " + akActor + " base " + akActor.GetLeveledActorBase())
	EndIf
	string now = StateOf(akActor)
	If now != states[k]
		If Kind(now) != Kind(states[k]) && Kind(now) != "dead"
			Debug.TraceUser(LogName, "z" + aiZone + "#" + aiIndex + " " + akActor + " " + FactionsOf(akActor))
		EndIf
		states[k] = now
		Debug.TraceUser(LogName, "z" + aiZone + "#" + aiIndex + " " + akActor + ": " + now)
	EndIf
EndFunction

; The first word of a state: "dead", "PEACE" or "FIGHT".
string Function Kind(string asState)
	If asState == "" || asState == "dead"
		Return asState
	ElseIf asState >= "PEACE" && asState < "PEACE~"
		Return "PEACE"
	EndIf
	Return "FIGHT"
EndFunction

string Function StateOf(Actor akActor)
	If akActor.IsDead()
		Return "dead"
	EndIf
	string s = "FIGHT"
	If akActor.IsInFaction(PeaceFaction)
		s = "PEACE"
	EndIf
	s += " | aggression " + (akActor.GetValue(Aggression) as int) + " | AI " + akActor.IsAIEnabled() + " | in combat " + akActor.IsInCombat()
	Actor target = akActor.GetCombatTarget()
	If target
		s += " | target " + Who(target) + " (reaction " + akActor.GetFactionReaction(target) + ")"
	EndIf
	Return s
EndFunction

; Its factions among TeamFactions (slow: one check each), and the peace faction.
string Function FactionsOf(Actor akActor)
	string s = "factions:"
	int n = TeamFactions.GetSize()
	int f = 0
	While f < n
		Faction fac = TeamFactions.GetAt(f) as Faction
		If fac && akActor.IsInFaction(fac)
			s += " " + fac
		EndIf
		f += 1
	EndWhile
	If akActor.IsInFaction(PeaceFaction)
		s += " PEACE"
	EndIf
	Return s
EndFunction

; The zone (z) and place (i) of a spawn as z * 1000 + i, or -1 for anything else.
int Function SpawnIndex(ObjectReference akRef)
	int z = 0
	While akRef && z < Zones.Length
		SandboxRoom:ArenaZoneScript zone = Zones[z] as SandboxRoom:ArenaZoneScript
		If zone
			ObjectReference[] list = zone.GetSpawned()
			If list
				int i = list.Find(akRef)
				If i >= 0
					Return z * 1000 + i
				EndIf
			EndIf
		EndIf
		z += 1
	EndWhile
	Return -1
EndFunction

; "player", "SPAWN z<zone>#<place> [Actor <...>]" or the reference as it is.
string Function Who(ObjectReference akRef)
	If akRef == Game.GetPlayer()
		Return "player"
	EndIf
	int k = SpawnIndex(akRef)
	If k >= 0
		Return "SPAWN z" + (k / 1000) + "#" + (k % 1000) + " " + akRef
	EndIf
	Return "" + akRef
EndFunction

Event OnHit(ObjectReference akTarget, ObjectReference akAggressor, Form akSource, Projectile akProjectile, bool abPowerAttack, bool abSneakAttack, bool abBashAttack, bool abHitBlocked, string apMaterial)
	Actor a = akTarget as Actor
	Actor by = akAggressor as Actor
	If by && SpawnIndex(by) >= 0 && a != Game.GetPlayer()
		string line = "HIT " + Who(a) + " hit by " + Who(by) + " with " + akSource + " / " + akProjectile
		line += " | reaction target->hitter " + a.GetFactionReaction(by) + ", hitter->target " + by.GetFactionReaction(a)
		line += " | target's target " + Who(a.GetCombatTarget()) + ", hitter's target " + Who(by.GetCombatTarget())
		Debug.TraceUser(LogName, line)
	EndIf
	If a && !a.IsDead()
		RegisterForHitEvent(a)  ; hit events are one-shot
	EndIf
EndEvent
