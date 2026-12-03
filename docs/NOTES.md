# Notes: open issues and leads after 1.3.0

1.3.0 is released and the user is happy with it as it is. These are for whenever work on the next version starts.

## Assaultrons still infight in the indoor arena (seen 2026-12-04)

Recorded with `Sandbox Room - Debug.esp` during the AgentCreationKit 0.3 video:

```
00:08:15  Z0#4: FIGHT | aggression 2 | AI True | in combat True | target SPAWN z0#5 (reaction 3)
00:08:22  HIT SPAWN z0#2 hit by SPAWN z0#4 with AssaultronRightClaw | reaction target->hitter 0, hitter->target 0
```

- Reaction 3 is *friend*: the Assaultron picked a friendly spawn as its combat target, so the faction setup is
  probably not the cause this time (unlike the Track/Enter race fixed in 1.3.0, which left spawns in the hostile
  faction).
- It happened while new spawns were still arriving, with the player inside the arena (zone 0): 10 Assaultrons
  spawned one every 1-2 seconds from 00:08:04. Earlier in the same session, 11 Assaultrons already in the save and
  8 Raiders on the island showed no infighting.
- Lead: whatever starts combat for a spawn that appears in a fighting zone (it is made hostile and enabled while
  the others already fight). Check how a new spawn's combat target is picked there, e.g. against StopInfight and
  OnHit in ArenaZoneScript.
- The user chose to show this in the ACK 0.3 video, as an honest example of the recorder catching what watching
  the game cannot.

## Player messages never shown (all releases so far)

`-release` strips every `Debug.` call in Fallout 4, including `Debug.Notification` and `Debug.MessageBox` (the whole
Debug script is DebugOnly; checked by compiling both ways). The shipped ArenaZoneScript.pex and SafetyNetScript.pex
of 1.1.0, 1.2.0 and 1.3.0 contain no Notification calls. `python -m ack papyrus compile` (ACK 0.3) lists 29
such calls in source/User/SandboxRoom. Fix: Message forms shown with `.Show()`, or compile without `-release`
(`-final` alone keeps them) in tools/build/compile.py.

## The ACK 0.3 video (2026-12-04)

ACK launched the game through MO2 and recorded with ffmpeg; the user played (door, Raiders, indoor arena);
ACK refused a save while the game ran. Scripts and footage were in the session scratchpad (`video/edit2.py`,
`clips/take2.mkv`), which is temporary: the user keeps the finished `ack_0.3.mp4`. Settings changed for recording
(2560x1440, Debug.esp on, Papyrus log on) were restored.
