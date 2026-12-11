import json

from referee import players as P
from referee.gun import to_px, to_raw
from referee.match import schedule
from referee.mame import TRIGGER, BOMB


def test_gun_round_trip():
    for x, y in [(203, 129), (10, 20), (390, 240), (100, 200)]:
        px, py = to_px(*to_raw(x, y))
        assert abs(px - x) <= 1 and abs(py - y) <= 1


def test_gun_clamps():
    assert to_raw(-50, -50) == (255, 0)
    assert to_raw(1000, 1000) == (0, 255)


def test_parse_good_and_clamped():
    aim, fire, missile, why, err = P.parse('ok {"aim": [900, -4], "fire": true, "missile": false, "why": "hk"}')
    assert err == "" and aim == [P.SHOT_W - 1, 0] and fire and not missile and why == "hk"


def test_parse_bad_means_hold():
    for raw in ["nothing", '{"aim": "left", "fire": true, "missile": false}', '{"aim": [1,2], "fire": "yes"}']:
        aim, fire, missile, _, err = P.parse(raw)
        assert err and aim is None and not fire and not missile


def test_schedule_glides_then_holds_and_one_missile():
    s = schedule((100, 100), (140, 60), True, True, 12)
    assert len(s) == 12
    assert s[0][1] == (110, 90) and s[3][1] == (140, 60) and s[11][1] == (140, 60)
    assert all(b & TRIGGER for b, _ in s)
    assert [bool(b & BOMB) for b, _ in s] == [True] * 4 + [False] * 8
