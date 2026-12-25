"""File and folder discovery for supported image and video formats."""

import fnmatch
from pathlib import Path
from typing import Iterable, Optional

from PIL import Image

from core.models import MediaItem, MediaType

IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".webp",
    ".avif",
    ".heic",
    ".heif",
    ".bmp",
    ".tiff",
    ".tif",
    ".gif",
}

VIDEO_EXTENSIONS = {
    ".mp4",
    ".mov",
    ".mkv",
    ".avi",
    ".webm",
    ".m4v",
    ".wmv",
    ".flv",
}


def detect_media_type(path: Path) -> Optional[MediaType]:
    """Return MediaType for supported extensions, or None if unsupported."""
    ext = path.suffix.lower()
    if ext in IMAGE_EXTENSIONS:
        return MediaType.IMAGE
    if ext in VIDEO_EXTENSIONS:
        return MediaType.VIDEO
    return None


def scan_paths(
    paths: Iterable[Path],
    recursive: bool = True,
    media_filter: Optional[MediaType] = None,
    ignore_dirs: Optional[set[str]] = None,
    include_patterns: Optional[list[str]] = None,
    exclude_patterns: Optional[list[str]] = None,
    read_image_dimensions: bool = False,
) -> list[MediaItem]:
    """Discover supported media files from files or directories."""
    ignored = ignore_dirs if ignore_dirs is not None else {"compressed", ".venv", "__pycache__"}
    seen: set[Path] = set()
    items: list[MediaItem] = []

    for raw_path in paths:
        path = raw_path.expanduser().resolve()
        if not path.exists():
            continue

        if path.is_file():
            _maybe_add_file(
                path,
                path.parent,
                media_filter,
                include_patterns,
                exclude_patterns,
                read_image_dimensions,
                seen,
                items,
            )
        elif path.is_dir():
            iterator = path.rglob("*") if recursive else path.glob("*")
            for candidate in iterator:
                if not candidate.is_file():
                    continue
                if any(part in ignored for part in candidate.relative_to(path).parts[:-1]):
                    continue
                _maybe_add_file(
                    candidate,
                    path,
                    media_filter,
                    include_patterns,
                    exclude_patterns,
                    read_image_dimensions,
                    seen,
                    items,
                )

    items.sort(key=lambda item: str(item.source_path).lower())
    return items


def _matches_patterns(name: str, include: Optional[list[str]], exclude: Optional[list[str]]) -> bool:
    if include and not any(fnmatch.fnmatch(name, pat) for pat in include):
        return False
    if exclude and any(fnmatch.fnmatch(name, pat) for pat in exclude):
        return False
    return True


def _maybe_add_file(
    file_path: Path,
    base_dir: Path,
    media_filter: Optional[MediaType],
    include_patterns: Optional[list[str]],
    exclude_patterns: Optional[list[str]],
    read_image_dimensions: bool,
    seen: set[Path],
    items: list[MediaItem],
) -> None:
    resolved = file_path.resolve()
    if resolved in seen:
        return
    media_type = detect_media_type(resolved)
    if media_type is None:
        return
    if media_filter is not None and media_type != media_filter:
        return
    if not _matches_patterns(resolved.name, include_patterns, exclude_patterns):
        return

    width: Optional[int] = None
    height: Optional[int] = None
    if read_image_dimensions and media_type == MediaType.IMAGE:
        try:
            with Image.open(resolved) as img:
                width, height = img.size
        except Exception:
            pass

    seen.add(resolved)
    items.append(
        MediaItem(
            source_path=resolved,
            base_dir=base_dir.resolve(),
            relative_path=resolved.relative_to(base_dir.resolve()),
            media_type=media_type,
            size_bytes=resolved.stat().st_size,
            extension=resolved.suffix.lstrip(".").lower(),
            width=width,
            height=height,
        )
    )
