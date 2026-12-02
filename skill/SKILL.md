---
name: flowreel
description: >-
  End-to-end AI video production and publishing pipeline powered by flowreel.
  Use when the user asks to create, edit, QA, or publish a multi-shot AI video
  (musical kids video, habit song, holiday song, or narrated/dialogue short)
  from a single prompt — covering music/TTS generation, audio beat & word
  alignment, character-consistent keyframes, batch video generation with
  resume/redo, early dual covers, Remotion rendering, automated QA, and
  Douyin publishing.
---

# flowreel — 一句话从制作到发布的长视频生产工作流

当你接到类似指令时：
- 「用 flowreel 做一集 2 分钟的中文刷牙歌，质检通过后发抖音」
- 「做一集恐龙摇滚主题的双语儿歌，先不出视频，出完图给我看一眼」
- 「把 `episodes/brush_teeth` 的第 12 镜重做一下，再重新渲染质检」

按下面的标准闭环执行。**除 3 个必要的人工确认点外，其余步骤全部自动推进，不要每步停下来问用户。**

## 3 个必须请用户确认的关卡

1. **批量生视频前（扣积分）**：先跑 `gflow credits list`，向用户汇报 `镜头数 × 单镜积分` 与当前余额，确认后再跑 `flowreel.gen_videos`。
2. **登录态失效或账号未授权时**：
   - `gflow` / `fmusic` / `sau` 提示未登录或 Cookie 失效（`fmusic` 退出码 3）时，请用户完成一次登录或扫码。
   - `gen_images` / `gen_videos` 输出里出现 `profiles_skipped`，或某账号报退出码 27（`MediaUploadRejectedError`）时，说明该 Flow 账号还没点过一次性的「Rights to use this image」。**不要尝试用浏览器自动化替用户点击**，这是用户本人对图片权利的声明。请用户：用该账号打开 flow.google.com 任一项目 → 点 **+** 手动上传任意图片 → 点 **Agree**。其余账号会继续跑，用户点完后重跑同一命令即可让该账号重新加入。
3. **正式发布前**：默认先执行不带 `--yes` 的干跑检查，展示成片质检结论、标题、标签与封面，用户明确同意（或一开始就授权自动发布）后再加 `--yes` 上传。

---

## 核心铁律（实战避坑）

1. **语言默认中文**：除非用户指定英文或中英双语，默认使用中文歌词、中文大词卡与中文封面标题。三种模式对应的参数：
   - 中文：`flowreel.music --language zh`，`flowreel.analyze_audio --language zh`；
   - 英文：`--language en`（两处都是 `en`）；
   - 中英双语：`flowreel.music --language bilingual`，`flowreel.analyze_audio --language auto`；`timeline.json` 的 `word` 写英文、`zh_hint` 写中文提示。
2. **画面禁止出字**：所有 `image_prompt` 和 `video_prompt` 必须追加 `strictly no text, no letters, no numbers, no words, no watermark`，预留左上角与底部字幕安全区；文字、字卡、字幕统一由 Remotion 矢量渲染。
3. **角色跨集一致**：所有镜头在 `project_spec.json` 的 `refs` 中引用共享角色参考图目录（如 `characters/hero_front.jpg`、`characters/turnaround.jpg`、`characters/scene_master.jpg`），不每集重新发明角色。
4. **实测音频为唯一真相**：作曲或导入音频后，必须运行 `flowreel.analyze_audio` 获取真实逐词时间与节拍，严格按实测时间写 `output/timeline.json`，绝不凭估算盲写时间轴。
5. **封面前置产出**：`00_Intro` 片头关键帧一生成，就立刻调用 `flowreel.thumbnail` 生成 16:9 横版 + 3:4 竖版双封面，不等所有视频出完再做。
6. **严控积分零浪费**：
   - 生图 0 视频积分，生视频优先用 `config.toml` 配置的默认模型与 `max_credits` 上限。
   - 中断或单镜失败直接重跑同一命令即可断点续作；遇到已扣费但下载失败（`billed_not_downloaded`），绝不重新生成，按 `state.json` 记录的 `media_id` 免费拉回。
   - 局部返工一律使用 `--redo <scene_id>`，不要手删文件重跑整集。
7. **合规声明**：发布到抖音时始终保留 `--declaration 内容由AI生成`（`flowreel.publish` 默认已强制携带）。

---

## 标准目录约定

共享资产（角色参考图、场景母版）放在项目根目录下的 `characters/`，每集一个独立目录：

```text
episodes/<slug>/
├── input/
│   ├── lyrics.txt          # 歌词（音乐类）
│   └── music/              # 作曲生成的无损 WAV
├── lines.json              # 对白脚本（配音类，可选）
├── project_spec.json       # 分镜定义：id / refs / image_prompt / video_prompt
├── state.json              # flowreel 自动维护的断点状态
├── assets/images/          # 关键帧
├── assets/videos/          # 视频片段
├── logs/                   # 音频分析、rejected_* 归档、qa_frames
└── output/                 # timeline.json、多端成片、双封面、quality_report.md
```

---

## 端到端 8 步执行流

### Step 1：建集与脚本策划
1. 创建 `episodes/<slug>/` 目录。
2. 根据用户主题确定语言模式、音乐风格（可运行 `python -m flowreel.music --list` 查看内置 16 种风格预设）或对白脚本、分镜清单、30 字以内标题与话题标签。
3. 将歌词写入 `episodes/<slug>/input/lyrics.txt`（音乐类）或对白写入 `episodes/<slug>/lines.json`（配音类）。

### Step 2：生成音乐或配音
- **音乐类**（推荐先用内置风格预设，支持逗号分隔一次做 A/B 风格对比）：
  ```powershell
  python -m flowreel.music --project-dir episodes\<slug> --style habit_song --language zh --lyrics episodes\<slug>\input\lyrics.txt --topic "<主题>"
  ```
  若客户端已接入 `fmusic` MCP，也可直接调用 `fmusic_generate`（`format="wav"`）落盘到 `episodes\<slug>\input\music\`。
- **对白类**：
  ```powershell
  python -m flowreel.tts --project-dir episodes\<slug> --lines episodes\<slug>\lines.json
  ```

### Step 3：音频实测分析
```powershell
# 中文用 zh，英文用 en，中英双语用 auto
python -m flowreel.analyze_audio --wav episodes\<slug>\input\music\<song>.wav --out episodes\<slug>\logs\audio_analysis.json --language zh
```
读取 `audio_analysis.json` 中的 `unconditioned_segments`、`guided_segments` 和 `librosa.beat_times`，核对实际唱词与时长。

### Step 4：编写分镜配置 + 批量出关键帧 + 提前出双封面
1. 参考 `examples/project_spec.example.json` 写出 `episodes/<slug>/project_spec.json`（每镜配好共享 `refs`、画面无字约束、与音乐段落对应的动作描述）。
2. 批量出图（支持 `config.toml` 多账号轮询）：
   ```powershell
   python -m flowreel.gen_images --project-dir episodes\<slug> --spec episodes\<slug>\project_spec.json
   ```
3. 片头图 `00_Intro.*` 出完后立刻生成双封面：
   ```powershell
   python -m flowreel.thumbnail --src episodes\<slug>\assets\images\00_Intro.jpg --out-16x9 episodes\<slug>\output\thumbnail.png --out-3x4 episodes\<slug>\output\thumbnail_3x4.png --title-top "<系列/角标>" --title-main "<主标题>"
   ```

### Step 5：查积分并批量图生视频
1. 执行 `gflow credits list`，向用户汇报所需积分与当前余额，获确认后执行：
   ```powershell
   python -m flowreel.gen_videos --project-dir episodes\<slug> --spec episodes\<slug>\project_spec.json
   ```
2. 常用运维命令：
   - 看进度：`python -m flowreel.gen_videos --project-dir episodes\<slug> --spec episodes\<slug>\project_spec.json --status`
   - 失败续跑：直接重跑上条生成命令
   - 单镜重做：`python -m flowreel.gen_videos --project-dir episodes\<slug> --spec episodes\<slug>\project_spec.json --redo <scene_id>`

### Step 6：生成 `timeline.json` 并一键渲染多端成片
1. 对照 `engine/src/types.ts` 与 `examples/timeline.example.json`，结合 Step 3 的实测时间戳和 Step 5 的实际视频文件，写出 `episodes/<slug>/output/timeline.json`（注意每行字幕长度简洁，避免超过两行）。
2. 一键渲染（同步产出原画、1080p、≤ 50 MiB 抖音版、720p 预览及可选 9:16 竖屏切片）：
   ```powershell
   .\engine\render_episode.ps1 -EpisodeDir episodes\<slug> -OutPrefix <Slug> -VerticalSlices "<start-end>"
   ```

### Step 7：自动质检（发布前硬关卡）
```powershell
python -m flowreel.qa --final-video episodes\<slug>\output\<Slug>_Final.mp4
```
- 退出码为 `0` 才可进入发布；
- 若退出码为 `1`，读取 `episodes/<slug>/output/quality_report.md` 定位问题：
  - 字幕超宽 → 缩短 `timeline.json` 对应字幕并重渲；
  - 某镜头黑屏/异常 → `--redo <scene_id>` 重做该镜头并重渲；
  - 静音/响度异常 → 检查音频母版与混音配置。

### Step 8：发布（先干跑检查，确认后上传）
1. 干跑检查登录态、文件大小（≤ 50 MiB）与标题长度（≤ 30 字）：
   ```powershell
   python -m flowreel.publish douyin --video episodes\<slug>\output\<Slug>_Douyin_1080p.mp4 --title "<标题>" --tags <标签1,标签2> --cover-portrait episodes\<slug>\output\thumbnail_3x4.png
   ```
2. 若提示 Cookie 失效，请用户执行一次登录续期；检查通过且用户确认后，追加 `--yes` 正式上传。
