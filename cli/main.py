"""Command-line interface for image and video compression."""

import platform
import sys
from pathlib import Path
from typing import Optional

import PIL
import typer
from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TaskProgressColumn, TextColumn
from rich.table import Table

from core.image import get_supported_image_formats
from core.models import (
    CollisionStrategy,
    CompressionJobConfig,
    MediaType,
    OutputMode,
)
from core.presets import PRESETS, get_preset
from core.runner import run_batch
from core.scanner import scan_paths
from core.video import discover_ffmpeg, get_available_encoders, get_ffmpeg_version

APP_VERSION = "0.1.0"

app = typer.Typer(
    name="mediacompress",
    help="Compress images and videos with presets, custom quality, and safe renaming.",
    no_args_is_help=True,
)
presets_app = typer.Typer(help="Inspect built-in compression presets.", no_args_is_help=True)
app.add_typer(presets_app, name="presets")

console = Console()


def _format_bytes(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024.0 or unit == "GB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024.0
    return f"{size} B"


@app.command()
def version() -> None:
    """Display application version."""
    console.print(f"mediacompress {APP_VERSION}")


@app.command()
def doctor(
    output_dir: Path = typer.Option(Path("."), "--output-dir", help="Directory to check write permissions"),
) -> None:
    """Check Python, Pillow, image formats, FFmpeg, and write permissions."""
    table = Table(title="MediaCompress Diagnostics")
    table.add_column("Check", style="cyan")
    table.add_column("Status / Value", style="white")

    table.add_row("App Version", APP_VERSION)
    table.add_row("Python", f"{platform.python_version()} ({sys.executable})")
    table.add_row("Pillow", PIL.__version__)

    img_formats = get_supported_image_formats()
    fmt_str = ", ".join(f"{k}: {'ok' if v else 'no'}" for k, v in img_formats.items())
    table.add_row("Image Formats", fmt_str)

    try:
        ff_exe, ff_src = discover_ffmpeg()
        ff_ver = get_ffmpeg_version(ff_exe)
        encoders = get_available_encoders(ff_exe)
        enc_str = ", ".join(f"{k}: {'ok' if v else 'no'}" for k, v in encoders.items())
        table.add_row("FFmpeg Path", f"{ff_exe} ({ff_src})")
        table.add_row("FFmpeg Version", ff_ver)
        table.add_row("Video Encoders", enc_str)
    except Exception as exc:
        table.add_row("FFmpeg", f"[red]Error: {exc}[/red]")

    writable = output_dir.exists() and output_dir.is_dir()
    if writable:
        try:
            probe = output_dir / ".mc_write_probe"
            probe.write_text("ok")
            probe.unlink()
        except Exception as exc:
            writable = False
            table.add_row("Output Write Check", f"[red]Failed: {exc}[/red]")
        else:
            table.add_row("Output Write Check", f"[green]Writable ({output_dir.resolve()})[/green]")
    else:
        table.add_row("Output Write Check", f"[yellow]Directory missing: {output_dir}[/yellow]")

    console.print(table)


@presets_app.command("list")
def presets_list() -> None:
    """List built-in compression presets."""
    table = Table(title="Available Compression Presets")
    table.add_column("Name", style="cyan", no_wrap=True)
    table.add_column("Description", style="white")
    for name, info in PRESETS.items():
        table.add_row(name, info["description"])
    console.print(table)


@presets_app.command("show")
def presets_show(name: str = typer.Argument(..., help="Preset name (web, social, archive)")) -> None:
    """Display full configuration for a preset."""
    cfg = get_preset(name)
    console.print_json(cfg.model_dump_json(indent=2))


@app.command()
def inspect(
    paths: list[Path] = typer.Argument(..., help="Files or folders to inspect"),
    recursive: bool = typer.Option(False, "--recursive", "-R", help="Scan subfolders"),
    media: Optional[MediaType] = typer.Option(None, "--type", help="Filter: image or video"),
    include: Optional[list[str]] = typer.Option(None, "--include", help="Glob pattern(s) to include"),
    exclude: Optional[list[str]] = typer.Option(None, "--exclude", help="Glob pattern(s) to exclude"),
) -> None:
    """Inspect files/folders and report formats, dimensions, and sizes."""
    items = scan_paths(
        paths,
        recursive=recursive,
        media_filter=media,
        include_patterns=include,
        exclude_patterns=exclude,
        read_image_dimensions=True,
    )
    if not items:
        console.print("[yellow]No supported image or video files found.[/yellow]")
        raise typer.Exit(code=0)

    img_count = sum(1 for i in items if i.media_type == MediaType.IMAGE)
    vid_count = sum(1 for i in items if i.media_type == MediaType.VIDEO)
    total_size = sum(i.size_bytes for i in items)

    table = Table(title=f"Media Inventory ({len(items)} files, {_format_bytes(total_size)})")
    table.add_column("File", style="cyan")
    table.add_column("Type", style="magenta")
    table.add_column("Format", style="white")
    table.add_column("Dimensions", justify="right")
    table.add_column("Size", justify="right", style="green")

    for item in items[:50]:
        dims = f"{item.width}x{item.height}" if item.width and item.height else "-"
        table.add_row(
            str(item.relative_path),
            item.media_type.value,
            item.extension,
            dims,
            _format_bytes(item.size_bytes),
        )

    console.print(table)
    if len(items) > 50:
        console.print(f"[dim]...and {len(items) - 50} more files.[/dim]")
    console.print(f"Images: [bold]{img_count}[/bold] | Videos: [bold]{vid_count}[/bold]")


@app.command()
def run(
    paths: list[Path] = typer.Argument(..., help="Files or folders to compress"),
    preset: Optional[str] = typer.Option(None, "--preset", "-p", help="Preset: web, social, archive"),
    media: Optional[MediaType] = typer.Option(None, "--type", help="Filter: image or video"),
    recursive: bool = typer.Option(False, "--recursive", "-R", help="Scan subfolders"),
    include: Optional[list[str]] = typer.Option(None, "--include", help="Glob pattern(s) to include"),
    exclude: Optional[list[str]] = typer.Option(None, "--exclude", help="Glob pattern(s) to exclude"),
    quality: Optional[int] = typer.Option(None, "--quality", "-q", min=1, max=100, help="Image quality (1-100)"),
    img_format: Optional[str] = typer.Option(None, "--format", "-f", help="Image format: jpeg, png, webp, avif"),
    max_width: Optional[int] = typer.Option(None, "--max-width", min=1, help="Max width in px"),
    max_height: Optional[int] = typer.Option(None, "--max-height", min=1, help="Max height in px"),
    strip_metadata: Optional[bool] = typer.Option(None, "--strip-metadata/--keep-metadata", help="Strip EXIF metadata"),
    codec: Optional[str] = typer.Option(None, "--codec", help="Video codec: libx264, libx265, libvpx-vp9, libaom-av1"),
    crf: Optional[int] = typer.Option(None, "--crf", min=0, max=51, help="Video CRF (lower = higher quality)"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Custom output directory"),
    inplace: bool = typer.Option(False, "--inplace", help="Write alongside original files"),
    rename: Optional[str] = typer.Option(None, "--rename", "-r", help="Rename template, e.g. '{name}_min.{ext}'"),
    on_conflict: CollisionStrategy = typer.Option(
        CollisionStrategy.INCREMENT, "--on-conflict", help="skip, overwrite, increment"
    ),
    workers: int = typer.Option(2, "--workers", "-w", min=1, max=16, help="Parallel worker count"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview outputs without compressing"),
) -> None:
    """Compress images and videos in the given files or folders."""
    config = get_preset(preset) if preset else CompressionJobConfig()

    if quality is not None:
        config.image.quality = quality
    if img_format is not None:
        config.image.format = img_format.lower()  # type: ignore[assignment]
    if max_width is not None:
        config.image.max_width = max_width
        config.video.max_width = max_width
    if max_height is not None:
        config.image.max_height = max_height
        config.video.max_height = max_height
    if strip_metadata is not None:
        config.image.strip_metadata = strip_metadata

    if codec is not None:
        config.video.codec = codec  # type: ignore[assignment]
    if crf is not None:
        config.video.crf = crf

    if inplace:
        config.rename.output_mode = OutputMode.INPLACE
    elif output is not None:
        config.rename.output_mode = OutputMode.CUSTOM
        config.rename.output_dir = output

    if rename is not None:
        config.rename.template = rename

    config.rename.collision = on_conflict
    config.workers = workers
    config.dry_run = dry_run

    items = scan_paths(
        paths,
        recursive=recursive,
        media_filter=media,
        include_patterns=include,
        exclude_patterns=exclude,
    )
    if not items:
        console.print("[yellow]No supported image or video files found.[/yellow]")
        raise typer.Exit(code=0)

    mode_label = "[cyan]DRY RUN[/cyan] " if dry_run else ""
    console.print(f"{mode_label}Found [bold]{len(items)}[/bold] media file(s).")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console,
    ) as progress:
        task_id = progress.add_task("Processing...", total=len(items))

        def _on_progress(_done: int, _total: int, res) -> None:
            progress.update(task_id, advance=1, description=res.source_path.name)

        summary = run_batch(items, config, on_progress=_on_progress)

    table = Table(title="Compression Results" if not dry_run else "Dry-Run Preview")
    table.add_column("Source", style="cyan")
    table.add_column("Output", style="white")
    table.add_column("Status", style="magenta")
    table.add_column("Original", justify="right")
    table.add_column("Compressed", justify="right")
    table.add_column("Saved", justify="right", style="green")

    for res in summary.results:
        out_str = str(res.output_path.name) if res.output_path else "-"
        comp_str = _format_bytes(res.compressed_bytes) if res.status == "compressed" else "-"
        saved_str = f"-{res.savings_percent:.1f}%" if res.status == "compressed" else (res.error or "-")
        table.add_row(
            res.source_path.name,
            out_str,
            res.status,
            _format_bytes(res.original_bytes),
            comp_str,
            saved_str,
        )

    console.print(table)
    if not dry_run:
        console.print(
            f"[bold green]Done:[/bold green] {summary.compressed_count} compressed, "
            f"{summary.skipped_count} skipped, {summary.error_count} errors | "
            f"Saved [bold]{_format_bytes(summary.total_saved_bytes)}[/bold] "
            f"({summary.total_savings_percent:.1f}%)"
        )
