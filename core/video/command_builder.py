"""Build FFmpeg CLI arguments from VideoConfig."""

from pathlib import Path

from core.models import VideoConfig


def resolve_target_video_ext(config: VideoConfig) -> str:
    """Determine the output container extension for a video."""
    if config.codec == "libvpx-vp9" and config.output_format == "mp4":
        return "webm"
    return config.output_format


def build_ffmpeg_command(
    ffmpeg_exe: str,
    source_path: Path,
    output_path: Path,
    config: VideoConfig,
) -> list[str]:
    """Translate VideoConfig into an FFmpeg command with machine-readable -progress pipe:1."""
    cmd = [
        ffmpeg_exe,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-nostats",
        "-progress",
        "pipe:1",
        "-i",
        str(source_path),
        "-c:v",
        config.codec,
        "-crf",
        str(config.crf),
    ]

    if config.codec in {"libx264", "libx265"}:
        cmd.extend(["-preset", config.preset])

    vf_filter = _build_scale_filter(config.max_width, config.max_height)
    if vf_filter:
        cmd.extend(["-vf", vf_filter])

    if config.audio_mode == "mute":
        cmd.append("-an")
    elif config.audio_mode == "copy":
        cmd.extend(["-c:a", "copy"])
    else:
        cmd.extend(["-c:a", "aac", "-b:a", config.audio_bitrate])

    if output_path.suffix.lower() == ".mp4":
        cmd.extend(["-movflags", "+faststart"])

    cmd.append(str(output_path))
    return cmd


def _build_scale_filter(max_width: int | None, max_height: int | None) -> str | None:
    if not max_width and not max_height:
        return None
    if max_width and max_height:
        return (
            f"scale='min({max_width},iw)':'min({max_height},ih)':force_original_aspect_ratio=decrease,"
            "scale=trunc(iw/2)*2:trunc(ih/2)*2"
        )
    if max_width:
        return f"scale='min({max_width},iw)':-2"
    return f"scale=-2:'min({max_height},ih)'"
