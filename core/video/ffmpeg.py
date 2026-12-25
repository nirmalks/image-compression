"""FFmpeg executable discovery, version reporting, and encoder availability checks."""

import re
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from core.exceptions import FFmpegNotFoundError

TARGET_ENCODERS = ("libx264", "libx265", "libvpx-vp9", "libaom-av1")


def discover_ffmpeg(explicit_path: Optional[Path] = None) -> tuple[str, str]:
    """Locate FFmpeg in priority order: explicit path -> system PATH -> bundled imageio-ffmpeg.

    Returns (executable_path, source_label).
    """
    if explicit_path is not None:
        resolved = explicit_path.expanduser().resolve()
        if resolved.exists():
            return str(resolved), "explicit"
        raise FFmpegNotFoundError(f"Configured FFmpeg path does not exist: {resolved}")

    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg, "system_path"

    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe(), "imageio_ffmpeg"
    except Exception as exc:
        raise FFmpegNotFoundError(
            "FFmpeg not found on PATH and bundled imageio-ffmpeg fallback is unavailable."
        ) from exc


def get_ffmpeg_version(ffmpeg_exe: str) -> str:
    """Return the first line of `ffmpeg -version` output."""
    completed = subprocess.run(
        [ffmpeg_exe, "-version"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    if completed.returncode != 0:
        return "unknown"
    first_line = completed.stdout.splitlines()[0] if completed.stdout else "unknown"
    return first_line.strip()


def get_available_encoders(ffmpeg_exe: str) -> dict[str, bool]:
    """Check which target video encoders are supported by the discovered FFmpeg binary."""
    completed = subprocess.run(
        [ffmpeg_exe, "-hide_banner", "-encoders"],
        capture_output=True,
        text=True,
        timeout=10,
    )
    output = completed.stdout if completed.returncode == 0 else ""
    return {
        enc: bool(re.search(rf"\b{re.escape(enc)}\b", output))
        for enc in TARGET_ENCODERS
    }
