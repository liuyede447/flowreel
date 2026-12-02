import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";

const SPARKLES = [
  { x: 8, y: 18, size: 22, speed: 0.06, phase: 0.0, color: "#FFD166", symbol: "✦" },
  { x: 92, y: 20, size: 26, speed: 0.05, phase: 1.2, color: "#FF595E", symbol: "★" },
  { x: 14, y: 74, size: 20, speed: 0.07, phase: 2.3, color: "#4CC9F0", symbol: "♪" },
  { x: 88, y: 72, size: 24, speed: 0.06, phase: 3.1, color: "#06D6A0", symbol: "♫" },
  { x: 50, y: 10, size: 18, speed: 0.08, phase: 4.0, color: "#FFCA3A", symbol: "✦" },
  { x: 78, y: 38, size: 18, speed: 0.05, phase: 5.1, color: "#F15BB5", symbol: "★" },
];

export const SparkleLayer: React.FC<{ beatPulse: number; intensity?: number }> = ({
  beatPulse,
  intensity = 1,
}) => {
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      {SPARKLES.map((sp, i) => {
        const yOff = Math.sin(frame * sp.speed + sp.phase) * 14;
        const rot = Math.sin(frame * sp.speed * 0.7 + sp.phase) * 18;
        const scale = (0.8 + 0.25 * Math.sin(frame * 0.1 + sp.phase) + beatPulse * 0.18) * intensity;
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: `${sp.x}%`,
              top: `${sp.y}%`,
              transform: `translate(-50%, -50%) translateY(${yOff}px) rotate(${rot}deg) scale(${scale})`,
              fontSize: sp.size * 1.4,
              color: sp.color,
              opacity: 0.85,
              textShadow: "0 0 12px rgba(255,255,255,0.9), 0 3px 6px rgba(0,0,0,0.18)",
              fontWeight: 900,
            }}
          >
            {sp.symbol}
          </div>
        );
      })}
    </AbsoluteFill>
  );
};
