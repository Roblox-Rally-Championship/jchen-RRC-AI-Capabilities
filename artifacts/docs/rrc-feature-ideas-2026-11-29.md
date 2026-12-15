# RRC feature ideas — 29 Nov 2026

Nov 29, 2026 · @chileil

## Summary

Build the quick wins first. Most reuse systems already in Beta Init: the replay recorder, event replays, the split comparison and the spectate bar. Leagues is the big one: design it as the layer above championships, after the quick wins.

| # | Idea | Size | Builds on | Order |
| --- | --- | --- | --- | --- |
| 1 | Save every event run's replay, finished or not | S | Replay recorder, event replays | Now |
| 2 | Split view toggle: exact split times / per-sector gaps | S | Split comparison, tower | Now |
| 3 | Mobile spectate declutter (one camera button, tap names to switch driver) | S–M | Spectate bar, lobby leaderboard | Now |
| 4 | Championship results: auto-expire, Save, Delete | S–M | Championships, event replay expiry | Now |
| 5 | Pick any leaderboard ghost to show in a replay | M | Ghost client, leaderboard Watch | Next |
| 6 | All event ghosts while watching a replay | M | Event ghosts spec (spectate doc) | Next |
| 7 | Host stage-entry timer with penalty or DNF | M | Rally event host controls, penalties | Next |
| 8 | Co-driver HUD (progress, deltas, win chance, gap ahead) | M–L | Stage progress map, spectate times | Next |
| 9 | Leagues (clubs): members, ranks, teams, championships | L | Championships, Events tab | Later |

S = a session, M = 1–2 sessions, L = several. Sizes are estimates.

## Replays and ghosts in rally events

**Save every run (#1).** In an event, upload the replay when a run ends for any reason: finish, DNF, restart, leave, stage closed. Tag it with the result (Finished / DNF at km X / Penalty). Same expiry as event replays. Leaderboard rows for unfinished runs show a grey "DNF" with a Watch button. Watch for: replay size on long DNF runs (cap stays 15:00), and a player who leaves mid-run (save from the server copy).

**All event ghosts in a replay (#6).** Same build as the spectator event ghosts already specced: download each crew's event replay for the stage, one see-through car per crew, posed on the replay's own clock. Reuse the Event Ghosts panel (All / None / per crew). Cap at about 8 ghosts with name tags; more = pick from the list.

**Pick a ghost from the leaderboard (#5).** On every leaderboard row (global, server, event): a "Ghost" button next to "Watch". Picked ghosts join the replay you are watching and your next run. Shown as a chip list in the replay bar so you can remove them. EA WRC's Racenet does the same idea outside the game: pick any leaderboard driver and overlay their run on yours.

Build #5 and #6 together: one ghost manager that takes a list of replays, used by spectate, replay and driving.

## Split time views (#2)

Add a toggle on the tower and the split pop-up that cycles three views. Put it in Settings too, with no keybind by default, like the other in-game keybinds.

| View | Shows at each split | Example |
| --- | --- | --- |
| Gap (today) | Total time difference to the comparison driver | -0.104 |
| Split time | Your exact elapsed time at the split, and theirs | 5:59.003 vs 5:59.107 |
| Sector | Gap gained or lost since the last split only, green or red | S3 +0.412 |

The end-of-stage card gets a small grid: one column per split with your time, their time and the sector gap. The comparison target stays the one already chosen (event leader / next fastest / freeplay setting).

## Co-driver HUD (#8)

The co-driver gets their own panel while riding, using the driver's live run data. The comparison target is whatever the driver set.

- Stage progress map (the same drawn route as the driver's), with the comparison car's dot.
- Live delta to the comparison and the gap to the next crew ahead in the rally.
- Chance to win the stage and the rally, as a % with a small arrow when it moves.
- Upcoming calls stay as planned in the co-driver vision (notebook view comes later).

Win chance, simple first version: project the finish time from the current pace versus the comparison's splits; compare with the times still to beat and the stages left. Show it only after split 1. Label it "estimate".

Open question: should the driver also see win chance, or only the co-driver?

## Mobile UI declutter (#3)

Your screenshot (spectating crazydude1916 on Rally Sweden SS8, phone) shows nine separate panels, and the same gap (-0.104) three times.

| Problem in the screenshot | Fix |
| --- | --- |
| Old top-bar labels (HELI, V CAMERA, DRIVER, U HIDE, LIVE) still draw behind the new round buttons | Remove the old spectate strip |
| Name card + two arrow buttons + camera selector + floating "P1 · CHILAY" line | One camera button; tap a name on the board to watch that driver |
| Event Stage Times and Lobby Leader both open on the left and right | One board at a time, with a tab to switch |
| -0.104 shown in the Lobby Leader, the green pop-up and the bottom bar | Keep the bottom bar only while spectating |
| Event Ghosts panel plus a "GHOSTS: 1 ON" pill, while the top bar says "Ghost: Off" | One ghost button; the two labels disagree (bug) |
| Row 2 shows "RALLY IF GAP…" with no time | Looks like a label leaking into the name column (bug) |
| Driving joystick visible while spectating | Hide it when not in a car |

Target layout while spectating on a phone: top bar, one board (tap names to switch driver), the bottom timing bar, and one camera button. Everything else behind the menu.

## Host stage-entry timer (#7)

The host sets a time limit for crews to reach the start of a stage. It works like the real "time control" before each stage in rallying.

- Set at event creation and changeable per stage by the host or co-hosts: 2 / 5 / 10 / 15 minutes or off.
- Countdown shows on the Events board and on screen for every enrolled crew not yet in the stage.
- When it runs out, the host's chosen rule applies: a time penalty (default +10 s per minute late, up to a cap), or a DNF for that stage (the existing "penalty time and keep going" rule).
- "In the stage" = in a car at the start box. A crew that joins late can still drive and takes the penalty.
- Fits live (not async) events. In async events it could mean "stage closes at" instead.

## Leagues (#9)

A league is a club that owns members, teams and championships. It is the layer above the championship system you already decided on. Base it on DiRT Rally 2.0 clubs, and copy the features EA WRC players complain were lost.

### What the AAA games do

| Feature | DiRT Rally 2.0 | EA Sports WRC | Notes from players |
| --- | --- | --- | --- |
| Roles | Owner, Admin, Player | Owner, Admin, Member | Admins create championships, kick, promote |
| Joining | Open or apply-to-join | Open or friends only | Players miss DR2's apply-to-join |
| Championships | Daily / weekly / long series; queue the next one | Templates; any length; WRC-style points | Players miss queuing championships back to back |
| Classes | One class per event | One class per event | Top request: multi-class in one event |
| Standings | Overall after each stage | Hard to find | Players want overall standings after every stage, DNFs listed |
| Ghosts | In-game | Club ghost per stage on Racenet | Compare against any club rival |
| Extras | Official clubs anyone can join | Discord / YouTube / Twitch links, share URL | Lock car for whole championship; reset only when stopped |

Sources: [DiRT Rally 2.0 clubs guide](https://forums.ea.com/discussions/other-ea-racing-games-en/how-to-create-and-join-clubs/7230370), [EA WRC clubs guide](https://forums.ea.com/discussions/wrc-general-discussion-en/ea-sports-wrc---how-to-create-join--manage-clubs/8365047), [championship creation](https://forums.ea.com/discussions/wrc-general-discussion-en/ea-sports-wrc---how-to-create-join--manage-clubs/8365047/replies/8365053), [player wishlist thread](https://forums.ea.com/discussions/wrc-general-discussion-en/clubs---feature-additionsimprovements/8378950), [Racenet](https://www.ea.com/games/ea-sports-wrc/wrc-24/news/racenet).

### Proposed RRC league

- **Create**: name, tag (e.g. MLR), description, Discord link, Open / Apply / Invite only.
- **Ranks**: Owner (transfer, delete), Admin (championships, members, teams), Steward (penalties, give a run back), Member. Owner can rename ranks.
- **Invites**: by username, or an invite code; join requests list for Apply mode.
- **Teams**: 2–3 crews (driver + co-driver) with a name and colour. Team points = best two results. Teams are entered into every new league championship automatically.
- **Championships**: made inside the league, from saved templates; a queue so the next starts when one ends; multi-class with a result per class.
- **History**: saved championship results, all-time points, title winners.
- **Where**: a Leagues tab next to Events in the beta main menu; league events also show in Events.

Build order: create + members + ranks → championships inside a league → teams → queue and templates → multi-class.

## Championship results: save or delete (#4)

Finished championships expire by default (suggest 7 days, same idea as event replays). The host gets two buttons on the results page:

- **Save**: keep the final standings and stage results forever. Replays still expire, to keep storage small.
- **Delete**: remove now (confirm first).

Show "Expires in 5 days" on unsaved results. In a league, saved results go to the league's history tab.

## Playtester feedback still open

Read on 29 Nov from #playtester-feedback, its threads and #bugs-and-suggestions. The bot only gets the last 100 channel messages, and today those are mostly chat. The "Menu UI Bug Bash" thread (s.wick, 16 points) has the most. Quick fixes first.

**Beta main menu (s.wick, Menu UI Bug Bash)**

| Issue | Fix | Size |
| --- | --- | --- |
| Some buttons have no border (globe "Select", stage arrows, "Return", "Travel") | One button style everywhere | S |
| Hand cursor shows over the whole menu | Hand only over things you can click | S |
| Only arrow keys navigate | Add WASD | S |
| Q/E shows a submenu without entering it; up/down then enters it | Q/E only highlights; Enter opens, for every tab | M |
| Back button only in Multiplayer | Back button on every submenu | S |
| Clicking a globe country jumps straight to stage select | First click shows country info, second (or Select) confirms | S |
| Pins are plain cylinders and not clickable; only the country mesh is | Real pin model, clickable | M |
| Black box chair at the desk; circle artifacts near the North Pole | Fix the chair and globe meshes | S |
| Old nationality picker, sitting on the avatar | Restyle, move it (thread asks: Profile tab or own submenu) | S |
| Units under Profile and under Settings | Keep Settings only | S |
| Profile scrollbar that can't scroll; white bar through the Events list | Hide scrollbars when nothing scrolls | S |
| "New championship" looks part of the selected one; "Join" teleports instead of signing up | Move New championship out; rename Join to "Drive now" or make it sign up | M |

Open question from the thread: Backspace to go back feels awkward. Right-click was suggested, then pushed back on; Esc is taken by Roblox.

**Other feedback**

| Who | Ask | Size |
| --- | --- | --- |
| noob488 | Menu UI sometimes never appears when joining on a phone | S–M bug |
| luanu7, azthenascarfan | Spanish pace notes: they are fixing the translations ("hacia" for "into", "izquierda uno" order); needs a co-driver language setting | M |
| Owner, el\_bazo | Spectators: humanoids dropped FPS to 20; el\_bazo suggests Iron's civilians (he made a tutorial) | M |
| kazeck12 | Make your own livery, picked by an ID | L |
| azthenascarfan | Sending 1–2 real stage ideas to build | – |
| crazydude | Zoom in the replay camera | S |
| al3xx.pap | Driving HUD styled like the replay UI | M |
| noaboe | Replay glitched once, fixed by moving the timeline bar | S |
| sander\_rr | New England SS3 stuttering, no detail | Ask |
| petrolsamurai | Confirm the Japan SS2 15:00 freeze fix | Ask |

Also seen: the new MAP ISSUES thread is set up for map screenshots but has none yet.
