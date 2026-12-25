"""Image metadata, EXIF orientation, and ICC profile helpers."""

from typing import Optional

from PIL import Image, ImageOps


def extract_metadata(img: Image.Image) -> tuple[Optional[bytes], Optional[bytes]]:
    """Extract EXIF and ICC profile bytes from an opened Pillow Image."""
    return img.info.get("exif"), img.info.get("icc_profile")


def normalize_orientation(img: Image.Image) -> Image.Image:
    """Apply EXIF orientation transpose so pixel orientation is preserved if EXIF is stripped."""
    return ImageOps.exif_transpose(img)
