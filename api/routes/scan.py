"""Routes for media scanning, rename previews, presets, and native OS pickers."""

import asyncio
from pathlib import Path
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel, Field

from core.image import resolve_target_image_ext
from core.models import CompressionJobConfig, MediaItem, MediaType
from core.presets import PRESETS
from core.renamer import resolve_output_path
from core.scanner import scan_paths
from core.video import resolve_target_video_ext

router = APIRouter(prefix="/api", tags=["scan"])


class ScanRequest(BaseModel):
    paths: list[str]
    recursive: bool = True
    media_filter: Optional[MediaType] = None
    include_patterns: Optional[list[str]] = None
    exclude_patterns: Optional[list[str]] = None


class ScanResponse(BaseModel):
    items: list[MediaItem]
    total_files: int
    total_bytes: int
    image_count: int
    video_count: int


class RenamePreviewRequest(BaseModel):
    paths: list[str]
    recursive: bool = True
    media_filter: Optional[MediaType] = None
    config: CompressionJobConfig = Field(default_factory=CompressionJobConfig)


class RenamePreviewItem(BaseModel):
    source_name: str
    source_path: str
    output_name: Optional[str]
    output_path: Optional[str]
    conflict_action: str


@router.get("/presets")
def list_presets() -> dict:
    """Return available built-in compression presets."""
    return {
        name: {
            "description": info["description"],
            "config": info["config"].model_dump(mode="json"),
        }
        for name, info in PRESETS.items()
    }


@router.post("/scan", response_model=ScanResponse)
async def scan_media(req: ScanRequest) -> ScanResponse:
    """Scan selected local files/folders and return discovered media."""
    path_objs = [Path(p) for p in req.paths]
    items = await asyncio.to_thread(
        scan_paths,
        path_objs,
        recursive=req.recursive,
        media_filter=req.media_filter,
        include_patterns=req.include_patterns,
        exclude_patterns=req.exclude_patterns,
        read_image_dimensions=True,
    )
    return ScanResponse(
        items=items,
        total_files=len(items),
        total_bytes=sum(i.size_bytes for i in items),
        image_count=sum(1 for i in items if i.media_type == MediaType.IMAGE),
        video_count=sum(1 for i in items if i.media_type == MediaType.VIDEO),
    )


@router.post("/preview-rename")
async def preview_rename(req: RenamePreviewRequest) -> list[RenamePreviewItem]:
    """Preview resolved output filenames and paths without modifying files."""
    items = await asyncio.to_thread(
        scan_paths,
        [Path(p) for p in req.paths],
        recursive=req.recursive,
        media_filter=req.media_filter,
    )
    previews: list[RenamePreviewItem] = []
    for idx, item in enumerate(items[:100], start=1):
        if item.media_type == MediaType.IMAGE:
            target_ext = resolve_target_image_ext(item.extension, req.config.image)
            quality_label = f"q{req.config.image.quality}"
            res_label = f"{req.config.image.max_width or 'auto'}x{req.config.image.max_height or 'auto'}"
        else:
            target_ext = resolve_target_video_ext(req.config.video)
            quality_label = f"crf{req.config.video.crf}"
            res_label = f"{req.config.video.max_width or 'auto'}x{req.config.video.max_height or 'auto'}"

        out_path = resolve_output_path(
            item=item,
            rename_config=req.config.rename,
            target_ext=target_ext,
            index=idx,
            quality_label=quality_label,
            resolution_label=res_label,
        )
        previews.append(
            RenamePreviewItem(
                source_name=item.source_path.name,
                source_path=str(item.source_path),
                output_name=out_path.name if out_path else None,
                output_path=str(out_path) if out_path else None,
                conflict_action="skip" if out_path is None else ("exists" if out_path.exists() else "ok"),
            )
        )
    return previews


def _pick_folder_dialog() -> Optional[str]:
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    selected = filedialog.askdirectory(title="Select Media Folder")
    root.destroy()
    return selected or None


def _pick_files_dialog() -> list[str]:
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    selected = filedialog.askopenfilenames(title="Select Images or Videos")
    root.destroy()
    return list(selected)


@router.post("/pick-folder")
async def pick_folder() -> dict:
    """Open native OS folder picker on localhost."""
    folder = await asyncio.to_thread(_pick_folder_dialog)
    return {"path": folder}


@router.post("/pick-files")
async def pick_files() -> dict:
    """Open native OS multi-file picker on localhost."""
    files = await asyncio.to_thread(_pick_files_dialog)
    return {"paths": files}
