"""Record RAM every 6 frames from states/1p.sta through scripted phases; npz + screenshots for analysis."""
import sys; sys.path.insert(0, '.')
from pathlib import Path
import numpy as np
from PIL import Image
from referee.mame import Mame, TRIGGER, BOMB
from referee.gun import to_raw
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
m = Mame(Path('roms/term2.zip'))
m.load(Path(sys.argv[2] if len(sys.argv) > 2 else 'states/1p.sta'))
SEAT = int(sys.argv[3]) if len(sys.argv) > 3 else 1
rams, tags = [], []
def rec(tag):
    rams.append(np.frombuffer(m.ram(), dtype=np.uint8)); tags.append(tag)
    if len(tags) % 10 == 0: Image.fromarray(m.frame()).save(out / f'{len(tags):04d}_{tag}.png')
phases = [('idle', 0, (203,129), 60), ('fire', TRIGGER, (143,185), 300), ('idle2', 0, (203,129), 60)]
for i in range(3):
    phases += [(f'bomb{i}', BOMB, (200,180), 6), (f'after{i}', 0, (200,180), 90)]
phases += [('idle3', 0, (203,129), 1200)]
for name, mask, aim, n in phases:
    for i in range(max(1, n // 6)):
        m.run(min(6, n), *( (mask, 0, to_raw(*aim)) if SEAT == 1 else (0, mask, to_raw(203,129), to_raw(*aim)) )); rec(name)
np.savez(out / 'scan.npz', rams=np.array(rams), tags=np.array(tags))
m.close()
