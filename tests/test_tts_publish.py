import argparse
import subprocess
from pathlib import Path

from flowreel import publish, tts
from flowreel.state import DONE, EpisodeState


def test_speak_cmd_has_voice_seed_and_instruct(tmp_path):
    cmd = tts.speak_cmd("vs", {"voice": "alien", "seed": 3, "instruct": "flat"}, "你好", tmp_path / "a.wav", "voxcpm2", "zh")
    assert cmd[0] == "vs" and cmd[-1] == "你好"
    assert cmd[cmd.index("--voice") + 1] == "alien"
    assert cmd[cmd.index("--seed") + 1] == "3"
    assert cmd[cmd.index("--instruct") + 1] == "flat"


def test_synth_line_resumes(tmp_path, monkeypatch):
    calls = []

    def fake_run(cmd, **kw):
        calls.append(cmd)
        Path(cmd[cmd.index("-o") + 1]).write_bytes(b"x" * 2000)
        return subprocess.CompletedProcess(cmd, 0, "{}", "")

    monkeypatch.setattr(tts.subprocess, "run", fake_run)
    monkeypatch.setattr(tts, "duration", lambda p: 1.5)
    st = EpisodeState(tmp_path)
    line = {"id": "S01", "speaker": "a", "text": "hi"}
    voices = {"a": {"voice": "v1"}}
    r1 = tts.synth_line(line, voices, tmp_path, st, "vs", "voxcpm2", "zh")
    r2 = tts.synth_line(line, voices, tmp_path, st, "vs", "voxcpm2", "zh")
    assert r1["status"] == "succeeded" and r2["status"] == "cached"
    assert len(calls) == 1
    assert st.status("tts", "S01") == DONE


def test_douyin_cmd_always_declares_ai_content():
    a = argparse.Namespace(account="main", video="v.mp4", title="t", desc="", tags="a,b",
                           cover_portrait="c.png", cover_landscape=None, schedule=None, collection=None)
    cmd = publish.douyin_upload_cmd(["sau"], a)
    assert cmd[cmd.index("--declaration") + 1] == "内容由AI生成"
    assert "--thumbnail-portrait" in cmd and "--thumbnail-landscape" not in cmd


def test_publish_without_yes_is_a_dry_run(tmp_path, monkeypatch, capsys):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"x" * 10)
    calls = []

    def fake_run(cmd, **kw):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "valid", "")

    monkeypatch.setattr(publish.subprocess, "run", fake_run)
    monkeypatch.setattr(publish, "sau_executable", lambda d: ["sau"])
    monkeypatch.setenv("FLOWREEL_CONFIG", str(tmp_path / "none.toml"))
    rc = publish.main(["douyin", "--video", str(video), "--title", "标题"])
    assert rc == 0
    assert len(calls) == 1 and calls[0][1:3] == ["douyin", "check"]
    assert "dry run" in capsys.readouterr().out


def test_publish_rejects_long_title(tmp_path, monkeypatch):
    video = tmp_path / "v.mp4"
    video.write_bytes(b"x")
    monkeypatch.setenv("FLOWREEL_CONFIG", str(tmp_path / "none.toml"))
    assert publish.main(["douyin", "--video", str(video), "--title", "长" * 31]) == 2
