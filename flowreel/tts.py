"""Dialogue lines to WAV through the VoiceStudio CLI, resumable per line.

    python -m flowreel.tts --project-dir EP --lines EP/lines.json [--only S02_alien] [--redo S03_mom]

lines.json:
    {"voices": {"alien": {"voice": "<saved VoiceStudio voice name or id>",
                          "instruct": "flat, polite, slightly fast", "seed": 3}},
     "lines":  [{"id": "S02_alien", "speaker": "alien", "text": "..."}]}

Writes EP/audio_lines/<id>.wav and EP/audio_lines/durations.json, which the
editing step uses to fit each line inside its clip.

VoiceStudio (AGPL-3.0, https://github.com/debpalash/VoiceStudio) is called as a
separate program; nothing from it is bundled here. Create and lock voices in the
app first (`voicestudio voices --help`), then refer to them by name or id.
Only clone voices you have the right to use.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from . import config as config_mod
from .state import DONE, FAILED, RUNNING, EpisodeState

STAGE = "tts"


def duration(path: Path) -> float | None:
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                              "-of", "csv=p=0", str(path)], capture_output=True, text=True, timeout=20).stdout
        return round(float(out.strip()), 3)
    except (ValueError, subprocess.SubprocessError, OSError):
        return None


def speak_cmd(cli: str, voice: dict, text: str, out: Path, engine: str, language: str) -> list[str]:
    cmd = [cli, "--json", "--timeout", "1800", "speak", "--voice", voice["voice"],
           "--engine", voice.get("engine", engine), "--language", voice.get("language", language),
           "--overwrite", "-o", str(out)]
    if voice.get("seed") is not None:
        cmd += ["--seed", str(voice["seed"])]
    if voice.get("instruct"):
        cmd += ["--instruct", voice["instruct"]]
    if voice.get("speed"):
        cmd += ["--speed", str(voice["speed"])]
    return cmd + [text]


def synth_line(line: dict, voices: dict, out_dir: Path, state: EpisodeState, cli: str,
               engine: str, language: str) -> dict:
    lid = line["id"]
    out = out_dir / f"{lid}.wav"
    if out.exists() and out.stat().st_size > 1000 and state.status(STAGE, lid) == DONE:
        return {"id": lid, "status": "cached", "dur": state.get(STAGE, lid).get("dur")}
    voice = voices[line["speaker"]]
    attempts = state.get(STAGE, lid).get("attempts", 0) + 1
    state.update(STAGE, lid, status=RUNNING, attempts=attempts, speaker=line["speaker"])
    proc = subprocess.run(speak_cmd(cli, voice, line["text"], out, engine, language),
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    dur = duration(out) if proc.returncode == 0 else None
    if dur:
        state.update(STAGE, lid, status=DONE, path=str(out), dur=dur, error=None)
        return {"id": lid, "status": "succeeded", "dur": dur}
    err = (proc.stderr or proc.stdout or "")[-300:]
    state.update(STAGE, lid, status=FAILED, error=err)
    return {"id": lid, "status": "failed", "error": err}


def main(argv: list[str] | None = None) -> int:
    cfg = config_mod.load()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project-dir", required=True)
    ap.add_argument("--lines", required=True)
    ap.add_argument("--cli", default=cfg.voicestudio_cli)
    ap.add_argument("--engine", default=cfg.voicestudio_engine)
    ap.add_argument("--language", default=cfg.voicestudio_language)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--redo", nargs="*")
    a = ap.parse_args(argv)

    if not shutil.which(a.cli) and not Path(a.cli).exists():
        print(f"VoiceStudio CLI not found: {a.cli}. Set [voicestudio].cli or FLOWREEL_VOICESTUDIO_CLI.", file=sys.stderr)
        return 2

    ep = Path(a.project_dir)
    data = json.loads(Path(a.lines).read_text(encoding="utf-8"))
    out_dir = ep / "audio_lines"
    out_dir.mkdir(parents=True, exist_ok=True)
    state = EpisodeState(ep)

    redo = set(a.redo or [])
    for lid in redo:
        old = out_dir / f"{lid}.wav"
        if old.exists():
            dst = ep / "logs" / "rejected_audio"
            dst.mkdir(parents=True, exist_ok=True)
            shutil.move(str(old), str(dst / f"{lid}__{time.strftime('%Y%m%d-%H%M%S')}.wav"))
        state.reset(STAGE, lid)
    wanted = set(a.only or []) | redo

    results = []
    for line in data["lines"]:
        if wanted and line["id"] not in wanted:
            continue
        r = synth_line(line, data["voices"], out_dir, state, a.cli, a.engine, a.language)
        print(f"{r['id']:24s} {r['status']:10s} {r.get('dur') or r.get('error', '')}", flush=True)
        results.append(r)

    durations = {lid: e.get("dur") for lid, e in state._data["stages"].get(STAGE, {}).items() if e.get("dur")}
    (out_dir / "durations.json").write_text(json.dumps(durations, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if any(r["status"] == "failed" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
