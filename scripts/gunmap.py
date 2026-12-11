"""Measure where the P1 crosshair lands for raw gun values (from states/2p.sta, no firing)."""
import sys; sys.path.insert(0, '.')
from pathlib import Path
import numpy as np
from referee.mame import Mame
m = Mame(Path('roms/term2.zip'))
m.load(Path('states/1p.sta'))
img = m.frame()
ys, xs = np.nonzero((img[..., 2] > 200) & (img[..., 0] < 100) & (img[..., 1] < 140))
print('blue px', len(xs))
for rx, ry in [(128,128),(255,0),(0,255),(250,10),(5,245),(200,60),(60,200),(240,128),(16,128),(128,16),(128,240),(192,128),(64,128),(128,64),(128,192)]:
    m.run(12, 0, 0, (rx, ry))
    img = m.frame()[20:240]
    mask = (img[..., 0] == 0) & (img[..., 1] == 99) & (img[..., 2] == 255)
    mask[:, :10] = False; mask[:, 395:] = False
    ys, xs = np.nonzero(mask)
    print(rx, ry, '->', (round(xs.mean(),1), round(ys.mean()+20,1)) if len(xs) else None, len(xs), (xs.min(), xs.max()) if len(xs) else '')
m.close()
