# RRC replay length limit: why 15 minutes, and the move to 25

Nov 25, 2026 · @chileil

## Summary

Replays now record for up to 25 minutes instead of 15, live in Beta Init v31. A run longer than the limit still finishes and counts; only its replay and ghost stop at the limit.

- The limit exists because one replay is saved as one DataStore entry, which can hold about 4 MB.
- 15 minutes used about half of that. 25 minutes uses 3.52 MB and leaves about 670 KB spare.
- The 15-minute mark also used to freeze the game. That was a separate bug, fixed in v28.
- Production stages are not changed. They still have the 15-minute limit and have not been checked for the freeze.

## Why there is a limit

A replay costs 1,760 bytes for every second driven, and the whole replay has to fit in one DataStore entry of at most 4,194,304 characters.

- Recording rate: 20 samples a second (`Config.REPLAY_HZ`).
- Size of one sample: 88 bytes (`ReplayCodec.FRAME_BYTES`), covering the car's position and rotation, four wheels, speed, pedals, steering, gear and RPM.
- Saving turns the bytes into text (base64), which makes it one third bigger.

| Run length | Raw size | Saved size | Share of the 4 MB entry |
| --- | --- | --- | --- |
| 5 min | 0.53 MB | 0.70 MB | 17% |
| 15 min (old limit) | 1.58 MB | 2.11 MB | 50% |
| 25 min (new limit) | 2.64 MB | 3.52 MB | 84% |
| 29 min 47 s | 3.15 MB | 4.19 MB | 100%, the hard ceiling |

The 25-minute figure was measured, not only calculated: a full-length recording encoded the way the game saves it, with a generous set of run details attached, came to 3,520,776 characters. Rally events save their own copy of a replay the same way, one entry per replay, so the same limit holds there.

## The freeze at 15:00

Until v28, any run that reached the replay limit froze the game on every platform, not only Xbox. It was reported as "Japan SS2 freezes around this turn" because SS2 Isegami's Tunnel is the first stage long enough to reach 15:00. The player's clip freezes at 15:02 on the stage clock with all 13 splits done.

- Cause: when the recording filled up, the recorder called its stop routine. The stop routine takes one last sample, which hit the full recording again and called the stop routine again, without end, on every frame.
- Fix (`TimingSystemClient.Logger`): a full recording now stops directly, and the stop routine marks itself stopped before taking its last sample.
- The limit itself was never the problem. Reaching it is now harmless, at 15 or at 25 minutes.

## What was tested

The fix and the new limit were tested in the dev space, but nobody has yet driven a real run past the limit.

| Check | Result |
| --- | --- |
| Recorder with the limit shortened to 2 seconds, left running for 4 | Stopped at the limit, one warning, no errors, replay still produced |
| Full 25-minute recording encoded as it is saved | 3,520,776 characters, 673,528 under the limit |
| Normal short run with the 25-minute limit in place | Started, finished and timed with no errors |
| Live package after publishing | Matches the dev space; limit reads 1500 seconds |

Not tested:

- A real run longer than 25 minutes, or longer than 15 on a live server.
- Saving and loading a replay near the full size through a real DataStore.
- Watching back a replay or ghost that was cut at the limit.
- Memory on phones and consoles: the game now sets aside 2.6 MB per run for the recording instead of 1.6 MB.

## Going past 25 minutes

25 minutes is close to the most the current format allows, so a longer limit needs a change in how replays are recorded or saved. Option 1 is done; options 2 and 3 are open.

| Option | What it gives | Cost |
| --- | --- | --- |
| 1. Raise the limit to 25 minutes (done, v31) | Covers every current stage at a reasonable pace | A very slow run on the longest stage is still cut |
| 2. Thin out samples on long runs | No cut-off at any run length | Slightly less smooth playback on very long replays |
| 3. Split a replay over several DataStore entries | No practical limit, full quality | Most work: saving, loading and the rally event copies all change |

For scale: Simba's Trail, the longest stage at 30.6 km, takes about 18 minutes at a 100 km/h average. It was cut under the old limit and fits under the new one. A driver averaging under about 73 km/h there would still pass 25 minutes.

## Rule for future features

Every feature with a limit, a buffer or a timer gets tested past that limit before it ships, on the assumption that some driver will be very slow or a run very long.

- Shrink the limit in a test and run through it, rather than only testing the normal path.
- When a limit is reached, the run must carry on and count. Only the extra (replay, ghost, comparison) may stop.
- Write the reason for a limit next to the number, with the sum behind it, so the next person can tell whether it can move.

Other limits checked on 25 Nov: the timing settings have no other cap on run length, and the clock check that guards against cheating allows 5% of the run time, so it grows with long runs. This was a check of the timing settings, not of every script.
