"""Template-based output path resolution and collision handling."""

from datetime import datetime
from pathlib import Path
from typing import Optional

from core.models import CollisionStrategy, MediaItem, OutputMode, RenameConfig


def resolve_output_path(
    item: MediaItem,
    rename_config: RenameConfig,
    target_ext: str,
    index: int = 1,
    quality_label: str = "",
    resolution_label: str = "",
) -> Optional[Path]:
    """Compute the final output path, returning None if collision strategy says skip."""
    clean_ext = target_ext.lstrip(".").lower()
    date_str = datetime.fromtimestamp(item.source_path.stat().st_mtime).strftime("%Y%m%d")

    tokens = {
        "name": item.source_path.stem,
        "ext": clean_ext,
        "quality": quality_label,
        "resolution": resolution_label,
        "date": date_str,
        "index": f"{index:03d}",
    }

    try:
        filename = rename_config.template.format(**tokens)
    except KeyError as exc:
        raise ValueError(f"Unknown rename template token: {exc}") from exc

    # Ensure filename has an extension even if user omitted .{ext}
    if "." not in Path(filename).name:
        filename = f"{filename}.{clean_ext}"

    target_dir = _resolve_target_dir(item, rename_config)
    candidate = target_dir / filename

    if not candidate.exists():
        return candidate

    if rename_config.collision == CollisionStrategy.OVERWRITE:
        return candidate
    if rename_config.collision == CollisionStrategy.SKIP:
        return None

    # CollisionStrategy.INCREMENT
    stem = candidate.stem
    suffix = candidate.suffix
    counter = 1
    while True:
        next_candidate = target_dir / f"{stem}_{counter}{suffix}"
        if not next_candidate.exists():
            return next_candidate
        counter += 1


def _resolve_target_dir(item: MediaItem, rename_config: RenameConfig) -> Path:
    rel_parent = item.relative_path.parent if rename_config.preserve_structure else Path(".")

    if rename_config.output_mode == OutputMode.INPLACE:
        return item.source_path.parent

    if rename_config.output_mode == OutputMode.CUSTOM:
        if rename_config.output_dir is None:
            raise ValueError("output_dir must be set when output_mode is 'custom'")
        return rename_config.output_dir.expanduser().resolve() / rel_parent

    # OutputMode.SIBLING
    return item.base_dir / rename_config.sibling_folder_name / rel_parent
