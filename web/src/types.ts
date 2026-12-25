export type MediaType = "image" | "video";
export type CollisionStrategy = "skip" | "overwrite" | "increment";
export type OutputMode = "sibling" | "custom" | "inplace";

export interface MediaItem {
  source_path: string;
  base_dir: string;
  relative_path: string;
  media_type: MediaType;
  size_bytes: number;
  extension: string;
  width?: number | null;
  height?: number | null;
}

export interface ScanResponse {
  items: MediaItem[];
  total_files: number;
  total_bytes: number;
  image_count: number;
  video_count: number;
}

export interface ImageConfig {
  format: "jpeg" | "png" | "webp" | "avif" | null;
  quality: number;
  lossless: boolean;
  max_width: number | null;
  max_height: number | null;
  strip_metadata: boolean;
}

export interface VideoConfig {
  codec: "libx264" | "libx265" | "libvpx-vp9" | "libaom-av1";
  crf: number;
  preset: "ultrafast" | "fast" | "medium" | "slow" | "veryslow";
  max_width: number | null;
  max_height: number | null;
  audio_mode: "copy" | "aac" | "mute";
  audio_bitrate: string;
  output_format: "mp4" | "mkv" | "webm";
}

export interface RenameConfig {
  output_mode: OutputMode;
  output_dir: string | null;
  sibling_folder_name: string;
  preserve_structure: boolean;
  template: string;
  collision: CollisionStrategy;
  allow_overwrite_source: boolean;
}

export interface CompressionJobConfig {
  image: ImageConfig;
  video: VideoConfig;
  rename: RenameConfig;
  workers: number;
  dry_run: boolean;
}

export interface RenamePreviewItem {
  source_name: string;
  source_path: string;
  output_name: string | null;
  output_path: string | null;
  conflict_action: string;
}

export interface FileResult {
  source_path: string;
  output_path: string | null;
  media_type: MediaType;
  status: "compressed" | "skipped" | "dry_run" | "cancelled" | "error";
  original_bytes: number;
  compressed_bytes: number;
  error?: string | null;
}

export interface JobStatusResponse {
  job_id: string;
  status: "queued" | "running" | "completed" | "cancelled" | "failed";
  total_files: number;
  completed_files: number;
  cancelled: boolean;
  error?: string | null;
  summary?: {
    results: FileResult[];
    cancelled: boolean;
  } | null;
}
