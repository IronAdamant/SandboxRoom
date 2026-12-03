Scriptname SandboxRoom:TimeTerminalScript extends Terminal
{The island's Time terminal (1.3; it replaced the building's Lighting terminal). Item N (1 to 24) sets the island's
hour to N - 1 (00:00 to 23:00); item 100 goes back to the default. The hour is kept in SBR_IslandHour: IslandScript
sets the clock to it on arrival and every few minutes while the player is on the island, so it stays that time
until changed here.}

GlobalVariable Property SBR_IslandHour Auto Const Mandatory
GlobalVariable Property GameHour Auto Const Mandatory
Location Property IslandLocation Auto Const Mandatory
float Property DefaultHour = 15.0 Auto Const

int Property MenuDefault = 100 AutoReadOnly

Event OnMenuItemRun(int auiMenuItemID, ObjectReference akTerminalRef)
	float hour
	If auiMenuItemID == MenuDefault
		hour = DefaultHour
	ElseIf auiMenuItemID >= 1 && auiMenuItemID <= 24
		hour = (auiMenuItemID - 1) as float
	Else
		Return
	EndIf
	SBR_IslandHour.SetValue(hour)
	If Game.GetPlayer().IsInLocation(IslandLocation)
		GameHour.SetValue(hour)
	EndIf
	Debug.Notification("Island time: " + (hour as int) + ":00")
	Debug.Trace(self + " SandboxRoom time: island hour " + hour)
EndEvent
