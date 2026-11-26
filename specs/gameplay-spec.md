# Gameplay spec v1 (draft)

The plain-English rules our hockey game is built from. It cites NHL '94 measurements where we have them (see `research/` and the other `specs/`) and marks **TBD** where research is still open. Our game uses original code, art, names and menus; NHL '94 informs only feel and timing.

## Rink
- 200 × 85 ft, rounded corners (radius TBD; NHL standard 28 ft). Origin at center ice, +Y toward the top goal.
- Goal lines 11 ft from the end boards (±89 ft). NHL '94 matches: nets at ±268 units ≈ ±89 ft.
- Orientation on screen: **user decision D1** (NHL '94 is vertical).

## Skaters
- 5 skaters + 1 goalie per side.
- Momentum skating (skating-spec.md): top speed ≈ 41.5 ft/s for an average skater, ~1 s to reach it, glide ×0.985 per frame, the stick-reverse brake sheds 70% in ~0.4 s, no direction snapping.
- Ratings scale top speed and acceleration (how: TBD, Q-H09).
- Human control: one skater at a time; switch to the nearest on defense; auto-switch to the puck carrier on offense (mechanism TBD, Q-H11).

## Puck
- Full 3D: gravity ≈ 30 ft/s², no air drag, ice bounce e≈0.55, constant ice friction (≈4 ft/s²).
- Boards: side e≈0.45, end ≈0.15, corners ≈0.65 (low confidence; refine).
- Carried 3-5 ft in front of the carrier.
- Passes ≈ 60-70 ft/s with slight lift. Wrist shots lifted, ≈ 50 ft/s (1 sample). Slap shots charge-scaled (TBD, Q-H10).
- Deflects off skaters/sticks within ~3 ft, losing about half its speed.

## Goalies
- Positioning and save model **TBD** (Q-H04). Needs human-play data or a code trace.

## Contact
- Body checks, stick checks, knockdowns: **TBD** (Q-H12).

## Game flow
- Periods: options 5 / 10 / 20 minutes (the NHL '94 defaults). The game clock runs **2.5× real time** (one clock second per 24 frames), so a "20-minute" period lasts 8 real minutes.
- Overtime period: 10 minutes (NHL '94).
- Penalty clock ticks at the same accelerated rate.
- Faceoff: the puck drops about 300 frames (5 s) after the faceoff screen appears in NHL '94. We'll make it snappier, around 1-2 s.
- Whistles: icing (seen), offsides, goalie freeze, puck out of play: rules TBD (R6.5).

## Not taken from NHL '94
Menus, team/player names, art, audio, presentation. These are all original to our game.
