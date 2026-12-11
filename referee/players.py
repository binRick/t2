"""AI players for Terminator 2. Every aim and trigger pull comes from a model reply; a broken or late reply means the
gun stays where it was and nothing is fired."""
import base64
import json
import re
import subprocess
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

SHOT_W, SHOT_H = 808, 510  # players see the 404x255 screen at 2x; aim is given in these pixels

RULES = """You are playing the 1991 arcade light-gun game Terminator 2: Judgment Day as {hero}.
{partner_line}
The game moves on by itself through the stage; you only aim and shoot. Shoot the machines: endoskeleton
Terminators, flying Hunter-Killers, tanks and their shots, so they cannot hurt you. Do NOT shoot humans (the
resistance soldiers and civilians): that costs you. When ENERGY reaches zero your game is over.
Your machine gun fires while "fire" is true; firing drains GUNPOWER, which refills when you stop.
"missile" launches one rocket (big damage, limited supply) at where you aim.
Every {frames} frames (about 0.2 seconds) the game pauses and you choose where your crosshair goes and whether to shoot.
The screenshot is {w}x{h} pixels: x from 0 (left) to {w} (right), y from 0 (top) to {h} (bottom). Your crosshair
is the {color} one.
Answer with ONLY one JSON object:
{{"aim": [x, y], "fire": true or false, "missile": true or false, "why": "one short sentence"}}"""


COLORS = {"Player 1": "blue", "Player 2": "red"}


def rules(hero: str, partner: str | None, frames: int) -> str:
    partner_line = (f"Your partner {partner} plays beside you on the same screen; you each have your own crosshair, "
                    "energy and score." if partner else "You are the only player.")
    return RULES.format(hero=hero, partner_line=partner_line, frames=frames, w=SHOT_W, h=SHOT_H,
                        color=COLORS.get(hero, "blue"))


@dataclass
class Answer:
    aim: list[int] | None   # [x, y] in screenshot pixels, or None to keep the last aim
    fire: bool
    missile: bool
    why: str
    raw: str
    seconds: float
    ok: bool
    error: str = ""


def parse(raw: str) -> tuple[list[int] | None, bool, bool, str, str]:
    """-> aim, fire, missile, why, error. Anything malformed means: keep the aim, hold fire."""
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        return None, False, False, "", "no JSON object"
    try:
        obj = json.loads(m.group(0))
    except ValueError as e:
        return None, False, False, "", f"bad JSON: {e}"
    why = str(obj.get("why", ""))[:200]
    aim = obj.get("aim")
    if not (isinstance(aim, list) and len(aim) == 2 and all(isinstance(v, (int, float)) for v in aim)):
        return None, False, False, why, f"bad aim: {aim!r}"
    fire, missile = obj.get("fire", False), obj.get("missile", False)
    if not isinstance(fire, bool) or not isinstance(missile, bool):
        return None, False, False, why, f"bad fire/missile: {fire!r} {missile!r}"
    aim = [max(0, min(SHOT_W - 1, round(aim[0]))), max(0, min(SHOT_H - 1, round(aim[1])))]
    return aim, fire, missile, why, ""


def observation(decision: int, facts: dict, history: list[dict]) -> str:
    lines = [f"Decision {decision}.", "Facts read from the game: " + json.dumps(facts, separators=(",", ":"))]
    if history:
        lines.append("Your recent choices (oldest first):")
        lines += [f"  #{h['decision']}: aim {h['aim']} fire={h['fire']} missile={h['missile']} - {h['why']}"
                  for h in history]
    return "\n".join(lines)


@dataclass
class Player:
    name: str               # e.g. "claude:claude-haiku-5-5" or "ollama:qwen3:4b"
    hero: str
    partner: str | None
    frames: int
    vision: bool = True
    timeout_s: float = 60.0
    history: list[dict] = field(default_factory=list)
    keep: int = 4
    effort: str = ""

    def label(self) -> str:
        return self.name.split(":", 1)[1]

    def decide(self, decision: int, screenshot: Path, facts: dict) -> Answer:
        t = time.monotonic()
        try:
            raw = self._ask(decision, screenshot, facts)
        except Exception as e:  # timeouts, HTTP errors: the player stands still this turn
            return Answer(None, False, False, "", "", time.monotonic() - t, False, f"{type(e).__name__}: {e}")
        aim, fire, missile, why, err = parse(raw)
        ans = Answer(aim, fire, missile, why, raw, time.monotonic() - t, not err, err)
        self.history = (self.history + [{"decision": decision, "aim": aim, "fire": fire, "missile": missile,
                                         "why": why}])[-self.keep:]
        return ans

    def _ask(self, decision, screenshot, facts) -> str:
        raise NotImplementedError


class ClaudePlayer(Player):
    """claude -p, one fresh call per decision (the recent-choice window gives it short memory)."""

    def _ask(self, decision, screenshot, facts):
        model = self.label()
        prompt = observation(decision, facts, self.history)
        if self.vision:
            prompt += f"\nThe current screen is the image file {Path(screenshot).absolute()} - Read it, then answer."
        # A bare game-playing session: only the Read tool, no MCP, skills, hooks or user/project settings, and the
        # game rules as the whole system prompt (cheap, and nothing else for the model to wander into).
        cmd = ["claude", "-p", prompt, "--model", model, "--output-format", "json",
               "--system-prompt", rules(self.hero, self.partner, self.frames),
               "--tools", "Read" if self.vision else "", "--strict-mcp-config", "--disable-slash-commands",
               "--setting-sources", "", "--no-session-persistence"]
        if self.effort:
            cmd += ["--effort", self.effort]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout_s,
                           cwd=str(Path(screenshot).parent))
        if p.returncode != 0:
            raise RuntimeError((p.stderr or p.stdout)[-300:])
        return json.loads(p.stdout).get("result", "")


class OllamaPlayer(Player):
    endpoint: str = "http://127.0.0.1:11434"

    def _ask(self, decision, screenshot, facts):
        msg = {"role": "user", "content": observation(decision, facts, self.history)}
        if self.vision:
            msg["images"] = [base64.b64encode(Path(screenshot).read_bytes()).decode()]
        body = {"model": self.label(), "stream": False, "think": False,
                "messages": [{"role": "system", "content": rules(self.hero, self.partner, self.frames)}, msg],
                "format": {"type": "object", "properties": {
                    "aim": {"type": "array", "items": {"type": "integer"}, "minItems": 2, "maxItems": 2},
                    "fire": {"type": "boolean"}, "missile": {"type": "boolean"},
                    "why": {"type": "string", "maxLength": 160}}, "required": ["aim", "fire", "missile", "why"]},
                "options": {"temperature": 0.2, "seed": 17, "num_ctx": 4096, "num_predict": 200}}
        req = urllib.request.Request(self.endpoint + "/api/chat", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout_s) as r:
            msg = json.loads(r.read())["message"]
        # some thinking builds (qwen3-vl) put the whole structured answer in "thinking" even with think=false
        return msg.get("content") or msg.get("thinking", "")


class DummyPlayer(Player):
    def _ask(self, decision, screenshot, facts):
        x = (decision * 37) % SHOT_W
        y = 200 + (decision * 53) % 240
        return json.dumps({"aim": [x, y], "fire": decision % 3 != 0, "missile": decision % 40 == 0, "why": "sweep"})


VISION_MODELS = {"qwen3-vl:4b", "gemma3:4b", "llava:7b"}


def make(spec: str, hero: str, partner: str | None, frames: int) -> Player | None:
    """spec: none | claude:<model> | ollama:<model>  (append @text to withhold the screenshot)."""
    if spec in ("none", ""):
        return None
    vision = not spec.endswith("@text")
    spec = spec.removesuffix("@text")
    kind = spec.split(":", 1)[0]
    if kind == "dummy":   # dummy:<seed> sweeps the screen firing (tests and smoke runs)
        return DummyPlayer(spec, hero, partner, frames)
    if kind == "claude":
        return ClaudePlayer(spec, hero, partner, frames, vision=vision, timeout_s=90, effort="low")
    if kind == "ollama":
        model = spec.split(":", 1)[1]
        return OllamaPlayer(spec, hero, partner, frames, vision=vision and model in VISION_MODELS, timeout_s=120)
    raise ValueError(f"unknown player spec {spec!r}")
