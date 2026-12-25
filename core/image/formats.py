"""Image format detection and runtime encoder capability checks."""

from PIL import features

from core.exceptions import UnsupportedFormatError
from core.models import ImageConfig

try:
    from pillow_heif import register_heif_opener

    register_heif_opener()
    HEIF_AVAILABLE = True
except ImportError:
    HEIF_AVAILABLE = False


def get_supported_image_formats() -> dict[str, bool]:
    """Check runtime support for key image output/input formats."""
    return {
        "jpeg": bool(features.check("jpg")),
        "png": bool(features.check("zlib")),
        "webp": bool(features.check("webp")),
        "avif": bool(features.check("avif")) or HEIF_AVAILABLE,
        "heif": HEIF_AVAILABLE,
    }


def resolve_target_image_ext(source_ext: str, config: ImageConfig) -> str:
    """Determine the output file extension for an image."""
    if config.format is not None:
        return "jpg" if config.format == "jpeg" else config.format
    ext = source_ext.lower().lstrip(".")
    if ext in {"heic", "heif", "bmp", "tiff", "tif"}:
        return "jpg"
    return ext


def ext_to_pil_format(ext: str) -> str:
    """Map a file extension to its Pillow format identifier."""
    mapping = {
        "jpg": "JPEG",
        "jpeg": "JPEG",
        "png": "PNG",
        "webp": "WEBP",
        "avif": "AVIF",
        "gif": "GIF",
    }
    fmt = mapping.get(ext.lower().lstrip("."))
    if fmt is None:
        raise UnsupportedFormatError(f"Unsupported target image format: {ext}")
    return fmt
