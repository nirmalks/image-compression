"""Domain-specific exceptions for the media compression engine."""


class MediaCompressError(Exception):
    """Base exception for all media compression errors."""


class UnsupportedFormatError(MediaCompressError):
    """Raised when an input or target format is not supported."""


class UnsafePathError(MediaCompressError):
    """Raised when an output path would dangerously collide with input or invalid paths."""


class FFmpegNotFoundError(MediaCompressError):
    """Raised when FFmpeg cannot be located on the system."""


class EncoderUnavailableError(MediaCompressError):
    """Raised when a requested video or image encoder is unavailable."""


class CompressionError(MediaCompressError):
    """Raised when image or video compression fails."""


class OutputValidationError(MediaCompressError):
    """Raised when a compressed output fails post-write validation."""
