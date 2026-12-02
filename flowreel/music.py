"""Songs and background music from Google Flow Music (Lyria) through flowmusic-cli, with style presets.

    python -m flowreel.music --list
    python -m flowreel.music --project-dir EP --style kids_pop --lyrics EP/input/lyrics.txt --topic "brushing teeth"
    python -m flowreel.music --project-dir EP --style kids_pop,dino_rock,guofeng --lyrics ...   # A/B several styles
    python -m flowreel.music --project-dir EP --style cinematic_tension --dry-run              # print, spend nothing

One style writes to EP/input/music/. Several styles write to EP/input/music/<style>/ so
you can listen and pick. Progress is kept in EP/state.json (stage "music"), so a rerun
skips styles that already have audio; --redo regenerates them.

flowmusic-cli: https://github.com/JvanLeeuwen4/flowmusic-cli (MIT, unofficial). It uses
your own Flow Music account and credits; run `fmusic auth login` once first.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from . import config as config_mod
from .state import DONE, FAILED, RUNNING, EpisodeState

STAGE = "music"


@dataclass(frozen=True)
class Style:
    label: str          # shown in --list
    use: str            # what it suits
    prompt: str         # sent to the Flow Music producer
    bpm: int | None
    instrumental: bool = False


STYLES: dict[str, Style] = {
    # Kids songs
    "kids_pop": Style("儿歌流行", "知识点清单、字母、数字、水果",
                      "super catchy modern kids pop sing-along, bright marimba and xylophone lead, playful slap bass, "
                      "handclaps on 2 and 4, call-and-response hook, joyful kid-friendly energy", 124),
    "nursery_rhyme": Style("经典童谣", "低龄、慢节奏认知",
                           "gentle classic nursery rhyme, simple repeating melody, ukulele and glockenspiel, "
                           "warm soft vocals, easy to sing along", 104),
    "habit_song": Style("习惯养成", "刷牙、洗手、收玩具",
                        "upbeat routine song for toddlers, step-by-step action lyrics, bouncy piano and claps, "
                        "clear spoken cues between lines, encouraging tone", 112),
    "freeze_dance": Style("冰冻舞跟跳", "互动跟跳、停顿游戏",
                          "high-energy kids dance track with sudden full stops for a freeze game, punchy drums, "
                          "funky bass, shouted 'freeze!' cues, party feeling", 130),
    "lullaby": Style("摇篮曲", "哄睡长版",
                     "soothing lullaby, soft music box and felt piano, slow gentle female vocals, "
                     "warm pads, very calm, no drums", 66),
    "dino_rock": Style("恐龙摇滚", "恐龙、挖掘机等兴趣题材",
                       "kids rock band anthem, crunchy electric guitars, big stomping drums, roaring backing vocals, "
                       "fun and loud but friendly", 140),
    "kids_edm": Style("电子舞曲", "跳舞、律动",
                      "kid-friendly EDM pop, bright synth leads, four-on-the-floor kick, build-up and playful drop, "
                      "chantable chorus", 128),
    "kids_hiphop": Style("童趣说唱", "口诀、顺口溜",
                         "playful kids hip-hop, boom-bap beat, bouncy bass, rhythmic rap verses with a sung hook, "
                         "clean and positive", 95),
    # Holidays
    "christmas": Style("圣诞", "圣诞节前 1–2 周",
                       "festive Christmas pop, sleigh bells, jingle percussion, brass stabs, warm choir backing, "
                       "cozy and joyful", 120),
    "chinese_new_year": Style("春节", "春节、元宵",
                              "festive Chinese New Year pop, guzheng and suona melody, lion-dance drums and gongs, "
                              "bright celebratory vocals", 120),
    # Chinese styles
    "guofeng": Style("国风", "古诗、成语、传统文化",
                     "Chinese guofeng pop, erhu and dizi melody, pipa plucks, pentatonic scale, "
                     "soft modern drums, elegant vocals", 88),
    # Background music for short dramas (instrumental)
    "warm_acoustic": Style("温情吉他", "亲情、回忆段落", "warm acoustic guitar and soft piano, gentle strings, "
                           "nostalgic and tender, instrumental background score", 76, True),
    "cinematic_tension": Style("悬疑紧张", "反转前、揭秘段落", "cinematic tension underscore, low pulsing synth, "
                               "ticking percussion, rising strings, suspenseful, instrumental", 90, True),
    "comedy_quirky": Style("搞笑轻快", "喜剧、反差桥段", "quirky comedic underscore, pizzicato strings, bassoon, "
                           "woodblock hits, playful and light, instrumental", 110, True),
    "sci_fi_ambient": Style("科幻氛围", "外星人、太空题材", "spacious sci-fi ambient score, shimmering synth pads, "
                            "soft arpeggios, distant choir, wonder and mystery, instrumental", 80, True),
    "lofi_study": Style("Lo-fi 学习", "学习陪伴、长视频背景", "lo-fi hip-hop study beat, dusty drums, mellow Rhodes, "
                        "vinyl crackle, relaxed, instrumental", 80, True),
}

LANGUAGE_HINTS = {
    "zh": "sung in Mandarin Chinese",
    "en": "sung in English",
    "bilingual": "sung mainly in Mandarin Chinese with key words in English",
}


def build_prompt(style: Style, topic: str = "", bpm: int | None = None, language: str = "zh",
                 extra: str = "", instrumental: bool | None = None) -> str:
    parts = [style.prompt]
    if topic:
        parts.append(f"about {topic}")
    tempo = bpm or style.bpm
    if tempo:
        parts.append(f"{tempo} bpm")
    if not (style.instrumental if instrumental is None else instrumental):
        parts.append(LANGUAGE_HINTS.get(language, language))
    if extra:
        parts.append(extra)
    return ", ".join(parts)


def fmusic_cmd(cli: str, prompt: str, out_dir: Path, *, lyrics: str | None, instrumental: bool,
               model: str, profile: str = "") -> list[str]:
    cmd = [cli, "--json"]
    if profile:
        cmd += ["--profile", profile]
    cmd += ["generate", prompt, "--model", model, "--format", "wav", "--cover", "-o", str(out_dir)]
    if instrumental:
        cmd.append("--instrumental")
    elif lyrics:
        cmd += ["--lyrics", lyrics]
    return cmd


def _pad(text: str, cells: int) -> str:
    """Left-align in a terminal where CJK characters take two cells."""
    width = sum(2 if ord(c) > 0x2E80 else 1 for c in text)
    return text + " " * max(0, cells - width)


def print_styles() -> None:
    width = max(len(k) for k in STYLES)
    print(f"{'style':{width}s}  {_pad('风格', 12)}{'BPM':>4s}  {_pad('人声', 8)}适合")
    for key, s in STYLES.items():
        vocal = "纯音乐" if s.instrumental else "演唱"
        print(f"{key:{width}s}  {_pad(s.label, 12)}{str(s.bpm or '-'):>4s}  {_pad(vocal, 8)}{s.use}")


def generate_style(key: str, ep: Path, out_dir: Path, state: EpisodeState, a: argparse.Namespace, cli: str) -> dict:
    style = STYLES[key]
    entry = state.get(STAGE, key)
    if entry["status"] == DONE and all(Path(f).exists() for f in entry.get("files", [])) and entry.get("files"):
        return {"style": key, "status": "cached", "files": entry["files"]}
    instrumental = a.instrumental or style.instrumental
    prompt = build_prompt(style, a.topic, a.bpm, a.language, a.extra, instrumental)
    cmd = fmusic_cmd(cli, prompt, out_dir, lyrics=a.lyrics, instrumental=instrumental,
                     model=a.model, profile=a.music_profile)
    if a.dry_run:
        print(f"[{key}] {subprocess.list2cmdline(cmd)}")
        return {"style": key, "status": "dry_run"}
    out_dir.mkdir(parents=True, exist_ok=True)
    state.update(STAGE, key, status=RUNNING, attempts=entry.get("attempts", 0) + 1, prompt=prompt)
    print(f"[{key}] generating: {prompt}", flush=True)
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    payload = {}
    i = (proc.stdout or "").find("{")
    if i >= 0:
        try:
            payload = json.loads(proc.stdout[i:])
        except json.JSONDecodeError:
            pass
    files = [f for c in payload.get("clips", []) for f in c.get("files", [])]
    if proc.returncode == 0 and files:
        state.update(STAGE, key, status=DONE, files=files, title=payload.get("title"),
                     conversation_id=payload.get("conversation_id"),
                     clip_ids=[c.get("id") for c in payload.get("clips", [])], error=None)
        return {"style": key, "status": "succeeded", "files": files}
    err = (proc.stderr or payload.get("message") or "no audio produced")[-300:]
    if proc.returncode == 3:
        err = "Flow Music session expired: run `fmusic auth login`. " + err
    state.update(STAGE, key, status=FAILED, error=err)
    return {"style": key, "status": "failed", "error": err}


def main(argv: list[str] | None = None) -> int:
    cfg = config_mod.load()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--list", action="store_true", help="list style presets and exit")
    ap.add_argument("--project-dir")
    ap.add_argument("--style", default="kids_pop", help="one preset, or several separated by commas")
    ap.add_argument("--lyrics", help="lyrics file (ignored for instrumental styles)")
    ap.add_argument("--topic", default="", help='what the song is about, e.g. "brushing teeth"')
    ap.add_argument("--language", default="zh", choices=sorted(LANGUAGE_HINTS))
    ap.add_argument("--bpm", type=int, help="override the preset tempo")
    ap.add_argument("--extra", default="", help="anything else to add to the prompt")
    ap.add_argument("--instrumental", action="store_true", help="force no vocals")
    ap.add_argument("--model", default=cfg.music_model)
    ap.add_argument("--music-profile", default=cfg.music_profile, help="fmusic --profile")
    ap.add_argument("--redo", action="store_true", help="regenerate styles that already have audio")
    ap.add_argument("--dry-run", action="store_true", help="print the fmusic commands; spend nothing")
    a = ap.parse_args(argv)

    if a.list:
        print_styles()
        return 0
    if not a.project_dir:
        ap.error("--project-dir is required unless --list is given")
    keys = [k.strip() for k in a.style.split(",") if k.strip()]
    unknown = [k for k in keys if k not in STYLES]
    if unknown:
        print(f"unknown style(s): {', '.join(unknown)}. See --list.", file=sys.stderr)
        return 2
    cli = cfg.music_cli
    if not a.dry_run and not (shutil.which(cli) or Path(cli).exists()):
        print(f"flowmusic-cli not found ({cli}). Install it: uv tool install flowmusic-cli", file=sys.stderr)
        return 2

    ep = Path(a.project_dir)
    state = EpisodeState(ep)
    base = ep / "input" / "music"
    results = []
    for key in keys:
        if a.redo and not a.dry_run:
            state.reset(STAGE, key)
        out_dir = base / key if len(keys) > 1 else base
        r = generate_style(key, ep, out_dir, state, a, cli)
        if r["status"] in ("succeeded", "cached"):
            print(f"[{key}] {r['status']}: " + ", ".join(Path(f).name for f in r["files"]))
        elif r["status"] == "failed":
            print(f"[{key}] failed: {r['error']}", file=sys.stderr)
        results.append(r)
    return 1 if any(r["status"] == "failed" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
