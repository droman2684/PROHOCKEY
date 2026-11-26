# Open questions

## Q-H01: Does logic run every frame?
Status: RESOLVED (2026-11-26)
Conclusion: The rate is variable. It runs every frame when light and drops to 4 of 5 frames under load; steps are time-scaled (double step after a skip). Game logic runs in the main loop paced by the VBlank counter `$FFB03E`.
Evidence: r2 slot 3 frames 340-372 vs slot 4 frames 1100-1160; code at `$1727E`.
Confidence: CONFIRMED

## Q-H02: Is the puck 3D?
Status: RESOLVED
Conclusion: Yes. Z at record `+18`, VelZ at `+2C`, gravity ≈30 ft/s², bounces off the ice.
Evidence: r3 frames 1625-1661, 380-406.
Confidence: CONFIRMED

## Q-H03: How is the pass receiver chosen?
Status: OPEN
Evidence: Pass releases are 14-17k speed. Direction relative to stick vs. teammates not yet analyzed.
Next experiment: Human-play recording (`nhl94_record_human.lua`) with deliberate passes; for each release compare the release vector with the stick direction and each teammate's bearing.
Confidence: UNKNOWN

## Q-H04: What decides a goalie save?
Status: OPEN
Evidence: Only 2 shots on goal so far (r4). One goalie touch reversed the puck at |v| 14.6k → (804, 3463).
Next experiment: Human-play session of 20+ shots. Then a static trace: write-watchpoint on puck VelX/VelY (`$B772`/`$B774`) in Exodus during a save to find the save routine.
Confidence: UNKNOWN

## Q-H05: What is the one-timer window?
Status: OPEN. Next: human-play passes followed by an immediate C.

## Q-H06: What scale converts ROM units to feet?
Status: RESOLVED
Conclusion: ≈3.02 units per foot. Skater X limits ±128.7 → 85 ft wide; nets (goal lines) at Y ±268 → 178 ft apart.
Confidence: HIGH

## Q-H07: Rink orientation for our game
Status: OPEN (user decision D1). NHL '94 scrolls vertically (+Y up-screen).

## Q-H08: Turning / steering rate at speed
Status: OPEN. Next: human holds a direction at full speed, then a 90° and a 180° stick change, at least 5 times each.

## Q-H09: How do ratings change speed and acceleration?
Status: OPEN
Evidence: Words at record `+4E..+5E` are constant per player and differ between slots (packed nibbles?).
Next experiment: Compare top speeds of several skaters in the human recordings against those words.

## Q-H10: Slap shot charge → speed
Status: OPEN. The bot saw 20.9k-24.7k release speeds, but its hold timing didn't map cleanly. Next: human recording, holding C for different lengths.

## Q-H11: Which variable holds the human-controlled skater?
Status: OPEN
Evidence: No variable found yet that tracks control switches; slot 4 was P1's skater for most of r2.
Next experiment: Human-play recording with frequent B switches on defense, then search for a word matching the stick-following slot.

## Q-H12: Body checks
Status: OPEN. Next: human checks (C on defense); measure contact distance, the victim's velocity change, and knockdown frames. Port football's `md95_tackle.py` method.

## Q-H13: Score, shots, penalty list, lines/fatigue addresses
Status: OPEN. Next: diff RAM across a goal and across a penalty in human recordings.
