# Shinshiro stage: criticisms and advice

Nov 19, 2026 · @chileil

Everything the owner criticised or advised during the first Rally Japan generation session (KYOKO LINE study, then building Shinshiro in the place Japan SS1 ShinShiro), with what was done about each point. It covers that one conversation only. Status is as of the v5 build at the end of that session, which had not been driven.

## Criticisms of KYOKO LINE (the handmade baseline)

The owner likes the section and calls it their best work, but wants these fixed in generated maps.

| Criticism | Status in Shinshiro |
| --- | --- |
| Textures are awful | Open. Road, terrain and guardrail still use stock Roblox materials. |
| The brick guardrail is awful | Shape fixed (white W-profile beam with posts). No texture yet. |
| The terrain is awful | Partly. Built from real elevation data, but still coarse and faceted. |
| Vegetation is generic and not the right species | Open. Placeholder spruce and pine cards, not Japanese cedar or cypress. |
| Hairpins are bumpy on the inside (triangular bumps); micro bumps in general are irritating | Fixed in the generator: near-flat grade inside tight corners and shorter segments where the surface would fold. Owner: "map drives well now". |
| Feels like primitive pre-covid Roblox | Open until textures, species and scenery are done. |

## Standing requirements for generated stages

- Use the 2D Richard Burns Rally mod style for vegetation, fans and tape; check Harju and the New England stages.
- Build 3D buildings like the ones on the real road, plus signs and farmland, so it looks like the real stage was ported in, with a KYOKO LINE twist.
- Use a wide range of road textures, friction and micro bumps: not too many, not too big, and visible through the texture. Concrete is the default tarmac friction; Slate is for cracked or poor tarmac.
- Include gutters sized against the car wheel in the same proportion as real life.
- Add the scripts, path, pace notes and functions other stages have (Beta Init and the rest); check the project docs.
- Mimic KYOKO LINE's road hitbox on fast and medium sections: no high-triangle roads unless absolutely necessary.
- Research the stage, country, road, route, plant species and what the signs say.
- Make turns 1.5 to 2 times as long or as tight because the cars have a lot of grip, and calculate first so the route does not run into itself or squeeze the scenery between road sections.

## After driving the first build

| Criticism or advice | What was done |
| --- | --- |
| Medium corners (3, 4, 5) feel flat out; make them a bit tighter | Corner exaggeration raised and applied to longer bends. The shift in corner grades was modest. |
| Pace note bricks are sometimes off the road and cannot be driven through | Bricks re-seated on the line, square to the road, and made non-solid. |
| Mark splits with the stopwatch split markers, as general practice | Harju's marker placed on both sides at every split. |
| The road must exist before the start line so cars can queue, with a parking area before that | Paddock and queue lane added before the start. |
| Invisible blocks hit the car like a wall; imaginary hills on the road | Cause was automatic mesh collision on the far terrain. Removed; only triangle parts collide. |
| Advice: import the triangles as invisible triangle parts for hitboxes, and make sure every triangle faces the right way so none pops out of the road | Already the method. Road surface ray-tested at 48,000 points, largest error 0.04 studs. |
| Many pace notes are too early, especially consecutive slow turns | Notes moved later; a slow corner is not called before the previous corner is reached. |
| Change the brick positions, not the timing in the code | Generator timing left untouched; bricks moved afterwards. |

## After the second build

| Criticism or advice | What was done |
| --- | --- |
| Gutter bottoms should be flat, a rectangular channel, not triangles pointing down | Fixed in the generator. |
| More runway after the finish for meeting friends, and a stop marshal | Runway, pad, stop boards and marshals added. |
| Distances should be halved: pace note distance calls and path distance calculations. Remember for future chats | Done and saved to memory. The two length figures still disagree (9.05 km and 11.1 km). |
| Vegetation is often floating; scan the entire road | Every card scanned and reseated; repeated after each terrain change. |
| The guardrail looks primitive and unlike the real thing; wish it had textures | Beam shape rebuilt. Texture open. |
| Will the road and terrain have textures? | Not yet. Planned as the next pass. |
| Fully build everything | Not achieved in that session. |

## Junctions and honesty

| Criticism or advice | What was done |
| --- | --- |
| Are any junctions missing? | All of them were: the stage had been generated as one ribbon. The real route has 34 side roads. |
| The first junction fix "feels a little lazy"; "did you really watch the video?" | Fair on both counts. The first fix was slabs laid on top of the terrain, and the onboard had only been sampled at nine frames. Junctions were rebuilt into the terrain (25 of 34). The video still had not been watched through. |
| Adjust the terrain accordingly | Side roads now share vertices with the road and ground. |
| Leave space or proper terrain for buildings, farmland and signs | 170 flat building pads, terraced farmland, and a flat verge for signs. Pad positions are map guesses. |
| Do not forget the floating vegetation | Rescanned after the terrain change: 17 undergrowth cards fixed or removed, no trees floating. |

## Patterns worth keeping in mind

- **Check against the real thing before building.** The two sharpest criticisms (lazy junctions, the unwatched video) came from building from map data and presenting it as finished.
- **Collision must be exact near the road.** Only invisible triangle parts; never automatic mesh collision.
- **Fix things in the generator, not on top.** Gutters and junctions only came right once they were part of the terrain build.
- **After any terrain change, rescan vegetation.** Floating vegetation came back each time the ground moved.
- **Small bumps matter more than triangle count.** Smoothness on the driven surface comes first; low triangle counts are wanted only where they do not cost smoothness.
- **Every stage needs its surroundings:** paddock and queue before the start, runway and stop marshal after the finish, split markers, junctions.
- **Pace notes:** move bricks, not code; consecutive slow corners are never called early; distances are halved.

## Still open at the end of that session

- Watching the onboard properly.
- Textures for road, terrain and guardrail; white lines.
- Correct plant species.
- Buildings, signs with real wording, curve mirrors, paddies, retaining walls.
- Spectators, tape, service-area dressing, junction arrow boards and marshals.
- Rivers and the 12 bridges; gutter covers at junction mouths.
- The remaining 9 junctions.
