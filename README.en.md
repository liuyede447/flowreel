<div align="center">

[简体中文](README.md) | **English**

# flowreel

**Set it up once, give your AI assistant one sentence, and go from songwriting, storyboards and video generation through editing and QA to publishing**

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![built on gflow-cli](https://img.shields.io/badge/built%20on-gflow--cli-34A853.svg)](https://github.com/ffroliva/gflow-cli)
[![music by flowmusic-cli](https://img.shields.io/badge/music-flowmusic--cli-EA4335.svg)](https://github.com/JvanLeeuwen4/flowmusic-cli)
[![Remotion](https://img.shields.io/badge/editing-Remotion-0B84F3.svg)](https://github.com/remotion-dev/remotion)
[![FFmpeg](https://img.shields.io/badge/QA-FFmpeg-007808.svg?logo=ffmpeg&logoColor=white)](https://ffmpeg.org/)

<table>
<tr>
<td align="center"><img src="docs/assets/showcase/a_z.gif" alt="A to Z Magic Song, vertical clip" height="360"></td>
<td align="center"><img src="docs/assets/showcase/fruit.gif" alt="Juicy Fruit Rainbow Party, vertical clip" height="360"></td>
</tr>
<tr>
<td align="center"><b>A to Z Magic Song</b><br><sub>26 letters · 32 shots · 2:08</sub></td>
<td align="center"><b>Juicy Fruit Rainbow Party</b><br><sub>10 fruits · 16 shots · 1:55</sub></td>
</tr>
</table>

<sub>Both episodes are published on Douyin. Lyrics, music, character art, video and the final edit all came out of this workflow.</sub>

</div>

flowreel is a production and publishing layer for AI coding assistants (agent + skill). It joins existing open-source tools into one pipeline that resumes after failures, redoes single shots, keeps characters consistent and checks the finished video automatically. Once it's set up, you give your assistant one sentence, for example *"make a 2-minute Chinese tooth-brushing song and publish it to Douyin once QA passes"*, and the whole chain runs to the end. Every step is also a standalone Python CLI, so you can debug one step or redo part of an episode by hand.

> 中文文档：[README.md](README.md)

## Contents

- [How the pieces fit](#how-the-pieces-fit)
- [Example episodes](#example-episodes)
- [What flowreel solves](#what-flowreel-solves)
- [One-time setup](#one-time-setup)
- [Daily use: one sentence, whole pipeline](#daily-use-one-sentence-whole-pipeline)
- [Music: 16 style presets](#music-16-style-presets)
- [Chinese, English, bilingual](#chinese-english-bilingual)
- [Multiple accounts](#multiple-accounts)
- [Resume and automatic QA](#resume-and-automatic-qa)
- [Command reference](#command-reference)
- [FAQ](#faq)
- [Tests](#tests)
- [Limitations](#limitations)
- [Credits and compliance](#credits-and-compliance)

## How the pieces fit

flowreel doesn't rebuild what already exists. It combines flowreel itself (state tracking, QA, wrapper scripts) with the bundled [`skill/SKILL.md`](skill/SKILL.md), which teaches the assistant how to direct and schedule the work, and strings the best tool for each step into a closed loop:

```mermaid
flowchart LR
    user["Your one-sentence request"] --> agent["AI assistant + flowreel skill<br/>lyrics / storyboard / timeline"]
    agent --> music["Music / voice<br/>flowreel.music · tts"]
    music --> audio["Measure the audio<br/>flowreel.analyze_audio"]
    agent --> spec["project_spec.json<br/>shot prompts + character refs"]
    spec --> img["Keyframes + two covers<br/>flowreel.gen_images · thumbnail"]
    img --> vid["Image-to-video<br/>flowreel.gen_videos"]
    vid --> tl["timeline.json"]
    audio --> tl
    tl --> eng["Render every format<br/>Remotion + FFmpeg"]
    eng --> qa{"Automatic QA<br/>flowreel.qa"}
    qa -- pass --> pub["Publish<br/>flowreel.publish"]
    qa -- fail --> redo["--redo one shot"]
    redo --> vid
    state[("state.json<br/>per-shot progress")] -.-> music
    state -.-> img
    state -.-> vid
```

You only need to know what each external tool is responsible for (installation is covered in each project's own repository):

| Step | Tool | Role in the workflow |
|---|---|---|
| Brain and scheduling | Any assistant that supports skills (Claude Code, Codex, Antigravity, Cursor, …) | Reads [`skill/SKILL.md`](skill/SKILL.md), writes lyrics, storyboard and timeline from your request, and drives every step below |
| Songwriting and vocals | [flowmusic-cli](https://github.com/JvanLeeuwen4/flowmusic-cli) (`fmusic`) | Calls Google Flow Music (Lyria) to produce lossless WAV songs or score; can also run as an MCP server |
| Images and video | [gflow-cli](https://github.com/ffroliva/gflow-cli) (`gflow`) | Calls Google Flow (Nano Banana keyframes, Veo image-to-video) across several accounts |
| Dialogue voice (optional) | [VoiceStudio](https://github.com/debpalash/VoiceStudio) | Local voice for story or narration videos that aren't songs |
| Audio alignment (optional) | `faster-whisper` + `librosa` | Measures word timestamps and beats so subtitles and cuts land on time |
| Editing and encoding | [Remotion](https://github.com/remotion-dev/remotion) + [FFmpeg](https://ffmpeg.org/) | Subtitles, word cards, 9:16 vertical slices, a Douyin cut under 50 MiB, and the QA checks |
| Publishing (optional) | [social-auto-upload](https://github.com/dreammis/social-auto-upload) (`sau`) | Reuses a saved browser login to upload to Douyin and other platforms, always ticking the "AI-generated content" declaration |

It isn't limited to kids' English songs. The bundled [`flowreel/music.py`](flowreel/music.py) has 16 style presets (kids pop, habit songs, freeze dance, dino rock, Christmas and Chinese New Year, guofeng, suspense / warm / sci-fi score and more), supports Chinese, English and bilingual content, and handles both music videos and voiced dialogue videos.

## Example episodes

Two kids' learning episodes starring the same original characters. Music, keyframes, animation, beat-synced editing and both covers were produced by this workflow.

### A to Z Magic Song

<img src="docs/assets/showcase/a_z_cover.jpg" alt="A to Z Magic Song cover" width="480">

<img src="docs/assets/showcase/a_z_frames.jpg" alt="Frames from six shots of A to Z Magic Song: intro, Cat, Goat, Juice, Nest, Queen" width="760">

| Item | Details |
|---|---|
| Song | Lyria 3.5, 123 BPM, 2:08 |
| Shots | 32 (26 letters plus intro, choruses, bridge and finale), all Veo 3.1 Lite |
| Outputs | 16:9 master, 1080p, Douyin cut (< 50 MiB), 9:16 chorus slice, two covers |

### Juicy Fruit Rainbow Party (learning fruits)

<img src="docs/assets/showcase/fruit_cover.jpg" alt="Juicy Fruit Rainbow Party cover" width="480">

<img src="docs/assets/showcase/fruit_frames.jpg" alt="Frames from six shots of Juicy Fruit Rainbow Party" width="760">

| Item | Details |
|---|---|
| Song | Lyria 3.5, 117 BPM, 1:55 |
| Shots | 16, all Veo 3.1 Lite |
| Outputs | 16:9 master, 1080p, Douyin cut, two 9:16 slices, two covers |

> The frames and GIFs are pulled straight from the finished videos by [`docs/make_showcase.py`](docs/make_showcase.py). One command does the same for your own episode.

## What flowreel solves

A 2-minute video has twenty or thirty shots, and an assistant or script calling the CLIs directly breaks easily. flowreel handles these seven things in the middle layer:

| Problem | What flowreel does |
|---|---|
| A failure halfway means starting over | Every shot (and every music style) has its state written atomically to `state.json`. A rerun skips finished items, and a power cut or killed process can't corrupt the record. |
| Credits charged but the clip never downloaded | When `gflow` exits with code 6 (charged, download interrupted), the shot is recorded as `billed_not_downloaded` with its `media_id` and pulled back with `gflow data download` for 0 credits. It is never regenerated and never charged twice. |
| One account is too slow | `config.toml` takes several `gflow` profiles (`profiles = ["main", "alt"]`). All shots go into one shared queue and whichever account is free takes the next one. |
| A new account fails every upload | That's Flow's one-time "Rights to use this image" confirmation, which you have to accept yourself on the website (see [step 2](#step-2-install-and-sign-in-to-the-external-tools)). On exit code 27 flowreel takes that account out of the current run, hands its shot to another account and prints the fix. |
| You only want to change one shot | `--redo 26_Chorus` archives the old file to `logs/rejected_videos/` and regenerates just that shot. |
| Characters drift between shots and episodes | Every shot lists `refs` in `project_spec.json` (shared front view, turnaround, scene master) and is generated from them. You can also build a 3D model first and render reference angles from it. |
| Black frames, silence and overflowing subtitles need a human to spot | `flowreel.qa` checks black frames, silence, loudness and audio/video length, measures subtitle width with the real font (more than two lines fails), and exports each shot's middle frame for a quick look. |

How each shot moves through `state.json`:

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> running
    running --> done: generated and downloaded
    running --> failed: generation failed (not charged)
    running --> billed_not_downloaded: charged, download failed
    running --> pending: upload rejected (exit 27, retried on another account)
    billed_not_downloaded --> done: gflow data download, free
    failed --> running: rerun the same command
    done --> pending: --redo (old file archived)
```

## One-time setup

You configure the pipeline once. After that you rarely touch the command line.

### Step 1: Install this repository and the editing engine

Requirements: Python 3.11+, [FFmpeg](https://ffmpeg.org/download.html), Node.js 18+. [uv](https://github.com/astral-sh/uv) is recommended.

```powershell
git clone https://github.com/liuyede447/flowreel.git; cd flowreel
uv venv; uv pip install -e ".[dev]"      # add [audio] for beat and lyric alignment
cd engine; npm install; cd ..
copy examples\timeline.example.json engine\src\timelineData.json
copy config.example.toml config.toml
```

> Neither `engine/src/timelineData.json` nor `config.toml` is tracked by git. The first is overwritten by the current episode on every render; the second holds your local accounts and paths.

### Step 2: Install and sign in to the external tools

```powershell
# 1. Google Flow (required; sign in several accounts to run them in parallel)
uv tool install gflow-cli
gflow auth login --profile main --browser chrome
# optional second account: gflow auth login --profile alt --browser chrome

# 2. Google Flow Music (required for songs; can also be added to your assistant as an MCP server)
uv tool install flowmusic-cli
fmusic auth login

# 3. Douyin publishing (optional: install social-auto-upload, then scan the QR code once)
sau douyin login --account main
```

> Publishing from mainland China: if you use an overseas proxy to reach Google Flow, configure `social-auto-upload`'s browser to connect directly (for example, disable the proxy). Douyin's web uploader otherwise tends to show captchas or drop the login because of the foreign IP.

#### Every Flow account must click "Agree" once, by hand

This step can't be automated and is the easiest one to miss. The first time a Google account uploads a file to Flow, Flow shows a one-time **"Rights to use this image"** dialog in which you state that you have the rights to the image. gflow won't click it for you, because the statement is yours to make ([gflow-cli's documentation](https://github.com/ffroliva/gflow-cli/blob/develop/docs/MCP.md) says so explicitly). Until it's accepted, every upload from that account is blocked:

- keyframes with reference images (i2i) and image-to-video (i2v) both upload images, so both fail;
- gflow reports `MediaUploadRejectedError` with exit code 27;
- no credits are charged.

Do this once per account:

1. Run `gflow auth login --profile <name>` to open that account's browser window, or sign in to [flow.google.com](https://flow.google.com/) with it;
2. Open any project, click the **+** next to the prompt box and upload any local image;
3. When "Rights to use this image" appears, click **Agree** and let the upload finish.

After that the account runs i2i and i2v unattended. If you forget, the batch still finishes on your other accounts; see [Multiple accounts](#multiple-accounts).

#### Does Google Flow Music need the same step?

According to [flowmusic-cli's documentation](https://github.com/JvanLeeuwen4/flowmusic-cli), **not for generating songs from text and lyrics**. flowmusic-cli calls the same endpoints the flowmusic.app website uses, without clicking anything on the page, and `flowreel.music` only generates from text; it never uploads audio. What does matter:

- the account needs Flow Music access (a Google AI subscription gives the most credits); `fmusic auth status` shows the account, plan and remaining credits;
- when the session expires fmusic exits with code 3 (`Session expired`); run `fmusic auth login` again;
- uploading your own audio with `--audio` for a remix is restricted in some regions (including the EU), where tracks with vocals can't be uploaded;
- whether a brand-new account sees a first-use terms page on the website has not been verified. To be safe, generate one song by hand on [flowmusic.app](https://flowmusic.app/) with that account, confirm it works, then hand it to the CLI.

### Step 3: Fill in `config.toml`

Edit the `config.toml` you copied from [`config.example.toml`](config.example.toml). Every key can also be overridden by an environment variable:

| Section | Key | Meaning |
|---|---|---|
| `[gflow]` | `profiles` | Google Flow accounts, e.g. `["main", "alt"]`, shared from one queue |
| `[gflow]` | `image_model` / `video_model` | Defaults `nano2` / `veo-lite` |
| `[gflow]` | `max_credits` | Hard credit cap per video clip (default `30`) |
| `[music]` | `cli` / `model` | Defaults `fmusic` / `Lyria 3.5` |
| `[voicestudio]` | `cli` / `engine` | Only needed for dialogue videos |
| `[publish]` | `sau_dir` / `douyin_account` | social-auto-upload folder and account name; leave empty if you don't publish automatically |

### Step 4: Prepare shared character references (so every episode looks the same)

Create a `characters/` folder in the project root with your fixed character references (front view, turnaround, group shot, common scene masters). Each episode's `project_spec.json` points to them in `refs`, so you never redesign a character.

Each episode gets its own folder, separate from the shared base:

```text
flowreel/
├── characters/                   # shared character refs and scene masters
├── config.toml                   # local config (git-ignored)
├── skill/SKILL.md                # workflow skill for your AI assistant
└── episodes/<name>/
    ├── input/music/              # master WAV & lyrics.txt
    ├── project_spec.json         # storyboard: id, refs, image_prompt, video_prompt
    ├── state.json                # progress, maintained automatically
    ├── assets/images/            # keyframes
    ├── assets/videos/            # video clips
    ├── logs/                     # audio analysis, rejected_* archives, qa_frames
    └── output/                   # timeline.json, every render, two covers, quality_report.md
```

### Step 5: Install the bundled skill in your AI assistant

[`skill/SKILL.md`](skill/SKILL.md) already contains the production rules (Chinese by default, no text in generated images, timing from measured audio, covers as soon as the intro frame exists, no double charges, the QA gate, the AI declaration). Copy it into your assistant's skills folder:

| Assistant | Where SKILL.md goes |
|---|---|
| Antigravity / generic workspace | `.agents/skills/flowreel/SKILL.md` |
| Claude Code | `.claude/skills/flowreel/SKILL.md`, or globally `~/.claude/skills/flowreel/SKILL.md` |
| Codex, Cursor and others | Wherever the client reads custom skills or rules |

If you want the assistant to generate and audition music in the chat, you can also register `flowmusic-cli` as an MCP server (see its documentation). Without MCP the skill simply runs `python -m flowreel.music`.

## Daily use: one sentence, whole pipeline

Once the tools and the skill are set up, you just talk to your assistant:

Make an episode from scratch and publish it:

> "Use flowreel to make a 2-minute Chinese tooth-brushing habit song, keep it upbeat, use the main characters in `characters/`, and publish to Douyin if QA passes."
Try styles first, approve in stages:

> "Use flowreel to make the dinosaur song in 3 styles (`kids_pop,dino_rock,kids_edm`) so I can listen, then continue once I pick one."
Redo one shot:

> "In `episodes/brush_teeth`, shot 12 looks stiff. Make the prompt more exaggerated, `--redo` that shot, then re-render and run QA."

### What runs automatically and what needs your OK

The skill stops at only three light checkpoints; everything else runs on its own:

| Stage | Done automatically | Needs you |
|---|---|---|
| Planning, music, audio alignment, keyframes, covers | Fully automatic (keyframes don't use video credits; the 16:9 and 3:4 covers are made as soon as the intro frame exists) | Nothing |
| Image-to-video batch | Checks credits, resumes after failures, pulls back charged clips for free | **Checkpoint 1:** reports `shots × credits per shot` and your balance; you approve before it starts |
| `timeline.json`, Remotion render, QA | Fully automatic; on a QA failure it finds the cause, fixes it and re-renders | Nothing |
| Publishing | Dry run first: checks the login, file size (≤ 50 MiB) and title (≤ 30 characters), always adds the AI declaration | **Checkpoint 2:** scan the QR code if the login expired; **checkpoint 3:** confirm, then it adds `--yes` |

One more thing only you can do: a newly added Flow account has to accept "Rights to use this image" once on the website (see [step 2](#every-flow-account-must-click-agree-once-by-hand)). When the assistant hits exit code 27 it stops and reminds you; it won't try to click it for you.

## Music: 16 style presets

[`flowreel/music.py`](flowreel/music.py) turns common music styles into presets. Each preset holds the style description sent to Flow Music, a default BPM and whether it's instrumental. You pick a style and give a topic and lyrics; it builds the prompt and hands it to [flowmusic-cli](https://github.com/JvanLeeuwen4/flowmusic-cli), which generates and downloads a lossless WAV.

<img src="docs/assets/music.png" alt="The style preset list and a dry run with two styles" width="820">

| Group | Presets | Good for |
|---|---|---|
| Kids songs | `kids_pop`, `nursery_rhyme`, `habit_song`, `freeze_dance`, `lullaby`, `dino_rock`, `kids_edm`, `kids_hiphop` | Learning, habits, dance-along, bedtime |
| Holidays | `christmas`, `chinese_new_year` | Release 1–2 weeks before the holiday |
| Chinese style | `guofeng` | Classical poems, idioms, traditional culture |
| Drama score (instrumental) | `warm_acoustic`, `cinematic_tension`, `comedy_quirky`, `sci_fi_ambient`, `lofi_study` | Background music for dialogue videos |

| Option | Effect |
|---|---|
| `--style a,b,c` | One or several styles. With several, each goes to `input/music/<style>/` for side-by-side listening |
| `--topic "..."` | What the song is about, added to the prompt |
| `--lyrics file` | Lyrics file; ignored for instrumental styles |
| `--language zh / en / bilingual` | Singing language, Chinese by default; see [the next section](#chinese-english-bilingual) |
| `--bpm 100` | Override the preset tempo |
| `--extra "ukulele solo"` | Add anything else to the prompt |
| `--instrumental` | Force no vocals |
| `--dry-run` | Print the fmusic commands only; spends nothing |
| `--redo` | Regenerate styles that already have audio |

To add a style, add an entry to `STYLES`; the tests check that every preset builds a prompt. A finished song can be revised with `fmusic chat <conversation_id> "make it faster, add a bridge"`; the conversation_id is stored in `state.json`.

## Chinese, English, bilingual

The whole pipeline supports three language modes. Chinese is the default:

| Step | Chinese (default) | English | Bilingual |
|---|---|---|---|
| Music `flowreel.music` | `--language zh` | `--language en` | `--language bilingual` (sung mainly in Chinese, key words in English) |
| Alignment `flowreel.analyze_audio` | `--language zh` | `--language en` | `--language auto` |
| Word cards and subtitles | `word` in Chinese in `timeline.json` | `word` in English | `word` in English, `zh_hint` with the Chinese hint |
| Covers `flowreel.thumbnail` | Titles with Chinese switch to a Chinese font | Rounded Latin font | Lines with Chinese use the Chinese font (which also covers Latin) |
| QA subtitle width | Measured with the Chinese font | Measured with the Latin font | Each character measured with its own font |
| AI skill | Chinese by default | Switches when you say "English" | Switches when you say "bilingual" |

Example: three language versions of the same fruit song to compare:

```powershell
python -m flowreel.music --project-dir episodes\fruit_zh --style kids_pop --language zh --topic "rainbow fruits" --lyrics episodes\fruit_zh\input\lyrics.txt
python -m flowreel.music --project-dir episodes\fruit_en --style kids_pop --language en --topic "rainbow fruits" --lyrics episodes\fruit_en\input\lyrics.txt
python -m flowreel.music --project-dir episodes\fruit_bi --style kids_pop --language bilingual --topic "rainbow fruits" --lyrics episodes\fruit_bi\input\lyrics.txt
```

The documentation also comes in two languages: this page is English, and the Chinese version is [README.md](README.md).

## Multiple accounts

List several gflow profiles under `profiles` in `config.toml`. All shots go into one shared queue; each account runs one job at a time, and whichever account is free takes the next shot.

<img src="docs/assets/accounts.png" alt="The newbie account steps aside after its upload is rejected; main and backup finish every shot" width="760">

In the screenshot, `newbie` hasn't accepted Flow's "Rights to use this image" yet. Its first shot is rejected (exit code 27), so flowreel takes it out of the run and prints the fix. The shot goes back on the queue, `main` regenerates it, and all 6 shots finish.

Two safeguards:

- if two different accounts reject the same shot, the image itself (size, format, content) is the likelier problem, so that shot is marked failed instead of taking down more accounts;
- if every account has been taken out, the remaining shots stay `pending`; fix the accounts and rerun the same command.

## Resume and automatic QA

### Resume and single-shot redo

Real command output below (the tests replace `gflow` with a fake process, so no credits are spent). On the first run `03_Chorus` fails and the other five shots finish; running the same command again fills in just that shot.

<img src="docs/assets/resume.png" alt="03_Chorus fails on the first run; the status view; the second run only fills in 03_Chorus" width="760">

### Automatic QA and subtitle width

`flowreel.qa` checks the finished video item by item, writes `quality_report.md` and saves every shot's middle frame to `logs/qa_frames/` for a visual pass. The test clip below was built with a black section, a silent gap and an overlong subtitle:

<img src="docs/assets/qa.png" alt="QA output: black frames, silence and an overlong subtitle fail; exit code 1" width="760">

The subtitle check doesn't count characters. It measures each line's pixel width with the font file and compares it with the maximum width in [`SubtitleBar.tsx`](engine/src/components/SubtitleBar.tsx); more than two lines fails. A song's closing fade-out and dark night scenes only produce warnings:

<img src="docs/assets/subtitle_check.png" alt="Subtitle width check: a one-line subtitle passes, one squeezed into three lines fails" width="760">

### Covers made early

One 16:9 and one 3:4 cover from the intro keyframe, ready for Douyin and Bilibili:

<img src="docs/assets/covers.png" alt="Example 16:9 and 3:4 covers made by thumbnail" width="760">

## Command reference

Without an assistant, or to debug a single step, every stage runs on its own:

```powershell
# 1. Music (16 style presets, several styles at once for comparison; --list shows them all)
python -m flowreel.music --list
python -m flowreel.music --project-dir episodes\demo --style habit_song --language zh --lyrics episodes\demo\input\lyrics.txt --topic "brushing teeth"

# 2. Measure the audio (word timestamps + beats; zh / en / auto for bilingual)
python -m flowreel.analyze_audio --wav episodes\demo\input\music\song.wav --out episodes\demo\logs\audio_analysis.json --language zh

# 3. Credits + keyframes + covers
gflow credits list
python -m flowreel.gen_images --project-dir episodes\demo --spec episodes\demo\project_spec.json
python -m flowreel.thumbnail --src episodes\demo\assets\images\00_Intro.jpg --out-16x9 episodes\demo\output\thumbnail.png --out-3x4 episodes\demo\output\thumbnail_3x4.png --title-top "Episode 1" --title-main "Example Title"

# 4. Image-to-video / progress / single-shot redo
python -m flowreel.gen_videos --project-dir episodes\demo --spec episodes\demo\project_spec.json
python -m flowreel.gen_videos --project-dir episodes\demo --spec episodes\demo\project_spec.json --status
python -m flowreel.gen_videos --project-dir episodes\demo --spec episodes\demo\project_spec.json --redo 26_Chorus

# 5. Dialogue voice (optional, for non-music videos; lines.json format at the top of flowreel/tts.py)
python -m flowreel.tts --project-dir episodes\demo --lines episodes\demo\lines.json

# 6. Render (master, 1080p, Douyin cut ≤ 50 MiB, 720p preview, optional 9:16 slices)
.\engine\render_episode.ps1 -EpisodeDir episodes\demo -OutPrefix Demo -VerticalSlices "41.3-63"

# 7. QA (exit code 1 on failure)
python -m flowreel.qa --final-video episodes\demo\output\Demo_Final.mp4

# 8. Publish to Douyin (without --yes it only checks the login and prints the command; --yes uploads, always with the AI declaration)
python -m flowreel.publish douyin --video episodes\demo\output\Demo_Douyin_1080p.mp4 --title "Title" --tags kids,animation --cover-portrait episodes\demo\output\thumbnail_3x4.png
```

Examples of `project_spec.json` and `timeline.json` are in [`examples/`](examples/); the timeline fields are defined in [`engine/src/types.ts`](engine/src/types.ts).

## FAQ

**Every keyframe or video from a new account fails with exit code 27.** The account hasn't accepted "Rights to use this image" on the Flow website. Follow [step 2](#every-flow-account-must-click-agree-once-by-hand): upload one image by hand and click Agree. No credits are charged.

**The same shot is still rejected on another account.** Check the keyframe or reference image: is the file damaged, too small, or likely to trip moderation?

**A shot shows `billed_not_downloaded`.** The credits were charged but the clip didn't download. Rerun the same command; it pulls the clip back with `gflow data download` first and won't charge again.

**`fmusic` says `Session expired` (exit code 3).** Run `fmusic auth login` again.

**QA reports trailing silence.** A fade-out under 5 seconds is only a warning. Longer than that means the ending is too empty: shorten the timeline or adjust `--max-trailing-silence`.

**The Douyin cut is over 50 MiB.** The render script lowers the bitrate from the duration and re-encodes up to 3 times; for videos over 10 minutes, make a shorter cut.

**`sau douyin check` says the login is invalid.** Run `sau douyin login --account <name>` and scan again.

## Tests

```powershell
python -m pytest
```

34 tests, none of which call the real `gflow` or `fmusic` or spend credits:

- `gflow` is a fake process covering resume, single-shot redo, free recovery after a charge, exit-code-10 retries and account switching on exit code 27;
- `fmusic` is a fake process covering several styles, resume, `--redo` and `--dry-run`;
- QA runs on test clips built with FFmpeg that contain black frames, silence and a closing fade-out.

The terminal screenshots and diagrams in this README are generated the same way by [`docs/make_assets.py`](docs/make_assets.py) and can be rebuilt any time.

## Limitations

- Aligning beats and shots in `timeline.json` is done per episode by the AI assistant from `audio_analysis.json`; there is no rule-based script yet.
- Default font paths and `render_episode.ps1` target Windows.
- The subtitle width check is an approximation from the font file. Browser layout can differ by a few pixels, so look at subtitles close to the limit.

## Credits and compliance

flowreel calls the open-source projects below, as separate external tools or standard dependencies. Please follow each license:

| Project | Used for | License |
|---|---|---|
| [ffroliva/gflow-cli](https://github.com/ffroliva/gflow-cli) | Google Flow images and video, credit checks, free recovery of charged clips | MIT |
| [JvanLeeuwen4/flowmusic-cli](https://github.com/JvanLeeuwen4/flowmusic-cli) | Google Flow Music (Lyria) songwriting, vocals and WAV download; also an MCP server | MIT |
| [remotion-dev/remotion](https://github.com/remotion-dev/remotion) | Editing engine: subtitles, word cards, vertical slices | [Remotion License](https://www.remotion.dev/docs/license) (companies may need a paid license) |
| [FFmpeg](https://ffmpeg.org/) | Douyin encode, black-frame / silence / loudness detection | LGPL / GPL |
| [debpalash/VoiceStudio](https://github.com/debpalash/VoiceStudio) | Local voice design and dubbing, called as a separate program; none of its code is included | AGPL-3.0 |
| [dreammis/social-auto-upload](https://github.com/dreammis/social-auto-upload) | Optional: automatic upload to Douyin and other platforms, installed separately | MIT |
| [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper) | Optional: word timestamps for lyrics and dialogue | MIT |
| [librosa/librosa](https://github.com/librosa/librosa) | Optional: beat and section detection | ISC |
| [opencv/opencv-python](https://github.com/opencv/opencv-python) | Frame grabs and brightness in QA | Apache-2.0 |
| [python-pillow/Pillow](https://github.com/python-pillow/Pillow) | Covers and subtitle width measurement | MIT-CMU |
| [biliup/biliup](https://github.com/biliup/biliup) | Optional: Bilibili upload | MIT |

- `gflow-cli` and `flowmusic-cli` are unofficial tools, not affiliated with Google, and use your own account's credits and subscription. Read gflow-cli's [DISCLAIMER](https://github.com/ffroliva/gflow-cli/blob/develop/DISCLAIMER.md) and Google's [Terms of Service](https://policies.google.com/terms) and [Generative AI Prohibited Use Policy](https://policies.google.com/terms/generative-ai/use-policy) first.
- Automatic publishing relies on a local browser login, not an official platform API, so it can hit risk controls or expire. Test with a spare account first. AI-generated videos published in mainland China should keep the "AI-generated content" label switched on.
- Only clone or dub voices you are authorized to use.

## License

flowreel is released under the [MIT License](LICENSE).
