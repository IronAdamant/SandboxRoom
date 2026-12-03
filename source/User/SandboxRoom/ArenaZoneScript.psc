Scriptname SandboxRoom:ArenaZoneScript extends ObjectReference
{A fighting zone, on a persistent marker: the arena in the Sandbox Room, or the island outdoors (since 1.3). Keeps
what the spawn terminals put there frozen (AI off) while the player is out of the zone, and awake while the player
is in it. Checks the player's position every PollInterval seconds while the zone's cell is attached; polling starts
when the script is first attached (OnInit) and whenever that cell attaches.
The zone is the box MinX..MaxX, MinY..MaxY, MinZ..MaxZ in the marker's cell (World unset: an interior), or in the
marker's worldspace (World set). Invert: the zone is everywhere in that cell or worldspace except the box (the
island: everywhere but the ground floor of its building).
Rounds: the player cannot die in the zone (SafetyNetScript keeps them essential while inside). Going down ends the
round: every enemy still standing freezes, healed, at a random spawn point, and the player is healed. Once they are
up, a countdown of CountdownSeconds runs with everything still frozen: time to leave, or to get ready; then the next
round starts. Leaving the zone ends it all (spawns frozen, protection off, the knockout count back to 0).
Freeze button (1.3, FreezeButtonScript): shooting or using it freezes the enemies where they stand, and again wakes
them; the FREEZE signs show while they are awake, the UNFREEZE signs while they are frozen (and while the player is
out of the zone). Coming into the zone always starts awake.
Peace (1.3): out of the zone, the spawns are not enemies: they leave their factions for PeaceFaction and lose their
aggression, so crafting stations, waiting and sleeping no longer see enemies nearby. They can still be shot (one that
is hit goes back to its factions, frozen). Back in the zone they get their own factions back, as they were at spawn
time (those listed in TeamFactions, or HostileFaction if none of them), and their aggression.}

float Property MinX Auto Const Mandatory
float Property MaxX Auto Const Mandatory
float Property MinY Auto Const Mandatory
float Property MaxY Auto Const Mandatory
float Property MinZ = -1000000.0 Auto Const
float Property MaxZ = 1000000.0 Auto Const
bool Property Invert = false Auto Const
{The zone is everywhere but the box.}
WorldSpace Property World Auto Const
{Set for a zone in a worldspace (outdoors); unset for one in an interior cell.}
float Property PollInterval = 0.5 Auto Const
SandboxRoom:SafetyNetScript Property SafetyNet Auto Const Mandatory
ObjectReference[] Property SpawnPoints Auto Const Mandatory
{Where the enemies go back to when a round resets (one picked at random for each).}
ActorValue Property Health Auto Const Mandatory
ActorValue Property Rads Auto Const Mandatory
ActorValue Property Aggression Auto Const Mandatory
float Property CountdownSeconds = 13.0 Auto Const
{After a knockout, once the player is up: seconds before the enemies wake for the next round.}
ObjectReference[] Property FreezeSigns Auto Const
{Shown while the enemies are awake (the button freezes them).}
ObjectReference[] Property UnfreezeSigns Auto Const
{Shown while the enemies are frozen.}
FormList Property TeamFactions Auto Const Mandatory
{The factions a spawn's membership is remembered in (at most 31 * MaskInts).}
Faction Property HostileFaction Auto Const Mandatory
{An enemy of the player: for a spawn that was in none of TeamFactions.}
Faction Property PeaceFaction Auto Const Mandatory
{Neutral to everyone: the spawns' only faction while the player is out of the zone.}
string Property ZoneName = "arena" Auto Const

float Property RestoreAll = 100000.0 AutoReadOnly  ; more than any health or radiation
float Property RespawnSpread = 150.0 AutoReadOnly   ; enemies land this far around their spawn point
float Property UpPoll = 0.25 AutoReadOnly           ; how often to check whether the downed player is up again
int Property UpMaxPolls = 60 AutoReadOnly           ; carry on anyway after this many checks (15 seconds)
int Property MessageAfter = 2 AutoReadOnly          ; seconds into the countdown: the knockout camera can outlast
                                                    ; the bleedout, and a message sent while it hides the HUD is lost
float Property ButtonDelay = 1.0 AutoReadOnly       ; a second press within this long is ignored (a shotgun's pellets)
int Property MaskInts = 3 AutoReadOnly              ; mask arrays (31 factions each): masks0, masks1, masks2
int Property PollTimer = 0 AutoReadOnly
int Property UpTimer = 1 AutoReadOnly
int Property CountdownTimer = 2 AutoReadOnly
int Property Fighting = 0 AutoReadOnly
int Property Down = 1 AutoReadOnly
int Property Countdown = 2 AutoReadOnly

bool inside = false
bool frozenByButton = false
bool peaceful = true         ; the spawns are in PeaceFaction (the player is out of the zone; at first too)
ObjectReference[] spawned
int[] masks0                 ; per spawn (in spawned order), its memberships of TeamFactions 0-30 as bits
int[] masks1                 ; 31-61
int[] masks2                 ; 62-92
float[] aggro                ; per spawn, its aggression when it was spawned
int round = 0                ; Fighting, Down or Countdown (only matters while the player is inside)
float roundStart
float lastPress
int knockouts                ; since the player came into the zone
int lastRound                ; seconds
int upPolls
int countdownLeft

Event OnInit()
	Debug.Trace(self + " SandboxRoom zone " + ZoneName + ": polling (init)")
	StartTimer(PollInterval)
EndEvent

Event OnCellAttach()
	Debug.Trace(self + " SandboxRoom zone " + ZoneName + ": polling (cell attach)")
	StartTimer(PollInterval)
EndEvent

Event OnCellDetach()
	CancelTimer(PollTimer)
	Leave()  ; e.g. teleported out from inside the zone
EndEvent

Event OnTimer(int aiTimerID)
	If aiTimerID == UpTimer
		WhenUp()
		Return
	ElseIf aiTimerID == CountdownTimer
		Tick()
		Return
	EndIf
	If !PlayerHere()
		Leave()
		Return  ; the player left: OnCellAttach starts polling again on the way back
	EndIf
	bool now = PlayerInside()
	If now && !inside
		Enter()
	ElseIf !now && inside
		Leave()
	EndIf
	StartTimer(PollInterval)
EndEvent

; In the zone's cell (interior) or worldspace (outdoors).
bool Function PlayerHere()
	Actor player = Game.GetPlayer()
	If World
		Return player.GetWorldSpace() == World
	EndIf
	Return player.GetParentCell() == GetParentCell()
EndFunction

bool Function PlayerInside()
	Actor player = Game.GetPlayer()
	float px = player.GetPositionX()
	float py = player.GetPositionY()
	float pz = player.GetPositionZ()
	bool inBox = px > MinX && px < MaxX && py > MinY && py < MaxY && pz > MinZ && pz < MaxZ
	Return PlayerHere() && inBox != Invert
EndFunction

; Into the zone: the spawns are enemies again and wake, the player is protected, and a round starts.
Function Enter()
	inside = true
	frozenByButton = false
	Debug.Trace(self + " SandboxRoom zone " + ZoneName + ": player inside")
	SetPeace(false)
	SafetyNet.SetArena(true, self)
	knockouts = 0
	StartRound()
EndFunction

; Out of the zone (into the lobby or the building, or away): everything stops, and the spawns are no enemies.
Function Leave()
	CancelTimer(UpTimer)
	CancelTimer(CountdownTimer)
	If !inside
		Return
	EndIf
	inside = false
	frozenByButton = false
	Debug.Trace(self + " SandboxRoom zone " + ZoneName + ": player outside")
	SetAI(false)
	SetPeace(true)
	SafetyNet.SetArena(false, self)
	UpdateSigns()
EndFunction

bool Function Awake()
	Return inside && round == Fighting && !frozenByButton
EndFunction

Function StartRound()
	round = Fighting
	roundStart = Utility.GetCurrentRealTime()
	SetAI(Awake())
	UpdateSigns()
EndFunction

; The freeze button was shot or used (FreezeButtonScript).
Function PressButton()
	float now = Utility.GetCurrentRealTime()
	; real time counts from the game's launch, lastPress is saved: after a reload now can be less than it (round 11:
	; the arena's button did nothing until the new session caught up with the old one)
	If now >= lastPress && now - lastPress < ButtonDelay
		Return
	EndIf
	lastPress = now
	If !inside
		Debug.Notification("The enemies are frozen while you are out of the " + ZoneName + ".")
		Return
	EndIf
	If round != Fighting
		; during a knockout's countdown: start the next round now
		CancelTimer(CountdownTimer)
		frozenByButton = false
		Debug.Notification("Fight!")
		StartRound()
		Return
	EndIf
	frozenByButton = !frozenByButton
	If frozenByButton
		Debug.Notification("Enemies frozen")
	Else
		Debug.Notification("Enemies unfrozen")
	EndIf
	Debug.Trace(self + " SandboxRoom zone " + ZoneName + ": button, frozen = " + frozenByButton)
	SetAI(Awake())
	UpdateSigns()
EndFunction

Function UpdateSigns()
	bool awakeNow = Awake()
	int i = 0
	While FreezeSigns && i < FreezeSigns.Length
		If awakeNow
			FreezeSigns[i].Enable()
		Else
			FreezeSigns[i].Disable()
		EndIf
		i += 1
	EndWhile
	i = 0
	While UnfreezeSigns && i < UnfreezeSigns.Length
		If awakeNow
			UnfreezeSigns[i].Disable()
		Else
			UnfreezeSigns[i].Enable()
		EndIf
		i += 1
	EndWhile
EndFunction

; The player went down in the zone (from SafetyNetScript): the round is over and resets.
Function Knockout()
	If !inside || round == Down
		Return
	EndIf
	Actor player = Game.GetPlayer()
	int seconds = (Utility.GetCurrentRealTime() - roundStart) as int
	If seconds < 0
		seconds = 0  ; the round began before a reload (real time counts from the game's launch)
	EndIf
	If round == Fighting
		knockouts += 1
		lastRound = seconds
	EndIf
	Debug.Trace(self + " SandboxRoom zone " + ZoneName + ": knockout after " + seconds + " s")
	round = Down
	CancelTimer(CountdownTimer)
	ResetEnemies()
	UpdateSigns()
	player.ResetHealthAndLimbs()
	player.RestoreValue(Health, RestoreAll)
	upPolls = 0
	StartTimer(UpPoll, UpTimer)
EndFunction

; Every enemy still standing: frozen, out of combat, healed, back at a random spawn point. An actor with its AI off
; that is only moved stays drawn where it was until its AI is back (it then snaps over, mid-pose), so it is taken
; out of the world for the move and put back, which also redraws it standing.
Function ResetEnemies()
	int i = 0
	While spawned && i < spawned.Length
		Actor a = spawned[i] as Actor
		If a && !a.IsDead()
			a.EnableAI(false)
			a.StopCombat()
			a.Disable()
			ObjectReference point = SpawnPoints[Utility.RandomInt(0, SpawnPoints.Length - 1)]
			a.MoveTo(point, Utility.RandomFloat(-RespawnSpread, RespawnSpread), Utility.RandomFloat(-RespawnSpread, RespawnSpread), 0.0)
			a.Enable()
			a.ResetHealthAndLimbs()
		EndIf
		i += 1
	EndWhile
EndFunction

Function WhenUp()
	Actor player = Game.GetPlayer()
	If player.IsBleedingOut() && upPolls < UpMaxPolls
		upPolls += 1
		StartTimer(UpPoll, UpTimer)
		Return
	EndIf
	player.ResetHealthAndLimbs()
	player.RestoreValue(Health, RestoreAll)
	player.RestoreValue(Rads, RestoreAll)
	round = Countdown
	countdownLeft = CountdownSeconds as int
	Debug.Trace(self + " SandboxRoom zone " + ZoneName + ": up after " + upPolls + " checks")
	StartTimer(1.0, CountdownTimer)
EndFunction

Function Tick()
	countdownLeft -= 1
	If countdownLeft <= 0
		Debug.Notification("Fight!")
		frozenByButton = false
		StartRound()
		Return
	EndIf
	If countdownLeft == (CountdownSeconds as int) - MessageAfter
		Debug.Trace(self + " SandboxRoom zone " + ZoneName + ": knockout message")
		Debug.Notification("Knockout #" + knockouts + " after " + lastRound + " seconds. Next round in " + countdownLeft + " seconds: leave the " + ZoneName + " to stop.")
	ElseIf countdownLeft == 5 || countdownLeft <= 3
		Debug.Notification(countdownLeft + "...")
	EndIf
	StartTimer(1.0, CountdownTimer)
EndFunction

; A new spawn: its factions and aggression remembered, then frozen or awake, enemy or at peace, to match the player
; and the round.
Function Track(ObjectReference akRef)
	If spawned == None || masks0 == None || aggro == None
		; first spawn, or a save from 1.2 (spawned kept, the 1.3 arrays never made): start the lists over
		spawned = new ObjectReference[0]
		masks0 = new int[0]
		masks1 = new int[0]
		masks2 = new int[0]
		aggro = new float[0]
	EndIf
	; Its factions and aggression first, and only then into the lists, all at once (no call out between the Adds, so
	; nothing else runs in this script in between). Round 11 log: noting the factions (a check per team faction)
	; took a moment with the spawn already listed; the player walking in then (Enter, SetPeace, MakeHostile) found
	; it with no factions and gave it HostileFaction, and its own kind fought it.
	Actor a = akRef as Actor
	int[] m = new int[3]
	float ag = 0.0
	If a
		ag = a.GetValue(Aggression)
		m = FactionMasks(a, ag)
	EndIf
	If spawned.Length >= 120
		Forget(0)  ; Papyrus arrays stop at 128: forget the oldest (it stays in the world)
	EndIf
	spawned.Add(akRef)
	masks0.Add(m[0])
	masks1.Add(m[1])
	masks2.Add(m[2])
	aggro.Add(ag)
	Debug.Trace(self + " SandboxRoom zone " + ZoneName + ": tracking " + akRef + ", player inside = " + inside)
	If a
		; round 10/11 tests: spawns of one faction (RobotFaction is its own friend) fought each other: crowded round
		; the spawn points their claws and shots hit each other, and the game turns an ally on one that keeps
		; hitting it. Set here and in MakeHostile and SpawnTerminalScript.SpawnOne (once in the world: it does not
		; take on an actor with no 3D)
		a.IgnoreFriendlyHits(true)
		a.EnableAI(Awake())
		If peaceful
			MakePeaceful(a, spawned.Length - 1)
		EndIf
	EndIf
EndFunction

; For the debug recorder (Sandbox Room - Debug.esp, SandboxRoomDebug:SpawnLogScript): read only.
ObjectReference[] Function GetSpawned()
	Return spawned
EndFunction

bool Function IsPlayerInside()
	Return inside
EndFunction

bool Function IsPeaceful()
	Return peaceful
EndFunction

Function Forget(int aiIndex)
	spawned.Remove(aiIndex)
	masks0.Remove(aiIndex)
	masks1.Remove(aiIndex)
	masks2.Remove(aiIndex)
	aggro.Remove(aiIndex)
EndFunction

; Faction memberships as bits, with plain arithmetic (vanilla Papyrus has no bit operations; F4SE's are not used).
int Function Pow2(int aiBit) global
	int v = 1
	int i = 0
	While i < aiBit
		v *= 2
		i += 1
	EndWhile
	Return v
EndFunction

int Function MaskOf(int aiIndex, int aiFaction)
	If aiFaction < 31
		Return masks0[aiIndex]
	ElseIf aiFaction < 62
		Return masks1[aiIndex]
	EndIf
	Return masks2[aiIndex]
EndFunction

bool Function HasBit(int aiIndex, int aiFaction)
	Return (MaskOf(aiIndex, aiFaction) / Pow2(aiFaction % 31)) % 2 == 1
EndFunction

; A spawn's memberships of TeamFactions as bits: [0] factions 0-30, [1] 31-61, [2] 62-92.
int[] Function FactionMasks(Actor akActor, float afAggression)
	int[] m = new int[3]
	int n = TeamFactions.GetSize()
	int f = 0
	string found = ""
	While f < n && f < 31 * MaskInts
		Faction fac = TeamFactions.GetAt(f) as Faction
		If fac && akActor.IsInFaction(fac)
			m[f / 31] = m[f / 31] + Pow2(f % 31)
			found += " " + fac
		EndIf
		f += 1
	EndWhile
	If found == ""
		found = " none of the team factions (HostileFaction in the zone)"
	EndIf
	Debug.Trace(self + " SandboxRoom zone " + ZoneName + ": " + akActor + " factions:" + found + ", aggression " + afAggression)
	Return m
EndFunction

; Peace (player out of the zone) or war (player in it) for every spawn still standing.
Function SetPeace(bool abPeace)
	peaceful = abPeace
	int i = 0
	While spawned && i < spawned.Length
		Actor a = spawned[i] as Actor
		If a && !a.IsDead()
			If abPeace
				MakePeaceful(a, i)
			Else
				MakeHostile(a, i)
			EndIf
		EndIf
		i += 1
	EndWhile
EndFunction

Function MakePeaceful(Actor akActor, int aiIndex)
	akActor.StopCombat()
	akActor.RemoveFromAllFactions()
	akActor.AddToFaction(PeaceFaction)
	akActor.SetValue(Aggression, 0)
	RegisterForHitEvent(akActor)  ; shot while at peace: back to its factions (OnHit)
EndFunction

; A spawn fighting another spawn: out of that fight (it takes up the player again).
Function StopInfight(Actor akActor, int aiIndex)
	Actor target = akActor.GetCombatTarget()
	If target && spawned.Find(target) >= 0
		akActor.StopCombat()
		Debug.Trace(self + " SandboxRoom zone " + ZoneName + ": spawn " + aiIndex + " " + akActor + " was fighting spawn " + target + ": stopped")
	EndIf
EndFunction

Function MakeHostile(Actor akActor, int aiIndex)
	UnregisterForHitEvent(akActor)
	akActor.StopCombat()  ; no fight left over from before (spawns must not carry on against each other)
	akActor.RemoveFromAllFactions()
	bool any = false
	string given = ""
	int n = TeamFactions.GetSize()
	int f = 0
	While f < n && f < 31 * MaskInts
		If HasBit(aiIndex, f)
			Faction fac = TeamFactions.GetAt(f) as Faction
			If fac
				akActor.AddToFaction(fac)
				any = true
				given += " " + fac
			EndIf
		EndIf
		f += 1
	EndWhile
	If !any
		akActor.AddToFaction(HostileFaction)
		given = " " + HostileFaction
	EndIf
	akActor.SetValue(Aggression, aggro[aiIndex])
	akActor.IgnoreFriendlyHits(true)
	RegisterForHitEvent(akActor)  ; OnHit: a spawn that turns on another is stopped
	Debug.Trace(self + " SandboxRoom zone " + ZoneName + ": spawn " + aiIndex + " " + akActor + " hostile, factions:" + given + ", aggression " + aggro[aiIndex])
EndFunction

; A peaceful spawn was hit (by the player, a companion or a stray blast): it is an enemy again, still frozen, so
; killing it is not a crime and companions do not mind.
Event OnHit(ObjectReference akTarget, ObjectReference akAggressor, Form akSource, Projectile akProjectile, bool abPowerAttack, bool abSneakAttack, bool abBashAttack, bool abHitBlocked, string apMaterial)
	int i = spawned.Find(akTarget)
	Actor a = akTarget as Actor
	If i < 0 || !a
		Return
	EndIf
	If peaceful
		MakeHostile(a, i)
	ElseIf !a.IsDead()
		; in the fight: a spawn hit by another spawn (a claw or a shot meant for the player) must not take it up
		Actor by = akAggressor as Actor
		If by && spawned.Find(by) >= 0
			StopInfight(a, i)
			StopInfight(by, spawned.Find(by))
		EndIf
		RegisterForHitEvent(a)  ; hit events are one-shot
	EndIf
EndEvent

Function SetAI(bool abOn)
	; EnableAI waits for the game (about a frame) each time: called in turn, 20 spawns froze one by one over a
	; second or so (round 11: "a bit of a delay" in the arena, which had 20 to the island's 10). Sent without waiting,
	; all of them in the same moment.
	Var[] args = new Var[2]
	args[0] = abOn
	args[1] = false
	int i = 0
	While spawned && i < spawned.Length
		Actor a = spawned[i] as Actor
		If a && !a.IsDead()
			a.CallFunctionNoWait("EnableAI", args)
		EndIf
		i += 1
	EndWhile
EndFunction

Function RemoveAll()
	int i = 0
	While spawned && i < spawned.Length
		If spawned[i]
			UnregisterForHitEvent(spawned[i])
			spawned[i].Disable()
			spawned[i].Delete()
		EndIf
		i += 1
	EndWhile
	spawned = new ObjectReference[0]
	masks0 = new int[0]
	masks1 = new int[0]
	masks2 = new int[0]
	aggro = new float[0]
EndFunction

Function KillAll()
	int i = 0
	While spawned && i < spawned.Length
		Actor a = spawned[i] as Actor
		If a && !a.IsDead()
			If peaceful
				MakeHostile(a, i)  ; killed as an enemy: no crime, no companion disapproval
			EndIf
			a.EnableAI(true)  ; a frozen actor does not ragdoll
			a.Kill()
		EndIf
		i += 1
	EndWhile
EndFunction
