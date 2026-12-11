"""Render a tape to video: the replayed game (every frame, with game audio) plus each seat's model, inputs, stats and
stated reason. Normal game speed; model thinking time is removed (the game was paused while they decided).

uv run python -I scripts/render.py tapes/<id> [--short] [--from N] [--to N] [--out FILE]
  default: 1920x1080 (game on top, a panel per seat below)
  --short: 1080x1920 vertical for YouTube Shorts (panels above and below the game)
"""
import argparse, json, subprocess, sys, textwrap; sys.path.insert(0, '.')
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from referee.mame import Mame, CENTER
from referee.match import ROM, ram_hash, records, step

ap = argparse.ArgumentParser()
ap.add_argument('tape'); ap.add_argument('--short', action='store_true')
ap.add_argument('--from', dest='first', type=int, default=1); ap.add_argument('--to', type=int, default=0)
ap.add_argument('--out', default=''); ap.add_argument('--title', default='')
a = ap.parse_args()
tape = Path(a.tape)
meta = json.loads((tape / 'meta.json').read_text())
recs = records(tape)
F = meta['frames_per_decision']
last = a.to or recs[-1]['decision']
out = Path(a.out) if a.out else Path('renders') / f"{tape.name}{'-short' if a.short else ''}{'' if (a.first, a.to) == (1, 0) else f'-{a.first}-{last}'}.mp4"
out.parent.mkdir(parents=True, exist_ok=True)

HZ = 54.706840                             # term2 refresh rate (mame -listxml)
SF = '/System/Library/Fonts/SFNS.ttf'
font = lambda s: ImageFont.truetype(SF, s)
COL = [(70, 140, 255), (240, 70, 70)]      # P1 blue, P2 red (the game's own crosshair colours)
BG, CARD, DIM, TXT = (6, 8, 14), (16, 20, 32), (130, 140, 160), (238, 238, 238)
two = meta['p2'] != 'none'
seats = [meta['p1']] + ([meta['p2']] if two else [])

if a.short:
    W, H = 1080, 1920
    GS = 1080 / 404; GW, GH = 1080, round(255 * GS); GX, GY = 0, 620
    boxes = [(30, 60, 1050, 590), (30, GY + GH + 30, 1050, 1890)] if two else [(30, GY + GH + 30, 1050, 1890)]
    fs = dict(name=54, sub=32, stat=38, why=44, wrap=40, lines=6)
else:
    W, H = 1920, 1080
    GS = 3.0; GW, GH = 1212, 765; GX, GY = (W - GW) // 2, 20
    boxes = [(30, 800, 945, 1060), (975, 800, 1890, 1060)] if two else [(GX, 800, GX + GW, 1060)]
    fs = dict(name=40, sub=26, stat=30, why=30, wrap=52 if two else 72, lines=2)
F_ = {k: font(v) for k, v in fs.items() if k not in ('wrap', 'lines')}


def nice(spec):
    kind, model = spec.split(':', 1)
    return model.removesuffix('@text'), {'claude': 'Anthropic', 'ollama': 'local model', 'dummy': 'test dummy'}.get(kind, kind)


def panel(img, seat, rec):
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = boxes[seat]
    c = COL[seat]
    ans = rec['answers'][seat]
    st = rec['facts'][('Player 1', 'Player 2')[seat]]
    model, maker = nice(seats[seat])
    d.rounded_rectangle([x0, y0, x1, y1], 22, fill=CARD, outline=c, width=4)
    d.text((x0 + 28, y0 + 18), f'P{seat + 1}  {model}', font=F_['name'], fill=c)
    d.text((x1 - 28, y0 + 26), maker, font=F_['sub'], fill=DIM, anchor='ra')
    y = y0 + 18 + fs['name'] + 16
    if st.get('game_over'):
        d.text((x0 + 28, y), f"GAME OVER    score {st['score']:,}", font=F_['stat'], fill=(255, 90, 90))
    else:
        stats = f"score {st['score']:,}   energy {st['energy_percent']}%   gun {st['gunpower_percent']}%   rockets {st['missiles']}"
        d.text((x0 + 28, y), stats, font=F_['stat'], fill=TXT)
    y += fs['stat'] + 14
    tags = [('FIRE', ans and ans['fire']), ('ROCKET', ans and ans['missile'])]
    tx = x0 + 28
    for label, on in tags:
        w = d.textlength(label, font=F_['sub']) + 30
        d.rounded_rectangle([tx, y, tx + w, y + fs['sub'] + 14], 10, fill=c if on else (40, 46, 62))
        d.text((tx + w / 2, y + (fs['sub'] + 14) / 2), label, font=F_['sub'], fill=(0, 0, 0) if on else DIM, anchor='mm')
        tx += w + 14
    if ans:
        d.text((x1 - 28, y + 6), f"#{rec['decision']}  thought {ans['seconds']:.1f}s", font=F_['sub'], fill=DIM, anchor='ra')
    y += fs['sub'] + 30
    why = (ans or {}).get('why') or ('(no valid answer: gun held still)' if ans else '')
    lines = textwrap.wrap(f'"{why}"', fs['wrap'])
    if len(lines) > fs['lines']:
        lines = lines[:fs['lines']]; lines[-1] = lines[-1].rstrip('.,') + '…'
    for i, line in enumerate(lines):
        d.text((x0 + 28, y + i * (fs['why'] + 10)), line, font=F_['why'], fill=TXT)


def header(img, rec):
    """Solo Short: the top third holds the title and the run's progress."""
    d = ImageDraw.Draw(img)
    title = a.title or f'Can {nice(seats[0])[0]} survive Judgment Day?'
    for i, line in enumerate(textwrap.wrap(title.upper(), 22)[:3]):
        d.text((W / 2, 110 + i * 92), line, font=font(80), fill=(255, 255, 255), anchor='mm')
    secs = (rec['decision'] - 1) * F / HZ
    d.text((W / 2, 470), f"{secs:4.0f}s survived   ·   decision #{rec['decision']}", font=font(40), fill=DIM, anchor='mm')


wav = out.with_suffix('.wav')
m = Mame(ROM, wav=wav)
ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                       '-r', str(HZ), '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18',
                       str(out.with_suffix('.video.mp4'))], stdin=subprocess.PIPE)
skip_frames = 0
try:
    m.load(tape / 'start.sta')
    guns = [list(CENTER), list(CENTER)]
    for rec in recs:
        if rec['decision'] < a.first:
            guns = step(m, rec, guns, F); skip_frames += F; continue
        if rec['decision'] > last:
            break
        base = Image.new('RGB', (W, H), BG)
        for s in range(len(seats)):
            panel(base, s, rec)
        if a.short and not two:
            header(base, rec)
        def put(k, g1, g2):
            frame = base.copy()
            frame.paste(Image.fromarray(m.frame()).resize((GW, GH), Image.NEAREST), (GX, GY))
            ff.stdin.write(frame.tobytes())
        guns = step(m, rec, guns, F, put)
    ok = last != recs[-1]['decision'] or ram_hash(m.ram()) == meta.get('final_ram_sha1')
finally:
    m.close(); ff.stdin.close(); ff.wait()
# the wav holds every emulated frame from the load: cut the skipped lead-in 
subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', str(out.with_suffix('.video.mp4')),
                '-ss', f'{(skip_frames + 2) / HZ:.4f}', '-i', str(wav),
                '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', str(out)], check=True)
out.with_suffix('.video.mp4').unlink(); wav.unlink()
print('render', out, 'replay verified' if ok else 'REPLAY MISMATCH')
