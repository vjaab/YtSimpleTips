import React from "react";
import { Composition } from "remotion";
import { HighCtrThumbnail, type ThumbnailProps } from "./HighCtrThumbnail";

const defaultProps: ThumbnailProps = {
  bgFile: "",
  thumbText: "உண்மை இதுதான்!",
  badgeText: "தெரியுமா?",
  accentHex: "#00D4FF",
  variant: "hero_left",
  faceFile: null,
  width: 1280,
  height: 720,
};

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="HighCtrThumbnail"
      component={HighCtrThumbnail}
      durationInFrames={1}
      fps={30}
      width={1280}
      height={720}
      defaultProps={defaultProps}
      calculateMetadata={({ props }) => ({
        width: props.width || 1280,
        height: props.height || 720,
        durationInFrames: 1,
        fps: 30,
      })}
    />
  );
};
