"""Shared Pydantic domain models for CLI, API, and core engine."""

from enum import Enum
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, Field


class MediaType(str, Enum):
    IMAGE = "image"
    VIDEO = "video"


class CollisionStrategy(str, Enum):
    SKIP = "skip"
    OVERWRITE = "overwrite"
    INCREMENT = "increment"


class OutputMode(str, Enum):
    SIBLING = "sibling"
    CUSTOM = "custom"
    INPLACE = "inplace"


class ImageConfig(BaseModel):
    """Settings for image compression."""

    format: Optional[Literal["jpeg", "png", "webp", "avif"]] = None
    quality: int = Field(default=80, ge=1, le=100)
    lossless: bool = False
    max_width: Optional[int] = Field(default=None, ge=1)
    max_height: Optional[int] = Field(default=None, ge=1)
    strip_metadata: bool = True
    background_color: tuple[int, int, int] = (255, 255, 255)


class VideoConfig(BaseModel):
    """Settings for video compression."""

    codec: Literal["libx264", "libx265", "libvpx-vp9", "libaom-av1"] = "libx264"
    crf: int = Field(default=24, ge=0, le=51)
    preset: Literal["ultrafast", "fast", "medium", "slow", "veryslow"] = "medium"
    max_width: Optional[int] = Field(default=None, ge=1)
    max_height: Optional[int] = Field(default=None, ge=1)
    audio_mode: Literal["copy", "aac", "mute"] = "aac"
    audio_bitrate: str = "128k"
    output_format: Literal["mp4", "mkv", "webm"] = "mp4"
    ffmpeg_path: Optional[Path] = None
    timeout_seconds: Optional[int] = Field(default=None, ge=1)


class RenameConfig(BaseModel):
    """Settings for output path and filename templating."""

    output_mode: OutputMode = OutputMode.SIBLING
    output_dir: Optional[Path] = None
    sibling_folder_name: str = "compressed"
    preserve_structure: bool = True
    template: str = "{name}.{ext}"
    collision: CollisionStrategy = CollisionStrategy.INCREMENT
    allow_overwrite_source: bool = False


class CompressionJobConfig(BaseModel):
    """Top-level configuration for a batch compression job."""

    image: ImageConfig = Field(default_factory=ImageConfig)
    video: VideoConfig = Field(default_factory=VideoConfig)
    rename: RenameConfig = Field(default_factory=RenameConfig)
    workers: int = Field(default=2, ge=1, le=16)
    dry_run: bool = False


class MediaItem(BaseModel):
    """A discovered media file ready for inspection or compression."""

    source_path: Path
    base_dir: Path
    relative_path: Path
    media_type: MediaType
    size_bytes: int
    extension: str
    width: Optional[int] = None
    height: Optional[int] = None
    duration_seconds: Optional[float] = None


MediaFile = MediaItem


class FileResult(BaseModel):
    """Outcome of processing a single media file."""

    source_path: Path
    output_path: Optional[Path] = None
    media_type: MediaType
    status: Literal["compressed", "skipped", "dry_run", "cancelled", "error"]
    original_bytes: int
    compressed_bytes: int = 0
    error: Optional[str] = None

    @property
    def saved_bytes(self) -> int:
        if self.status != "compressed":
            return 0
        return max(0, self.original_bytes - self.compressed_bytes)

    @property
    def savings_percent(self) -> float:
        if self.status != "compressed" or self.original_bytes == 0:
            return 0.0
        return (self.original_bytes - self.compressed_bytes) / self.original_bytes * 100.0


JobResult = FileResult


class JobSummary(BaseModel):
    """Aggregated statistics for a completed batch job."""

    results: list[FileResult] = Field(default_factory=list)
    cancelled: bool = False

    @property
    def total_files(self) -> int:
        return len(self.results)

    @property
    def compressed_count(self) -> int:
        return sum(1 for r in self.results if r.status == "compressed")

    @property
    def skipped_count(self) -> int:
        return sum(1 for r in self.results if r.status == "skipped")

    @property
    def error_count(self) -> int:
        return sum(1 for r in self.results if r.status == "error")

    @property
    def total_original_bytes(self) -> int:
        return sum(r.original_bytes for r in self.results if r.status == "compressed")

    @property
    def total_compressed_bytes(self) -> int:
        return sum(r.compressed_bytes for r in self.results if r.status == "compressed")

    @property
    def total_saved_bytes(self) -> int:
        return max(0, self.total_original_bytes - self.total_compressed_bytes)

    @property
    def total_savings_percent(self) -> float:
        if self.total_original_bytes == 0:
            return 0.0
        return self.total_saved_bytes / self.total_original_bytes * 100.0
