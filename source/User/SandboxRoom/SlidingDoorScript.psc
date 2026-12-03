Scriptname SandboxRoom:SlidingDoorScript extends ObjectReference
{The island building's front door (1.3, round 11): two leaves standing out from the doorway block's face, on this
reference and Partner, slid apart along the face (TranslateTo) while the player is within Range of the middle of the
doorway, and back together when the player walks away. The leaves are their own models (island_meshes.py,
DoorLeaf.nif) with keyframed collision, so they move as references: the vanilla door's Open and Close animations
never played on the island. Each leaf's closed place is where it was first seen (its place in the plugin).
Polling starts when the leaf is first attached (OnInit), its 3D loaded (OnLoad) or its cell attached.}

ObjectReference Property Partner Auto Const Mandatory
{The other leaf: it slides the opposite way.}
float Property SlideX Auto Const Mandatory
{How far this leaf slides when the door opens (the partner: the opposite).}
float Property SlideY = 0.0 Auto Const
float Property Range = 320.0 Auto Const
float Property Speed = 200.0 Auto Const
{Units a second.}
float Property PollInterval = 0.25 Auto Const

bool homeSet = false
float homeX
float homeY
float homeZ
float partnerX
float partnerY
float partnerZ
bool isOpen = false

Event OnInit()
	StartPolling()
EndEvent

Event OnLoad()
	StartPolling()
EndEvent

Event OnCellAttach()
	StartPolling()
EndEvent

Event OnCellDetach()
	CancelTimer()
EndEvent

Function StartPolling()
	If !homeSet
		homeX = GetPositionX()
		homeY = GetPositionY()
		homeZ = GetPositionZ()
		partnerX = Partner.GetPositionX()
		partnerY = Partner.GetPositionY()
		partnerZ = Partner.GetPositionZ()
		homeSet = true
	EndIf
	StartTimer(PollInterval)
EndFunction

Event OnTimer(int aiTimerID)
	Actor player = Game.GetPlayer()
	If player.GetWorldSpace() != GetWorldSpace() || !Is3DLoaded()
		Return  ; OnCellAttach / OnLoad start polling again when the player is back
	EndIf
	float dx = player.GetPositionX() - (homeX + partnerX) / 2
	float dy = player.GetPositionY() - (homeY + partnerY) / 2
	bool near = dx * dx + dy * dy < Range * Range
	If near != isOpen
		isOpen = near
		Slide(isOpen)
	EndIf
	StartTimer(PollInterval)
EndEvent

Function Slide(bool abOpen)
	float k = 0.0
	If abOpen
		k = 1.0
	EndIf
	TranslateTo(homeX + k * SlideX, homeY + k * SlideY, homeZ, GetAngleX(), GetAngleY(), GetAngleZ(), Speed)
	Partner.TranslateTo(partnerX - k * SlideX, partnerY - k * SlideY, partnerZ, Partner.GetAngleX(), Partner.GetAngleY(), Partner.GetAngleZ(), Speed)
EndFunction
