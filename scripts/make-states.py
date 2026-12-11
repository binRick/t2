"""Write the start states.

states/attract.sta : fresh CMOS, both guns calibrated, attract mode
states/1p.sta      : one credit, P1 started, first frames of the first stage
states/2p.sta      : two credits, P1 and P2 started
"""
import sys; sys.path.insert(0, '.')
import shutil
from pathlib import Path
from PIL import Image
from referee.mame import Mame, COIN, START, TRIGGER, CENTER
ROM = Path('roms/term2.zip')
Path('states').mkdir(exist_ok=True)
CAL = [(255, 0), (128, 128), (0, 255)]  # raw gun values for the upper-left, centre and lower-right targets


def playing(img) -> bool:
    """The yellow ENERGY bar at the left edge is drawn only during play."""
    bar = img[130:250, 0:8].astype(int)
    return int(((bar[..., 0] > 180) & (bar[..., 1] > 180) & (bar[..., 2] < 90)).sum()) > 40


def keep(m, name):
    shutil.copy(m.save(name), Path('states') / f'{name}.sta')
    Image.fromarray(m.frame()).save(Path('states') / f'{name}.png')
    print(name, 'frame', m.frame_number, flush=True)


m = Mame(ROM)
m.run(3000)
m.run(10, TRIGGER); m.run(120)                 # "errors detected (fresh CMOS) -- any button to continue"
for g in CAL:
    m.run(30, 0, 0, g); m.run(10, TRIGGER, 0, g); m.run(60, 0, 0, g)
for g in CAL:
    m.run(30, 0, 0, CENTER, g); m.run(10, 0, TRIGGER, CENTER, g); m.run(60, 0, 0, CENTER, g)
m.run(600)
keep(m, 'attract')
m.close()

for name, players in (('1p', 1), ('2p', 2)):
    m = Mame(ROM)
    m.load(Path('states/attract.sta'))
    for _ in range(players):
        m.run(6, COIN); m.run(90)
    m.run(10, START); m.run(30)
    if players == 2:
        m.run(10, 0, START); m.run(30)
    m.run(60)
    for _ in range(40):                          # the trigger skips the story text; stop once the energy bar is up
        if playing(m.frame()):
            break
        m.run(10, TRIGGER, TRIGGER, (255, 0), (255, 0)); m.run(30)  # aimed at the top-left corner, so nothing is shot
    else:
        raise SystemExit(f'{name}: never reached play')
    m.run(30)
    keep(m, name)
    m.close()
