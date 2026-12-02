"""Batch image-to-video generation with gflow (Veo), resumable per shot.

    python -m flowreel.gen_videos --project-dir EP --spec EP/project_spec.json
    python -m flowreel.gen_videos --project-dir EP --spec ... --only 26_Chorus
    python -m flowreel.gen_videos --project-dir EP --spec ... --redo 26_Chorus
    python -m flowreel.gen_videos --project-dir EP --spec ... --status

Each shot's progress lives in EP/state.json (see flowreel.state). A rerun skips
shots that are done and starts with any shot that was billed but not
downloaded, pulling it back with `gflow data download` for 0 credits.
--redo moves the current clip to logs/rejected_videos/ and generates it again.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import config as config_mod
from .pool import RC_UPLOAD_REJECTED, UPLOAD_REJECTED, run_pool
from .state import BILLED, DONE, FAILED, RUNNING, EpisodeState

STAGE = "videos"
RC_DOWNLOAD_FAILED_AFTER_BILLING = 6
RC_NOT_BILLED_RETRYABLE = 10

sleep = time.sleep  # patched in tests


def probe_video(path: str | os.PathLike) -> dict | None:
    path = str(path)
    if not os.path.exists(path) or os.path.getsize(path) < 50_000:
        return None
    try:
        out = subprocess.check_output(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", path],
            text=True, encoding="utf-8", timeout=20,
        )
    except (subprocess.SubprocessError, OSError):
        return None
    info = json.loads(out)
    vstreams = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    dur = float(info.get("format", {}).get("duration", 0) or 0)
    if not vstreams or dur < 1.0:
        return None
    return {"width": vstreams[0].get("width"), "height": vstreams[0].get("height"),
            "duration": round(dur, 3), "size_bytes": os.path.getsize(path)}


def _parse_json(stdout: str) -> dict:
    i = (stdout or "").find("{")
    if i < 0:
        return {}
    try:
        return json.loads(stdout[i:])
    except json.JSONDecodeError:
        return {}


def find_keyframe(img_dir: Path, shot_id: str) -> Path | None:
    for ext in (".jpg", ".png", ".jpeg", ".webp"):
        p = img_dir / f"{shot_id}{ext}"
        if p.exists():
            return p
    return None


def recover_media(media_id: str, profile: str, out_path: Path, tmp_dir: Path) -> dict | None:
    """Download an already-billed clip by media id. Costs no credits."""
    tmp_dir.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        ["gflow", "data", "download", media_id, "--profile", profile, "--out", str(tmp_dir), "--json"],
        capture_output=True, text=True, timeout=120, encoding="utf-8", errors="replace",
    )
    if proc.returncode != 0:
        return None
    for fn in os.listdir(tmp_dir):
        if media_id in fn and fn.endswith(".mp4"):
            shutil.move(str(tmp_dir / fn), str(out_path))
            return probe_video(out_path)
    return None


def archive_existing(ep: Path, shot_id: str) -> Path | None:
    src = ep / "assets" / "videos" / f"{shot_id}.mp4"
    if not src.exists():
        return None
    dst_dir = ep / "logs" / "rejected_videos"
    dst_dir.mkdir(parents=True, exist_ok=True)
    dst = dst_dir / f"{shot_id}__{time.strftime('%Y%m%d-%H%M%S')}.mp4"
    shutil.move(str(src), str(dst))
    return dst


def generate_one(shot: dict, ep: Path, state: EpisodeState, profile: str, model: str,
                 aspect: str, max_credits: int, max_attempts: int = 3) -> dict:
    sid = shot["id"]
    out_path = ep / "assets" / "videos" / f"{sid}.mp4"
    logs_dir = ep / "logs"
    entry = state.get(STAGE, sid)

    meta = probe_video(out_path)
    if meta:
        if entry["status"] != DONE:
            state.update(STAGE, sid, status=DONE, path=str(out_path), **meta)
        return {"id": sid, "status": "cached", **meta}

    if entry["status"] == BILLED and entry.get("media_id"):
        rec = recover_media(entry["media_id"], entry.get("profile", profile), out_path, logs_dir / "recovered")
        if rec:
            state.update(STAGE, sid, status=DONE, recovered=True, path=str(out_path), **rec)
            return {"id": sid, "status": "recovered", **rec}

    keyframe = find_keyframe(ep / "assets" / "images", sid)
    if not keyframe:
        state.update(STAGE, sid, status=FAILED, error=f"missing keyframe for {sid}")
        return {"id": sid, "status": "failed", "error": f"missing keyframe for {sid}"}

    cmd = ["gflow", "video", "i2v", "--initial-frame", str(keyframe), shot["video_prompt"],
           "--model", model, "--aspect", aspect, "--profile", profile,
           "--max-credits", str(max_credits), "--out-file", str(out_path), "--json"]

    attempts = entry.get("attempts", 0)
    last_err = None
    for n in range(1, max_attempts + 1):
        attempts += 1
        state.update(STAGE, sid, status=RUNNING, attempts=attempts, profile=profile, model=model)
        print(f"[{profile}] i2v {sid} (attempt {n})", flush=True)
        t0 = time.time()
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=420,
                                  encoding="utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            last_err = "timeout after 420s"
            state.update(STAGE, sid, status=FAILED, error=last_err)
            continue
        result = _parse_json(proc.stdout)
        meta = probe_video(out_path)
        if proc.returncode == 0 and meta:
            state.update(STAGE, sid, status=DONE, path=str(out_path), error=None,
                         media_id=result.get("media_id"), credits=result.get("quoted_credits"),
                         elapsed_sec=round(time.time() - t0, 1), **meta)
            return {"id": sid, "status": "succeeded", **meta}

        err = result.get("error") or {}
        if proc.returncode == RC_UPLOAD_REJECTED or err.get("class") == "MediaUploadRejectedError":
            state.update(STAGE, sid, status=FAILED,
                         error=f"upload rejected on profile {profile} (exit 27): accept Flow's 'Rights to use this image' once by hand")
            return {"id": sid, "status": UPLOAD_REJECTED, "profile": profile}
        if proc.returncode == RC_DOWNLOAD_FAILED_AFTER_BILLING:
            media_id = err.get("operation_id") or result.get("media_id")
            if media_id:
                # Record first, so a crash during recovery still leaves the id on disk.
                state.update(STAGE, sid, status=BILLED, media_id=media_id, error="download failed after billing")
                sleep(5.0)
                rec = recover_media(media_id, profile, out_path, logs_dir / "recovered")
                if rec:
                    state.update(STAGE, sid, status=DONE, recovered=True, path=str(out_path), **rec)
                    return {"id": sid, "status": "recovered", **rec}
                # Billed: never regenerate automatically. The next run retries the free download.
                return {"id": sid, "status": BILLED, "media_id": media_id}

        last_err = f"rc={proc.returncode} {err.get('class') or ''} {(proc.stderr or '')[-250:]}".strip()
        state.update(STAGE, sid, status=FAILED, error=last_err)
        print(f"[{profile}] FAIL {sid}: {last_err}", flush=True)
        if proc.returncode != RC_NOT_BILLED_RETRYABLE and n >= 2:
            break
        sleep(15.0 if proc.returncode == RC_NOT_BILLED_RETRYABLE else 6.0)

    return {"id": sid, "status": "failed", "error": last_err}


def print_status(scenes: list[dict], state: EpisodeState) -> None:
    for s in scenes:
        e = state.get(STAGE, s["id"])
        extra = e.get("error") or e.get("media_id") or ""
        print(f"{s['id']:28s} {e['status']:24s} attempts={e.get('attempts', 0)} {extra}")
    print(state.summary(STAGE))


def main(argv: list[str] | None = None) -> int:
    cfg = config_mod.load()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project-dir", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--profiles", default=",".join(cfg.gflow_profiles))
    ap.add_argument("--model", default=cfg.video_model)
    ap.add_argument("--aspect", default="16:9")
    ap.add_argument("--max-credits", type=int, default=cfg.max_credits)
    ap.add_argument("--only", nargs="*", help="generate only these shot ids")
    ap.add_argument("--redo", nargs="*", help="archive these shots' clips and generate them again")
    ap.add_argument("--status", action="store_true", help="print shot state and exit")
    a = ap.parse_args(argv)

    ep = Path(a.project_dir)
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    scenes = spec["scenes"]
    state = EpisodeState(ep)
    if a.status:
        print_status(scenes, state)
        return 0

    redo = set(a.redo or [])
    for sid in redo:
        moved = archive_existing(ep, sid)
        state.reset(STAGE, sid)
        print(f"redo {sid}: archived to {moved}" if moved else f"redo {sid}: no existing clip")
    wanted = set(a.only or []) | redo
    selected = [s for s in scenes if not wanted or s["id"] in wanted]

    (ep / "assets" / "videos").mkdir(parents=True, exist_ok=True)
    profiles = [p.strip() for p in a.profiles.split(",") if p.strip()]

    def work(shot, profile, ctx):
        return generate_one(shot, ep, state, profile, a.model, a.aspect, a.max_credits)

    def pause(res):
        if res["status"] != "cached":
            sleep(random.uniform(2.0, 4.0))

    results, blocked = run_pool(selected, profiles, work, pause)
    bad = [r for r in results if r["status"] not in ("succeeded", "cached", "recovered")]
    summary = {"total": len(results), "not_done": len(bad), "state": state.summary(STAGE)}
    if blocked:
        summary["profiles_skipped"] = blocked
    print(json.dumps(summary, ensure_ascii=False))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
