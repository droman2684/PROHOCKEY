# Puck spec (v1, from NHL '94 measurements)

Source: recording r3 (P1 driving with button schedule), reproduced by
`python tools/genesis/nhl94_ram.py puck research/recordings/r3/ram.bin`. Units as in skating-spec.md (≈3.02 units/ft, velocity/3930 = units per frame).

## Physics

| Property | Measured | Real units | Confidence |
|---|---|---|---|
| Puck is **3D** (X, Y, Z) | Z field `+18`, VelZ `+2C` | resolves Q-H02 | CONFIRMED |
| Gravity in flight | VelZ drops ≈ 99 per frame | ≈ **30 ft/s²** (near real g) | HIGH |
| Air drag | none: horizontal velocity is constant in flight (`-14890, 1021` unchanged over 36 frames) | | HIGH |
| Ice friction | **constant deceleration**, not proportional: 11.9/frame at |v|≈1,000, 13.7/frame at ≈8,700 | ≈ 4 ft/s² | LIKELY (2 samples) |
| Bounce off the ice | VelZ -2002 → +1103 | restitution ≈ 0.55 | LIKELY (2 samples) |
| Side board | normal 10708 → -4580 (e≈0.43); tangential -10706 → -7722 (keeps ≈0.72) | | LIKELY (1 sample) |
| End board (behind net) | normal 4263 → -427 (e≈0.1); tangential kept ≈1.0 | "dead" end boards | SPECULATIVE (1 sample) |
| Corner board | |v| 15208 → 9707 (≈0.64), redirected along the curve | | SPECULATIVE (1 sample) |
| Player/stick deflection | sudden direction change with |v| dropping ~50% when passing within ~10 units of a skater | | LIKELY |

## Releases

| Action | Release speed |v| | VelZ at release | Confidence |
|---|---|---|---|
| Pass (B; P1 or CPU) | **14,200-16,900** (≈ 60-70 ft/s) | 600-3,500 (slight lift / saucer) | HIGH (8 samples) |
| Wrist shot (C tap) | 11,400 in one clean sample; lifted (VelZ 5,838 → peak about 40 units high) | | SPECULATIVE (1 sample) |
| Slap shot (C held) | bot samples reached 20,900-24,700, but timing is unclear | | SPECULATIVE; needs human-play data (Q-H05, Q-H10) |
| Carry | puck rides 8-16 units from the carrier at the carrier's speed | | HIGH |

## Proposal for our engine

```text
puck.z, puck.vz with gravity 30 ft/s^2; bounce off ice e=0.55; settle when |vz| small
on ice:   speed -= ICE_FRICTION (≈4 ft/s^2 equivalent) per tick, never below 0
boards:   reflect normal component * e_board (side 0.45, end 0.15, corner 0.65); tangential * 0.75
pass:     ~65 ft/s, small lift;   wrist: ~50 ft/s, lifted;   slap: charge-scaled, up to ~100 ft/s (verify)
```
