"""Regenerate the README images in docs/assets/.

    python docs/make_assets.py

Everything here is produced by the project's own code on synthetic input:
gflow is faked (no credits spent), the QA clip is made with ffmpeg lavfi, and
the cover background is drawn procedurally. Needs ffmpeg and Windows fonts
(Consolas, Microsoft YaHei); edit FONT_* for other systems.
"""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "docs" / "assets"

from flowreel import gen_videos, qa, thumbnail  # noqa: E402

FONT_MONO = r"C:\Windows\Fonts\consola.ttf"
FONT_MONO_BOLD = r"C:\Windows\Fonts\consolab.ttf"
FONT_CJK = r"C:\Windows\Fonts\msyh.ttc"
FONT_CJK_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"

BG = (30, 30, 46)
FG = (205, 214, 244)
DIM = (127, 132, 156)
GREEN = (166, 227, 161)
RED = (243, 139, 168)
YELLOW = (249, 226, 175)
BLUE = (137, 180, 250)
MAUVE = (203, 166, 247)


# ---------------------------------------------------------------- terminal

def _color_for(line: str):
    s = line.lstrip()
    if s.startswith("$"):
        return BLUE
    if s.startswith("#"):
        return DIM
    if s.startswith("PASS") or " done" in s or "succeeded" in s or "RECOVERED" in s:
        return GREEN
    if s.startswith("FAIL") or " failed" in s or "FAIL " in s:
        return RED
    if s.startswith("WARN") or "billed_not_downloaded" in s or "running" in s or "upload rejected" in s:
        return YELLOW
    if s.startswith("[") and "] fmusic" in s:
        return FG
    if s.startswith("{"):
        return MAUVE
    return FG


def _adv(ch, mono):
    """Terminal cell advance: CJK takes two cells, everything else one."""
    return mono.getlength("M") * (2 if ord(ch) > 0x2E80 else 1)


def _fit(text, mono, cjk, max_w):
    """Trim to max_w pixels, adding an ellipsis when cut."""
    width, out = 0.0, ""
    for ch in text:
        width += _adv(ch, mono)
        if width > max_w - mono.getlength("M"):
            return out + "…"
        out += ch
    return out


def _draw_mixed(draw, xy, text, mono, cjk, fill):
    x, y = xy
    baseline = y + mono.getmetrics()[0]  # shared baseline so CJK and Latin line up
    for ch in text:
        f = cjk if ord(ch) > 0x2E80 else mono
        cell = _adv(ch, mono)
        dx = (cell - f.getlength(ch)) / 2 if f is cjk else 0  # centre CJK glyphs in their two cells
        draw.text((x + dx, baseline), ch, font=f, fill=fill, anchor="ls")
        x += cell


def _wrap(text, mono, cjk, max_w, indent="    "):
    """Soft-wrap to max_w pixels at spaces when possible; continuation lines get an indent."""
    out, cur = [], ""
    cells = lambda t: sum(_adv(c, mono) for c in t)  # noqa: E731
    for word in text.split(" "):
        cand = (cur + " " + word) if cur.strip() else (cur + word)
        if cells(cand) <= max_w:
            cur = cand
            continue
        if cur.strip():
            out.append(cur)
            cur = indent + word
        else:
            cur = cand
        while cells(cur) > max_w:  # a single word longer than the line
            cut = len(cur)
            while cells(cur[:cut]) > max_w:
                cut -= 1
            out.append(cur[:cut])
            cur = indent + cur[cut:]
    return out + [cur]


def terminal_png(lines: list[str], path: Path, title: str, width_chars: int = 96, wrap: bool = False) -> None:
    size = 22
    mono = ImageFont.truetype(FONT_MONO, size)
    cjk = ImageFont.truetype(FONT_CJK, size - 1)
    char_w = mono.getlength("M")
    line_h = int(size * 1.55)
    pad = 28
    bar = 44
    w = int(pad * 2 + char_w * width_chars)
    colored = []
    for ln in lines:
        color = _color_for(ln)
        pieces = _wrap(ln, mono, cjk, w - 2 * pad) if wrap else [_fit(ln, mono, cjk, w - 2 * pad)]
        colored += [(p, color) for p in pieces]
    lines = colored
    h = bar + pad + line_h * len(lines) + pad
    scale = 2
    img = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=14, fill=BG)
    d.rounded_rectangle((0, 0, w - 1, bar + 14), radius=14, fill=(24, 24, 37))
    d.rectangle((0, bar, w - 1, bar + 14), fill=BG)
    for i, c in enumerate([(243, 139, 168), (249, 226, 175), (166, 227, 161)]):
        d.ellipse((20 + i * 26, 15, 34 + i * 26, 29), fill=c)
    tf = ImageFont.truetype(FONT_CJK, 17)
    tw = tf.getlength(title)
    d.text(((w - tw) / 2, 11), title, font=tf, fill=DIM)
    y = bar + pad - 6
    for ln, color in lines:
        _draw_mixed(d, (pad, y), ln, mono, cjk, color)
        y += line_h
    # transparent rounded corners
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=14, fill=255)
    rgba = img.convert("RGBA")
    rgba.putalpha(mask)
    rgba = rgba.resize((w * scale // 2, h * scale // 2), Image.Resampling.LANCZOS) if scale != 2 else rgba
    rgba.save(path, optimize=True)
    print("wrote", path.relative_to(ROOT))


# ---------------------------------------------------------------- resume demo (fake gflow)

class _FakeGflow:
    def __init__(self, fail=()):
        self.fail = set(fail)

    def __call__(self, cmd, **kw):
        out = Path(cmd[cmd.index("--out-file") + 1])
        if out.stem in self.fail:
            return subprocess.CompletedProcess(cmd, 1, json.dumps({"error": {"class": "GenerationFailed"}}), "policy check")
        out.write_bytes(b"x" * 100)
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"media_id": "m-" + out.stem, "quoted_credits": 10}), "")


def resume_demo() -> list[str]:
    shots = ["00_Intro", "01_Verse_A", "02_Verse_B", "03_Chorus", "04_Bridge", "05_Finale"]
    real_run, real_probe, real_sleep = gen_videos.subprocess.run, gen_videos.probe_video, gen_videos.sleep
    gen_videos.probe_video = lambda p: {"width": 1280, "height": 720, "duration": 8.0, "size_bytes": 100} if Path(p).exists() else None
    gen_videos.sleep = lambda s: None
    lines: list[str] = []
    try:
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp) / "demo"
            (ep / "assets" / "images").mkdir(parents=True)
            for s in shots:
                (ep / "assets" / "images" / f"{s}.jpg").write_bytes(b"x")
            spec = ep / "project_spec.json"
            spec.write_text(json.dumps({"scenes": [{"id": s, "video_prompt": s} for s in shots]}), encoding="utf-8")
            base = ["--project-dir", str(ep), "--spec", str(spec), "--profiles", "main"]
            cmd = "$ python -m flowreel.gen_videos --project-dir demo --spec demo/project_spec.json"

            def capture(argv, fake):
                gen_videos.subprocess.run = fake
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    gen_videos.main(argv)
                return [ln for ln in buf.getvalue().splitlines() if ln.strip()]

            lines += ["# 第一次运行：03_Chorus 生成失败", cmd]
            lines += capture(base, _FakeGflow(fail={"03_Chorus"}))
            lines += ["", "# 查看每个镜头的状态", cmd + " --status"]
            lines += [ln.split(" rc=")[0].rstrip() for ln in capture(base + ["--status"], _FakeGflow())]
            lines += ["", "# 再跑一次同样的命令：只补 03_Chorus，其余跳过", cmd]
            lines += capture(base, _FakeGflow())
    finally:
        gen_videos.subprocess.run, gen_videos.probe_video, gen_videos.sleep = real_run, real_probe, real_sleep
    return lines


def pool_demo() -> list[str]:
    """Three profiles, one of which never accepted Flow's rights dialog (gflow exit 27)."""
    import time as _time
    shots = ["00_Intro", "01_Verse_A", "02_Verse_B", "03_Chorus", "04_Bridge", "05_Finale"]

    def fake(cmd, **kw):
        profile = cmd[cmd.index("--profile") + 1]
        out = Path(cmd[cmd.index("--out-file") + 1])
        if profile == "newbie":
            return subprocess.CompletedProcess(cmd, 27, json.dumps({"error": {"class": "MediaUploadRejectedError"}}), "")
        _time.sleep(0.15)
        out.write_bytes(b"x" * 100)
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"media_id": "m"}), "")

    real_run, real_probe, real_sleep = gen_videos.subprocess.run, gen_videos.probe_video, gen_videos.sleep
    gen_videos.subprocess.run = fake
    gen_videos.probe_video = lambda p: {"duration": 8.0} if Path(p).exists() else None
    gen_videos.sleep = lambda s: None
    try:
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp) / "demo"
            (ep / "assets" / "images").mkdir(parents=True)
            for s in shots:
                (ep / "assets" / "images" / f"{s}.jpg").write_bytes(b"x")
            spec = ep / "project_spec.json"
            spec.write_text(json.dumps({"scenes": [{"id": s, "video_prompt": s} for s in shots]}), encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                gen_videos.main(["--project-dir", str(ep), "--spec", str(spec), "--profiles", "newbie,main,backup"])
    finally:
        gen_videos.subprocess.run, gen_videos.probe_video, gen_videos.sleep = real_run, real_probe, real_sleep
    lines = ["# newbie 这个账号还没在 Flow 网页上点过「Rights to use this image」",
             "$ python -m flowreel.gen_videos --project-dir demo --spec demo/project_spec.json --profiles newbie,main,backup"]
    return lines + [ln for ln in buf.getvalue().splitlines() if ln.strip()]


def music_demo() -> list[str]:
    from flowreel import music
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        music.main(["--list"])
    lines = ["$ python -m flowreel.music --list"] + buf.getvalue().splitlines()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        music.main(["--project-dir", "demo", "--style", "habit_song,dino_rock", "--topic", "brushing teeth",
                    "--lyrics", "demo/input/lyrics.txt", "--dry-run"])
    lines += ["", "# 同一份歌词出两种风格，先看命令不花积分",
              "$ python -m flowreel.music --project-dir demo --style habit_song,dino_rock --topic \"brushing teeth\" "
              "--lyrics demo/input/lyrics.txt --dry-run"]
    return lines + [ln.replace("\\", "/") for ln in buf.getvalue().splitlines()]


# ---------------------------------------------------------------- QA demo (real ffmpeg)

def qa_demo() -> list[str]:
    with tempfile.TemporaryDirectory() as tmp:
        clip = Path(tmp) / "output" / "Demo_Final.mp4"
        clip.parent.mkdir()
        subprocess.run(["ffmpeg", "-y", "-v", "error",
                        "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=12",
                        "-f", "lavfi", "-i", "sine=frequency=440:duration=12",
                        "-vf", "drawbox=enable='between(t,4,4.6)':color=black:t=fill,format=yuv420p",
                        "-af", "volume=enable='between(t,7,9)':volume=0",
                        "-c:v", "libx264", "-c:a", "aac", "-shortest", str(clip)], check=True)
        timeline = {"duration_sec": 12.0,
                    "segments": [{"id": f"{i:02d}_Shot", "start": i * 3, "end": i * 3 + 3} for i in range(4)],
                    "subtitles": [{"start": 0, "end": 6, "text": "刷牙刷牙刷刷刷"},
                                  {"start": 6, "end": 12, "text": "这一句字幕写得太长了，一行放不下，两行也放不下，在画面上会被挤成三四行，挡住人物的脸"}]}
        (clip.parent / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False), encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = qa.main(["--final-video", str(clip)])
    lines = ["$ python -m flowreel.qa --final-video demo/output/Demo_Final.mp4"]
    for ln in buf.getvalue().splitlines():
        if ln.startswith("report:"):
            ln = "report: demo/output/quality_report.md"
        lines.append(ln.replace(" (font files not found; widths estimated)", ""))
    lines.append(f"$ echo $LASTEXITCODE")
    lines.append(str(rc) + "    # 不通过就返回 1，发布脚本可以直接拿它当关卡")
    return lines


# ---------------------------------------------------------------- covers

def procedural_scene(path: Path) -> None:
    w, h = 1920, 1080
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        d.line([(0, y), (w, y)], fill=(int(120 + 110 * t), int(190 + 50 * t), int(250 - 20 * t)))
    d.ellipse((1380, 120, 1640, 380), fill=(255, 214, 102))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((1300, 40, 1720, 460), fill=(255, 230, 150, 90))
    img = Image.alpha_composite(img.convert("RGBA"), glow.filter(ImageFilter.GaussianBlur(40)))
    d = ImageDraw.Draw(img)
    for cx, cy, s in [(420, 220, 1.0), (980, 150, 0.7), (1720, 520, 0.6)]:
        for dx, dy, r in [(0, 0, 70), (70, -25, 85), (150, 0, 70), (75, 25, 75)]:
            d.ellipse((cx + dx * s - r * s, cy + dy * s - r * s, cx + dx * s + r * s, cy + dy * s + r * s), fill=(255, 255, 255))
    d.ellipse((-400, 640, 1100, 1500), fill=(124, 201, 112))
    d.ellipse((700, 700, 2400, 1600), fill=(98, 181, 96))
    # a tree: trunk plus layered crown
    d.rounded_rectangle((1185, 690, 1225, 860), radius=12, fill=(140, 96, 64))
    for cx, cy, r in [(1205, 640, 110), (1130, 690, 80), (1280, 690, 80), (1205, 570, 85)]:
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(72, 150, 80))
    for x in range(80, 1900, 140):
        y = 880 + (x * 37 % 120)
        d.ellipse((x, y, x + 22, y + 22), fill=(255, 255, 255))
        d.ellipse((x + 7, y + 7, x + 15, y + 15), fill=(255, 196, 61))
    img.convert("RGB").save(path, quality=95)


def covers_png(path: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        src = tmp / "scene.jpg"
        procedural_scene(src)
        with contextlib.redirect_stdout(io.StringIO()):
            thumbnail.build_16x9(str(src), str(tmp / "c16.png"), "YOUR BRAND", "第 1 集", "示例标题", "flowreel 自动生成")
            thumbnail.build_3x4(str(src), str(tmp / "c34.png"), "YOUR BRAND", "第 1 集", "示例标题", "flowreel 自动生成", focus_x=0.62)
        a = Image.open(tmp / "c16.png")
        b = Image.open(tmp / "c34.png")
        hgt = 540
        a = a.resize((int(a.width * hgt / a.height), hgt), Image.Resampling.LANCZOS)
        b = b.resize((int(b.width * hgt / b.height), hgt), Image.Resampling.LANCZOS)
        gap, pad, label_h = 32, 24, 46
        sheet = Image.new("RGBA", (pad * 2 + a.width + gap + b.width, pad * 2 + hgt + label_h), (0, 0, 0, 0))
        d = ImageDraw.Draw(sheet)
        f = ImageFont.truetype(FONT_CJK, 22)
        sheet.paste(a, (pad, pad))
        sheet.paste(b, (pad + a.width + gap, pad))
        for x, wdt, label in [(pad, a.width, "16:9 横版（B 站 / YouTube / 抖音横屏）"), (pad + a.width + gap, b.width, "3:4 竖版（抖音封面）")]:
            tw = f.getlength(label)
            d.rounded_rectangle((x + (wdt - tw) / 2 - 14, pad + hgt + 8, x + (wdt + tw) / 2 + 14, pad + hgt + 42), radius=17, fill=(110, 110, 130, 60))
            d.text((x + (wdt - tw) / 2, pad + hgt + 11), label, font=f, fill=(110, 110, 130))
        sheet.save(path, optimize=True)
    print("wrote", path.relative_to(ROOT))


# ---------------------------------------------------------------- subtitle check illustration

def subtitle_check_png(path: Path) -> None:
    w, h = 1920, 1080
    style = qa.SUBTITLE_STYLE["landscape"]
    avail = w * style["max_width_frac"] - 2 * (style["pad_x"] + style["border"])
    img = Image.new("RGB", (w, h), (52, 61, 84))
    d = ImageDraw.Draw(img)
    for x in range(0, w, 80):
        d.line([(x, 0), (x, h)], fill=(60, 70, 95))
    for y in range(0, h, 80):
        d.line([(0, y), (w, y)], fill=(60, 70, 95))
    big = ImageFont.truetype(FONT_CJK_BOLD, 64)
    small = ImageFont.truetype(FONT_CJK, 34)
    left = (w - w * style["max_width_frac"]) / 2
    right = w - left

    def dashed_v(x, y0, y1, color):
        for y in range(int(y0), int(y1), 22):
            d.line([(x, y), (x, min(y + 12, y1))], fill=color, width=4)

    fs = ImageFont.truetype(FONT_CJK_BOLD, style["font_px"])
    sym = ImageFont.truetype(r"C:\Windows\Fonts\seguisym.ttf", style["font_px"])
    font_of = lambda ch: sym if ch == "♪" else fs  # noqa: E731
    width_of = lambda s: sum(font_of(c).getlength(c) for c in s)  # noqa: E731
    no_line_start = set("，。！？、；：）》」")

    def wrap(s: str) -> list[str]:
        lines, cur = [], ""
        for ch in s:
            if cur and width_of(cur + ch) > avail and ch not in no_line_start:
                lines.append(cur)
                cur = ""
            cur += ch
        return lines + [cur]

    rows = [("刷牙刷牙刷刷刷", 230),
            ("这一句字幕写得太长了，一行放不下，两行也放不下，在画面上会被挤成三行，"
             "压住画面下半部分，把人物的脸和动作都挡住，观众根本来不及读完", 470)]
    for text, y in rows:
        n, *_ = qa.subtitle_lines(text, w, h, [r"C:\Windows\Fonts\ARLRDBD.TTF"], [FONT_CJK_BOLD])
        ok = n <= 2
        chunks = wrap("♪ " + text + " ♪")
        lh = style["font_px"] * 1.25
        bw = max(width_of(c) for c in chunks) + 2 * style["pad_x"]
        bh = len(chunks) * lh + 36
        x0 = (w - bw) / 2
        d.rounded_rectangle((x0, y, x0 + bw, y + bh), radius=44, fill=(255, 248, 228),
                            outline=(255, 146, 76) if ok else RED, width=6)
        for i, c in enumerate(chunks):
            x = (w - width_of(c)) / 2
            for ch in c:
                d.text((x, y + 18 + i * lh), ch, font=font_of(ch), fill=(58, 45, 107))
                x += font_of(ch).getlength(ch)
        verdict = f"{n} 行：通过" if ok else f"{n} 行：超过 2 行，判为不通过"
        d.text((left + 20, y - 52), verdict, font=small, fill=GREEN if ok else RED)
    dashed_v(left, 150, 1000, YELLOW)
    dashed_v(right, 150, 1000, YELLOW)
    cap = f"字幕框最大宽度 = 画面宽 × {style['max_width_frac']:.0%}（与 SubtitleBar.tsx 一致）"
    d.text(((w - small.getlength(cap)) / 2, 1010), cap, font=small, fill=YELLOW)
    title = "按实际字体测量每行字幕的渲染宽度"
    d.text(((w - big.getlength(title)) / 2, 60), title, font=big, fill=(240, 240, 250))
    img = img.resize((1280, 720), Image.Resampling.LANCZOS)
    img.save(path, optimize=True)
    print("wrote", path.relative_to(ROOT))


def main() -> None:
    if shutil.which("ffmpeg") is None:
        raise SystemExit("ffmpeg is required")
    OUT.mkdir(parents=True, exist_ok=True)
    terminal_png(resume_demo(), OUT / "resume.png", "断点续作：失败的镜头单独补，不用从头再来")
    terminal_png(qa_demo(), OUT / "qa.png", "成片自动质检")
    terminal_png(pool_demo(), OUT / "accounts.png", "多账号并发：没点过授权的账号自动让出，镜头交给其他账号", wrap=True)
    terminal_png(music_demo(), OUT / "music.png", "Flow Music 风格预设", width_chars=110, wrap=True)
    covers_png(OUT / "covers.png")
    subtitle_check_png(OUT / "subtitle_check.png")


if __name__ == "__main__":
    main()
