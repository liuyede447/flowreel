"""Load settings from config.toml (or $FLOWREEL_CONFIG) with environment overrides."""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Config:
    gflow_profiles: list[str] = field(default_factory=lambda: ["main"])
    image_model: str = "nano2"
    video_model: str = "veo-lite"
    max_credits: int = 30
    voicestudio_cli: str = "voicestudio"
    voicestudio_engine: str = "voxcpm2"
    voicestudio_language: str = "zh"
    sau_dir: str = ""
    douyin_account: str = "main"
    music_cli: str = "fmusic"
    music_profile: str = ""
    music_model: str = "Lyria 3.5"


def _split(value: str) -> list[str]:
    return [p.strip() for p in value.split(",") if p.strip()]


def load(path: str | os.PathLike | None = None) -> Config:
    cfg = Config()
    candidate = Path(path or os.environ.get("FLOWREEL_CONFIG") or "config.toml")
    if candidate.is_file():
        data = tomllib.loads(candidate.read_text(encoding="utf-8"))
        g = data.get("gflow", {})
        v = data.get("voicestudio", {})
        p = data.get("publish", {})
        cfg.gflow_profiles = list(g.get("profiles", cfg.gflow_profiles))
        cfg.image_model = g.get("image_model", cfg.image_model)
        cfg.video_model = g.get("video_model", cfg.video_model)
        cfg.max_credits = int(g.get("max_credits", cfg.max_credits))
        cfg.voicestudio_cli = v.get("cli", cfg.voicestudio_cli)
        cfg.voicestudio_engine = v.get("engine", cfg.voicestudio_engine)
        cfg.voicestudio_language = v.get("language", cfg.voicestudio_language)
        cfg.sau_dir = p.get("sau_dir", cfg.sau_dir)
        cfg.douyin_account = p.get("douyin_account", cfg.douyin_account)
        m = data.get("music", {})
        cfg.music_cli = m.get("cli", cfg.music_cli)
        cfg.music_profile = m.get("profile", cfg.music_profile)
        cfg.music_model = m.get("model", cfg.music_model)

    env = os.environ
    if env.get("FLOWREEL_GFLOW_PROFILES"):
        cfg.gflow_profiles = _split(env["FLOWREEL_GFLOW_PROFILES"])
    if env.get("FLOWREEL_MAX_CREDITS"):
        cfg.max_credits = int(env["FLOWREEL_MAX_CREDITS"])
    if env.get("FLOWREEL_VOICESTUDIO_CLI"):
        cfg.voicestudio_cli = env["FLOWREEL_VOICESTUDIO_CLI"]
    if env.get("FLOWREEL_SAU_DIR"):
        cfg.sau_dir = env["FLOWREEL_SAU_DIR"]
    if env.get("FLOWREEL_FMUSIC_CLI"):
        cfg.music_cli = env["FLOWREEL_FMUSIC_CLI"]
    return cfg
