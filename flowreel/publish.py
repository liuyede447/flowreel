"""Thin wrapper around social-auto-upload (`sau`) for Douyin.

    python -m flowreel.publish douyin --video X_Douyin_1080p.mp4 --title "..." \
        --desc "..." --tags a,b,c --cover-portrait cover_3x4.png [--schedule "2026-12-20 18:00"] [--yes]

Without --yes it only checks the login and prints the command it would run.
Publishing is never automatic: you pass --yes for each upload.

social-auto-upload (https://github.com/dreammis/social-auto-upload) drives the
Douyin web uploader with a saved browser session. It is not an official API:
sessions expire, captchas appear, and automated posting may break the
platform's terms. Install it yourself and point [publish].sau_dir at it.

The AI-content self-declaration is always sent (`--declaration 内容由AI生成`),
as required for AI-generated video in mainland China since 2025-09-01.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from . import config as config_mod

AI_DECLARATION = "内容由AI生成"
DOUYIN_MAX_BYTES = 50 * 1024 * 1024  # the web uploader used here rejects larger files


def sau_executable(sau_dir: str) -> list[str]:
    if sau_dir:
        for rel in (".venv/Scripts/sau.exe", ".venv/bin/sau"):
            p = Path(sau_dir) / rel
            if p.exists():
                return [str(p)]
    found = shutil.which("sau")
    if found:
        return [found]
    raise SystemExit("sau not found. Install social-auto-upload and set [publish].sau_dir or FLOWREEL_SAU_DIR.")


def douyin_upload_cmd(sau: list[str], a: argparse.Namespace) -> list[str]:
    cmd = sau + ["douyin", "upload-video", "--account", a.account, "--file", a.video, "--title", a.title,
                 "--declaration", AI_DECLARATION, "--headless"]
    if a.desc:
        cmd += ["--desc", a.desc]
    if a.tags:
        cmd += ["--tags", a.tags]
    if a.cover_portrait:
        cmd += ["--thumbnail-portrait", a.cover_portrait]
    if a.cover_landscape:
        cmd += ["--thumbnail-landscape", a.cover_landscape]
    if a.schedule:
        cmd += ["--schedule", a.schedule]
    if a.collection:
        cmd += ["--collection", a.collection]
    return cmd


def main(argv: list[str] | None = None) -> int:
    cfg = config_mod.load()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="platform", required=True)
    d = sub.add_parser("douyin")
    d.add_argument("--video", required=True)
    d.add_argument("--title", required=True, help="30 characters or fewer")
    d.add_argument("--desc", default="")
    d.add_argument("--tags", default="", help="comma-separated, without #")
    d.add_argument("--cover-portrait", help="3:4 cover")
    d.add_argument("--cover-landscape", help="4:3 cover")
    d.add_argument("--schedule", help='"YYYY-MM-DD HH:MM"')
    d.add_argument("--collection", help="existing collection name")
    d.add_argument("--account", default=cfg.douyin_account)
    d.add_argument("--yes", action="store_true", help="actually upload")
    a = ap.parse_args(argv)

    video = Path(a.video)
    if not video.is_file():
        print(f"video not found: {video}", file=sys.stderr)
        return 2
    if video.stat().st_size > DOUYIN_MAX_BYTES:
        print(f"{video.name} is {video.stat().st_size / 2**20:.1f} MiB; the Douyin web uploader limit used here is 50 MiB",
              file=sys.stderr)
        return 2
    if len(a.title) > 30:
        print(f"title is {len(a.title)} characters; Douyin allows 30", file=sys.stderr)
        return 2

    sau = sau_executable(cfg.sau_dir)
    cwd = cfg.sau_dir or None
    check = subprocess.run(sau + ["douyin", "check", "--account", a.account], cwd=cwd,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
    print((check.stdout + check.stderr).strip())
    if check.returncode != 0 or "invalid" in (check.stdout + check.stderr).lower():
        print(f"login for account '{a.account}' is not valid; run `sau douyin login --account {a.account}` first",
              file=sys.stderr)
        return 3

    cmd = douyin_upload_cmd(sau, a)
    if not a.yes:
        print("dry run; add --yes to upload:\n  " + subprocess.list2cmdline(cmd))
        return 0
    proc = subprocess.run(cmd, cwd=cwd)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
