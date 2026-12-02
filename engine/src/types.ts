export interface SubtitleItem {
  start: number;
  end: number;
  text: string;
}

export interface TimelineSegment {
  id: string;
  type: "intro_overture" | "intro_verse" | "letter" | "item" | "chorus" | "bridge" | "finale";
  section?: string;
  // Alphabet-compatible fields
  letter_upper?: string;
  letter_lower?: string;
  // Universal teaching item fields (Numbers, Fruits, Animals, Colors, etc.)
  badge_primary?: string;
  badge_secondary?: string;
  count_stars?: number;
  word?: string;
  zh_hint?: string;
  start: number;
  end: number;
  video: string;
  lyric: string;
  subtitle?: string;
  subtitles?: SubtitleItem[];
  action?: string;
  // 9:16 vertical: horizontal focus of the centre crop (0 = left edge, 0.5 = centre, 1 = right edge)
  vertical_focus_x?: number;
}

export interface TimelineData {
  project: string;
  brand: string;
  title_main?: string;
  title_sub?: string;
  progress_label?: string;
  finale_header?: string;
  finale_wall_start_sec?: number;
  // 9:16 vertical: width/height of the cropped video window (0.5625 = full-bleed 9:16 centre crop)
  vertical_panel_aspect?: number;
  audio_master: string;
  audio_filename?: string;
  duration_sec: number;
  fps: number;
  total_frames: number;
  width: number;
  height: number;
  bpm: number;
  beat_times: number[];
  segments: TimelineSegment[];
  subtitles: SubtitleItem[];
}

// Props shared by Episode (16:9) and VerticalEpisode (9:16). `type`, not `interface`,
// so it satisfies Remotion's Record<string, unknown> constraint.
export type EpisodeProps = {
  sliceStartSec?: number;
  sliceEndSec?: number;
  verticalPanelAspect?: number;
};
