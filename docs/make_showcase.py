"""Build README showcase images from a finished episode folder.

    python docs/make_showcase.py --episode D:/episodes/A_Z --slug a_z [--gif-start 41.3]

Writes docs/assets/showcase/<slug>_cover.jpg (the 16:9 cover), <slug>_frames.jpg
(frames from six shots, picked from timeline.json) and <slug>.gif (a short loop
from the first vertical slice, or from the final cut when there is none).
"""
from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parent / "assets" / "showcase"


def pick(output: Path, pattern: str) -> Path | None:
    hits = sorted(output.glob(pattern))
    return hits[0] if hits else None


def cover(ep: Path, slug: str) -> None:
    src = ep / "output" / "thumbnail.png"
    im = Image.open(src).convert("RGB")
    im.thumbnail((960, 540), Image.Resampling.LANCZOS)
    im.save(OUT / f"{slug}_cover.jpg", quality=86, optimize=True)


def frames(ep: Path, slug: str, n: int = 6) -> None:
    final = pick(ep / "output", "*_Final.mp4")
    tl = json.loads((ep / "output" / "timeline.json").read_text(encoding="utf-8"))
    segs = [s for s in tl["segments"] if s["end"] - s["start"] >= 1.5]
    step = max(1, len(segs) // n)
    chosen = segs[::step][:n]
    tiles = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, s in enumerate(chosen):
            t = (s["start"] + s["end"]) / 2
            jpg = Path(tmp) / f"{i}.jpg"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", str(final),
                            "-frames:v", "1", "-vf", "scale=480:-2", str(jpg)], check=True)
            tiles.append(Image.open(jpg).convert("RGB"))
    cols, gap = 3, 8
    w, h = tiles[0].size
    rows = -(-len(tiles) // cols)
    sheet = Image.new("RGB", (cols * w + (cols - 1) * gap, rows * h + (rows - 1) * gap), (255, 255, 255))
    for i, tile in enumerate(tiles):
        sheet.paste(tile, ((i % cols) * (w + gap), (i // cols) * (h + gap)))
    sheet.save(OUT / f"{slug}_frames.jpg", quality=84, optimize=True)


def gif(ep: Path, slug: str, start: float, seconds: float) -> None:
    src = pick(ep / "output", "*_Vertical_01.mp4") or pick(ep / "output", "*_Final.mp4")
    portrait = "Vertical" in src.name
    scale = "270:-2" if portrait else "480:-2"
    with tempfile.TemporaryDirectory() as tmp:
        pal = Path(tmp) / "pal.png"
        vf = f"fps=10,scale={scale}:flags=lanczos"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(start), "-t", str(seconds), "-i", str(src),
                        "-vf", vf + ",palettegen=max_colors=96", str(pal)], check=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(start), "-t", str(seconds), "-i", str(src), "-i", str(pal),
                        "-lavfi", vf + "[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4", str(OUT / f"{slug}.gif")],
                       check=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--episode", required=True)
    ap.add_argument("--slug", required=True)
    ap.add_argument("--gif-start", type=float, default=0.0, help="seconds into the source clip")
    ap.add_argument("--gif-seconds", type=float, default=4.0)
    a = ap.parse_args()
    ep = Path(a.episode)
    OUT.mkdir(parents=True, exist_ok=True)
    cover(ep, a.slug)
    frames(ep, a.slug)
    gif(ep, a.slug, a.gif_start, a.gif_seconds)
    for f in sorted(OUT.glob(f"{a.slug}*")):
        print(f"{f.name:28s} {f.stat().st_size / 1024:7.0f} KiB")


if __name__ == "__main__":
    main()
