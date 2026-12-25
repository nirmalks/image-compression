"""Parser for FFmpeg machine-readable `-progress pipe:1` output."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class FFmpegProgress:
    """Parsed progress snapshot from FFmpeg `-progress pipe:1`."""

    out_time_us: int = 0
    speed: Optional[str] = None
    status: str = "continue"


def parse_progress_line(line: str, state: FFmpegProgress) -> bool:
    """Update state from a single key=value line. Returns True when a progress block ends."""
    stripped = line.strip()
    if "=" not in stripped:
        return False
    key, value = stripped.split("=", 1)
    if key == "out_time_us":
        try:
            state.out_time_us = max(0, int(value))
        except ValueError:
            pass
    elif key == "speed":
        state.speed = value.strip()
    elif key == "progress":
        state.status = value.strip()
        return True
    return False
