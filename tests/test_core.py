"""Unit tests for scanner, renamer, presets, image compression, and batch runner."""

from pathlib import Path

from PIL import Image

from core.models import CollisionStrategy, CompressionJobConfig, ImageConfig, OutputMode, RenameConfig
from core.presets import get_preset
from core.renamer import resolve_output_path
from core.runner import run_batch
from core.scanner import scan_paths


def _make_sample_image(path: Path, size: tuple[int, int] = (400, 300), color=(200, 100, 50)) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", size, color)
    img.save(path, format="PNG")


def test_scanner_finds_images_and_skips_compressed_dir(tmp_path: Path) -> None:
    _make_sample_image(tmp_path / "a.png")
    _make_sample_image(tmp_path / "sub" / "b.png")
    _make_sample_image(tmp_path / "compressed" / "c.png")
    (tmp_path / "notes.txt").write_text("ignore me")

    items = scan_paths([tmp_path], recursive=True)
    names = [item.source_path.name for item in items]
    assert names == ["a.png", "b.png"]


def test_renamer_templates_and_collisions(tmp_path: Path) -> None:
    src = tmp_path / "photo.png"
    _make_sample_image(src)
    items = scan_paths([src])
    item = items[0]

    cfg = RenameConfig(
        output_mode=OutputMode.SIBLING,
        template="{name}_{quality}.{ext}",
        collision=CollisionStrategy.INCREMENT,
    )
    out1 = resolve_output_path(item, cfg, target_ext="webp", index=1, quality_label="q80")
    assert out1 == tmp_path / "compressed" / "photo_q80.webp"

    out1.parent.mkdir(parents=True, exist_ok=True)
    out1.write_bytes(b"existing")

    out2 = resolve_output_path(item, cfg, target_ext="webp", index=1, quality_label="q80")
    assert out2 == tmp_path / "compressed" / "photo_q80_1.webp"

    cfg_skip = cfg.model_copy(update={"collision": CollisionStrategy.SKIP})
    assert resolve_output_path(item, cfg_skip, target_ext="webp", index=1, quality_label="q80") is None


def test_image_batch_compression_webp(tmp_path: Path) -> None:
    src = tmp_path / "sample.png"
    _make_sample_image(src, size=(800, 600))
    items = scan_paths([tmp_path])

    cfg = CompressionJobConfig(
        image=ImageConfig(format="webp", quality=75, max_width=400),
        rename=RenameConfig(template="{name}_min.{ext}"),
    )
    summary = run_batch(items, cfg)
    assert summary.compressed_count == 1
    assert summary.error_count == 0
    out_file = summary.results[0].output_path
    assert out_file is not None and out_file.exists()
    assert out_file.name == "sample_min.webp"
    with Image.open(out_file) as compressed:
        assert compressed.width <= 400


def test_presets_load_cleanly() -> None:
    web = get_preset("web")
    assert web.image.format == "webp"
    assert web.video.codec == "libx264"

    photos = get_preset("photos")
    assert photos.image.format == "webp"
    assert photos.image.strip_metadata is False

    people_casual = get_preset("people-casual")
    assert people_casual.image.format == "webp"
    assert people_casual.image.quality == 72
    assert people_casual.image.max_width == 1920

    photos_compat = get_preset("photos-compat")
    assert photos_compat.image.format == "jpeg"

    videos = get_preset("videos")
    assert videos.video.codec == "libx264"

    videos_compact = get_preset("videos-compact")
    assert videos_compact.video.codec == "libx265"
