"""Screen pixels <-> raw light-gun values for the calibrated term2 guns (measured with scripts/gunmap.py).

The game screen is 404 x 255. Raw axis 1 ("AD Stick X") moves the crosshair left-right, reversed; raw axis 2 moves it up-down.
Measured: raw (128,128) -> pixel (203,129); one raw step = 1.5625 px across, 1 px down.
"""
W, H = 404, 255


def to_raw(x: float, y: float) -> tuple[int, int]:
    rx = round(128 + (203 - x) / 1.5625)
    ry = round(y - 1)
    return max(0, min(255, rx)), max(0, min(255, ry))


def to_px(rx: int, ry: int) -> tuple[float, float]:
    return 203 - (rx - 128) * 1.5625, ry + 1
