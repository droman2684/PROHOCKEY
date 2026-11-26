# Skating spec (v1, from NHL '94 measurements)

Behavioral numbers for **our** engine, derived from measurements, not code. Source: recording r2 (controlled skater = slot 4), reproduced with
`python tools/genesis/nhl94_ram.py skating research/recordings/r2/ram.bin`.

## Units

| Quantity | NHL '94 | Our engine |
|---|---|---|
| Position | 16.16 fixed point, rink X ±128.7, nets at Y ±268 | **feet**, origin at center ice, +Y toward the top net |
| Scale | **≈3.02 units per foot** (85 ft width = 257 units; goal lines 178 ft apart = 536 units) | HIGH CONFIDENCE |
| Velocity word | ≈3930 units = 1 position unit per frame | convert: ft/s = v / 3930 / 3.02 × 60 |

## Measured behavior (one average skater; ratings not yet separated)

| Property | Measured | In ft/s or frames | Confidence |
|---|---|---|---|
| Top speed (stick held) | |v| ≈ 8,200 | **≈41.5 ft/s** (2.09 units/frame) | HIGH |
| Acceleration from rest | 301 → 7,961 in 60 frames; gains shrink as speed rises (6-frame gains 1131, 1028, 936, 850 … 483) | ~1 s to 95% of top speed | HIGH |
| Accel model that fits | per frame: v += 202 − 0.0164·v (approaches ~12,800), **capped at top speed** | ≈61 ft/s² from rest, falling as speed rises | LIKELY |
| Braking (stick reversed) | 7,864 → 2,329 in 24 frames (6-frame drops 1635, 1424, 1297, 1179) | ≈0.4 s to shed 70% | HIGH |
| Brake model that fits | per frame: v −= 143 + 0.019·v | | LIKELY |
| **Glide (no stick)** | ×0.985 per frame (slot 4: 0.9848; slot 3: 0.987) | half-life ≈ 45 frames; full speed to a crawl in about 2-2.5 s | HIGH |
| Turning | the direction never snaps; velocity rotates over several frames (example: 90° change took 20+ frames at speed) | | LIKELY. Exact steer rate is OPEN (Q-H08) |
| Facings | 8 stick directions in; sprite facings not yet counted | | OPEN |
| Speed burst (A) | not yet isolated | | OPEN |
| Sim cadence | variable: every frame when light, 4/5 when busy; steps are time-scaled | | CONFIRMED |

## Rules for our engine (proposal)

```text
each 60 Hz tick, for a skater with stick direction s (unit vector or none):
  if s:   v_along_s += ACCEL_THRUST - ACCEL_DRAG * |v|        # 202, 0.0164 in NHL'94 units
          perpendicular component decays (turning arc)          # rate = OPEN (Q-H08)
          if stick opposes velocity: brake = BRAKE_THRUST + BRAKE_DRAG*|v|   # 143, 0.019
          clamp |v| <= top_speed(rating)                        # ~41.5 ft/s average
  else:   v *= GLIDE                                            # 0.985
```

Ratings will scale `top_speed` and `ACCEL_THRUST` (Q-H09: how NHL '94 does it).
This maps onto football's `Player._drive_momentum` with much lower friction. Football glides at 0.88/frame; hockey needs 0.985, and CPU skaters glide too.
