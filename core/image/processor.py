"""Pillow-based image compression with transparency, animation, ICC, and output validation."""

from pathlib import Path

from PIL import Image, ImageSequence

from core.exceptions import CompressionError, OutputValidationError
from core.image.formats import ext_to_pil_format, resolve_target_image_ext
from core.image.metadata import extract_metadata, normalize_orientation
from core.models import ImageConfig
from core.output import atomic_output_file


def compress_image(
    source_path: Path,
    output_path: Path,
    config: ImageConfig,
    allow_overwrite_source: bool = False,
) -> int:
    """Compress an image file atomically and validate the resulting file."""
    target_ext = resolve_target_image_ext(source_path.suffix, config)
    pil_format = ext_to_pil_format(target_ext)

    with atomic_output_file(
        source_path, output_path, allow_overwrite_source=allow_overwrite_source
    ) as tmp_path:
        try:
            with Image.open(source_path) as img:
                exif_bytes, icc_profile = extract_metadata(img)
                is_animated = (
                    img.format in {"GIF", "WEBP", "PNG"}
                    and getattr(img, "is_animated", False)
                    and getattr(img, "n_frames", 1) > 1
                )

                if is_animated and pil_format in {"GIF", "WEBP"}:
                    _save_animated(img, tmp_path, pil_format, config)
                else:
                    _save_single_frame(
                        img, tmp_path, pil_format, config, exif_bytes, icc_profile
                    )
        except Exception as exc:
            raise CompressionError(f"Failed to compress image '{source_path.name}': {exc}") from exc

        _validate_written_image(tmp_path)

    return output_path.stat().st_size


def _save_single_frame(
    img: Image.Image,
    tmp_path: Path,
    pil_format: str,
    config: ImageConfig,
    exif_bytes: bytes | None,
    icc_profile: bytes | None,
) -> None:
    frame = normalize_orientation(img)

    if config.max_width or config.max_height:
        max_w = config.max_width or frame.width
        max_h = config.max_height or frame.height
        frame.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)

    if pil_format == "JPEG":
        frame = _flatten_for_jpeg(frame, config.background_color)

    save_kwargs: dict = {}
    if pil_format == "JPEG":
        save_kwargs.update({"quality": config.quality, "optimize": True, "progressive": True})
    elif pil_format == "PNG":
        save_kwargs.update({"optimize": True, "compress_level": 9})
    elif pil_format == "WEBP":
        save_kwargs.update({"quality": config.quality, "lossless": config.lossless, "method": 6})
    elif pil_format == "AVIF":
        save_kwargs.update({"quality": config.quality})

    if icc_profile and pil_format in {"JPEG", "PNG", "WEBP", "AVIF"}:
        save_kwargs["icc_profile"] = icc_profile
    if not config.strip_metadata and exif_bytes and pil_format in {"JPEG", "WEBP", "AVIF"}:
        save_kwargs["exif"] = exif_bytes

    frame.save(tmp_path, format=pil_format, **save_kwargs)


def _save_animated(
    img: Image.Image,
    tmp_path: Path,
    pil_format: str,
    config: ImageConfig,
) -> None:
    frames: list[Image.Image] = []
    durations: list[int] = []
    for raw_frame in ImageSequence.Iterator(img):
        frame = raw_frame.copy()
        if config.max_width or config.max_height:
            max_w = config.max_width or frame.width
            max_h = config.max_height or frame.height
            frame.thumbnail((max_w, max_h), Image.Resampling.LANCZOS)
        frames.append(frame)
        durations.append(raw_frame.info.get("duration", 100))

    save_kwargs: dict = {
        "save_all": True,
        "append_images": frames[1:],
        "duration": durations,
        "loop": img.info.get("loop", 0),
    }
    if pil_format == "WEBP":
        save_kwargs.update({"quality": config.quality, "lossless": config.lossless})
    frames[0].save(tmp_path, format=pil_format, **save_kwargs)


def _flatten_for_jpeg(img: Image.Image, bg: tuple[int, int, int]) -> Image.Image:
    if img.mode in ("RGBA", "LA", "P"):
        alpha_src = img.convert("RGBA")
        background = Image.new("RGB", alpha_src.size, bg)
        background.paste(alpha_src, mask=alpha_src.split()[-1])
        return background
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


def _validate_written_image(path: Path) -> None:
    try:
        with Image.open(path) as check:
            check.load()
    except Exception as exc:
        raise OutputValidationError(f"Compressed image failed validation: {exc}") from exc
