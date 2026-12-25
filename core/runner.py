"""Concurrent batch runner for image and video compression with cancellation support."""

import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable, Optional

from core.image import compress_image, resolve_target_image_ext
from core.models import CompressionJobConfig, FileResult, JobSummary, MediaItem, MediaType
from core.renamer import resolve_output_path
from core.video import compress_video, resolve_target_video_ext

ProgressCallback = Callable[[int, int, FileResult], None]


def run_batch(
    items: list[MediaItem],
    config: CompressionJobConfig,
    on_progress: Optional[ProgressCallback] = None,
    cancel_event: Optional[threading.Event] = None,
) -> JobSummary:
    """Process a list of MediaItems concurrently and return a JobSummary."""
    total = len(items)
    if total == 0:
        return JobSummary(results=[])

    results: list[Optional[FileResult]] = [None] * total

    def _process_one(idx: int, item: MediaItem) -> FileResult:
        if cancel_event is not None and cancel_event.is_set():
            return FileResult(
                source_path=item.source_path,
                media_type=item.media_type,
                status="cancelled",
                original_bytes=item.size_bytes,
            )

        try:
            if item.media_type == MediaType.IMAGE:
                target_ext = resolve_target_image_ext(item.extension, config.image)
                quality_label = f"q{config.image.quality}"
                res_label = (
                    f"{config.image.max_width or 'auto'}x{config.image.max_height or 'auto'}"
                )
            else:
                target_ext = resolve_target_video_ext(config.video)
                quality_label = f"crf{config.video.crf}"
                res_label = (
                    f"{config.video.max_width or 'auto'}x{config.video.max_height or 'auto'}"
                )

            out_path = resolve_output_path(
                item=item,
                rename_config=config.rename,
                target_ext=target_ext,
                index=idx + 1,
                quality_label=quality_label,
                resolution_label=res_label,
            )

            if out_path is None:
                return FileResult(
                    source_path=item.source_path,
                    media_type=item.media_type,
                    status="skipped",
                    original_bytes=item.size_bytes,
                )

            if config.dry_run:
                return FileResult(
                    source_path=item.source_path,
                    output_path=out_path,
                    media_type=item.media_type,
                    status="dry_run",
                    original_bytes=item.size_bytes,
                )

            if item.media_type == MediaType.IMAGE:
                compressed_bytes = compress_image(
                    item.source_path,
                    out_path,
                    config.image,
                    allow_overwrite_source=config.rename.allow_overwrite_source,
                )
            else:
                compressed_bytes = compress_video(
                    item.source_path,
                    out_path,
                    config.video,
                    allow_overwrite_source=config.rename.allow_overwrite_source,
                    cancel_event=cancel_event,
                )

            return FileResult(
                source_path=item.source_path,
                output_path=out_path,
                media_type=item.media_type,
                status="compressed",
                original_bytes=item.size_bytes,
                compressed_bytes=compressed_bytes,
            )
        except Exception as exc:
            return FileResult(
                source_path=item.source_path,
                media_type=item.media_type,
                status="error",
                original_bytes=item.size_bytes,
                error=str(exc),
            )

    completed_count = 0
    with ThreadPoolExecutor(max_workers=config.workers) as executor:
        future_to_idx = {
            executor.submit(_process_one, idx, item): idx for idx, item in enumerate(items)
        }
        for future in as_completed(future_to_idx):
            idx = future_to_idx[future]
            res = future.result()
            results[idx] = res
            completed_count += 1
            if on_progress is not None:
                on_progress(completed_count, total, res)

    return JobSummary(
        results=[r for r in results if r is not None],
        cancelled=bool(cancel_event and cancel_event.is_set()),
    )
