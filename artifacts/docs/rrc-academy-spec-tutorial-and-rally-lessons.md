# RRC Academy Spec: Tutorial and Rally Lessons

Dec 5, 2026 · @chileil

## Short version

- Academy = Tutorial + Rally Lessons. Lives in ACADEMY tab, next to Free Roam.
- Tutorial: short. About 5 min. Kids leave if 30 min.
- Tutorial teach: spawn car, go, stop, steer, read pace notes, change controls. Then done.
- Only most important part of tutorial is must-do. Rest skip OK.
- Rally Lessons: optional. Feel like RBR / Gran Turismo lessons. One skill per lesson, 1 to 3 min, 1 to 3 stars.
- BASIC: 6 skill lessons + 1 short stage. ADVANCED: 6 skill lessons + 1 short stage.
- Gravel is home surface. Gravel harder than tarmac, so gravel skills carry over.
- Other surface only when lesson is about it: mud, snow, ice, tarmac.
- Pace notes taught in tutorial. Every lesson after uses them.
- Each lesson: own private server, coach text, instant restart, no other cars.
- Controls screen = one shared module. Tutorial ends there. Menus like leaderboard popup open it too.
- Build order: tutorial, then BASIC, then ADVANCED. Other RRC work still higher priority.

## Who it is for and what it must do

The Academy turns a new player into someone who can finish a gravel stage without crashing, and gives keen players a place to get faster. Most new players are kids, so every minute before they are having fun counts.

**Goals**

- A new player is driving within 1 minute of starting the tutorial.
- After the tutorial, a player can spawn a car, drive, brake, follow pace notes and change their controls.
- Rally Lessons teach real rally technique one skill at a time, like RBR or Gran Turismo lessons.
- Stars give players a reason to replay a lesson and get faster.

**Not in scope**

- Menu tours (garage, events, leagues). Players find those on their own.
- Teaching every surface. Gravel first; mud, snow, ice and tarmac only in the lessons built around them.
- Multiplayer lessons.

**Counts as a failure even if it works**

- A tutorial that feels like school: long text walls, slow drills, nothing fun before minute 3.
- Lessons a beginner cannot pass, so they quit the game.
- Players stuck in a forced tutorial they cannot leave.

## How it runs

Every Academy run is a private server with one player, the lesson's car and a coach. Free Roam stays the public place to mess around.

**Menu flow**

1. ACADEMY tab shows three rows: FREE ROAM, TUTORIAL, RALLY LESSONS (TUTORIAL and RALLY LESSONS are greyed out as WIP today).
2. A first-time player is offered the tutorial on their first join: START or SKIP.
3. RALLY LESSONS opens a lesson list in two groups, BASIC and ADVANCED. Each card shows the skill, length, surface, car and stars won.
4. Picking a lesson teleports the player to a private (reserved) server with the lesson ID. Beta Init reads the mode flag `Academy` and the lesson ID, turns off free roam races, other cars and foam blocks, and loads that lesson's module.
5. Finishing shows the result screen: time, stars, what cost a star, and RETRY / NEXT LESSON / BACK TO MENU.

**Inside a lesson**

- Coach text: one short line at a time at the top of the screen, never a wall of text. Co-driver voice can come later.
- Pace notes on in every lesson, after the tutorial has taught them.
- Instant restart (one key or button) puts the car back at the start. Going off the road resets you to the last checkpoint.
- The lesson's goal is shown before the start: what to do and what earns each star.

**Stars and progress**

- 1 star = finished. 2 stars = finished under the silver time. 3 stars = gold time with a clean run.
- A clean run is judged on the lesson's own skill: gates hit, landing straight, braking zone used, no spins.
- Penalty seconds for knocked cones and tree hits (the same time-penalty idea as free roam races).
- Stars save to the player's profile and can show in MY PROFILE > CAREER.
- Proposal: coins for each new star, paid once per star.
- Proposal: ADVANCED unlocks after passing the BASIC short stage.

**Cars**

The Academy lends each lesson its own car, so level unlocks don't matter. BASIC lessons use one forgiving car for all of them. ADVANCED lessons choose the car the skill needs (Square Turns has to be RWD).

**Where the roads are**

The BASIC lessons fit on the Rally School map: gravel roads, the four jumps, the skidpad, the slalom field and the hairpins. ADVANCED needs mud, snow, ice and a thin tarmac road, which the autumn Pacific Northwest map doesn't have. See Open questions.

## Tutorial

The tutorial takes about 5 minutes and has six steps. Steps 1 to 4 are the must-do core (about 3 minutes); after step 4 a SKIP TO CONTROLS button appears. There are no stars: nobody should get 1 of 3 stars for spawning a car.

**What it feels like:** quick and friendly. One line of coach text, then you're doing it. You can't fail, only retry. Every step ends while it's still fun.

| # | Step | Player does | Done when | Must-do |
| --- | --- | --- | --- | --- |
| 1 | Spawn a car | Opens the garage, picks a car, spawns it | Car is on the road | Yes |
| 2 | Go and stop | Floors it down a gravel straight, brakes to a stop inside a marked box | Stops in the box (2 tries, then it moves on anyway) | Yes |
| 3 | Steer | Drives a short gravel road with a few easy corners | Reaches the end | Yes |
| 4 | Pace notes | Same kind of road with co-driver calls on screen | Reaches the end | Yes |
| 5 | Handbrake taste | One wide hairpin with a "pull the handbrake now" prompt | Gets round | No |
| 6 | Controls | The shared controls screen opens; changes or confirms a binding | Presses DONE | No |

**Step details**

- **1 Spawn a car.** Uses the real garage, so the player learns where cars come from. The coach points at each button with an arrow.
- **2 Go and stop.** Gran Turismo brake-test feel, but short so kids don't get bored: one run, two at most. Coach: "Full throttle. Now brake hard before the box."
- **3 Steer.** Corners easy enough to take flat. The racing line aid is on.
- **4 Pace notes.** Before the road: "The co-driver tells you what's coming. The number is how sharp the turn is: lower number = sharper turn." The road has calls from 6 (easy) down to 2 (slow down) so the player feels the difference.
- **5 Handbrake taste.** A preview only. Hairpin technique is taught properly in BASIC.
- **6 Controls.** Shows the controls for the device the player is using (keyboard, gamepad or touch), lets them rebind, then ends with "Want to get faster? Try Rally Lessons" and buttons for RALLY LESSONS, FREE ROAM and MAIN MENU.

## Rally Lessons: BASIC

BASIC has six skill lessons and a short stage, all on gravel in one forgiving car. Every lesson is 1 to 2 minutes, so a player can earn a star in one sitting.

| # | Lesson | Skill | Length |
| --- | --- | --- | --- |
| B1 | Racing Line | Out-in-out | about 1 min |
| B2 | Flat Out | Holding full throttle through wide corners | about 1 min |
| B3 | Braking | Braking before the corner, not in it | about 1.5 min |
| B4 | Jumps | Speed, keeping steady, landing straight | about 1 min |
| B5 | Hairpin | Brake, then handbrake round | about 1 min |
| B6 | Tight Cornering | Clean low-speed corners | about 1.5 min |
| B7 | Short Stage | Everything above | about 2 min |

**B1 Racing Line**

- Teaches: go wide, cut to the inside (the apex), drift back out. Out-in-out.
- Plays like: 3 or 4 medium corners. Cone gates mark the outside, the apex and the exit. The racing line aid is on the first run and fades out after.
- Feels like: faster without trying harder. Coach: "Wide, cut in, let it run out."
- Stars: finish / every gate hit / gold time.

**B2 Flat Out Cornering**

- Teaches: easy corners don't need a lift.
- Plays like: a run of easy, wide corners. A throttle bar shows how much of the run was full throttle.
- Feels like: fast and a bit scary, then confident. Coach: "Stay flat. Trust it."
- Stars: finish / over 90% of the run at full throttle / gold time.

**B3 Braking Before Corners**

- Teaches: brake in a straight line before the turn, then turn.
- Plays like: 4 left and 4 right corners, a bit long, nothing hard. A coloured braking zone sits before each corner and fades out over the lesson.
- Feels like: in control instead of sliding wide. Coach: "Brake now. Off the brake. Turn."
- Stars: finish / brakes inside the zone at most corners, never mid-corner / gold time.

**B4 Jumps**

- Teaches: build speed, keep the car straight in the air, land, then turn.
- Plays like: a run-up to a jump, a turn a little after the landing, then a second jump. Uses the Rally School jump shape (ramp, round tip, ramp).
- Feels like: the fun lesson. Big air, a thump, and you're still on the road.
- Stars: finish / both landings straight (no big angle on touchdown) / gold time.

**B5 Hairpin**

- Teaches: brake first, then pull the handbrake to swing the car round.
- Plays like: 2 or 3 hairpins joined by short straights. Coach prompts "BRAKE" then "HANDBRAKE" at the right spots on the first run only.
- Feels like: a rally move that looks cool when you get it.
- Stars: finish / round each hairpin without stopping or reversing / gold time.

**B6 Tight Cornering**

- Teaches: clean, slow, tight corners. Handbrake is allowed but not needed.
- Plays like: a twisty section of tight corners at low speed.
- Feels like: careful and precise, about rhythm more than speed.
- Stars: finish / no cones or walls hit / gold time.

**B7 BASIC Short Stage**

- Teaches: putting it all together.
- Plays like: a real stage: start box countdown, pace notes, timer, no coach hints. It has a racing-line section, flat corners, braking corners, a jump, a hairpin and a tight section.
- Feels like: your first real rally stage.
- Stars: finish / no resets / gold time. Passing unlocks ADVANCED (proposal).

## Rally Lessons: ADVANCED

ADVANCED has six lessons and a short stage. These are the only lessons that leave gravel, because each one is about a surface or a car. Coach hints are shorter and the gold times are tighter.

| # | Lesson | Skill | Surface | Car | Length |
| --- | --- | --- | --- | --- | --- |
| A1 | RPM Management | Keeping the revs high | Mud (Wales-like) | AWD | about 1.5 min |
| A2 | Tight Cornering II | Tight corners with less grip | Snow | AWD | about 1.5 min |
| A3 | Late Apex | Corners that tighten at the end | Gravel | AWD | about 1.5 min |
| A4 | Blind Jumps | Turning in the air | Gravel | AWD | about 1 min |
| A5 | Square Turns | Straight-line braking in a RWD car | Thin tarmac | RWD | about 1 min |
| A6 | Ice | Small inputs, using power carefully | Ice | AWD | about 30 s |
| A7 | Short Stage | Blind jumps, late apex, mud, tight corners | Mixed | AWD | about 2.5 min |

**A1 RPM Management**

- Teaches: keep the engine in its high RPM range. Up there the car has more torque, more stability and more control. Let the revs drop and it bogs down and gets lazy to steer.
- Plays like: a muddy, Wales-style forest road with sharp corners and short uphill bits, where low revs bog you down. A rev band on the tacho glows green in the sweet spot and red when you drop below it. Shift late, downshift early before corners.
- Feels like: the car pulls hard and stays sharp as long as you keep it screaming. Coach: "Keep it up in the revs. Shift down before the corner."
- Stars: finish / most of the run in the green rev band / gold time.

**A2 Tight Cornering II**

- Teaches: the B6 skill again with much less grip.
- Plays like: a harder set of tight corners on snow, with banks at the edges.
- Feels like: B6 but you have to plan each corner earlier.
- Stars: finish / no bank hits / gold time.

**A3 Late Apex**

- Teaches: when a corner tightens at the end, wait and turn in late.
- Plays like: long corners that sharpen right at the end, with straights between. Pace notes call "tightens".
- Feels like: patience pays. Turn in early and you run wide.
- Stars: finish / no running wide at the exit / gold time.

**A4 Blind Jumps**

- Teaches: when the road turns after a crest, start turning while in the air.
- Plays like: a run of blind crests where the road bends on the far side. Pace notes and arrow signs call the direction, for example "over crest into left 4".
- Feels like: trusting the co-driver, the most "real rally" lesson.
- Stars: finish / no crashes after a landing / gold time.

**A5 Square Turns**

- Teaches: in a RWD car, brake in a straight line before a 90-degree turn or the back steps out.
- Plays like: a thin tarmac road through junctions and village-style square corners, with walls or kerbs close by.
- Feels like: tense and precise. Braking while turning spins you.
- Stars: finish / no spins / gold time.

**A6 Ice**

- Teaches: be cautious. Throttle can turn the car, but too much makes it understeer off the road.
- Plays like: a short section, about 30 seconds, with ice in the corners and some patches on the straights.
- Feels like: walking on a frozen pond. Short so it doesn't get frustrating.
- Stars: finish / no going off / gold time.

**A7 ADVANCED Short Stage**

- Teaches: putting the ADVANCED skills together.
- Plays like: a real stage with blind jumps, late apex corners, muddy sections and tight corners, in no fixed order. Start box, pace notes and timer, no coach.
- Feels like: a proper rally stage.
- Stars: finish / no resets / gold time.

## Controls module

One reusable controls popup, built like the fortune module, opens from anywhere a player might want to change controls. The tutorial ends on it.

- **Opens from:** the end of the tutorial, the lesson pause menu, the leaderboard popup, the in-stage menu and SETTINGS.
- **Shows:** the controls for the device being used (keyboard, gamepad or touch), each action with its current binding and a picture of the key or button.
- **Lets you:** rebind an action, reset one or all to default, and close.
- **Data:** reads and saves through the same settings schema the Settings page uses (`ReplicatedStorage.RRCSettings.Schema`), so changes made in any place show up everywhere.
- **Feels like:** a quick check, not a settings maze. One screen, no tabs.

## Open questions

- [ ] **Where do the lesson roads live?** BASIC fits on Rally School. ADVANCED needs mud, snow, ice and thin tarmac. Options: a separate Academy Lessons place with short self-contained tracks, or themed pockets added to Rally School.
- [ ] **Snow:** keep it in Tight Cornering II, or fold it into the Ice lesson as Bazo suggested?
- [ ] **Must-do tutorial:** is steps 1 to 4 the right core? Can experienced players skip all of it on first join?
- [ ] **Cars:** which car for BASIC (the Fiesta Rally3 FWD once it's done?), and which AWD and RWD cars for ADVANCED?
- [ ] **Star times:** set gold and silver from the owner's own runs plus a margin?
- [ ] **Rewards:** coins per new star, XP, or both? How much?
- [ ] **ADVANCED unlock:** gate it behind the BASIC short stage, or open from the start?

## Calls made in this draft

These are proposals, not team decisions. Change any of them.

- Straight-line accelerate and brake went into the tutorial (step 2), not a Rally Lesson, so B1 can stay Racing Line.
- Pace notes are taught in the tutorial, not in a lesson (Bazo's idea).
- Spawning a car is tutorial step 1, with no stars (chileil's idea).
- The tutorial has no stars. Lessons have 1 to 3 stars.
- Lessons run on private servers using the `Academy` mode flag. Free Roam stays public.
- Lesson lengths and the star rule (finish / skill check / gold time).
