"""Profile pool (exit 27 handling) and music presets. No gflow or fmusic is called."""
import json
import subprocess
from pathlib import Path

import pytest

from flowreel import gen_videos, music
from flowreel.pool import UPLOAD_REJECTED, run_pool
from flowreel.state import DONE, EpisodeState

SHOTS = [{"id": f"S{i:02d}"} for i in range(1, 7)]


def test_pool_moves_work_off_a_profile_that_never_accepted_the_rights_dialog():
    calls, messages = [], []

    def work(shot, profile, ctx):
        calls.append((shot["id"], profile))
        if profile == "new_account":
            return {"id": shot["id"], "status": UPLOAD_REJECTED}
        return {"id": shot["id"], "status": "succeeded"}

    results, blocked = run_pool(SHOTS, ["new_account", "ok1", "ok2"], work, say=messages.append)
    assert [r["status"] for r in results] == ["succeeded"] * 6
    assert [r["id"] for r in results] == [s["id"] for s in SHOTS]
    assert sum(1 for _, p in calls if p == "new_account") <= 1
    if blocked:
        assert blocked == ["new_account"]
        assert "Rights to use this image" in messages[0]
        assert "gflow auth login --profile new_account" in messages[0]


def test_pool_blames_the_input_when_two_profiles_reject_the_same_shot():
    def work(shot, profile, ctx):
        if shot["id"] == "S03":
            return {"id": "S03", "status": UPLOAD_REJECTED}
        return {"id": shot["id"], "status": "succeeded"}

    results, blocked = run_pool(SHOTS, ["a", "b"], work, say=lambda m: None)
    by_id = {r["id"]: r for r in results}
    assert by_id["S03"]["status"] == "failed"
    assert "check the input image" in by_id["S03"]["error"]
    assert all(by_id[s]["status"] == "succeeded" for s in by_id if s != "S03")
    assert len(blocked) == 1


def test_pool_reports_pending_when_every_profile_is_blocked():
    results, blocked = run_pool(SHOTS[:2], ["only"], lambda s, p, c: {"id": s["id"], "status": UPLOAD_REJECTED},
                                say=lambda m: None)
    assert blocked == ["only"]
    assert {r["status"] for r in results} == {"pending"}


def test_pool_gives_each_profile_its_own_context():
    seen = {}

    def work(shot, profile, ctx):
        ctx.setdefault("n", 0)
        ctx["n"] += 1
        seen[profile] = ctx["n"]
        return {"id": shot["id"], "status": "succeeded"}

    run_pool(SHOTS, ["a", "b"], work)
    assert sum(seen.values()) == 6


def test_gen_videos_switches_profiles_on_exit_27(tmp_path, monkeypatch):
    ep = tmp_path / "ep"
    (ep / "assets" / "images").mkdir(parents=True)
    scenes = [{"id": f"S{i}", "video_prompt": "p"} for i in range(4)]
    for s in scenes:
        (ep / "assets" / "images" / f"{s['id']}.jpg").write_bytes(b"x")
    spec = ep / "spec.json"
    spec.write_text(json.dumps({"scenes": scenes}), encoding="utf-8")

    def fake_run(cmd, **kw):
        profile = cmd[cmd.index("--profile") + 1]
        out = Path(cmd[cmd.index("--out-file") + 1])
        if profile == "acc_new":
            return subprocess.CompletedProcess(cmd, 27, json.dumps({"error": {"class": "MediaUploadRejectedError"}}), "")
        out.write_bytes(b"x" * 100)
        return subprocess.CompletedProcess(cmd, 0, "{}", "")

    monkeypatch.setattr(gen_videos.subprocess, "run", fake_run)
    monkeypatch.setattr(gen_videos, "probe_video", lambda p: {"duration": 8.0} if Path(p).exists() else None)
    monkeypatch.setattr(gen_videos, "sleep", lambda s: None)
    monkeypatch.setenv("FLOWREEL_CONFIG", str(tmp_path / "none.toml"))
    rc = gen_videos.main(["--project-dir", str(ep), "--spec", str(spec), "--profiles", "acc_new,acc_ok"])
    assert rc == 0
    st = EpisodeState(ep)
    assert all(st.status("videos", s["id"]) == DONE for s in scenes)


# ---------------------------------------------------------------- music

def test_every_style_builds_a_prompt():
    for key, style in music.STYLES.items():
        p = music.build_prompt(style, topic="brushing teeth")
        assert "about brushing teeth" in p
        if style.instrumental:
            assert "Mandarin" not in p
        else:
            assert "sung in Mandarin Chinese" in p


def test_prompt_overrides():
    s = music.STYLES["kids_pop"]
    p = music.build_prompt(s, bpm=100, language="en", extra="ukulele solo")
    assert "100 bpm" in p and "124 bpm" not in p
    assert "sung in English" in p and p.endswith("ukulele solo")


def test_fmusic_cmd_drops_lyrics_for_instrumental(tmp_path):
    vocal = music.fmusic_cmd("fmusic", "x", tmp_path, lyrics="l.txt", instrumental=False, model="Lyria 3.5")
    inst = music.fmusic_cmd("fmusic", "x", tmp_path, lyrics="l.txt", instrumental=True, model="Lyria 3.5", profile="p2")
    assert vocal[vocal.index("--lyrics") + 1] == "l.txt" and "--instrumental" not in vocal
    assert "--lyrics" not in inst and "--instrumental" in inst
    assert inst[inst.index("--profile") + 1] == "p2"
    assert vocal[vocal.index("--format") + 1] == "wav"


@pytest.fixture
def music_env(tmp_path, monkeypatch):
    monkeypatch.setenv("FLOWREEL_CONFIG", str(tmp_path / "none.toml"))
    monkeypatch.setattr(music.shutil, "which", lambda c: c)
    calls = []

    def fake_run(cmd, **kw):
        calls.append(cmd)
        out = Path(cmd[cmd.index("-o") + 1])
        out.mkdir(parents=True, exist_ok=True)
        wav = out / f"song_{len(calls)}.wav"
        wav.write_bytes(b"RIFF")
        payload = {"conversation_id": "c1", "title": "Song", "clips": [{"id": f"clip{len(calls)}", "files": [str(wav)]}]}
        return subprocess.CompletedProcess(cmd, 0, json.dumps(payload), "")

    monkeypatch.setattr(music.subprocess, "run", fake_run)
    return tmp_path / "ep", calls


def test_music_multi_style_writes_subfolders_and_resumes(music_env):
    ep, calls = music_env
    assert music.main(["--project-dir", str(ep), "--style", "kids_pop,guofeng"]) == 0
    assert (ep / "input" / "music" / "kids_pop").is_dir() and (ep / "input" / "music" / "guofeng").is_dir()
    assert len(calls) == 2
    assert music.main(["--project-dir", str(ep), "--style", "kids_pop,guofeng"]) == 0
    assert len(calls) == 2  # both cached
    assert music.main(["--project-dir", str(ep), "--style", "guofeng", "--redo"]) == 0
    assert len(calls) == 3


def test_music_dry_run_spends_nothing(music_env, capsys):
    ep, calls = music_env
    assert music.main(["--project-dir", str(ep), "--style", "cinematic_tension", "--dry-run"]) == 0
    assert calls == []
    assert "--instrumental" in capsys.readouterr().out


def test_music_rejects_unknown_style(music_env):
    ep, _ = music_env
    assert music.main(["--project-dir", str(ep), "--style", "polka_metal"]) == 2
