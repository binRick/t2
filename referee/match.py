"""Run one Terminator 2 match: every N frames both seats see the same screen and facts and choose aim + trigger.

Tape (tapes/<id>/): meta.json, start.sta, decisions.jsonl (one line per decision with both answers and the exact
inputs applied), shots/<n>.png (what the players saw, 2x). replay() re-runs the inputs and checks the final RAM hash.
"""
import hashlib
import json
import shutil
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from PIL import Image

from referee import players as P
from referee.gun import to_raw
from referee.mame import Mame, TRIGGER, BOMB, CENTER
from referee.t2_facts import facts as raw_facts, ENERGY_FULL, GUNPOWER_FULL

ROM = Path("roms/term2.zip")
HEROES = ("Player 1", "Player 2")
GLIDE = 4      # frames the crosshair takes to slide to a new aim (a real gun is moved, not teleported)
MISSILE = 4    # frames the missile button is held: one rocket


def schedule(prev: tuple[int, int], target: tuple[int, int], fire: bool, missile: bool, frames: int):
    """Per-frame (buttons, raw gun) for one seat over one decision. Deterministic: replay and render reuse it."""
    out = []
    for k in range(frames):
        t = min(1.0, (k + 1) / GLIDE)
        gun = (round(prev[0] + (target[0] - prev[0]) * t), round(prev[1] + (target[1] - prev[1]) * t))
        out.append(((TRIGGER if fire else 0) | (BOMB if missile and k < MISSILE else 0), gun))
    return out


def seat_facts(p: dict) -> dict:
    if p["out"]:
        return {"game_over": True, "score": p["score"]}
    return {"score": p["score"], "energy_percent": round(100 * p["energy"] / ENERGY_FULL),
            "gunpower_percent": round(100 * p["gunpower"] / GUNPOWER_FULL), "missiles": p["missiles"]}


def player_facts(raw: dict, two: bool) -> dict:
    f = {"Player 1": seat_facts(raw["p1"])}
    if two:
        f["Player 2"] = seat_facts(raw["p2"])
    return f


def game_over(raw: dict, two: bool) -> bool:
    return raw["p1"]["out"] and (raw["p2"]["out"] or not two)


def ram_hash(ram: bytes) -> str:
    return hashlib.sha1(ram).hexdigest()


def target_raw(ans, prev):
    if ans is None or ans["aim"] is None:
        return prev
    return to_raw(ans["aim"][0] * 404 / P.SHOT_W, ans["aim"][1] * 255 / P.SHOT_H)


def step(m: Mame, rec: dict, guns: list, frames: int, on_frame=None) -> list:
    """Apply one recorded decision frame by frame; returns the new gun positions."""
    plans = []
    for s, a in enumerate(rec["answers"]):
        tgt = tuple(rec["targets"][s])
        plans.append(schedule(tuple(guns[s]), tgt, bool(a and a["fire"]), bool(a and a["missile"]), frames))
    for k in range(frames):
        (b1, g1), (b2, g2) = plans[0][k], plans[1][k]
        m.run(1, b1, b2, g1, g2)
        if on_frame:
            on_frame(k, g1, g2)
    return [list(rec["targets"][0]), list(rec["targets"][1])]


def run_match(p1: str, p2: str, *, decisions: int = 300, frames: int = 12, tapes: Path = Path("tapes"),
              tag: str = "", log=print) -> Path:
    two = p2 != "none"
    start = Path("states") / ("2p.sta" if two else "1p.sta")
    mid = datetime.now().strftime("%Y%m%d-%H%M%S") + (f"-{tag}" if tag else "")
    tape = tapes / mid
    (tape / "shots").mkdir(parents=True)
    shutil.copy(start, tape / "start.sta")
    seats = [P.make(p1, HEROES[0], HEROES[1] if two else None, frames),
             P.make(p2, HEROES[1], HEROES[0], frames) if two else None]
    meta = {"id": mid, "p1": p1, "p2": p2, "frames_per_decision": frames, "max_decisions": decisions,
            "glide": GLIDE, "missile_frames": MISSILE,
            "start_state": str(start), "start_sha1": hashlib.sha1(start.read_bytes()).hexdigest(),
            "prompt_p1": P.rules(HEROES[0], HEROES[1] if two else None, frames),
            "prompt_p2": P.rules(HEROES[1], HEROES[0], frames) if two else None, "started": time.time()}
    (tape / "meta.json").write_text(json.dumps(meta, indent=2))
    m = Mame(ROM)
    m.load(start)
    pool = ThreadPoolExecutor(2)
    out = (tape / "decisions.jsonl").open("w")
    guns = [list(CENTER), list(CENTER)]
    n = 0
    try:
        for n in range(1, decisions + 1):
            shot = tape / "shots" / f"{n:04d}.png"
            Image.fromarray(m.frame()).resize((P.SHOT_W, P.SHOT_H), Image.NEAREST).save(shot)
            raw = raw_facts(m.ram())
            if game_over(raw, two):
                log("game over"); n -= 1; break
            facts = player_facts(raw, two)
            futs = [pool.submit(s.decide, n, shot, facts) if s else None for s in seats]
            answers = [f.result() if f else None for f in futs]
            ad = [a.__dict__ if a else None for a in answers]
            rec = {"decision": n, "frame": m.frame_number, "facts": facts, "raw": raw, "answers": ad,
                   "from": [list(g) for g in guns], "targets": [list(target_raw(a, tuple(g))) for a, g in zip(ad, guns)]}
            guns = step(m, rec, guns, frames)
            out.write(json.dumps(rec) + "\n"); out.flush()
            log(f"#{n:3d} " + " | ".join(
                f"{s.label()}: aim {a.aim} {'FIRE' if a.fire else '-'}{' MISSILE' if a.missile else ''} ({a.seconds:.1f}s)"
                f"{'' if a.ok else ' !' + a.error[:40]} {a.why[:60]}"
                for s, a in zip(seats, answers) if s) + f"  {facts}")
        meta.update(ended=time.time(), decisions=n, final_ram_sha1=ram_hash(m.ram()), final_frame=m.frame_number,
                    final=raw_facts(m.ram()))
        (tape / "meta.json").write_text(json.dumps(meta, indent=2))
    except BaseException as e:
        (tape / "error.txt").write_text(f"{type(e).__name__}: {e}")
        raise
    finally:
        out.close(); m.close(); pool.shutdown()
    return tape


def records(tape: Path) -> list[dict]:
    return [json.loads(line) for line in (tape / "decisions.jsonl").open()]


def replay(tape: Path) -> bool:
    """Re-run the recorded inputs from start.sta; True when the final RAM matches the tape exactly."""
    meta = json.loads((tape / "meta.json").read_text())
    m = Mame(ROM)
    try:
        m.load(tape / "start.sta")
        guns = [list(CENTER), list(CENTER)]
        for rec in records(tape):
            guns = step(m, rec, guns, meta["frames_per_decision"])
        return ram_hash(m.ram()) == meta.get("final_ram_sha1")
    finally:
        m.close()
