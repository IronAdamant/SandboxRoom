Scriptname SandboxRoom:FreezeButtonScript extends ObjectReference
{The red FREEZE / UNFREEZE button of a fighting zone (1.3): on the arena's south wall, and on a panel floating over
the island. Shooting it (any hit: bullets, blasts, a melee blow) or using it freezes the zone's enemies where they
stand, or wakes them again (ArenaZoneScript.PressButton, which also switches the signs). Hit events are one-shot, so
the button registers again after every hit, and whenever it loads.}

SandboxRoom:ArenaZoneScript Property Zone Auto Const Mandatory

Event OnInit()
	RegisterForHitEvent(self)
EndEvent

Event OnLoad()
	RegisterForHitEvent(self)
EndEvent

Event OnHit(ObjectReference akTarget, ObjectReference akAggressor, Form akSource, Projectile akProjectile, bool abPowerAttack, bool abSneakAttack, bool abBashAttack, bool abHitBlocked, string apMaterial)
	If akAggressor == Game.GetPlayer()
		Zone.PressButton()
	EndIf
	RegisterForHitEvent(self)
EndEvent

Event OnActivate(ObjectReference akActionRef)
	If akActionRef == Game.GetPlayer()
		Zone.PressButton()
	EndIf
EndEvent
