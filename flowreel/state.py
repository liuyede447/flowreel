"""Per-episode shot state, persisted to <episode>/state.json.

The spec (project_spec.json) says what each shot should be. This file records
what has happened to it: status, attempts, the gflow media id, credits and the
last error. A crash or Ctrl-C leaves state.json consistent, so the next run
continues from the first shot that is not done.

Layout:
    {"version": 1,
     "stages": {"videos": {"<shot id>": {"status": "done", "attempts": 1, ...}}}}

Statuses: pending, running, done, failed, billed_not_downloaded.
`billed_not_downloaded` means gflow charged for the clip but the download
failed (exit 6); the next run tries the 0-credit `gflow data download` first.
"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Any

PENDING = "pending"
RUNNING = "running"
DONE = "done"
FAILED = "failed"
BILLED = "billed_not_downloaded"


class EpisodeState:
    def __init__(self, episode_dir: str | os.PathLike):
        self.path = Path(episode_dir) / "state.json"
        self._lock = threading.Lock()
        self._data: dict[str, Any] = {"version": 1, "stages": {}}
        if self.path.is_file():
            self._data = json.loads(self.path.read_text(encoding="utf-8"))
            self._data.setdefault("stages", {})

    def get(self, stage: str, shot_id: str) -> dict[str, Any]:
        with self._lock:
            return dict(self._data["stages"].get(stage, {}).get(shot_id, {"status": PENDING, "attempts": 0}))

    def status(self, stage: str, shot_id: str) -> str:
        return self.get(stage, shot_id)["status"]

    def update(self, stage: str, shot_id: str, **fields: Any) -> dict[str, Any]:
        with self._lock:
            shots = self._data["stages"].setdefault(stage, {})
            entry = shots.setdefault(shot_id, {"status": PENDING, "attempts": 0})
            entry.update(fields)
            entry["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
            self._save_locked()
            return dict(entry)

    def reset(self, stage: str, shot_id: str) -> None:
        with self._lock:
            self._data["stages"].setdefault(stage, {}).pop(shot_id, None)
            self._save_locked()

    def summary(self, stage: str) -> dict[str, int]:
        with self._lock:
            counts: dict[str, int] = {}
            for entry in self._data["stages"].get(stage, {}).values():
                counts[entry["status"]] = counts.get(entry["status"], 0) + 1
            return counts

    def _save_locked(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)
