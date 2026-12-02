import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export const IntroTitle: React.FC<{
  durationFrames: number;
  brand?: string;
  titleMain?: string;
  titleSub?: string;
}> = ({
  durationFrames,
  brand = "YOUR BRAND",
  titleMain = "A to Z Magic Song",
  titleSub = "Sing, Dance & Learn!",
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const portrait = height > width;

  const enter = spring({ frame, fps, config: { damping: 12, stiffness: 120, mass: 0.8 } });
  const exitOpacity = interpolate(
    frame,
    [Math.max(1, durationFrames - 24), Math.max(2, durationFrames - 4)],
    [1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );
  const floatY = Math.sin(frame * 0.08) * 6;
  const subEnter = spring({ frame: Math.max(0, frame - 10), fps, config: { damping: 14, stiffness: 110 } });

  return (
    <AbsoluteFill
      style={{
        pointerEvents: "none",
        justifyContent: "flex-start",
        alignItems: "center",
        paddingTop: portrait ? 150 : 54,
        opacity: exitOpacity,
      }}
    >
      <div
        style={{
          transform: `scale(${enter}) translateY(${floatY * 0.5}px)`,
          background: "linear-gradient(135deg, #FF595E 0%, #FFCA3A 50%, #4CC9F0 100%)",
          padding: "10px 36px",
          borderRadius: 999,
          border: "5px solid #FFFFFF",
          boxShadow: "0 10px 28px rgba(0,0,0,0.22)",
          marginBottom: 18,
        }}
      >
        <span
          style={{
            fontFamily: "'Fredoka', 'Arial Rounded MT Bold', 'Microsoft YaHei UI', sans-serif",
            fontSize: portrait ? 38 : 34,
            fontWeight: 900,
            color: "#FFFFFF",
            letterSpacing: 2,
            textShadow: "0 3px 6px rgba(0,0,0,0.28)",
          }}
        >
          ★ {brand.toUpperCase()} ★
        </span>
      </div>

      <div
        style={{
          transform: `scale(${interpolate(subEnter, [0, 1], [0.7, 1])}) translateY(${floatY}px)`,
          opacity: subEnter,
          textAlign: "center",
          maxWidth: portrait ? "90%" : undefined,
          padding: portrait ? "18px 38px" : "16px 46px",
          borderRadius: 38,
          background: "rgba(255, 253, 247, 0.88)",
          border: "6px solid #FFD166",
          boxShadow: "0 16px 40px rgba(0,0,0,0.22)",
        }}
      >
        <div
          style={{
            fontFamily: "'Fredoka', 'Arial Rounded MT Bold', 'Microsoft YaHei UI', sans-serif",
            fontSize: portrait ? 92 : 80,
            fontWeight: 900,
            lineHeight: 1.08,
            background: "linear-gradient(90deg, #FF595E, #FF924C, #FFCA3A, #06D6A0, #1982C4, #9B5DE5)",
            WebkitBackgroundClip: "text",
            WebkitTextFillColor: "transparent",
            filter: "drop-shadow(0 4px 0px rgba(255,255,255,0.95)) drop-shadow(0 6px 10px rgba(0,0,0,0.18))",
          }}
        >
          {titleMain}
        </div>
        <div
          style={{
            fontFamily: "'Segoe UI', 'Arial Rounded MT Bold', 'Microsoft YaHei UI', sans-serif",
            fontSize: portrait ? 34 : 28,
            fontWeight: 800,
            color: "#5E4B8B",
            marginTop: 6,
            letterSpacing: 1.2,
          }}
        >
          {titleSub}
        </div>
      </div>
    </AbsoluteFill>
  );
};
