Scriptname SandboxRoom:WeatherTerminalScript extends Terminal
{The island's Weather terminal (1.3). Item N (1 up) forces Weathers[N - 1]; items 201 up force entry N - 200 of
ModdedWeathers, a form list that is empty in the Sandbox Room for mod authors to fill (FO4Edit); item 100 goes back
to the island's own sunny weather. A forced weather stays until changed here or until the player leaves the island
(IslandScript releases it).}

Form[] Property Weathers Auto Const Mandatory
FormList Property ModdedWeathers Auto Const Mandatory
GlobalVariable Property SBR_WeatherForced Auto Const Mandatory
Location Property IslandLocation Auto Const Mandatory

int Property MenuSunny = 100 AutoReadOnly
int Property ModdedBase = 200 AutoReadOnly

Event OnMenuItemRun(int auiMenuItemID, ObjectReference akTerminalRef)
	If !Game.GetPlayer().IsInLocation(IslandLocation)
		Debug.Notification("The weather can only be changed on the island.")
		Return
	EndIf
	If auiMenuItemID == MenuSunny
		SBR_WeatherForced.SetValue(0)
		Weather.ReleaseOverride()
		Debug.Notification("Weather: the island's sunny default")
		Return
	EndIf
	Weather w
	If auiMenuItemID > ModdedBase
		int slot = auiMenuItemID - ModdedBase
		If slot > ModdedWeathers.GetSize()
			Debug.Notification("Modded weather slot " + slot + " is empty. Mod authors: add a weather to SBR_ModdedWeathers (FO4Edit).")
			Return
		EndIf
		w = ModdedWeathers.GetAt(slot - 1) as Weather
	ElseIf auiMenuItemID >= 1 && auiMenuItemID <= Weathers.Length
		w = Weathers[auiMenuItemID - 1] as Weather
	EndIf
	If w
		w.ForceActive(true)
		SBR_WeatherForced.SetValue(1)
		Debug.Trace(self + " SandboxRoom weather: forced " + w)
	EndIf
EndEvent
