"""Batch keyframe generation with gflow (Nano Banana), resumable per shot.

    python -m flowreel.gen_images --project-dir EP --spec EP/project_spec.json [--only ID ...] [--redo ID ...]

Shots with `refs` (character sheets, location masters) use i2i so the same
characters appear in every frame; shots without refs use t2i. Relative ref
paths are resolved against the spec file's folder. Image generation does not
spend Flow video credits.
"""
from __future__ import annotations

import argparse
import json
import random
import shutil
import subprocess
import sys
import time
from pathlib import Path

from PIL import Image

from . import config as config_mod
from .pool import RC_UPLOAD_REJECTED, UPLOAD_REJECTED, run_pool
from .state import DONE, FAILED, RUNNING, EpisodeState

STAGE = "images"
sleep = time.sleep


def valid_image(path: Path) -> tuple[int, int] | None:
    if not path.exists() or path.stat().st_size < 20_000:
        return None
    try:
        with Image.open(path) as im:
            im.verify()
        with Image.open(path) as im:
            return im.size
    except Exception:
        return None


def existing_image(img_dir: Path, sid: str) -> Path | None:
    for ext in (".jpg", ".png", ".jpeg", ".webp"):
        p = img_dir / f"{sid}{ext}"
        if valid_image(p):
            return p
    return None


def resolve_refs(shot: dict, spec_dir: Path) -> list[Path]:
    refs = []
    for r in shot.get("refs", []):
        p = Path(r)
        p = p if p.is_absolute() else spec_dir / p
        if p.exists():
            refs.append(p)
        else:
            print(f"warning: ref not found for {shot['id']}: {p}", flush=True)
    return refs


def generate_one(shot, ep: Path, spec_dir: Path, state: EpisodeState, profile: str, model: str,
                 aspect: str, project_name: str, project_id: str | None):
    sid = shot["id"]
    img_dir = ep / "assets" / "images"
    found = existing_image(img_dir, sid)
    if found:
        if state.status(STAGE, sid) != DONE:
            state.update(STAGE, sid, status=DONE, path=str(found))
        return {"id": sid, "status": "cached"}, project_id

    out_path = img_dir / f"{sid}.jpg"
    refs = resolve_refs(shot, spec_dir)
    mode = "i2i" if refs else "t2i"
    base = ["gflow", "image", mode, shot["image_prompt"], "--model", model, "--aspect", aspect,
            "--profile", profile, "--out-file", str(out_path), "--json"]
    for r in refs:
        base += ["--ref", str(r)]

    attempts = state.get(STAGE, sid).get("attempts", 0)
    last_err = None
    for n in range(1, 3):
        attempts += 1
        cmd = base + (["--project", project_id] if project_id else ["--project-name", project_name])
        state.update(STAGE, sid, status=RUNNING, attempts=attempts, profile=profile, mode=mode)
        print(f"[{profile}] image {mode} {sid} (attempt {n})", flush=True)
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=240,
                                  encoding="utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            last_err = "timeout after 240s"
            state.update(STAGE, sid, status=FAILED, error=last_err)
            continue
        found = existing_image(img_dir, sid)
        if proc.returncode == 0 and found:
            i = proc.stdout.find("{")
            meta = {}
            if i >= 0:
                try:
                    meta = json.loads(proc.stdout[i:])
                except json.JSONDecodeError:
                    pass
            project_id = meta.get("project_id") or project_id
            state.update(STAGE, sid, status=DONE, path=str(found), error=None,
                         media_id=meta.get("media_id"), refs=[r.name for r in refs])
            return {"id": sid, "status": "succeeded"}, project_id
        if proc.returncode == RC_UPLOAD_REJECTED:
            state.update(STAGE, sid, status=FAILED,
                         error=f"upload rejected on profile {profile} (exit 27): accept Flow's 'Rights to use this image' once by hand")
            return {"id": sid, "status": UPLOAD_REJECTED, "profile": profile}, None
        last_err = f"rc={proc.returncode} {(proc.stderr or '')[-250:]}"
        state.update(STAGE, sid, status=FAILED, error=last_err)
        project_id = None  # a warm project can start refusing; retry in a fresh one
        sleep(3.0)
    return {"id": sid, "status": "failed", "error": last_err}, project_id


def main(argv: list[str] | None = None) -> int:
    cfg = config_mod.load()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project-dir", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--profiles", default=",".join(cfg.gflow_profiles))
    ap.add_argument("--model", default=cfg.image_model)
    ap.add_argument("--aspect", default="16:9")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--redo", nargs="*")
    a = ap.parse_args(argv)

    ep = Path(a.project_dir)
    spec_path = Path(a.spec)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    state = EpisodeState(ep)
    img_dir = ep / "assets" / "images"
    img_dir.mkdir(parents=True, exist_ok=True)

    redo = set(a.redo or [])
    for sid in redo:
        old = existing_image(img_dir, sid)
        if old:
            dst = ep / "logs" / "rejected_images"
            dst.mkdir(parents=True, exist_ok=True)
            shutil.move(str(old), str(dst / f"{sid}__{time.strftime('%Y%m%d-%H%M%S')}{old.suffix}"))
        state.reset(STAGE, sid)
    wanted = set(a.only or []) | redo
    selected = [s for s in spec["scenes"] if not wanted or s["id"] in wanted]

    profiles = [p.strip() for p in a.profiles.split(",") if p.strip()]
    name = spec.get("slug", "flowreel")

    def work(shot, profile, ctx):
        # ctx keeps each profile's warm gflow project between shots
        res, ctx["project_id"] = generate_one(shot, ep, spec_path.parent, state, profile, a.model, a.aspect,
                                              f"{name}_{profile}", ctx.get("project_id"))
        return res

    def pause(res):
        if res["status"] != "cached":
            sleep(random.uniform(1.5, 3.0))

    results, blocked = run_pool(selected, profiles, work, pause)
    bad = [r for r in results if r["status"] not in ("succeeded", "cached")]
    summary = {"total": len(results), "not_done": len(bad), "state": state.summary(STAGE)}
    if blocked:
        summary["profiles_skipped"] = blocked
    print(json.dumps(summary, ensure_ascii=False))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
