# 🤖 T2 AI: JUDGMENT DAY

Language models play the 1991 Midway light-gun arcade game *Terminator 2: Judgment Day*. No human on the gun.

Every 12 frames (about 0.22 s) the game freezes. Each player gets the same screenshot and the same facts read from
game RAM, and answers with **where to aim**, **whether to hold the trigger**, **whether to launch a rocket**, and
one sentence about why. The referee records everything to a tape that replays frame-exact and renders to 1080p
video and vertical Shorts, with each model's reason beside the game.

## Watch

| | |
|---|---|
| [**Claude Haiku and Claude Sonnet play T2 together**](https://youtu.be/jEL5ICQ6A9Q) | co-op, 400 decisions: Sonnet guarded, Haiku hunted; both survived |
| [Can Claude Haiku survive Judgment Day?](https://youtu.be/c6gOHejmEMA) | Short: solo, 57 s, 17,200 points; no rocket until it was nearly dead |
| [Sonnet guarded. Haiku hunted.](https://youtu.be/g41uPIVkBsw) | Short: the co-op game's last 260 decisions |
| [**Claude Haiku and Claude Sonnet play a full game of T2**](https://youtu.be/yKhMagSmIa4) | co-op with no cap, 812 decisions until both were out: Sonnet 201,500, Haiku 89,250 |
| [Sonnet scored double. Haiku outlived it.](https://youtu.be/j59CMvd2q6Q) | Short: the full game's last 260 decisions; Sonnet goes down at #764 |
| [**Claude Opus and Claude Sonnet play a full game of T2**](https://youtu.be/mmej7Qs31ok) | co-op with no cap, 1,550 decisions: Sonnet 466,200 and outlasted Opus, 203,300 |
| [Claude Opus at 1% energy still grabbed the bonus](https://youtu.be/ytrCzw4nSoc) | Short: decisions 1000-1259; Opus takes a 100,000 bonus at 1% energy, goes down at #1113 |

Results and notes: [`docs/PLAN.md`](docs/PLAN.md).

## Players

| Seat spec | What plays |
|---|---|
| `claude:<model>` | `claude -p` on the subscription, low effort, only the Read tool (to look at the screenshot) |
| `ollama:<model>` | a local model through Ollama; vision models get the screenshot, text models get facts only |
| `dummy:<n>` | sweeps the screen firing (tests) |
| `none` | empty seat (1-player game) |

One answer: `{"aim": [x, y], "fire": true, "missile": false, "why": "..."}` in the 808×510 screenshot's pixels.
The crosshair slides to the new aim over 4 frames; `fire` holds the trigger for all 12 (auto fire, drains gun power);
`missile` presses the rocket button for 4 frames (one rocket). A broken or late answer holds the gun still and doesn't fire.

## Run it

```sh
uv sync
uv run python -I scripts/make-states.py                       # calibrate the guns; states/{attract,1p,2p}.sta
uv run python -I scripts/match.py --p1 claude:claude-haiku-5-5 --decisions 300 --tag haiku-solo
uv run python -I scripts/match.py --p1 claude:claude-haiku-5-5 --p2 claude:claude-sonnet-5-5 --tag haiku-sonnet
uv run python -I scripts/render.py tapes/<id>                  # renders/<id>.mp4, 1920x1080
uv run python -I scripts/render.py tapes/<id> --short --from 40 --to 140   # 1080x1920 Short of decisions 40-140
uv run pytest
```

Needs the `mame` binary (Homebrew) and the *term2* MAME set (rev LA4) at `roms/term2.zip` (bring your own ROM).

## How it works

- `referee/mame.py` + `referee/bridge.lua`: standalone MAME in lockstep, driven over stdin by a Lua autoboot script
  (the same bridge as Toobin', with light-gun axes).
- `referee/gun.py`: screen pixel ↔ raw gun value, measured after calibration.
- `referee/t2_facts.py`: RAM map (score, energy, gun power, missiles per player). See `docs/RAM.md`.
- `referee/match.py`: the decision loop, input schedule, tape and replay check.
- `referee/players.py`: Claude, Ollama and dummy players; the rules prompt is in this file and recorded in every tape.
- `scripts/render.py`: replays a tape through MAME (with `-wavwrite` game audio) and draws the panels.
