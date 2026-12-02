"""gen_videos resume / redo / billing-recovery behaviour, with gflow faked. Spends no credits."""
import json
import subprocess
from pathlib import Path

import pytest

from flowreel import gen_videos
from flowreel.state import BILLED, DONE, EpisodeState


class FakeGflow:
    """Stands in for subprocess.run. `plan` maps shot id -> list of exit codes for successive i2v calls."""

    def __init__(self, plan=None, recover_ok=True):
        self.plan = {k: list(v) for k, v in (plan or {}).items()}
        self.recover_ok = recover_ok
        self.i2v_calls: list[str] = []
        self.download_calls: list[str] = []

    def __call__(self, cmd, **kw):
        if cmd[:3] == ["gflow", "video", "i2v"]:
            out = Path(cmd[cmd.index("--out-file") + 1])
            sid = out.stem
            self.i2v_calls.append(sid)
            rc = self.plan.get(sid, [0]).pop(0) if self.plan.get(sid) else 0
            if rc == 0:
                out.write_bytes(b"x" * 100)
                return subprocess.CompletedProcess(cmd, 0, json.dumps({"media_id": f"m-{sid}", "quoted_credits": 10}), "")
            if rc == 6:
                return subprocess.CompletedProcess(cmd, 6, json.dumps({"error": {"class": "MediaDownloadError", "operation_id": f"op-{sid}"}}), "download failed")
            return subprocess.CompletedProcess(cmd, rc, json.dumps({"error": {"class": "Transient"}}), "busy")
        if cmd[:3] == ["gflow", "data", "download"]:
            media_id = cmd[3]
            self.download_calls.append(media_id)
            if not self.recover_ok:
                return subprocess.CompletedProcess(cmd, 1, "", "not ready")
            out_dir = Path(cmd[cmd.index("--out") + 1])
            out_dir.mkdir(parents=True, exist_ok=True)
            (out_dir / f"{media_id}.mp4").write_bytes(b"x" * 100)
            return subprocess.CompletedProcess(cmd, 0, "{}", "")
        raise AssertionError(f"unexpected command {cmd}")


def fake_probe(path):
    p = Path(path)
    return {"width": 1280, "height": 720, "duration": 8.0, "size_bytes": p.stat().st_size} if p.exists() else None


@pytest.fixture
def episode(tmp_path, monkeypatch):
    ep = tmp_path / "ep"
    (ep / "assets" / "images").mkdir(parents=True)
    scenes = [{"id": f"S{i:02d}", "video_prompt": f"shot {i}"} for i in range(1, 4)]
    for s in scenes:
        (ep / "assets" / "images" / f"{s['id']}.jpg").write_bytes(b"img")
    spec = ep / "project_spec.json"
    spec.write_text(json.dumps({"scenes": scenes}), encoding="utf-8")
    monkeypatch.setattr(gen_videos, "probe_video", fake_probe)
    monkeypatch.setattr(gen_videos, "sleep", lambda s: None)
    monkeypatch.setenv("FLOWREEL_CONFIG", str(tmp_path / "missing.toml"))
    return ep, spec


def run(ep, spec, monkeypatch, fake, *extra):
    monkeypatch.setattr(gen_videos.subprocess, "run", fake)
    return gen_videos.main(["--project-dir", str(ep), "--spec", str(spec), "--profiles", "p1", *extra])


def test_fresh_run_generates_every_shot(episode, monkeypatch):
    ep, spec = episode
    fake = FakeGflow()
    assert run(ep, spec, monkeypatch, fake) == 0
    assert sorted(fake.i2v_calls) == ["S01", "S02", "S03"]
    st = EpisodeState(ep)
    assert all(st.status("videos", s) == DONE for s in ("S01", "S02", "S03"))
    assert st.get("videos", "S01")["media_id"] == "m-S01"


def test_resume_skips_done_shots(episode, monkeypatch):
    ep, spec = episode
    # First run: S02 fails twice with a non-retryable code.
    first = FakeGflow(plan={"S02": [1, 1]})
    assert run(ep, spec, monkeypatch, first) == 1
    assert EpisodeState(ep).status("videos", "S02") == "failed"
    # Second run only touches S02.
    second = FakeGflow()
    assert run(ep, spec, monkeypatch, second) == 0
    assert second.i2v_calls == ["S02"]


def test_existing_clip_without_state_counts_as_done(episode, monkeypatch):
    ep, spec = episode
    vids = ep / "assets" / "videos"
    vids.mkdir(parents=True)
    (vids / "S01.mp4").write_bytes(b"old")
    fake = FakeGflow()
    assert run(ep, spec, monkeypatch, fake, "--only", "S01") == 0
    assert fake.i2v_calls == []
    assert EpisodeState(ep).status("videos", "S01") == DONE


def test_redo_archives_and_regenerates(episode, monkeypatch):
    ep, spec = episode
    assert run(ep, spec, monkeypatch, FakeGflow()) == 0
    fake = FakeGflow()
    assert run(ep, spec, monkeypatch, fake, "--redo", "S02") == 0
    assert fake.i2v_calls == ["S02"]
    rejected = list((ep / "logs" / "rejected_videos").glob("S02__*.mp4"))
    assert len(rejected) == 1
    assert (ep / "assets" / "videos" / "S02.mp4").exists()


def test_retryable_rc10_retries_then_succeeds(episode, monkeypatch):
    ep, spec = episode
    fake = FakeGflow(plan={"S01": [10, 10, 0]})
    assert run(ep, spec, monkeypatch, fake, "--only", "S01") == 0
    assert fake.i2v_calls == ["S01", "S01", "S01"]
    assert EpisodeState(ep).get("videos", "S01")["attempts"] == 3


def test_billed_download_failure_is_recovered_for_free(episode, monkeypatch):
    ep, spec = episode
    fake = FakeGflow(plan={"S01": [6]})
    assert run(ep, spec, monkeypatch, fake, "--only", "S01") == 0
    assert fake.i2v_calls == ["S01"]
    assert fake.download_calls == ["op-S01"]
    entry = EpisodeState(ep).get("videos", "S01")
    assert entry["status"] == DONE and entry["recovered"] is True


def test_billed_clip_is_never_regenerated_and_next_run_recovers(episode, monkeypatch):
    ep, spec = episode
    fake = FakeGflow(plan={"S01": [6]}, recover_ok=False)
    assert run(ep, spec, monkeypatch, fake, "--only", "S01") == 1
    entry = EpisodeState(ep).get("videos", "S01")
    assert entry["status"] == BILLED and entry["media_id"] == "op-S01"
    assert fake.i2v_calls == ["S01"]  # no second paid attempt

    later = FakeGflow()
    assert run(ep, spec, monkeypatch, later, "--only", "S01") == 0
    assert later.i2v_calls == []
    assert later.download_calls == ["op-S01"]
    assert EpisodeState(ep).status("videos", "S01") == DONE


def test_missing_keyframe_fails_without_calling_gflow(episode, monkeypatch):
    ep, spec = episode
    (ep / "assets" / "images" / "S03.jpg").unlink()
    fake = FakeGflow()
    assert run(ep, spec, monkeypatch, fake, "--only", "S03") == 1
    assert fake.i2v_calls == []
