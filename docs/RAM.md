# Terminator 2 (term2, rev LA4) — RAM and inputs

## Reading RAM
The main CPU is a TMS34010, whose addresses are **bit** addresses. `bridge.lua` dumps work RAM
0x1000000–0x10fffff with `read_range(..., 8, 8)`: 128 KB, byte *k* at bit address 0x1000000 + 8·k, words little-endian.

## Per-player block (stride 0x5b0 bits; P1 0x10a2340, P2 0x10a28f0)
| Offset | Field | Notes |
|---|---|---|
| +0x000 | score (u32) | matched the HUD: 0, 250, 500, 1650 (P1); 250, 550, 6050 (P2) |
| +0x0c0 | energy (s16) | 100 full; −1 for a moment at death, then 0; 0 for an unseated player |
| +0x0d0 | gun power (u16) | 220 full; drains while firing, refills when not |
| +0x0e0 | missiles (u16) | 25 at start; −1 per BOMB press |

Found with `scripts/ramscan.py` (scripted fire/bomb phases, RAM every 6 frames) and checked over a 7,200-frame
idle run with `scripts/ramseries.py` (energy 100 → 0, score unchanged after death).

## Inputs
| MAME field | Use |
|---|---|
| P1/P2 Trigger | machine gun (hold = auto fire) |
| P1/P2 Bomb | missile |
| AD Stick X / Y (P1), AD Stick X 2 / Y 2 (P2) | gun position, 0–255 |

After the calibration in `scripts/make-states.py` (raw (255,0), (128,128), (0,255) for the three targets),
the measured mapping (`scripts/gunmap.py`) is: raw (128,128) → pixel (203,129); +1 raw on the X axis = 1.5625 px
**left**; +1 raw on the Y axis = 1 px down. See `referee/gun.py`.

The screen is 404×255 at 54.7068 Hz. MAME's raw bitmap is mirrored (the driver sets flipx); `Mame.frame()` un-mirrors it.

## Start states
- `states/attract.sta`: fresh CMOS (the "factory settings restored" boot), guns calibrated.
- `states/1p.sta`, `states/2p.sta`: credits in, start pressed, story text skipped by a trigger pulled at the
  top-left corner (so nothing is shot), first frames of stage 1.
