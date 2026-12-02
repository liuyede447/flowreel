import React from "react";
import { AbsoluteFill, interpolate, spring, useVideoConfig } from "remotion";

export interface ReviewTile {
  primary: string;
  secondary?: string;
}

const TILE_COLORS = ["#FF595E", "#FF924C", "#FFCA3A", "#06D6A0", "#1982C4", "#9B5DE5", "#F15BB5"];

export const FinaleReviewWall: React.FC<{
  showStartSec: number;
  currentTimeSec: number;
  beatPulse: number;
  headerText: string;
  tiles: ReviewTile[];
}> = ({ showStartSec, currentTimeSec, beatPulse, headerText, tiles }) => {
  const { fps, width, height } = useVideoConfig();
  const portrait = height > width;
  if (currentTimeSec < showStartSec || tiles.length === 0) return null;

  const localFrame = Math.max(0, Math.round((currentTimeSec - showStartSec) * fps));
  const bgOpacity = interpolate(localFrame, [0, 18], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Responsive column count: 13 for 26 letters, 5 for 10 numbers, 6 for 12 fruits/animals, etc.
  // Portrait: at most 7 columns, rows balanced (26 -> 7x4, 12 -> 6x2, 10 -> 5x2); header on top,
  // grid in the lower band so faces in the middle stay visible.
  const portraitRows = Math.ceil(tiles.length / 7);
  const cols = portrait
    ? Math.ceil(tiles.length / portraitRows)
    : tiles.length > 20 ? 13 : tiles.length > 12 ? 7 : tiles.length > 8 ? 5 : Math.max(4, tiles.length);
  const compact = tiles.length > 16;

  return (
    <AbsoluteFill
      style={{
        pointerEvents: "none",
        justifyContent: "flex-start",
        alignItems: "center",
        paddingTop: portrait ? 150 : 36,
        paddingBottom: portrait ? 380 : undefined,
        opacity: bgOpacity,
      }}
    >
      <div
        style={{
          padding: portrait ? "12px 34px" : "10px 42px",
          maxWidth: portrait ? "90%" : undefined,
          textAlign: portrait ? "center" : undefined,
          lineHeight: portrait ? 1.2 : undefined,
          borderRadius: portrait ? 40 : 999,
          background: "linear-gradient(90deg, #FF595E, #FFCA3A, #06D6A0, #1982C4, #9B5DE5)",
          border: "5px solid #FFFFFF",
          boxShadow: "0 10px 26px rgba(0,0,0,0.24)",
          marginBottom: 22,
          transform: `scale(${1 + beatPulse * 0.03})`,
        }}
      >
        <span
          style={{
            fontFamily: "'Fredoka', 'Arial Rounded MT Bold', 'Microsoft YaHei UI', sans-serif",
            fontSize: portrait ? 44 : 40,
            fontWeight: 900,
            color: "#FFFFFF",
            textShadow: "0 3px 6px rgba(0,0,0,0.25)",
          }}
        >
          {headerText}
        </span>
      </div>

      <div
        style={{
          display: "grid",
          marginTop: portrait ? "auto" : undefined,
          gridTemplateColumns: `repeat(${cols}, 1fr)`,
          gap: compact ? 12 : 16,
          padding: "20px 26px",
          borderRadius: 32,
          background: "rgba(255, 253, 247, 0.88)",
          border: "5px solid #FFD166",
          boxShadow: "0 16px 40px rgba(0,0,0,0.22)",
          width: "92%",
        }}
      >
        {tiles.map((tile, idx) => {
          const pop = spring({
            frame: Math.max(0, localFrame - idx * 2),
            fps,
            config: { damping: 11, stiffness: 180 },
          });
          const color = TILE_COLORS[idx % TILE_COLORS.length];
          const waveY = Math.sin(localFrame * 0.14 + idx * 0.45) * 4;
          return (
            <div
              key={`${tile.primary}-${idx}`}
              style={{
                transform: `scale(${pop}) translateY(${waveY}px)`,
                background: color,
                borderRadius: 18,
                border: "4px solid #FFFFFF",
                boxShadow: "0 6px 14px rgba(0,0,0,0.18)",
                padding: compact ? "10px 4px" : "14px 8px",
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
              }}
            >
              <span
                style={{
                  fontFamily: "'Fredoka', 'Arial Rounded MT Bold', 'Microsoft YaHei UI', sans-serif",
                  fontSize: portrait
                    ? tile.primary.length > 3 ? 30 : compact ? 50 : 56
                    : compact ? 42 : tile.primary.length > 3 ? 34 : 52,
                  fontWeight: 900,
                  lineHeight: 1.05,
                  color: "#FFFFFF",
                  textShadow: "0 3px 0 rgba(0,0,0,0.2)",
                }}
              >
                {tile.primary}
              </span>
              {tile.secondary && (
                <span
                  style={{
                    fontFamily: "'Fredoka', 'Arial Rounded MT Bold', 'Microsoft YaHei UI', sans-serif",
                    fontSize: compact ? 28 : 26,
                    fontWeight: 800,
                    lineHeight: 1.1,
                    color: "#FFFDF7",
                    opacity: 0.94,
                    marginTop: 2,
                  }}
                >
                  {tile.secondary}
                </span>
              )}
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
