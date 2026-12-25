"""Video processing subpackage."""

from core.video.command_builder import resolve_target_video_ext
from core.video.executor import compress_video
from core.video.ffmpeg import discover_ffmpeg, get_available_encoders, get_ffmpeg_version

__all__ = [
    "compress_video",
    "discover_ffmpeg",
    "get_available_encoders",
    "get_ffmpeg_version",
    "resolve_target_video_ext",
]
