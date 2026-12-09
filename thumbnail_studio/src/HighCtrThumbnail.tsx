import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";

export interface ThumbnailProps {
  bgFile?: string;
  thumbText: string;
  badgeText?: string;
  accentHex?: string;
  variant?: "hero_left" | "dramatic_center" | "split_accent";
  faceFile?: string | null;
  width?: number;
  height?: number;
}

function hexToRgba(hex: string, alpha: number): string {
  const clean = (hex || "#00D4FF").replace("#", "");
  const r = parseInt(clean.slice(0, 2), 16) || 0;
  const g = parseInt(clean.slice(2, 4), 16) || 212;
  const b = parseInt(clean.slice(4, 6), 16) || 255;
  return `rgba(${r}, ${g}, ${b}, ${alpha})`;
}

export const HighCtrThumbnail: React.FC<ThumbnailProps> = ({
  bgFile = "",
  thumbText,
  badgeText = "",
  accentHex = "#00D4FF",
  variant = "hero_left",
  faceFile = null,
  width = 1280,
  height = 720,
}) => {
  const isPortrait = height > width;
  const textStr = (thumbText || "").trim();
  const nChars = textStr.length;
  const fontPx = isPortrait
    ? nChars <= 16
      ? 96
      : nChars <= 28
        ? 78
        : 62
    : nChars <= 14
      ? 92
      : nChars <= 24
        ? 76
        : 60;

  const fontFaceCss = `
    @font-face { font-family: 'NotoSansTamil'; src: url('${staticFile("fonts/NotoSansTamil-Bold.ttf")}') format('truetype'); font-weight: 700; }
    @font-face { font-family: 'MontserratExtraBold'; src: url('${staticFile("fonts/Montserrat-ExtraBold.ttf")}') format('truetype'); font-weight: 800; }
  `;

  const scrimBg =
    variant === "dramatic_center"
      ? "linear-gradient(180deg, rgba(6,8,16,0.48) 0%, rgba(6,8,16,0.80) 54%, rgba(6,8,16,0.94) 100%)"
      : variant === "split_accent"
        ? `linear-gradient(125deg, rgba(6,8,16,0.94) 0%, rgba(6,8,16,0.72) 55%, ${hexToRgba(accentHex, 0.30)} 100%)`
        : "linear-gradient(90deg, rgba(6,8,16,0.95) 0%, rgba(6,8,16,0.75) 56%, rgba(6,8,16,0.22) 100%)";

  const contentStyle: React.CSSProperties =
    variant === "dramatic_center"
      ? {
          alignItems: "center",
          textAlign: "center",
          justifyContent: "center",
          padding: isPortrait ? "140px 80px 180px" : "60px 110px 96px",
        }
      : variant === "split_accent"
        ? {
            alignItems: "flex-start",
            textAlign: "left",
            justifyContent: "flex-end",
            padding: isPortrait ? "120px 80px 240px" : "60px 330px 84px 72px",
          }
        : {
            alignItems: "flex-start",
            textAlign: "left",
            justifyContent: "center",
            padding: isPortrait ? "120px 80px 220px" : "60px 350px 88px 72px",
          };

  const showFace = Boolean(faceFile) && variant !== "dramatic_center";

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#060810",
        fontFamily: "'NotoSansTamil', 'MontserratExtraBold', sans-serif",
        overflow: "hidden",
      }}
    >
      <style>{fontFaceCss}</style>

      {bgFile ? (
        <Img
          src={staticFile(bgFile)}
          style={{
            position: "absolute",
            inset: 0,
            width: "100%",
            height: "100%",
            objectFit: "cover",
          }}
        />
      ) : null}

      {/* High-contrast cinematic scrim */}
      <AbsoluteFill style={{ background: scrimBg }} />

      {/* Subtle top-left glow */}
      <div
        style={{
          position: "absolute",
          left: -120,
          top: -120,
          width: 520,
          height: 520,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${hexToRgba(accentHex, 0.28)} 0%, rgba(0,0,0,0) 70%)`,
        }}
      />

      {/* Main typography layer (safe-zone compliant) */}
      <AbsoluteFill
        style={{
          display: "flex",
          flexDirection: "column",
          gap: 24,
          zIndex: 2,
          ...contentStyle,
        }}
      >
        {badgeText ? (
          <div
            style={{
              display: "inline-block",
              padding: "11px 26px",
              borderRadius: 14,
              backgroundColor: accentHex,
              color: "#070a14",
              fontSize: 28,
              fontWeight: 800,
              letterSpacing: "1.6px",
              textTransform: "uppercase",
              boxShadow: `0 10px 28px ${hexToRgba(accentHex, 0.48)}`,
            }}
          >
            {badgeText}
          </div>
        ) : null}

        <div
          style={{
            fontSize: fontPx,
            fontWeight: 800,
            lineHeight: 1.16,
            color: "#FFFFFF",
            textShadow:
              "-3px -3px 0 rgba(0,0,0,0.96), 3px -3px 0 rgba(0,0,0,0.96), -3px 3px 0 rgba(0,0,0,0.96), 3px 3px 0 rgba(0,0,0,0.96), 0 12px 30px rgba(0,0,0,0.92)",
            maxWidth: isPortrait ? 920 : 840,
            wordBreak: "break-word",
          }}
        >
          {textStr}
        </div>

        <div
          style={{
            width: 240,
            height: 8,
            borderRadius: 999,
            background: `linear-gradient(90deg, ${accentHex}, transparent)`,
          }}
        />
      </AbsoluteFill>

      {/* Circular presenter face badge (upper-right, keeps YouTube duration pill clear) */}
      {showFace && faceFile ? (
        <div
          style={{
            position: "absolute",
            right: isPortrait ? 52 : 56,
            top: isPortrait ? 130 : "46%",
            transform: isPortrait ? undefined : "translateY(-50%)",
            width: isPortrait ? 230 : 254,
            height: isPortrait ? 230 : 254,
            borderRadius: "50%",
            padding: 8,
            background: `linear-gradient(135deg, ${accentHex}, #ffffff)`,
            boxShadow: `0 0 42px ${hexToRgba(accentHex, 0.68)}, 0 18px 46px rgba(0,0,0,0.82)`,
            zIndex: 3,
          }}
        >
          <Img
            src={staticFile(faceFile)}
            style={{
              width: "100%",
              height: "100%",
              borderRadius: "50%",
              objectFit: "cover",
              display: "block",
            }}
          />
        </div>
      ) : null}

      {/* Bottom brand accent strip */}
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          bottom: 0,
          height: 9,
          backgroundColor: accentHex,
          zIndex: 4,
        }}
      />
    </AbsoluteFill>
  );
};
