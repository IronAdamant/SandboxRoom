Scriptname SandboxRoom:IslandScript extends Quest
{The island outdoors (1.3): a sunny afternoon whenever the player is there, or the hour picked on the island's Time
terminal. On arrival the clock is set to that hour and runs at IslandTimeScale (real time), so the sun barely
moves, and goes back to it every ResetSeconds; on leaving the game's own time scale comes back, and
any weather the island's Weather terminal forced is released (the destination's own weather returns). Arrival and
departure are the player's location changes into and out of IslandLocation.}

Location Property IslandLocation Auto Const Mandatory
GlobalVariable Property GameHour Auto Const Mandatory
GlobalVariable Property TimeScale Auto Const Mandatory
GlobalVariable Property SBR_WeatherForced Auto Const Mandatory
{1 while the Weather terminal has forced a weather (WeatherTerminalScript).}
float Property Hour = 15.0 Auto Const
{The default hour; the Time terminal (TimeTerminalScript) changes SBR_IslandHour, which wins when set.}
GlobalVariable Property SBR_IslandHour Auto Const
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
	GameHour.SetValue(IslandHour())
	StartTimer(ResetSeconds)
	Debug.Trace(self + " SandboxRoom island: arrived, time scale " + savedTimeScale + " -> " + IslandTimeScale)
EndFunction

Event OnTimer(int aiTimerID)
	If savedTimeScale != 0.0
		GameHour.SetValue(IslandHour())
		StartTimer(ResetSeconds)
	EndIf
EndEvent

float Function IslandHour()
	If SBR_IslandHour
		Return SBR_IslandHour.GetValue()
	EndIf
	Return Hour
EndFunction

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
