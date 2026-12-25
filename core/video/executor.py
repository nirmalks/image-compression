"""Subprocess execution for FFmpeg video compression with cancellation and validation."""

import subprocess
import threading
import time
from pathlib import Path
from typing import Callable, Optional

from core.exceptions import CompressionError, EncoderUnavailableError, OutputValidationError
from core.models import VideoConfig
from core.output import atomic_output_file
from core.video.command_builder import build_ffmpeg_command
from core.video.ffmpeg import discover_ffmpeg, get_available_encoders
from core.video.progress import FFmpegProgress, parse_progress_line


def compress_video(
    source_path: Path,
    output_path: Path,
    config: VideoConfig,
    allow_overwrite_source: bool = False,
    cancel_event: Optional[threading.Event] = None,
    on_progress: Optional[Callable[[FFmpegProgress], None]] = None,
) -> int:
    """Compress a video atomically using FFmpeg, validating the output before replacing."""
    ffmpeg_exe, _ = discover_ffmpeg(config.ffmpeg_path)
    encoders = get_available_encoders(ffmpeg_exe)
    if not encoders.get(config.codec, False):
        raise EncoderUnavailableError(
            f"Requested video encoder '{config.codec}' is not available in {ffmpeg_exe}."
        )

    with atomic_output_file(
        source_path, output_path, allow_overwrite_source=allow_overwrite_source
    ) as tmp_path:
        cmd = build_ffmpeg_command(ffmpeg_exe, source_path, tmp_path, config)
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )

        progress_state = FFmpegProgress()
        start_time = time.monotonic()

        try:
            if proc.stdout is not None:
                for line in proc.stdout:
                    if cancel_event is not None and cancel_event.is_set():
                        proc.terminate()
                        proc.wait(timeout=5)
                        raise CompressionError("Video compression cancelled.")

                    if (
                        config.timeout_seconds is not None
                        and (time.monotonic() - start_time) > config.timeout_seconds
                    ):
                        proc.terminate()
                        proc.wait(timeout=5)
                        raise CompressionError(
                            f"Video compression timed out after {config.timeout_seconds}s."
                        )

                    if parse_progress_line(line, progress_state) and on_progress is not None:
                        on_progress(progress_state)

            returncode = proc.wait()
            stderr_text = proc.stderr.read().strip() if proc.stderr else ""
        except Exception:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            raise

        if returncode != 0:
            raise CompressionError(f"FFmpeg failed: {stderr_text or f'exit code {returncode}'}")

        if not tmp_path.exists() or tmp_path.stat().st_size == 0:
            raise OutputValidationError("Compressed video file is missing or empty.")

    return output_path.stat().st_size
