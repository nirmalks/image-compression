"""Unit tests for file safety, transparency handling, scanner patterns, and FFmpeg utilities."""

from pathlib import Path

import pytest
from PIL import Image

from core.exceptions import UnsafePathError
from core.image import compress_image
from core.models import ImageConfig
from core.output import atomic_output_file
from core.scanner import scan_paths
from core.video import discover_ffmpeg, get_available_encoders
from core.video.progress import FFmpegProgress, parse_progress_line


def test_atomic_output_cleans_up_temp_on_failure(tmp_path: Path) -> None:
    src = tmp_path / "orig.png"
    dst = tmp_path / "out.png"
    src.write_bytes(b"original-data")

    with pytest.raises(RuntimeError, match="boom"):
        with atomic_output_file(src, dst) as tmp_path_out:
            tmp_path_out.write_bytes(b"partial")
            raise RuntimeError("boom")

    assert not dst.exists()
    assert src.read_bytes() == b"original-data"
    assert list(tmp_path.glob("*.tmp*")) == []


def test_identical_source_and_output_refused_by_default(tmp_path: Path) -> None:
    src = tmp_path / "photo.png"
    src.write_bytes(b"data")

    with pytest.raises(UnsafePathError):
        with atomic_output_file(src, src, allow_overwrite_source=False):
            pass


def test_rgba_png_to_jpeg_flattens_transparency(tmp_path: Path) -> None:
    src = tmp_path / "transparent.png"
    dst = tmp_path / "flattened.jpg"
    img = Image.new("RGBA", (100, 100), (255, 0, 0, 128))
    img.save(src, format="PNG")

    size = compress_image(src, dst, ImageConfig(format="jpeg", quality=85))
    assert size > 0
    assert dst.exists()
    with Image.open(dst) as out:
        assert out.format == "JPEG"
        assert out.mode == "RGB"


def test_scanner_include_exclude_and_dimensions(tmp_path: Path) -> None:
    Image.new("RGB", (120, 80), (0, 0, 0)).save(tmp_path / "keep_a.png")
    Image.new("RGB", (100, 100), (0, 0, 0)).save(tmp_path / "skip_b.png")

    items = scan_paths(
        [tmp_path],
        include_patterns=["keep_*"],
        exclude_patterns=["*skip*"],
        read_image_dimensions=True,
    )
    assert len(items) == 1
    assert items[0].source_path.name == "keep_a.png"
    assert (items[0].width, items[0].height) == (120, 80)


def test_ffmpeg_progress_parser() -> None:
    state = FFmpegProgress()
    assert not parse_progress_line("out_time_us=1500000", state)
    assert not parse_progress_line("speed=2.5x", state)
    assert parse_progress_line("progress=end", state)
    assert state.out_time_us == 1500000
    assert state.speed == "2.5x"
    assert state.status == "end"


def test_ffmpeg_discovery_and_encoders() -> None:
    ff_exe, source = discover_ffmpeg()
    assert Path(ff_exe).exists()
    assert source in {"explicit", "system_path", "imageio_ffmpeg"}
    encoders = get_available_encoders(ff_exe)
    assert encoders["libx264"] is True


def test_multiframe_mpo_saves_primary_frame_as_webp(tmp_path: Path, monkeypatch) -> None:
    """MPO phone photos report is_animated=True with mismatched secondary frame sizes."""
    src = tmp_path / "portrait.jpg"
    dst = tmp_path / "portrait.webp"
    Image.new("RGB", (200, 300), (80, 120, 160)).save(src, format="JPEG")

    orig_open = Image.open

    def fake_open(path, *args, **kwargs):
        im = orig_open(path, *args, **kwargs)
        im.format = "MPO"
        im.is_animated = True
        im.n_frames = 2
        return im

    monkeypatch.setattr(Image, "open", fake_open)
    size = compress_image(src, dst, ImageConfig(format="webp", quality=60))
    assert size > 0
    assert dst.exists()
    with orig_open(dst) as out:
        assert out.format == "WEBP"
        assert out.size == (200, 300)
