import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

const CANDY_PALETTE = [
  { bg: "#FF595E", border: "#FFE66D", accent: "#D90429" },
  { bg: "#FF924C", border: "#FFF3B0", accent: "#E05A00" },
  { bg: "#06D6A0", border: "#E0FBF4", accent: "#049A73" },
  { bg: "#1982C4", border: "#CAF0F8", accent: "#0D5C8F" },
  { bg: "#9B5DE5", border: "#F3D9FA", accent: "#6C2BD9" },
  { bg: "#F15BB5", border: "#FFE5F4", accent: "#C9187E" },
  { bg: "#FFB703", border: "#FFF8D6", accent: "#D48800" },
];

export const ItemOverlay: React.FC<{
  badgePrimary: string;
  badgeSecondary?: string;
  countStars?: number;
  word: string;
  zhHint?: string;
  lyric: string;
  itemIndex: number;
  totalItems: number;
  progressLabel: string;
  beatPulse: number;
  durationFrames: number;
}> = ({
  badgePrimary,
  badgeSecondary,
  countStars,
  word,
  zhHint,
  lyric,
  itemIndex,
  totalItems,
  progressLabel,
  beatPulse,
  durationFrames,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  // Portrait (9:16): badge card centred above the heads, progress + word + lyric stacked at ~65-79% height,
  // clear of Douyin's bottom caption strip.
  const portrait = height > width;

  const colors = CANDY_PALETTE[itemIndex % CANDY_PALETTE.length];
  const badgeSpring = spring({ frame, fps, config: { damping: 11, stiffness: 170, mass: 0.7 } });
  const wordSpring = spring({ frame: Math.max(0, frame - 4), fps, config: { damping: 12, stiffness: 160, mass: 0.75 } });
  const exitFade = interpolate(
    frame,
    [Math.max(1, durationFrames - 6), Math.max(2, durationFrames)],
    [1, 0.3],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  const wobbleDeg = Math.sin(frame * 0.22) * 2.4;
  const pulseScale = 1 + beatPulse * 0.045;
  const wordFirst = word.slice(0, 1);
  const wordRest = word.slice(1);
  const primaryFontSize = badgePrimary.length > 2 ? 96 : 142;

  const progressPill = (absolute: boolean) => (
    <div
      style={{
        ...(absolute ? { position: "absolute" as const, top: 40, right: 44 } : {}),
        display: "flex",
        alignItems: "center",
        gap: 12,
        padding: "12px 26px",
        borderRadius: 999,
        background: "rgba(255, 253, 247, 0.90)",
        border: `4px solid ${colors.bg}`,
        boxShadow: "0 8px 20px rgba(0,0,0,0.16)",
      }}
    >
      <span
        style={{
          fontFamily: "'Arial Rounded MT Bold', 'Microsoft YaHei UI', sans-serif",
          fontSize: 26,
          fontWeight: 900,
          color: colors.accent,
        }}
      >
        {progressLabel}
      </span>
      <span
        style={{
          padding: "4px 14px",
          borderRadius: 999,
          background: colors.bg,
          color: "#FFFFFF",
          fontFamily: "'Arial Rounded MT Bold', sans-serif",
          fontSize: 24,
          fontWeight: 900,
        }}
      >
        {itemIndex + 1} / {totalItems}
      </span>
    </div>
  );

  return (
    <AbsoluteFill style={{ pointerEvents: "none", opacity: exitFade }}>
      {/* TOP-LEFT GIANT 3D BADGE CARD (portrait: top-centre) */}
      <div
        style={{
          position: "absolute",
          ...(portrait ? { top: 150, left: 0, right: 0 } : { top: 38, left: 44 }),
          transform: `scale(${badgeSpring * pulseScale}) rotate(${wobbleDeg}deg)`,
          transformOrigin: "center center",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 10,
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "baseline",
            justifyContent: "center",
            gap: 18,
            padding: "20px 42px 22px 42px",
            borderRadius: 42,
            background: `linear-gradient(145deg, ${colors.bg} 0%, ${colors.accent} 100%)`,
            border: "8px solid #FFFFFF",
            boxShadow: `0 14px 0 ${colors.accent}AA, 0 22px 40px rgba(0,0,0,0.28), inset 0 8px 18px rgba(255,255,255,0.45)`,
          }}
        >
          <span
            style={{
              fontFamily: "'Fredoka', 'Arial Rounded MT Bold', 'Microsoft YaHei UI', sans-serif",
              fontSize: primaryFontSize,
              fontWeight: 900,
              lineHeight: 0.95,
              color: "#FFFFFF",
              textShadow: "0 7px 0 rgba(0,0,0,0.22), 0 0 18px rgba(255,255,255,0.45)",
            }}
          >
            {badgePrimary}
          </span>
          {badgeSecondary && (
            <span
              style={{
                fontFamily: "'Fredoka', 'Arial Rounded MT Bold', 'Microsoft YaHei UI', sans-serif",
                fontSize: badgeSecondary.length > 2 ? 54 : 118,
                fontWeight: 900,
                lineHeight: 0.95,
                color: colors.border,
                textShadow: "0 6px 0 rgba(0,0,0,0.22)",
              }}
            >
              {badgeSecondary}
            </span>
          )}
        </div>

        {/* Optional visual counting stars for Numbers episodes */}
        {countStars && countStars > 0 && countStars <= 20 && (
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              maxWidth: 340,
              justifyContent: "center",
              gap: 6,
              padding: "8px 18px",
              borderRadius: 24,
              background: "rgba(255, 253, 247, 0.92)",
              border: `4px solid ${colors.bg}`,
              boxShadow: "0 8px 18px rgba(0,0,0,0.18)",
            }}
          >
            {Array.from({ length: countStars }).map((_, idx) => {
              const starPop = spring({
                frame: Math.max(0, frame - idx * 2),
                fps,
                config: { damping: 10, stiffness: 200 },
              });
              return (
                <span
                  key={idx}
                  style={{
                    transform: `scale(${starPop})`,
                    fontSize: countStars > 10 ? 28 : 36,
                    color: "#FFB703",
                    textShadow: "0 2px 4px rgba(0,0,0,0.2)",
                  }}
                >
                  ★
                </span>
              );
            })}
          </div>
        )}

        {/* Portrait: progress pill rides under the badge card to keep the bottom stack short */}
        {portrait && progressPill(false)}
      </div>

      {/* TOP-RIGHT PROGRESS PILL */}
      {!portrait && progressPill(true)}

      {/* BOTTOM-CENTER WORD BANNER + OPTIONAL CHINESE HINT + LYRIC */}
      <div
        style={{
          position: "absolute",
          bottom: portrait ? 340 : 34,
          left: 0,
          right: 0,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: portrait ? 14 : 10,
        }}
      >
        <div
          style={{
            transform: `scale(${interpolate(wordSpring, [0, 1], [0.65, 1]) * (1 + beatPulse * 0.03)})`,
            padding: portrait ? "12px 44px" : "14px 56px",
            maxWidth: portrait ? "88%" : undefined,
            borderRadius: 999,
            background: "rgba(255, 253, 247, 0.95)",
            border: `7px solid ${colors.bg}`,
            boxShadow: "0 12px 30px rgba(0,0,0,0.26)",
            display: "flex",
            alignItems: "baseline",
            gap: 6,
          }}
        >
          <span
            style={{
              fontFamily: "'Fredoka', 'Arial Rounded MT Bold', 'Microsoft YaHei UI', sans-serif",
              fontSize: 78,
              fontWeight: 900,
              lineHeight: 1.05,
              color: colors.bg,
              textShadow: "0 3px 0 rgba(0,0,0,0.12)",
            }}
          >
            {wordFirst}
          </span>
          <span
            style={{
              fontFamily: "'Fredoka', 'Arial Rounded MT Bold', 'Microsoft YaHei UI', sans-serif",
              fontSize: 78,
              fontWeight: 900,
              lineHeight: 1.05,
              color: "#2B2D42",
              letterSpacing: 1,
            }}
          >
            {wordRest}
          </span>
          {zhHint && (
            <span
              style={{
                fontFamily: "'Microsoft YaHei UI', 'PingFang SC', sans-serif",
                fontSize: 42,
                fontWeight: 800,
                color: colors.accent,
                marginLeft: 18,
              }}
            >
              {zhHint}
            </span>
          )}
        </div>

        <div
          style={{
            padding: portrait ? "8px 28px" : "6px 28px",
            maxWidth: portrait ? "88%" : undefined,
            textAlign: portrait ? "center" : undefined,
            borderRadius: portrait ? 30 : 999,
            background: "rgba(35, 28, 66, 0.72)",
            border: "2px solid rgba(255,255,255,0.5)",
          }}
        >
          <span
            style={{
              fontFamily: "'Segoe UI', 'Arial Rounded MT Bold', 'Microsoft YaHei UI', sans-serif",
              fontSize: portrait ? 34 : 30,
              fontWeight: 800,
              color: "#FFFDF7",
              letterSpacing: 0.8,
            }}
          >
            ♪ {lyric} ♪
          </span>
        </div>
      </div>
    </AbsoluteFill>
  );
};
