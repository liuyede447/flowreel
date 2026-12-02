"""QA checks against synthetic clips built with ffmpeg lavfi."""
import json
import shutil
import subprocess

import pytest

from flowreel import qa

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


def make_clip(path, *, black=None, silence=None, seconds=6):
    vf = "format=yuv420p"
    if black:
        vf = f"drawbox=enable='between(t,{black[0]},{black[1]})':color=black:t=fill," + vf
    af = "anull"
    if silence:
        af = f"volume=enable='between(t,{silence[0]},{silence[1]})':volume=0"
    subprocess.run(["ffmpeg", "-y", "-v", "error",
                    "-f", "lavfi", "-i", f"testsrc2=size=640x360:rate=30:duration={seconds}",
                    "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
                    "-vf", vf, "-af", af, "-c:v", "libx264", "-c:a", "aac", "-shortest", str(path)],
                   check=True)
    return path


def test_clean_clip_passes(tmp_path):
    clip = make_clip(tmp_path / "clean.mp4")
    assert qa.main(["--final-video", str(clip)]) == 0
    assert "PASS" in (tmp_path / "quality_report.md").read_text(encoding="utf-8")


def test_black_and_silent_gaps_fail(tmp_path):
    clip = make_clip(tmp_path / "bad.mp4", black=(2, 3), silence=(3, 5))
    assert qa.black_segments(clip)
    gaps = qa.silent_segments(clip, 1.5)
    assert gaps and 2.8 < gaps[0][0] < 3.3
    assert qa.main(["--final-video", str(clip)]) == 1
    report = (tmp_path / "quality_report.md").read_text(encoding="utf-8")
    assert "| black frames | FAIL" in report
    assert "| silence | FAIL" in report


def test_fade_out_at_the_end_only_warns(tmp_path):
    clip = make_clip(tmp_path / "fade.mp4", silence=(4.4, 6))
    assert qa.main(["--final-video", str(clip)]) == 0
    report = (tmp_path / "quality_report.md").read_text(encoding="utf-8")
    assert "| silence | PASS" in report
    assert "| trailing silence | PASS" in report


def test_long_trailing_silence_fails(tmp_path):
    clip = make_clip(tmp_path / "dead_air.mp4", silence=(2, 10), seconds=10)
    assert qa.main(["--final-video", str(clip), "--max-trailing-silence", "5"]) == 1


def test_timeline_sync_frames_and_subtitles(tmp_path):
    out = tmp_path / "ep" / "output"
    out.mkdir(parents=True)
    clip = make_clip(out / "final.mp4")
    timeline = {
        "duration_sec": 6.0,
        "segments": [{"id": "A", "start": 0, "end": 3}, {"id": "B", "start": 3, "end": 6}],
        "subtitles": [{"start": 0, "end": 3, "text": "short line"},
                      {"start": 3, "end": 6, "text": "这一句字幕实在太长了" * 6}],
    }
    (out / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False), encoding="utf-8")
    assert qa.main(["--final-video", str(clip)]) == 1
    report = (out / "quality_report.md").read_text(encoding="utf-8")
    assert "| A/V sync | PASS" in report
    assert "| subtitle overflow | FAIL" in report
    assert (tmp_path / "ep" / "logs" / "qa_frames" / "A.jpg").exists()


def test_subtitle_line_estimate_scales_with_text():
    fonts = (qa.DEFAULT_LATIN_FONTS, qa.DEFAULT_CJK_FONTS)
    short, *_ = qa.subtitle_lines("Hello!", 1920, 1080, *fonts)
    long, *_ = qa.subtitle_lines("Hello! " * 40, 1920, 1080, *fonts)
    assert short == 1 and long > 2
    # Portrait frames are narrower, so the same text wraps sooner.
    land, *_ = qa.subtitle_lines("小朋友们一起来刷牙吧刷刷刷", 1920, 1080, *fonts)
    port, *_ = qa.subtitle_lines("小朋友们一起来刷牙吧刷刷刷", 1080, 1920, *fonts)
    assert port >= land
