"""Built-in compression presets for common workflows."""

from core.models import CompressionJobConfig, ImageConfig, RenameConfig, VideoConfig

PRESETS: dict[str, dict] = {
    "web": {
        "description": "Balanced quality and small file size (WebP q80 / H.264 CRF 24)",
        "config": CompressionJobConfig(
            image=ImageConfig(format="webp", quality=80, max_width=2048, strip_metadata=True),
            video=VideoConfig(codec="libx264", crf=24, preset="medium", max_width=1920),
            rename=RenameConfig(template="{name}_web.{ext}"),
        ),
    },
    "social": {
        "description": "Fast sharing for messaging & social (JPEG q78 / H.264 1080p CRF 26)",
        "config": CompressionJobConfig(
            image=ImageConfig(format="jpeg", quality=78, max_width=1920, strip_metadata=True),
            video=VideoConfig(codec="libx264", crf=26, preset="fast", max_width=1920, max_height=1080),
            rename=RenameConfig(template="{name}_social.{ext}"),
        ),
    },
    "archive": {
        "description": "High visual fidelity with efficient storage (AVIF q85 / HEVC CRF 20)",
        "config": CompressionJobConfig(
            image=ImageConfig(format="avif", quality=85, strip_metadata=False),
            video=VideoConfig(codec="libx265", crf=20, preset="slow", audio_mode="copy"),
            rename=RenameConfig(template="{name}_archive.{ext}"),
        ),
    },
}


def get_preset(name: str) -> CompressionJobConfig:
    """Return a deep copy of a named preset's CompressionJobConfig."""
    key = name.lower().strip()
    if key not in PRESETS:
        available = ", ".join(sorted(PRESETS))
        raise ValueError(f"Unknown preset '{name}'. Available presets: {available}")
    return PRESETS[key]["config"].model_copy(deep=True)
