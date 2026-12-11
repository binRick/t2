"""Boot term2 (fresh CMOS), calibrate both guns, coin up and start; screenshots along the way."""
import sys; sys.path.insert(0, '.')
from pathlib import Path
from PIL import Image
from referee.mame import Mame, COIN, START, TRIGGER
out = Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
m = Mame(Path('roms/term2.zip'))
def shot(tag): Image.fromarray(m.frame()).save(out / f'{m.frame_number:06d}_{tag}.png'); print(tag, m.frame_number, flush=True)
m.run(3000)
m.run(10, TRIGGER); m.run(120)
CAL = [(255, 0), (128, 128), (0, 255)]   # raw values: the board reads X inverted
for p in (1, 2):
    for g in CAL:
        if p == 1: m.run(30, 0, 0, g); m.run(10, TRIGGER, 0, g); m.run(60, 0, 0, g)
        else: m.run(30, 0, 0, (128,128), g); m.run(10, 0, TRIGGER, (128,128), g); m.run(60, 0, 0, (128,128), g)
        shot(f'cal{p}')
for i in range(6): m.run(300); shot('attract')
m.run(6, COIN); m.run(60); m.run(6, COIN); m.run(60); shot('coins')
m.run(6, START); m.run(60); shot('start')
for i in range(8): m.run(150, TRIGGER, 0, (128, 128)); shot(f'play{i}')
m.close()
