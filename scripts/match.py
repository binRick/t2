"""uv run python -I scripts/match.py --p1 claude:claude-haiku-5-5 --p2 claude:claude-sonnet-5-5 --decisions 300"""
import argparse, sys; sys.path.insert(0, '.')
from pathlib import Path
from referee.match import run_match, replay
ap = argparse.ArgumentParser()
ap.add_argument('--p1', required=True); ap.add_argument('--p2', default='none')
ap.add_argument('--decisions', type=int, default=300); ap.add_argument('--frames', type=int, default=12)
ap.add_argument('--tag', default='')
a = ap.parse_args()
tape = run_match(a.p1, a.p2, decisions=a.decisions, frames=a.frames, tag=a.tag, log=lambda s: print(s, flush=True))
print('tape', tape)
print('replay verified:', replay(tape))
