import React from "react";
import { CalculateMetadataFunction, Composition } from "remotion";
import { Episode } from "./Episode";
import rawTimeline from "./timelineData.json";
import { EpisodeProps, TimelineData } from "./types";

const timeline = rawTimeline as TimelineData;

// VerticalEpisode renders [sliceStartSec, sliceEndSec) of the timeline (whole song when omitted).
const calculateSliceMetadata: CalculateMetadataFunction<EpisodeProps> = ({ props }) => {
  const fps = timeline.fps;
  const start = Math.min(timeline.total_frames - 1, Math.max(0, Math.round((props.sliceStartSec ?? 0) * fps)));
  const end =
    props.sliceEndSec != null
      ? Math.min(timeline.total_frames, Math.round(props.sliceEndSec * fps))
      : timeline.total_frames;
  return { durationInFrames: Math.max(1, end - start) };
};

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="Episode"
        component={Episode}
        durationInFrames={timeline.total_frames}
        fps={timeline.fps}
        width={timeline.width}
        height={timeline.height}
      />
      <Composition
        id="VerticalEpisode"
        component={Episode}
        durationInFrames={timeline.total_frames}
        fps={timeline.fps}
        width={1080}
        height={1920}
        defaultProps={{} as EpisodeProps}
        calculateMetadata={calculateSliceMetadata}
      />
    </>
  );
};
