Scriptname SandboxRoom:IslandScript extends Quest
{The island outdoors (1.3): a sunny afternoon whenever the player is there. On arrival the clock is set to Hour and
runs at IslandTimeScale (real time), so the sun barely moves, and goes back to Hour every ResetSeconds; on leaving the game's own time scale comes back, and
any weather the island's Weather terminal forced is released (the destination's own weather returns). Arrival and
departure are the player's location changes into and out of IslandLocation.}

Location Property IslandLocation Auto Const Mandatory
GlobalVariable Property GameHour Auto Const Mandatory
GlobalVariable Property TimeScale Auto Const Mandatory
GlobalVariable Property SBR_WeatherForced Auto Const Mandatory
{1 while the Weather terminal has forced a weather (WeatherTerminalScript).}
float Property Hour = 15.0 Auto Const
float Property IslandTimeScale = 1.0 Auto Const
float Property ResetSeconds = 600.0 Auto Const
{While the player is on the island, the clock goes back to Hour this often (real seconds): always afternoon.}

float savedTimeScale = 0.0  ; 0: not on the island

Event OnInit()
	RegisterForRemoteEvent(Game.GetPlayer(), "OnLocationChange")
	If Game.GetPlayer().IsInLocation(IslandLocation)
		Arrive()
	EndIf
EndEvent

Event Actor.OnLocationChange(Actor akSender, Location akOldLoc, Location akNewLoc)
	bool now = akNewLoc && (akNewLoc == IslandLocation || akNewLoc.IsChild(IslandLocation))
	If now && savedTimeScale == 0.0
		Arrive()
	ElseIf !now && savedTimeScale != 0.0
		Depart()
	EndIf
EndEvent

Function Arrive()
	savedTimeScale = TimeScale.GetValue()
	If savedTimeScale <= 0.0
		savedTimeScale = 20.0  ; the game's default
	EndIf
	TimeScale.SetValue(IslandTimeScale)
	GameHour.SetValue(Hour)
	StartTimer(ResetSeconds)
	Debug.Trace(self + " SandboxRoom island: arrived, time scale " + savedTimeScale + " -> " + IslandTimeScale)
EndFunction

Event OnTimer(int aiTimerID)
	If savedTimeScale != 0.0
		GameHour.SetValue(Hour)
		StartTimer(ResetSeconds)
	EndIf
EndEvent

Function Depart()
	CancelTimer()
	TimeScale.SetValue(savedTimeScale)
	Debug.Trace(self + " SandboxRoom island: left, time scale back to " + savedTimeScale)
	savedTimeScale = 0.0
	If SBR_WeatherForced.GetValue() == 1
		SBR_WeatherForced.SetValue(0)
		Weather.ReleaseOverride()
	EndIf
EndFunction
