"""Automatic QA for a finished episode. Exits 1 when any hard check fails.

    python -m flowreel.qa --final-video EP/output/X_Final.mp4 [--timeline EP/output/timeline.json]

Checks:
  black frames      ffmpeg blackdetect
  silence           ffmpeg silencedetect: gaps longer than --max-silence fail; silence that
                    runs to the end (a fade-out) fails only past --max-trailing-silence
  loudness          ffmpeg volumedetect: fails when the track is near-silent; a 0 dB peak warns
  A/V sync          video duration vs timeline duration_sec
  per-shot frames   mid-frame of every segment: undecodable fails; too dark or flat warns
  subtitle overflow measures every subtitle line with the engine's font size and
                    box width; wrapping past --max-subtitle-lines fails

Writes quality_report.md next to the video and frames to logs/qa_frames/.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

# Mirrors engine/src/components/SubtitleBar.tsx. Update both together.
SUBTITLE_STYLE = {
    "landscape": {"font_px": 52, "max_width_frac": 0.84, "pad_x": 48, "border": 6},
    "portrait": {"font_px": 56, "max_width_frac": 0.86, "pad_x": 34, "border": 6},
}
SUBTITLE_LETTER_SPACING = 0.8
SUBTITLE_WRAPPER = "♪ {} ♪"

DEFAULT_LATIN_FONTS = [r"C:\Windows\Fonts\ARLRDBD.TTF", "/System/Library/Fonts/Supplemental/Arial Rounded Bold.ttf",
                       "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
DEFAULT_CJK_FONTS = [r"C:\Windows\Fonts\msyhbd.ttc", "/System/Library/Fonts/PingFang.ttc",
                     "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"]


@dataclass
class Check:
    name: str
    ok: bool
    detail: str
    hard: bool = True


@dataclass
class Report:
    checks: list[Check] = field(default_factory=list)

    def add(self, name, ok, detail, hard=True):
        self.checks.append(Check(name, ok, detail, hard))

    @property
    def passed(self) -> bool:
        return all(c.ok for c in self.checks if c.hard)


def _ffmpeg_stderr(args: list[str]) -> str:
    proc = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *args], capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
    return proc.stderr


def probe(path: Path) -> dict:
    out = subprocess.check_output(["ffprobe", "-v", "quiet", "-print_format", "json",
                                   "-show_format", "-show_streams", str(path)], text=True, encoding="utf-8")
    return json.loads(out)


def black_segments(path: Path, min_dur: float = 0.1, pix_th: float = 0.10) -> list[tuple[float, float]]:
    err = _ffmpeg_stderr(["-i", str(path), "-vf", f"blackdetect=d={min_dur}:pix_th={pix_th}", "-an", "-f", "null", "-"])
    return [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+)\s+black_end:([\d.]+)", err)]


def silent_segments(path: Path, min_dur: float, noise_db: float = -50.0) -> list[tuple[float, float]]:
    err = _ffmpeg_stderr(["-i", str(path), "-af", f"silencedetect=noise={noise_db}dB:d={min_dur}", "-vn", "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"silence_start:\s*(-?[\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*([\d.]+)", err)]
    segs = []
    for i, s in enumerate(starts):
        segs.append((max(0.0, s), ends[i] if i < len(ends) else math.inf))
    return segs


def loudness(path: Path) -> tuple[float | None, float | None]:
    err = _ffmpeg_stderr(["-i", str(path), "-af", "volumedetect", "-vn", "-sn", "-dn", "-f", "null", "-"])
    mean = re.search(r"mean_volume:\s*(-?[\d.]+) dB", err)
    peak = re.search(r"max_volume:\s*(-?[\d.]+) dB", err)
    return (float(mean.group(1)) if mean else None, float(peak.group(1)) if peak else None)


def _first_font(candidates: list[str], size: int):
    from PIL import ImageFont
    for p in candidates:
        if p and Path(p).exists():
            return ImageFont.truetype(p, size)
    return None


def _is_cjk(ch: str) -> bool:
    return "\u2e80" <= ch <= "\u9fff" or "\uff00" <= ch <= "\uffef" or "\u3000" <= ch <= "\u303f"


def text_width(text: str, font_px: int, latin_fonts: list[str], cjk_fonts: list[str]) -> tuple[float, bool]:
    """Rendered width in px. Second value is False when no real font was found (estimate only)."""
    latin = _first_font(latin_fonts, font_px)
    cjk = _first_font(cjk_fonts, font_px) or latin
    exact = latin is not None and cjk is not None
    width = 0.0
    for ch in text:
        font = cjk if _is_cjk(ch) else latin
        if font is not None:
            width += font.getlength(ch)
        else:
            width += font_px * (1.0 if _is_cjk(ch) else 0.6)
        width += SUBTITLE_LETTER_SPACING
    return width, exact


def subtitle_lines(text: str, frame_w: int, frame_h: int, latin_fonts, cjk_fonts) -> tuple[int, float, float, bool]:
    style = SUBTITLE_STYLE["portrait" if frame_h > frame_w else "landscape"]
    avail = frame_w * style["max_width_frac"] - 2 * (style["pad_x"] + style["border"])
    w, exact = text_width(SUBTITLE_WRAPPER.format(text), style["font_px"], latin_fonts, cjk_fonts)
    return max(1, math.ceil(w / avail)), w, avail, exact


def check_subtitles(rep: Report, subs: list[dict], frame_w: int, frame_h: int, max_lines: int,
                    latin_fonts, cjk_fonts) -> list[str]:
    bad, rows, approx = [], [], False
    for s in subs:
        n, w, avail, exact = subtitle_lines(s["text"], frame_w, frame_h, latin_fonts, cjk_fonts)
        approx |= not exact
        if n > max_lines:
            bad.append(f"{s['start']:.2f}s \"{s['text']}\" ({n} lines, {w:.0f}px > {avail:.0f}px)")
        elif n > 1:
            rows.append(f"{s['start']:.2f}s \"{s['text']}\" wraps to {n} lines")
    note = " (font files not found; widths estimated)" if approx else ""
    rep.add("subtitle overflow", not bad, (f"{len(bad)} too long{note}: " + "; ".join(bad[:5])) if bad
            else f"{len(subs)} lines fit{note}")
    return rows


def check_frames(rep: Report, video: Path, segments: list[dict], qa_dir: Path, min_luma: float) -> list[dict]:
    import cv2
    import numpy as np
    qa_dir.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    rows = []
    for seg in segments:
        t = (seg["start"] + seg["end"]) / 2.0
        cap.set(cv2.CAP_PROP_POS_FRAMES, min(max(0, int(round(t * fps))), max(0, total - 1)))
        ok, frame = cap.read()
        if not ok or frame is None:
            rows.append({"id": seg["id"], "t": t, "luma": 0.0, "issue": "decode error"})
            continue
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        luma, std = float(np.mean(gray)), float(np.std(gray))
        cv2.imwrite(str(qa_dir / f"{seg['id']}.jpg"), frame, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
        issue = "too dark" if luma < min_luma else ("flat frame" if std < 10 else None)
        rows.append({"id": seg["id"], "t": t, "luma": luma, "issue": issue})
    cap.release()
    broken = [r for r in rows if r["issue"] == "decode error"]
    rep.add("per-shot decode", not broken,
            f"{len(rows) - len(broken)}/{len(rows)} decodable" + ("; " + ", ".join(r["id"] for r in broken) if broken else ""))
    # Dark or flat frames are often intentional (night scenes, title cards), so they only warn.
    dim = [r for r in rows if r["issue"] in ("too dark", "flat frame")]
    rep.add("per-shot brightness", not dim,
            ", ".join(f"{r['id']}: {r['issue']} (luma {r['luma']:.0f})" for r in dim) if dim else "all shots above threshold",
            hard=False)
    return rows


def run(video: Path, timeline: dict | None, *, max_silence: float, max_subtitle_lines: int,
        min_luma: float, latin_fonts, cjk_fonts, qa_dir: Path, max_trailing_silence: float = 5.0) -> tuple[Report, list[dict], list[str]]:
    rep = Report()
    meta = probe(video)
    vstream = next(s for s in meta["streams"] if s["codec_type"] == "video")
    has_audio = any(s["codec_type"] == "audio" for s in meta["streams"])
    duration = float(meta["format"]["duration"])
    w, h = int(vstream["width"]), int(vstream["height"])

    blacks = black_segments(video)
    rep.add("black frames", not blacks,
            ", ".join(f"{a:.2f}-{b:.2f}s" for a, b in blacks) if blacks else "none")

    if has_audio:
        gaps = silent_segments(video, max_silence)
        # A song's fade-out leaves silence that runs to the very end; that's expected unless it drags on.
        inner = [(a, b) for a, b in gaps if b < duration - 0.1]
        tail = [(a, min(b, duration)) for a, b in gaps if b >= duration - 0.1]
        rep.add("silence", not inner,
                ", ".join(f"{a:.2f}-{b:.2f}s" for a, b in inner) if inner else f"no gap > {max_silence}s")
        if tail:
            a, b = tail[0]
            rep.add("trailing silence", b - a <= max_trailing_silence,
                    f"{b - a:.2f}s at the end ({a:.2f}-{b:.2f}s)", hard=b - a > max_trailing_silence)
        mean, peak = loudness(video)
        rep.add("loudness", mean is not None and mean > -40, f"mean {mean} dB")
        if peak is not None and peak >= 0.0:
            rep.add("peak", False, f"peak {peak} dB; may clip after platform re-encode", hard=False)
    else:
        rep.add("silence", False, "no audio stream")

    frame_rows, wrap_rows = [], []
    if timeline:
        target = float(timeline["duration_sec"])
        diff = abs(duration - target)
        rep.add("A/V sync", diff < 0.25, f"video {duration:.2f}s vs timeline {target:.2f}s (diff {diff:.3f}s)")
        if timeline.get("segments"):
            frame_rows = check_frames(rep, video, timeline["segments"], qa_dir, min_luma)
        subs = timeline.get("subtitles") or []
        if subs:
            wrap_rows = check_subtitles(rep, subs, w, h, max_subtitle_lines, latin_fonts, cjk_fonts)
    rep.add("resolution", True, f"{w}x{h}, {vstream.get('r_frame_rate')} fps, {vstream.get('codec_name')}", hard=False)
    return rep, frame_rows, wrap_rows


def write_report(path: Path, video: Path, rep: Report, frame_rows: list[dict], wrap_rows: list[str]) -> None:
    lines = [f"# QA report: {video.name}", "", f"**Result: {'PASS' if rep.passed else 'FAIL'}**", "",
             "| Check | Result | Detail |", "|---|---|---|"]
    for c in rep.checks:
        mark = "PASS" if c.ok else ("FAIL" if c.hard else "WARN")
        lines.append(f"| {c.name} | {mark} | {c.detail} |")
    if frame_rows:
        lines += ["", "## Per-shot frames", "", "| Shot | Time | Mean luma | Issue |", "|---|---|---|---|"]
        lines += [f"| `{r['id']}` | {r['t']:.2f}s | {r['luma']:.1f} | {r['issue'] or ''} |" for r in frame_rows]
    if wrap_rows:
        lines += ["", "## Subtitles that wrap (allowed, worth a look)", ""] + [f"- {r}" for r in wrap_rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--final-video", required=True)
    ap.add_argument("--timeline", help="timeline.json (default: <video dir>/timeline.json if present)")
    ap.add_argument("--max-silence", type=float, default=1.5, help="longest allowed silent gap, seconds")
    ap.add_argument("--max-trailing-silence", type=float, default=5.0,
                    help="silence that runs to the end (a fade-out) only fails past this many seconds")
    ap.add_argument("--max-subtitle-lines", type=int, default=2)
    ap.add_argument("--min-luma", type=float, default=55.0)
    ap.add_argument("--font-latin", action="append", default=[])
    ap.add_argument("--font-cjk", action="append", default=[])
    ap.add_argument("--report", help="output markdown path (default: <video dir>/quality_report.md)")
    a = ap.parse_args(argv)

    video = Path(a.final_video)
    tl_path = Path(a.timeline) if a.timeline else video.parent / "timeline.json"
    timeline = json.loads(tl_path.read_text(encoding="utf-8")) if tl_path.is_file() else None
    episode_dir = video.parent.parent if video.parent.name == "output" else video.parent
    rep, frames, wraps = run(video, timeline, max_silence=a.max_silence, max_trailing_silence=a.max_trailing_silence,
                             max_subtitle_lines=a.max_subtitle_lines,
                             min_luma=a.min_luma, latin_fonts=a.font_latin + DEFAULT_LATIN_FONTS,
                             cjk_fonts=a.font_cjk + DEFAULT_CJK_FONTS, qa_dir=episode_dir / "logs" / "qa_frames")
    report_path = Path(a.report) if a.report else video.parent / "quality_report.md"
    write_report(report_path, video, rep, frames, wraps)
    for c in rep.checks:
        print(f"{'PASS' if c.ok else ('FAIL' if c.hard else 'WARN'):4s}  {c.name}: {c.detail}")
    print(f"report: {report_path}")
    return 0 if rep.passed else 1


if __name__ == "__main__":
    sys.exit(main())
