<div align="center">

**简体中文** | [English](README.en.md)

# flowreel

**配好一次环境，给 AI 一句话，从作曲、分镜、生视频、剪辑、质检一路跑到发布**

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![built on gflow-cli](https://img.shields.io/badge/built%20on-gflow--cli-34A853.svg)](https://github.com/ffroliva/gflow-cli)
[![music by flowmusic-cli](https://img.shields.io/badge/music-flowmusic--cli-EA4335.svg)](https://github.com/JvanLeeuwen4/flowmusic-cli)
[![Remotion](https://img.shields.io/badge/editing-Remotion-0B84F3.svg)](https://github.com/remotion-dev/remotion)
[![FFmpeg](https://img.shields.io/badge/QA-FFmpeg-007808.svg?logo=ffmpeg&logoColor=white)](https://ffmpeg.org/)

<table>
<tr>
<td align="center"><img src="docs/assets/showcase/a_z.gif" alt="A to Z Magic Song 竖屏片段" height="360"></td>
<td align="center"><img src="docs/assets/showcase/fruit.gif" alt="Juicy Fruit Rainbow Party 竖屏片段" height="360"></td>
</tr>
<tr>
<td align="center"><b>A to Z Magic Song</b><br><sub>26 个字母 · 32 个镜头 · 2 分 08 秒</sub></td>
<td align="center"><b>Juicy Fruit Rainbow Party</b><br><sub>10 种水果 · 16 个镜头 · 1 分 55 秒</sub></td>
</tr>
</table>

<sub>两集均已发布在抖音，从作词作曲、角色出图、视频生成到剪辑成片全部由这套工作流完成</sub>

</div>

flowreel 是一套**面向 AI 编码助手（Agent + Skill）的视频生产与发布编排层**。它把多个现成的开源工具拼成一条**可断点续跑、单镜可重做、角色不走样、成片自动质检**的流水线——配好之后，日常只需要给 AI 一句话（例如 *"做一集 2 分钟的中文刷牙歌，质检通过后发抖音"*），整条链路自动推进到底；同时所有环节也都提供独立的 Python CLI，可以随时单步调试或局部返工。

> English documentation: [README.en.md](README.en.md)

## 目录

- [整体搭配工作流](#整体搭配工作流)
- [作品展示](#作品展示)
- [flowreel 自己解决了什么问题](#flowreel-自己解决了什么问题)
- [一次性前置配置](#一次性前置配置)
- [日常怎么用：一句话跑完全流程](#日常怎么用一句话跑完全流程)
- [作曲：16 种风格预设](#作曲16-种风格预设)
- [中文、英文、中英双语](#中文英文中英双语)
- [多账号并发](#多账号并发)
- [断点续作与成片自动质检](#断点续作与成片自动质检)
- [底层命令速查](#底层命令速查)
- [常见问题](#常见问题)
- [测试](#测试)
- [目前的限制](#目前的限制)
- [致谢与合规说明](#致谢与合规说明)

---

## 整体搭配工作流

这套方案的思路不是从零造轮子，而是用 **flowreel（状态机 + 质检 + 封装脚本）** + **内置 [`skill/SKILL.md`](skill/SKILL.md)（教 AI 怎么导演和调度）**，把各环节最趁手的工具串成一条闭环流水线：

```mermaid
flowchart LR
    user["你的一句话需求"] --> agent["AI 助手 + flowreel Skill<br/>写脚本 / 分镜 / 时间轴"]
    agent --> music["作曲 / 配音<br/>flowreel.music · tts"]
    music --> audio["音频实测对齐<br/>flowreel.analyze_audio"]
    agent --> spec["project_spec.json<br/>镜头提示词 + 角色参考图"]
    spec --> img["批量出关键帧 + 双封面<br/>flowreel.gen_images · thumbnail"]
    img --> vid["批量图生视频<br/>flowreel.gen_videos"]
    vid --> tl["timeline.json"]
    audio --> tl
    tl --> eng["一键渲染多端成片<br/>Remotion + FFmpeg"]
    eng --> qa{"自动质检<br/>flowreel.qa"}
    qa -- 通过 --> pub["安全发布<br/>flowreel.publish"]
    qa -- 不通过 --> redo["--redo 单镜重做"]
    redo --> vid
    state[("state.json<br/>每个镜头的断点进度")] -.-> music
    state -.-> img
    state -.-> vid
```

各个环节搭配的外部工具只需要知道各自负责什么（具体安装见各自仓库，这里不做展开）：

| 环节 | 搭配工具 | 在工作流里的角色 |
|---|---|---|
| 大脑与调度 | 任意支持 Skill 的 AI 助手（Claude Code / Codex / Antigravity / Cursor 等） | 读取 [`skill/SKILL.md`](skill/SKILL.md)，按一句话需求自动写歌词、分镜、时间轴并串联下面所有步骤 |
| 作曲演唱 | [flowmusic-cli](https://github.com/JvanLeeuwen4/flowmusic-cli)（`fmusic`） | 调用 Google Flow Music（Lyria）生成无损 WAV 歌曲或配乐（也支持作为 MCP 接入 AI） |
| 出图与生视频 | [gflow-cli](https://github.com/ffroliva/gflow-cli)（`gflow`） | 调用 Google Flow（Nano Banana 出关键帧、Veo 图生视频），支持多账号轮询 |
| 对白配音（可选） | [VoiceStudio](https://github.com/debpalash/VoiceStudio) | 非唱歌类的剧情/解说视频本地配音 |
| 音频对齐（可选） | `faster-whisper` + `librosa` | 实测歌曲逐词时间戳与节拍，让字幕和镜头卡点准确 |
| 剪辑与压制 | [Remotion](https://github.com/remotion-dev/remotion) + [FFmpeg](https://ffmpeg.org/) | 合成字幕、词卡、9:16 竖屏切片、≤ 50 MiB 抖音版，并执行自动质检 |
| 自动发布（可选） | [social-auto-upload](https://github.com/dreammis/social-auto-upload)（`sau`） | 复用浏览器登录态上传抖音等多平台，自动勾选「内容由AI生成」声明 |

题材不限于儿童英语歌：内置的 [`flowreel/music.py`](flowreel/music.py) 自带 16 种音乐风格预设（儿歌流行、习惯养成、冰冻舞、恐龙摇滚、圣诞/春节、国风、悬疑/温情/科幻配乐等），支持**纯中文、中英双语、纯英文**以及**音乐类 / 对白配音类**视频。

---

## 作品展示

两集儿童启蒙动画，主角为同一组原创角色，从作曲、关键帧、动画到卡点剪辑和双封面全部由本工作流产出：

### A to Z Magic Song

<img src="docs/assets/showcase/a_z_cover.jpg" alt="A to Z Magic Song 封面" width="480">

<img src="docs/assets/showcase/a_z_frames.jpg" alt="A to Z Magic Song 六个镜头的截帧：片头、Cat、Goat、Juice、Nest、Queen" width="760">

| 项目 | 数据 |
|---|---|
| 歌曲 | Lyria 3.5，123 BPM，2 分 08 秒 |
| 镜头 | 32 个（26 个字母 + 片头、副歌、桥段、结尾），全部 Veo 3.1 Lite |
| 输出 | 16:9 原画、1080p、抖音版（< 50 MiB）、9:16 副歌竖屏切片、双封面 |

### Juicy Fruit Rainbow Party（认识水果）

<img src="docs/assets/showcase/fruit_cover.jpg" alt="Juicy Fruit Rainbow Party 封面" width="480">

<img src="docs/assets/showcase/fruit_frames.jpg" alt="Juicy Fruit Rainbow Party 六个镜头的截帧" width="760">

| 项目 | 数据 |
|---|---|
| 歌曲 | Lyria 3.5，117 BPM，1 分 55 秒 |
| 镜头 | 16 个，全部 Veo 3.1 Lite |
| 输出 | 16:9 原画、1080p、抖音版、两条 9:16 竖屏切片、双封面 |

> 截帧和动图由 [`docs/make_showcase.py`](docs/make_showcase.py) 直接从成片抽取，换成你自己的一集也能一条命令生成。

---

## flowreel 自己解决了什么问题

一条 2 分钟的视频有二三十个镜头，直接让 AI 或脚本裸调 CLI 非常容易翻车。flowreel 在中间层兜住了这 7 件事：

| 实战痛点 | flowreel 的做法 |
|---|---|
| 中途失败要重头再来 | 每个镜头（及音乐风格）的状态原子写入 `state.json`。重跑自动跳过已完成项，断电或强杀也不会写坏记录。 |
| 扣了积分却没下载下来 | `gflow` 返回退出码 6（已扣费、下载中断）时，记录 `media_id` 为 `billed_not_downloaded`，用 `gflow data download` 0 积分拉回，绝不重复扣费。 |
| 多账号跑得太慢 | `config.toml` 支持配多个 `gflow` profile（`profiles = ["main", "alt"]`），所有镜头进一个共享队列，谁空了谁取下一个。 |
| 新账号一上传参考图就全部失败 | 这是 Flow 的一次性「Rights to use this image」确认，必须本人在网页上点同意（见[第 2 步](#第-2-步安装并登录外部工具按需)）。flowreel 识别到退出码 27 后把这个账号移出本次轮换，镜头交给其他账号继续跑，并打印修复步骤。 |
| 只想改其中一个镜头 | `--redo 26_Chorus`：旧文件归档到 `logs/rejected_videos/`，只重新生成这一镜。 |
| 角色跨镜头、跨集走样 | 每个镜头在 `project_spec.json` 声明 `refs`（共享角色正面图、三视图、场景母版），全部走参考图生成；也支持先做 3D 模型再渲多角度图。 |
| 成片黑屏/静音/字幕撑爆要肉眼查 | `flowreel.qa` 自动检查黑帧、静音、响度、音画时长，并用真实字体测量字幕渲染宽度（超过两行判不通过），同时导出每镜中间帧方便快速复核。 |

每个镜头在 `state.json` 里的状态流转：

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> running
    running --> done: 生成并下载成功
    running --> failed: 生成失败（未扣费）
    running --> billed_not_downloaded: 已扣费，下载失败
    running --> pending: 上传被拒（退出码 27，换账号重试）
    billed_not_downloaded --> done: gflow data download 免费拉回
    failed --> running: 重跑同一条命令
    done --> pending: 使用 --redo（旧文件归档）
```

---

## 一次性前置配置

整套流程只需要配一次，配完之后日常基本不用再碰命令行。

### 第 1 步：安装本仓库与剪辑引擎

环境要求：Python 3.11+、[FFmpeg](https://ffmpeg.org/download.html)、Node.js 18+，推荐用 [uv](https://github.com/astral-sh/uv)。

```powershell
git clone https://github.com/liuyede447/flowreel.git; cd flowreel
uv venv; uv pip install -e ".[dev]"      # 需要音频节拍/歌词对齐再加 [audio]
cd engine; npm install; cd ..
copy examples\timeline.example.json engine\src\timelineData.json
copy config.example.toml config.toml
```

> `engine/src/timelineData.json` 和 `config.toml` 均不进 git：前者每次渲染会被当前集覆盖，后者保存你本机的账号与路径配置。

### 第 2 步：安装并登录外部工具（按需）

```powershell
# 1. Google Flow（必装，支持多账号登录用于并发轮询）
uv tool install gflow-cli
gflow auth login --profile main --browser chrome
# 可选第二个账号：gflow auth login --profile alt --browser chrome

# 2. Google Flow Music（做歌必装；也可将其配置为 AI 助手的 MCP 服务）
uv tool install flowmusic-cli
fmusic auth login

# 3. 抖音自动发布（可选：按 social-auto-upload 仓库装好后扫码一次保存登录态）
sau douyin login --account main
```

> **国内发布避坑提示**：如果你本机开着海外代理来访问 Google Flow，建议在 `social-auto-upload` 的浏览器启动参数中配直连（如禁用代理），避免抖音网页端因为海外 IP 频繁弹验证码或掉登录态。

#### 每个 Flow 账号必须手动点一次「同意」

这一步没法自动化，也最容易漏。一个 Google 账号第一次往 Flow 上传文件时，Flow 会弹出一次性的「**Rights to use this image**」确认框，内容是声明你有权使用这张图。gflow 不会替你点这个按钮，因为这是你本人的声明（[gflow-cli 文档](https://github.com/ffroliva/gflow-cli/blob/develop/docs/MCP.md)写明了这一点）。在点过之前，这个账号的每一次上传都会被拦下：

- 带参考图出关键帧（i2i）、图生视频（i2v）都要上传图片，都会失败；
- gflow 报 `MediaUploadRejectedError`，退出码 27；
- 不扣积分。

每个账号做一次：

1. 运行 `gflow auth login --profile <名字>` 打开这个账号的浏览器窗口，或直接用这个账号登录 [flow.google.com](https://flow.google.com/)；
2. 随便进一个项目，点输入框旁的 **+**，上传任意一张本地图片；
3. 弹出「Rights to use this image」时点 **Agree**，让这次上传完成。

点过之后这个账号就能无人值守地跑 i2i 和 i2v。忘了点也不会拖垮整批任务，见[多账号并发](#多账号并发)。

#### Google Flow Music 需要点同意吗

按 [flowmusic-cli 的文档](https://github.com/JvanLeeuwen4/flowmusic-cli)，**从文字和歌词生成歌曲不需要**。flowmusic-cli 直接调用 flowmusic.app 网站用的接口，不经过网页按钮；`flowreel.music` 也只做文字生成，不上传音频。需要注意的只有：

- 账号要有 Flow Music 的使用权限（Google AI 订阅给的积分最多），`fmusic auth status` 可查看账号、订阅档位和剩余积分；
- 登录过期时 fmusic 返回退出码 3（`Session expired`），重新 `fmusic auth login`；
- 用 `--audio` 上传自己的音频做改编时，部分地区（包括欧盟）不允许上传带人声的音轨；
- 一个从没用过 Flow Music 的新账号，网页端是否有首次使用的条款页，这里没有核实。稳妥做法：先用它在 [flowmusic.app](https://flowmusic.app/) 网页上手动生成一首，确认能出歌，再交给命令行。

### 第 3 步：填写 `config.toml`

打开刚才复制的 [`config.example.toml`](config.example.toml) → `config.toml`，按需修改这几项（每一项也支持环境变量覆盖）：

| 配置段 | 字段 | 说明 |
|---|---|---|
| `[gflow]` | `profiles` | Google Flow 账号列表，如 `["main", "alt"]`，多账号自动轮询 |
| `[gflow]` | `image_model` / `video_model` | 默认 `nano2` / `veo-lite` |
| `[gflow]` | `max_credits` | 单条视频积分硬上限（防意外超扣，默认 `30`） |
| `[music]` | `cli` / `model` | 默认 `fmusic` / `Lyria 3.5` |
| `[voicestudio]` | `cli` / `engine` | 对白类视频需要时填写，纯音乐类可留空 |
| `[publish]` | `sau_dir` / `douyin_account` | `social-auto-upload` 目录与账号名，不用自动发布可留空 |

### 第 4 步：准备共享角色参考图（让多集人物长一样）

在项目根目录建一个 `characters/` 文件夹，放入你的固定角色参考图（正面图、三视图、多人合照、常用场景母版）。之后每一集的 `project_spec.json` 直接在 `refs` 里引用它们，不需要每集重新捏人。

一集一个独立目录，和共享底座分离：

```text
flowreel/
├── characters/                   # 共享角色参考图与场景母版（多集复用）
├── config.toml                   # 本机配置（git 忽略）
├── skill/SKILL.md                # 给 AI 助手用的工作流 Skill
└── episodes/<集名>/
    ├── input/music/              # 音乐母版 WAV & lyrics.txt
    ├── project_spec.json         # 分镜定义：id、refs、image_prompt、video_prompt
    ├── state.json                # 自动维护的断点状态
    ├── assets/images/            # 关键帧
    ├── assets/videos/            # 视频片段
    ├── logs/                     # 音频分析、rejected_* 归档、qa_frames
    └── output/                   # timeline.json、多端成片、双封面、quality_report.md
```

### 第 5 步：把自带 Skill 装进你的 AI 助手

仓库里的 [`skill/SKILL.md`](skill/SKILL.md) 已经把整套生产铁律（默认中文、画面禁字、实测音频对齐、片头图出完立刻做双封面、防重扣费、质检关卡、合规声明）写好了。把它复制到你的 AI 编码助手的 skills 目录即可：

- **Antigravity / 通用工作区**：`.agents/skills/flowreel/SKILL.md`
- **Claude Code**：`.claude/skills/flowreel/SKILL.md`（或全局 `~/.claude/skills/flowreel/SKILL.md`）
- **Codex / Cursor 等**：放到对应客户端读取自定义 Skill / Rules 的目录

如果你希望 AI 直接在对话里试听/生成音乐，也可以把 `flowmusic-cli` 注册为 MCP Server（详见 `flowmusic-cli` 说明）；不配 MCP 也没关系，Skill 会直接调用 `python -m flowreel.music`。

---

## 日常怎么用：一句话跑完全流程

环境与 Skill 配好后，平时直接用自然语言跟 AI 助手对话就行：

- **从零做一集并发布**：
  > 「用 flowreel 做一集 2 分钟的中文刷牙习惯儿歌，风格活泼一点，用 `characters/` 里的主角，质检没问题发抖音」
- **先试风格 / 分阶段把关**：
  > 「用 flowreel 给恐龙主题做 3 种曲风（`kids_pop,dino_rock,kids_edm`）让我听一下，选好歌再往下做」
- **单镜返工**：
  > 「`episodes/brush_teeth` 第 12 镜动作太僵硬了，把提示词改夸张一点，用 `--redo` 重做这一镜再重新渲染质检」

### 全流程里哪些自动跑、哪些需要你点头

为了既省心又安全，Skill 约定**只有 3 个轻量关卡**会停下来等你确认，其余全自动：

| 阶段 | AI 自动完成 | 需要你确认 |
|---|---|---|
| 策划、作曲、音频对齐、出关键帧、双封面 | 全自动（生图不扣视频积分，片头图出完即产出 16:9 + 3:4 双封面） | 无 |
| 批量图生视频 | 自动查积分、断点续跑、免费拉回下载失败片段 | **关卡 1**：汇报 `镜头数 × 单镜积分` 与余额，你点头再开跑 |
| 写 `timeline.json`、Remotion 渲染、自动质检 | 全自动；质检不通过时自动定位原因并修复重渲 | 无 |
| 上传发布 | 先干跑检查 Cookie、体积（≤ 50 MiB）与标题（≤ 30 字），自动附带「内容由AI生成」声明 | **关卡 2**：Cookie 过期时扫码一次；**关卡 3**：确认后加 `--yes` 上传 |

另外有一件事只能你本人做：新加入的 Flow 账号要先在网页上点一次「Rights to use this image」（见[第 2 步](#每个-flow-账号必须手动点一次同意)）。AI 遇到退出码 27 时会停下来提醒你，不会尝试替你点。

---

## 作曲：16 种风格预设

[`flowreel/music.py`](flowreel/music.py) 把常用的音乐风格写成预设，每个预设包含给 Flow Music 的风格描述、默认 BPM、是否纯音乐。你只需要选风格、给主题和歌词，提示词由它拼好，再交给 [flowmusic-cli](https://github.com/JvanLeeuwen4/flowmusic-cli) 生成并下载无损 WAV。

<img src="docs/assets/music.png" alt="风格预设列表和一次双风格的 dry run" width="820">

| 分类 | 预设 | 适合 |
|---|---|---|
| 儿歌 | `kids_pop` 儿歌流行、`nursery_rhyme` 经典童谣、`habit_song` 习惯养成、`freeze_dance` 冰冻舞跟跳、`lullaby` 摇篮曲、`dino_rock` 恐龙摇滚、`kids_edm` 电子舞曲、`kids_hiphop` 童趣说唱 | 启蒙、习惯养成、互动跟跳、哄睡 |
| 节日 | `christmas` 圣诞、`chinese_new_year` 春节 | 节前 1–2 周上线 |
| 中国风 | `guofeng` 国风 | 古诗、成语、传统文化 |
| 短剧配乐（纯音乐） | `warm_acoustic` 温情吉他、`cinematic_tension` 悬疑紧张、`comedy_quirky` 搞笑轻快、`sci_fi_ambient` 科幻氛围、`lofi_study` Lo-fi 学习 | 对白类视频的背景音乐 |

| 参数 | 作用 |
|---|---|
| `--style a,b,c` | 一种或几种风格。几种时每种存到 `input/music/<风格>/`，方便试听对比 |
| `--topic "..."` | 歌曲主题，拼进提示词 |
| `--lyrics 文件` | 歌词文件；纯音乐风格自动忽略 |
| `--language zh / en / bilingual` | 演唱语言，默认中文，见[下一节](#中文英文中英双语) |
| `--bpm 100` | 覆盖预设速度 |
| `--extra "ukulele solo"` | 追加任意描述 |
| `--instrumental` | 强制纯音乐 |
| `--dry-run` | 只打印 fmusic 命令，不花积分 |
| `--redo` | 已生成的风格重新生成 |

想加自己的风格，在 `STYLES` 里加一项即可，测试会自动检查每个预设都能拼出提示词。生成好的歌还能继续用 fmusic 改：`fmusic chat <conversation_id> "make it faster, add a bridge"`，conversation_id 记在 `state.json` 里。

---

## 中文、英文、中英双语

整条流水线都支持三种语言模式，默认中文：

| 环节 | 中文（默认） | 英文 | 中英双语 |
|---|---|---|---|
| 作曲 `flowreel.music` | `--language zh` | `--language en` | `--language bilingual`（中文主唱，关键词英文） |
| 音频对齐 `flowreel.analyze_audio` | `--language zh` | `--language en` | `--language auto` |
| 字卡与字幕 | `timeline.json` 里的 `word` 写中文 | `word` 写英文 | `word` 写英文，`zh_hint` 写中文提示 |
| 封面 `flowreel.thumbnail` | 含中文的标题自动换用中文字体 | 英文圆体 | 含中文的行用中文字体（同样能显示英文） |
| 质检字幕宽度 | 按中文字体测量 | 按英文字体测量 | 中英文逐字分别测量 |
| AI 助手 Skill | 默认中文 | 用户说"英文"时切换 | 用户说"双语"时切换 |

示例：同一首「认识水果」做三个语言版本试听：

```powershell
python -m flowreel.music --project-dir episodes\fruit_zh --style kids_pop --language zh --topic "rainbow fruits" --lyrics episodes\fruit_zh\input\lyrics.txt
python -m flowreel.music --project-dir episodes\fruit_en --style kids_pop --language en --topic "rainbow fruits" --lyrics episodes\fruit_en\input\lyrics.txt
python -m flowreel.music --project-dir episodes\fruit_bi --style kids_pop --language bilingual --topic "rainbow fruits" --lyrics episodes\fruit_bi\input\lyrics.txt
```

文档也有两个语言版本：本页是中文，英文版见 [README.en.md](README.en.md)。

---

## 多账号并发

在 `config.toml` 的 `profiles` 里列几个 gflow profile，所有镜头放进一个共享队列，每个账号同时只跑一个任务，谁空了谁取下一个。

<img src="docs/assets/accounts.png" alt="newbie 账号上传被拒后自动让出，main 和 backup 跑完全部镜头" width="760">

上图里 `newbie` 还没点过 Flow 的「Rights to use this image」。它的第一个镜头被拒（退出码 27），flowreel 把它移出本次轮换并打印修复步骤，这个镜头交回队列由 `main` 重新生成，最后 6 个镜头全部完成。

两个保护：

- 同一个镜头被两个不同账号都拒绝时，问题更可能在图片本身（尺寸、格式、内容），这个镜头标为失败，不再拖下更多账号；
- 所有账号都被移出时，剩下的镜头保持 `pending`，修好账号后重跑同一条命令即可。

---

## 断点续作与成片自动质检

### 断点续作与单镜重做

下面是一次真实命令输出（测试中把 `gflow` 换成了假进程，不花积分）：第一次运行 `03_Chorus` 失败，其余五个镜头完成；再次执行同一命令，只补了这一个镜头。

<img src="docs/assets/resume.png" alt="第一次运行 03_Chorus 失败，查看状态，再次运行只补 03_Chorus" width="760">

### 自动质检与字幕宽度测量

`flowreel.qa` 逐项检查成片，结果写入 `quality_report.md`，同时把每个镜头的中间帧抽到 `logs/qa_frames/` 方便目视复核。下图测试片故意构造了一段黑屏、一段静音和一条过长字幕：

<img src="docs/assets/qa.png" alt="质检输出：黑帧、静音、字幕过长三项不通过，退出码为 1" width="760">

字幕检查不是简单数字数，而是用字体文件实测每行像素宽度，并与 [`SubtitleBar.tsx`](engine/src/components/SubtitleBar.tsx) 的最大宽度比对，超过两行判不通过（歌曲结尾淡出与夜景暗镜只给提醒，不误杀）：

<img src="docs/assets/subtitle_check.png" alt="字幕宽度检查示意：一行的通过，挤成三行的判为不通过" width="760">

### 提前双出封面

从片头关键帧一次生成 16:9 横版与 3:4 竖版双封面，抖音、B 站直接可用：

<img src="docs/assets/covers.png" alt="thumbnail 生成的 16:9 横版和 3:4 竖版封面示例" width="760">

---

## 底层命令速查

即使不用 AI 助手，或者想手动单步调试某个环节，每一步都可以直接执行：

```powershell
# 1. 作曲（支持 16 种风格预设与多风格 A/B 对比，--list 查看全部预设）
python -m flowreel.music --list
python -m flowreel.music --project-dir episodes\demo --style habit_song --language zh --lyrics episodes\demo\input\lyrics.txt --topic "刷牙"

# 2. 音频实测分析（逐词时间戳 + 节拍；中文 zh / 英文 en / 双语 auto）
python -m flowreel.analyze_audio --wav episodes\demo\input\music\song.wav --out episodes\demo\logs\audio_analysis.json --language zh

# 3. 查积分 + 批量出关键帧 + 提前出双封面
gflow credits list
python -m flowreel.gen_images --project-dir episodes\demo --spec episodes\demo\project_spec.json
python -m flowreel.thumbnail --src episodes\demo\assets\images\00_Intro.jpg --out-16x9 episodes\demo\output\thumbnail.png --out-3x4 episodes\demo\output\thumbnail_3x4.png --title-top "第 1 集" --title-main "示例标题"

# 4. 批量图生视频 / 查看进度 / 单镜重做
python -m flowreel.gen_videos --project-dir episodes\demo --spec episodes\demo\project_spec.json
python -m flowreel.gen_videos --project-dir episodes\demo --spec episodes\demo\project_spec.json --status
python -m flowreel.gen_videos --project-dir episodes\demo --spec episodes\demo\project_spec.json --redo 26_Chorus

# 5. 对白配音（非音乐类可选，lines.json 格式见 flowreel/tts.py 开头）
python -m flowreel.tts --project-dir episodes\demo --lines episodes\demo\lines.json

# 6. 一键渲染（输出原画、1080p、≤50 MiB 抖音版、720p 预览及可选 9:16 竖屏切片）
.\engine\render_episode.ps1 -EpisodeDir episodes\demo -OutPrefix Demo -VerticalSlices "41.3-63"

# 7. 自动质检（不通过时退出码为 1）
python -m flowreel.qa --final-video episodes\demo\output\Demo_Final.mp4

# 8. 发布到抖音（不加 --yes 只检查登录并打印命令；加 --yes 才真正上传，自动带 AI 声明）
python -m flowreel.publish douyin --video episodes\demo\output\Demo_Douyin_1080p.mp4 --title "标题" --tags 儿歌,动画 --cover-portrait episodes\demo\output\thumbnail_3x4.png
```

`project_spec.json` 和 `timeline.json` 的样例见 [`examples/`](examples/)，时间轴字段定义见 [`engine/src/types.ts`](engine/src/types.ts)。

---

## 常见问题

**新账号出图或出视频全部失败，退出码 27。** 这个账号还没在 Flow 网页上点过「Rights to use this image」。按[第 2 步](#每个-flow-账号必须手动点一次同意)手动上传一次图片并点 Agree，不扣积分。

**同一个镜头换了账号还是被拒。** 检查这张关键帧或参考图：文件是否损坏、尺寸是否过小、内容是否可能触发审核。

**镜头显示 `billed_not_downloaded`。** 积分已扣、视频没下载下来。直接重跑同一条命令，会先用 `gflow data download` 免费拉回，不会再扣一次。

**`fmusic` 报 `Session expired`（退出码 3）。** 重新 `fmusic auth login`。

**质检报结尾静音。** 歌曲淡出 5 秒以内只提醒；超过 5 秒说明结尾空得太长，截短时间线或调 `--max-trailing-silence`。

**抖音版超过 50 MiB。** 渲染脚本会按时长自动降码率重压，最多 3 次；10 分钟以上的长片建议剪短版。

**`sau douyin check` 显示登录失效。** 重新 `sau douyin login --account <账号>` 扫码。

---

## 测试

```powershell
python -m pytest
```

34 个测试，全部不调用真实的 `gflow` 和 `fmusic`，也不消耗积分：

- `gflow` 换成假进程，覆盖续跑、单镜重做、扣费后免费拉回、退出码 10 重试、退出码 27 时换账号；
- `fmusic` 换成假进程，覆盖多风格、续跑、`--redo`、`--dry-run`；
- 质检用 FFmpeg 合成带黑帧、静音与结尾淡出的测试片。

README 中的终端截图与示意图由 [`docs/make_assets.py`](docs/make_assets.py) 同法生成，可随时重跑。

---

## 目前的限制

- `timeline.json` 的节拍与镜头对齐由 AI 助手按集结合 `audio_analysis.json` 生成，尚未做无 AI 的纯规则脚本。
- 默认字体路径与 `render_episode.ps1` 目前面向 Windows。
- 字幕宽度检查基于字体文件近似测量，浏览器实际排版可能差数像素，贴近上限的字幕建议目视复核。

---

## 致谢与合规说明

本项目在底层调用了下列开源项目，均作为独立外部工具或标准依赖使用，请遵守各自许可证：

| 项目 | 在 flowreel 里的用途 | 许可证 |
|---|---|---|
| [ffroliva/gflow-cli](https://github.com/ffroliva/gflow-cli) | 调用 Google Flow 出图、出视频、查积分、免费拉回已扣费的片段 | MIT |
| [JvanLeeuwen4/flowmusic-cli](https://github.com/JvanLeeuwen4/flowmusic-cli) | 调用 Google Flow Music（Lyria）作曲、演唱、下载 WAV，也可作为 MCP 服务给 AI 助手用 | MIT |
| [remotion-dev/remotion](https://github.com/remotion-dev/remotion) | 剪辑引擎：字幕、字卡、竖屏切片 | [Remotion License](https://www.remotion.dev/docs/license)（公司使用可能需要购买授权） |
| [FFmpeg](https://ffmpeg.org/) | 压制抖音版、黑帧/静音/响度检测 | LGPL / GPL |
| [debpalash/VoiceStudio](https://github.com/debpalash/VoiceStudio) | 本地声音设计与配音，作为独立程序调用，不包含其代码 | AGPL-3.0 |
| [dreammis/social-auto-upload](https://github.com/dreammis/social-auto-upload) | 可选：抖音等平台的自动上传，需自行安装 | MIT |
| [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper) | 可选：歌词/对白的逐词时间戳 | MIT |
| [librosa/librosa](https://github.com/librosa/librosa) | 可选：节拍与段落检测 | ISC |
| [opencv/opencv-python](https://github.com/opencv/opencv-python) | 质检时抽帧、算亮度 | Apache-2.0 |
| [python-pillow/Pillow](https://github.com/python-pillow/Pillow) | 封面生成、字幕宽度测量 | MIT-CMU |
| [biliup/biliup](https://github.com/biliup/biliup) | 可选：B 站上传 | MIT |

- `gflow-cli` 与 `flowmusic-cli` 均为非官方工具，与 Google 无关，消耗你本人账号的积分与订阅。使用前请阅读 gflow-cli 的 [DISCLAIMER](https://github.com/ffroliva/gflow-cli/blob/develop/DISCLAIMER.md)，以及 Google 的[服务条款](https://policies.google.com/terms)与[生成式 AI 使用政策](https://policies.google.com/terms/generative-ai/use-policy)。
- 自动发布依赖本地浏览器登录态，非平台官方接口，存在风控与过期风险，建议先用测试账号验证；面向中国大陆发布的 AI 生成视频请保持开启「内容由AI生成」标识。
- 声音克隆/配音请仅使用你有合法授权的声音样本。

## 许可证

[MIT](LICENSE)
