import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Audio,
  Loop,
  OffthreadVideo,
  Sequence,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { EpisodeProps, TimelineData, TimelineSegment } from "./types";
import { IntroTitle } from "./components/IntroTitle";
import { ItemOverlay } from "./components/ItemOverlay";
import { SubtitleBar } from "./components/SubtitleBar";
import { FinaleReviewWall, ReviewTile } from "./components/FinaleReviewWall";
import { SparkleLayer } from "./components/SparkleLayer";
import rawTimeline from "./timelineData.json";

const timeline = rawTimeline as TimelineData;

function computeBeatPulse(currentSec: number, beatTimes: number[]): number {
  if (!beatTimes || beatTimes.length === 0) return 0;
  let lo = 0;
  let hi = beatTimes.length - 1;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (beatTimes[mid] < currentSec) lo = mid + 1;
    else hi = mid;
  }
  let minDist = Math.abs(beatTimes[lo] - currentSec);
  if (lo > 0) minDist = Math.min(minDist, Math.abs(beatTimes[lo - 1] - currentSec));
  return Math.exp(-(minDist * minDist) / (2 * 0.065 * 0.065));
}

function resolveAudioFilename(tl: TimelineData): string {
  if (tl.audio_filename) return tl.audio_filename;
  const parts = (tl.audio_master || "").replace(/\\/g, "/").split("/");
  return parts[parts.length - 1] || "song.wav";
}

// Width/height of the cropped video window in 9:16. 0.5625 would be a full-bleed centre crop, which keeps
// only the middle 32% of a 16:9 Veo shot and cuts side characters; 0.8 keeps the middle 45%.
const DEFAULT_PANEL_ASPECT = 0.8;

// 9:16 video layer: the same clip blurred as a full-bleed backdrop, with a centre-cropped window on top.
const PortraitVideo: React.FC<{
  src: string;
  width: number;
  height: number;
  panelAspect: number;
  focusX: number;
  scale: number;
}> = ({ src, width, height, panelAspect, focusX, scale }) => {
  const fullBleed = panelAspect <= width / height + 0.001;
  const panelH = fullBleed ? height : Math.min(height, Math.round(width / panelAspect));
  const panelTop = fullBleed ? 0 : Math.round((height - panelH) / 2 - height * 0.02);
  const fx = `${Math.min(1, Math.max(0, focusX)) * 100}%`;
  const feather = 56;
  return (
    <>
      {!fullBleed && (
        <AbsoluteFill style={{ transform: "scale(1.18)", filter: "blur(30px) brightness(0.95) saturate(1.15)" }}>
          <Loop durationInFrames={230}>
            {/* Distinct URL => Remotion downloads/decodes the backdrop separately from the crop window.
                Sharing one decoder for two simultaneous reads hit "No frame found at position" on A_Z. */}
            <OffthreadVideo src={`${src}?layer=bg`} muted style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          </Loop>
        </AbsoluteFill>
      )}
      <div
        style={{
          position: "absolute",
          left: 0,
          top: panelTop,
          width,
          height: panelH,
          overflow: "hidden",
          WebkitMaskImage: fullBleed
            ? undefined
            : `linear-gradient(to bottom, transparent 0px, black ${feather}px, black calc(100% - ${feather}px), transparent 100%)`,
        }}
      >
        <AbsoluteFill style={{ transform: `scale(${scale})`, transformOrigin: `${fx} 50%` }}>
          <Loop durationInFrames={230}>
            <OffthreadVideo
              src={src}
              muted
              style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: `${fx} 50%` }}
            />
          </Loop>
        </AbsoluteFill>
      </div>
    </>
  );
};

const SegmentClip: React.FC<{
  seg: TimelineSegment;
  isFirstVisible: boolean;
  panelAspect: number;
  segFrames: number;
  itemIndex: number;
  totalItems: number;
  reviewTiles: ReviewTile[];
  beatTimes: number[];
}> = ({ seg, isFirstVisible, panelAspect, segFrames, itemIndex, totalItems, reviewTiles, beatTimes }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const portrait = height > width;
  const globalSec = seg.start + frame / fps;
  const beatPulse = computeBeatPulse(globalSec, beatTimes);

  // CRITICAL: the segment shown on frame 0 of the render (segment 0, or the one a vertical slice starts in)
  // MUST stay at opacity 1.0 so platform auto-thumbnails are crisp & bright!
  const isTeachingItem = seg.type === "letter" || seg.type === "item";
  const fadeInFrames = isTeachingItem ? 5 : 10;
  const opacity =
    isFirstVisible
      ? 1
      : interpolate(frame, [0, fadeInFrames], [0.15, 1], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        });

  // Portrait already crops hard into the 16:9 source, so keep the Ken Burns push gentler there.
  const zoom = interpolate(frame, [0, Math.max(1, segFrames)], [1.0, portrait ? 1.02 : 1.05], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const enterPop = isTeachingItem
    ? interpolate(frame, [0, 6], [1.04, 1.0], { extrapolateRight: "clamp" })
    : 1.0;

  const badgePrimary = seg.badge_primary ?? seg.letter_upper ?? String(itemIndex + 1);
  const badgeSecondary = seg.badge_secondary ?? seg.letter_lower;
  const progressLabel = timeline.progress_label || "Your Brand";
  const finaleHeader = timeline.finale_header || `★ Wonderful Job! ${timeline.title_main || timeline.project} ★`;
  const finaleStartSec = timeline.finale_wall_start_sec ?? Math.max(0, timeline.duration_sec - 8.2);

  return (
    <AbsoluteFill style={{ opacity, backgroundColor: "#87CEEB" }}>
      {portrait ? (
        <PortraitVideo
          src={staticFile(`videos/${seg.video}`)}
          width={width}
          height={height}
          panelAspect={panelAspect}
          focusX={seg.vertical_focus_x ?? 0.5}
          scale={zoom * enterPop}
        />
      ) : (
        <AbsoluteFill style={{ transform: `scale(${zoom * enterPop})`, transformOrigin: "center center" }}>
          <Loop durationInFrames={230}>
            <OffthreadVideo
              src={staticFile(`videos/${seg.video}`)}
              muted
              style={{ width: "100%", height: "100%", objectFit: "cover" }}
            />
          </Loop>
        </AbsoluteFill>
      )}

      <AbsoluteFill
        style={{
          pointerEvents: "none",
          background: "radial-gradient(ellipse at center, rgba(255,255,255,0) 68%, rgba(255,244,214,0.16) 100%)",
        }}
      />

      <SparkleLayer
        beatPulse={beatPulse}
        intensity={seg.type === "chorus" || seg.type === "finale" ? 1.15 : 0.85}
      />

      {seg.type === "intro_overture" && (
        <IntroTitle
          durationFrames={segFrames}
          brand={timeline.brand || "YOUR BRAND"}
          titleMain={timeline.title_main || timeline.project}
          titleSub={timeline.title_sub || "Sing, Dance & Learn!"}
        />
      )}

      {isTeachingItem && seg.word && (
        <ItemOverlay
          badgePrimary={badgePrimary}
          badgeSecondary={badgeSecondary}
          countStars={seg.count_stars}
          word={seg.word}
          zhHint={seg.zh_hint}
          lyric={seg.lyric}
          itemIndex={itemIndex}
          totalItems={totalItems}
          progressLabel={progressLabel}
          beatPulse={beatPulse}
          durationFrames={segFrames}
        />
      )}

      {(seg.type === "intro_verse" || seg.type === "chorus" || seg.type === "bridge" || seg.type === "finale") &&
        seg.subtitles && (
          <SubtitleBar subtitles={seg.subtitles} currentTimeSec={globalSec} beatPulse={beatPulse} />
        )}

      {(seg.type === "intro_verse" || seg.type === "chorus" || seg.type === "bridge") && portrait && (
        <div style={{ position: "absolute", top: 150, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
          <div
            style={{
              padding: "10px 32px",
              borderRadius: 999,
              background: "linear-gradient(135deg, #FF595E, #FFCA3A)",
              border: "5px solid #FFFFFF",
              boxShadow: "0 8px 18px rgba(0,0,0,0.18)",
              transform: `scale(${1 + beatPulse * 0.03})`,
            }}
          >
            <span
              style={{
                fontFamily: "'Fredoka', 'Arial Rounded MT Bold', sans-serif",
                fontSize: 38,
                fontWeight: 900,
                color: "#FFFFFF",
                textShadow: "0 2px 4px rgba(0,0,0,0.22)",
              }}
            >
              ★ {timeline.brand || "Your Brand"}
            </span>
          </div>
        </div>
      )}

      {(seg.type === "intro_verse" || seg.type === "chorus" || seg.type === "bridge") && !portrait && (
        <div
          style={{
            position: "absolute",
            top: 32,
            left: 38,
            padding: "8px 24px",
            borderRadius: 999,
            background: "linear-gradient(135deg, #FF595E, #FFCA3A)",
            border: "4px solid #FFFFFF",
            boxShadow: "0 8px 18px rgba(0,0,0,0.18)",
            transform: `scale(${1 + beatPulse * 0.03})`,
          }}
        >
          <span
            style={{
              fontFamily: "'Fredoka', 'Arial Rounded MT Bold', sans-serif",
              fontSize: 26,
              fontWeight: 900,
              color: "#FFFFFF",
              textShadow: "0 2px 4px rgba(0,0,0,0.22)",
            }}
          >
            ★ {timeline.brand || "Your Brand"}
          </span>
        </div>
      )}

      {seg.type === "finale" && (
        <FinaleReviewWall
          showStartSec={finaleStartSec}
          currentTimeSec={globalSec}
          beatPulse={beatPulse}
          headerText={finaleHeader}
          tiles={reviewTiles}
        />
      )}
    </AbsoluteFill>
  );
};

export const Episode: React.FC<EpisodeProps> = ({ sliceStartSec, verticalPanelAspect }) => {
  const { fps } = useVideoConfig();
  // Always lay segments out against the full song, even when a vertical slice shortens the composition.
  const totalFrames = timeline.total_frames;
  const startFrame = Math.min(totalFrames - 1, Math.max(0, Math.round((sliceStartSec ?? 0) * fps)));
  const panelAspect = verticalPanelAspect ?? timeline.vertical_panel_aspect ?? DEFAULT_PANEL_ASPECT;

  const { layout, totalItems, reviewTiles } = useMemo(() => {
    let itemCounter = 0;
    const tiles: ReviewTile[] = [];
    const items = timeline.segments.map((seg, idx) => {
      const from = Math.round(seg.start * fps);
      const nextStart =
        idx < timeline.segments.length - 1
          ? Math.round(timeline.segments[idx + 1].start * fps)
          : totalFrames;
      const dur = Math.max(1, nextStart - from);
      const isTeach = seg.type === "letter" || seg.type === "item";
      const iIdx = isTeach ? itemCounter++ : -1;
      if (isTeach) {
        tiles.push({
          primary: seg.badge_primary ?? seg.letter_upper ?? seg.word ?? "",
          secondary: seg.badge_secondary ?? seg.letter_lower ?? seg.zh_hint ?? (seg.badge_primary ? seg.word : undefined),
        });
      }
      return { seg, idx, from, dur, iIdx };
    });
    return { layout: items, totalItems: itemCounter, reviewTiles: tiles };
  }, [fps, totalFrames]);

  const audioFile = resolveAudioFilename(timeline);

  const content = (
    <>
      <Audio src={staticFile(`music/${audioFile}`)} volume={1} />
      {layout.map(({ seg, from, dur, iIdx }) => (
        <Sequence key={seg.id} from={from} durationInFrames={dur} name={seg.id}>
          <SegmentClip
            seg={seg}
            isFirstVisible={from <= startFrame && startFrame < from + dur}
            panelAspect={panelAspect}
            segFrames={dur}
            itemIndex={iIdx}
            totalItems={totalItems}
            reviewTiles={reviewTiles}
            beatTimes={timeline.beat_times}
          />
        </Sequence>
      ))}
    </>
  );

  return (
    <AbsoluteFill style={{ backgroundColor: "#7EC8E3" }}>
      {startFrame > 0 ? (
        // Shift the whole song so the slice start lands on frame 0 (Remotion trims the audio to match).
        <Sequence from={-startFrame} name="vertical-slice">
          {content}
        </Sequence>
      ) : (
        content
      )}
    </AbsoluteFill>
  );
};
