import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { SubtitleItem } from "../types";

export const SubtitleBar: React.FC<{
  subtitles: SubtitleItem[];
  currentTimeSec: number;
  beatPulse: number;
}> = ({ subtitles, currentTimeSec, beatPulse }) => {
  const { fps, width, height } = useVideoConfig();
  const portrait = height > width;
  const active = subtitles.find((s) => currentTimeSec >= s.start && currentTimeSec < s.end);
  if (!active) return null;

  const localFrame = Math.max(0, Math.round((currentTimeSec - active.start) * fps));
  const totalFrames = Math.max(1, Math.round((active.end - active.start) * fps));
  const enter = spring({ frame: localFrame, fps, config: { damping: 14, stiffness: 160 } });
  const exit = interpolate(
    localFrame,
    [Math.max(1, totalFrames - 8), totalFrames],
    [1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  return (
    <AbsoluteFill
      style={{
        pointerEvents: "none",
        justifyContent: "flex-end",
        alignItems: "center",
        // Portrait: sit above Douyin's bottom caption / music strip (~bottom 20%).
        paddingBottom: portrait ? 340 : 44,
        opacity: exit,
      }}
    >
      <div
        style={{
          transform: `scale(${interpolate(enter, [0, 1], [0.85, 1]) * (1 + beatPulse * 0.025)})`,
          maxWidth: portrait ? "86%" : "84%",
          padding: portrait ? "16px 34px" : "18px 48px",
          borderRadius: portrait ? 44 : 999,
          lineHeight: portrait ? 1.22 : undefined,
          background: "linear-gradient(135deg, rgba(255,253,247,0.95) 0%, rgba(255,244,214,0.95) 100%)",
          border: "6px solid #FF924C",
          boxShadow: "0 14px 34px rgba(0,0,0,0.25)",
          textAlign: "center",
        }}
      >
        <span
          style={{
            fontFamily: "'Fredoka', 'Arial Rounded MT Bold', 'Comic Sans MS', sans-serif",
            fontSize: portrait ? 56 : 52,
            fontWeight: 900,
            color: "#3A2D6B",
            letterSpacing: 0.8,
            textShadow: "0 2px 0 rgba(255,255,255,0.9)",
          }}
        >
          ♪ {active.text} ♪
        </span>
      </div>
    </AbsoluteFill>
  );
};
