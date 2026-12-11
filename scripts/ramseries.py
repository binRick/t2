"""Print facts every N frames from a state, with screenshots: python scripts/ramseries.py OUT STATE FRAMES [fire]"""
import sys; sys.path.insert(0, '.')
from pathlib import Path
from PIL import Image
from referee.mame import Mame, TRIGGER
from referee.t2_facts import facts
from referee.gun import to_raw
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
m = Mame(Path('roms/term2.zip')); m.load(Path(sys.argv[2]))
fire = len(sys.argv) > 4
for i in range(int(sys.argv[3]) // 60):
    m.run(60, TRIGGER if fire and i % 2 else 0, 0, to_raw(203, 150))
    print(m.frame_number, facts(m.ram()), flush=True)
    if i % 5 == 0: Image.fromarray(m.frame()).save(out / f'{i:04d}.png')
m.close()
