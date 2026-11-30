#!/usr/bin/env python3
"""Render the short looping preview clips shown on the home page.

    python3 scripts/render_previews.py

Each clip comes from footage or a recording already in public/, never from
new simulation. P1 and P4 are cut from the real-robot videos (the MBot and the
RX200 arm), P3 from public/videos/p3-rickroll.mp4, and P2 replays the
/joint_states in public/data/p2-pendularm.json (its forward kinematics only
turns joint angles into link positions, as the page does). Needs Pillow and
ffmpeg.

Output: public/previews/<project>.mp4 (800 x 500, silent H.264) and a .jpg
poster frame for each.
"""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "public" / "data"
OUT = ROOT / "public" / "previews"
W, H, FPS, SS = 800, 500, 30, 2  # SS: supersampling factor for smooth edges

STAGE = (16, 21, 29)
MUTED = (141, 151, 168)
TEXT = (201, 209, 221)
MAIZE = (255, 203, 5)
GREEN = (76, 194, 122)
RED = (209, 73, 91)
LINKS = [(255, 203, 5), (92, 200, 255), (255, 123, 114)]


def font(size: int) -> ImageFont.ImageFont:
    for name in ("/System/Library/Fonts/SFNSMono.ttf", "/System/Library/Fonts/Menlo.ttc"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default()


class Encoder:
    """Pipe RGB frames to ffmpeg; keep one frame as the poster."""

    def __init__(self, name: str, poster_at: int) -> None:
        OUT.mkdir(parents=True, exist_ok=True)
        self.name, self.poster_at, self.count = name, poster_at, 0
        self.proc = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
             "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "27",
             "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(OUT / f"{name}.mp4")],
            stdin=subprocess.PIPE)

    def add(self, big: Image.Image) -> None:
        frame = big.resize((W, H), Image.LANCZOS)
        if self.count == self.poster_at:
            frame.save(OUT / f"{self.name}.jpg", quality=82)
        self.proc.stdin.write(frame.tobytes())
        self.count += 1

    def close(self) -> None:
        self.proc.stdin.close()
        self.proc.wait()
        size = (OUT / f"{self.name}.mp4").stat().st_size
        print(f"{self.name}: {self.count / FPS:.1f} s, {size / 1e3:.0f} kB")


def label(draw: ImageDraw.ImageDraw, text: str) -> None:
    draw.text((18 * SS, 14 * SS), text, fill=TEXT, font=font(17 * SS))


def cut(name: str, src: str, graph: str, start: float = 0.0, poster: float = 3.0) -> None:
    """Cut a silent 800 x 500 clip (and a poster frame) from a video in public/videos/."""
    OUT.mkdir(parents=True, exist_ok=True)
    source = str(ROOT / "public" / "videos" / src)
    encode = ["-an", "-c:v", "libx264", "-preset", "slow", "-crf", "27", "-pix_fmt", "yuv420p",
              "-movflags", "+faststart"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(start), "-i", source, "-filter_complex", graph,
                    *encode, str(OUT / f"{name}.mp4")], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(start + poster), "-i", source, "-frames:v", "1",
                    "-filter_complex", graph, "-q:v", "4", str(OUT / f"{name}.jpg")], check=True)
    size = (OUT / f"{name}.mp4").stat().st_size
    print(f"{name}: cut from {src}, {size / 1e3:.0f} kB")


def p1() -> None:
    # The robot footage after the navigator intro; crop from the left so the map inset stays in frame.
    cut("p1-astar", "mbot-astar.mp4", f"crop=ih*16/10:ih:0:0,scale={W}:{H}", start=5.5, poster=4.0)


def p4() -> None:
    # Portrait footage after the panel intro: the whole frame over a blurred, filled copy of itself.
    graph = (f"split[a][b];[a]scale={W}:-2,crop={W}:{H},boxblur=20[bg];"
             f"[b]scale=-2:{H}[fg];[bg][fg]overlay=(W-w)/2:0")
    cut("p4-ik", "rx200-arm.mp4", graph, start=2.5, poster=5.5)


def p2() -> None:
    rec = json.loads((DATA / "p2-pendularm.json").read_text())
    n, lengths, frames = rec["links"], rec["lengths"], rec["frames"]
    speed = 2.5
    reach = sum(lengths)
    scale = (H - 24) * SS / (2 * reach + 0.1)
    cx, cy = W * SS / 2, H * SS / 2 + 6 * SS
    P = lambda x, y: (cx + x * scale, cy - y * scale)  # noqa: E731
    goals = [e for e in rec["events"] if e["kind"] == "goal"]
    results = [e for e in rec["events"] if e["kind"] == "result"]
    times = [f[0] for f in frames]

    def sample(t: float) -> list[float]:
        i = max(0, min(len(frames) - 2, next((j for j, s in enumerate(times) if s > t), len(times)) - 1))
        a, b = frames[i], frames[i + 1]
        k = 0 if b[0] == a[0] else min(1, max(0, (t - a[0]) / (b[0] - a[0])))
        return [u + (v - u) * k for u, v in zip(a, b)]

    def joints(q: list[float]) -> list[tuple[float, float]]:
        pts, heading, x, y = [P(0, 0)], 0.0, 0.0, 0.0
        for i in range(n):
            heading += q[i]
            x += lengths[i] * math.cos(heading)
            y += lengths[i] * math.sin(heading)
            pts.append(P(x, y))
        return pts

    enc = Encoder("p2-pendularm", poster_at=int(4.5 * FPS))
    total = int(rec["duration"] / speed * FPS)
    for i in range(total):
        t = i * speed / FPS
        img = Image.new("RGB", (W * SS, H * SS), STAGE)
        d = ImageDraw.Draw(img)
        d.ellipse([cx - reach * scale, cy - reach * scale, cx + reach * scale, cy + reach * scale],
                  outline=(40, 47, 58), width=SS)
        frame = sample(t)
        q, setpoint = frame[1:1 + n], frame[1 + n:1 + 2 * n]
        goal = next((g for g in reversed(goals) if g["t"] <= t), None)
        if goal:
            done = any(goal["t"] < r["t"] <= t for r in results)
            ghost = joints(setpoint)
            for a, b in zip(ghost, ghost[1:]):
                d.line([a, b], fill=(70, 78, 92), width=2 * SS)
            gx, gy = P(goal["x"], goal["y"])
            r = 10 * SS
            d.ellipse([gx - r, gy - r, gx + r, gy + r], outline=GREEN if done else MAIZE, width=2 * SS)
            d.line([(gx, gy), (gx + 22 * SS * math.cos(goal["phi"]), gy - 22 * SS * math.sin(goal["phi"]))],
                   fill=GREEN if done else MAIZE, width=2 * SS)
        trail = [joints(sample(s)[1:1 + n])[-1] for s in [t - 1.2 + j * 0.04 for j in range(31)] if s >= 0]
        if len(trail) > 1:
            d.line(trail, fill=(58, 110, 140), width=2 * SS)
        pts = joints(q)
        for j in range(n):
            d.line([pts[j], pts[j + 1]], fill=LINKS[j], width=int(scale * 0.11))
        for x, y in pts:
            r = max(3 * SS, scale * 0.035)
            d.ellipse([x - r, y - r, x + r, y + r], fill=(231, 234, 240))
        label(d, "PID off: falling under gravity" if not goal else
              f"Goal {goals.index(goal) + 1}/{len(goals)} under PID   {speed}x speed")
        enc.add(img)
    enc.close()


def p3() -> None:
    cut("p3-forward-kinematics", "p3-rickroll.mp4", f"crop=ih*16/10:ih,scale={W}:{H}", poster=4.0)


if __name__ == "__main__":
    p1()
    p2()
    p3()
    p4()
