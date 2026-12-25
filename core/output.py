"""Safe output path validation and atomic temporary-file replacement."""

import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from core.exceptions import UnsafePathError


def validate_output_path(source_path: Path, output_path: Path, allow_overwrite_source: bool = False) -> None:
    """Ensure output_path does not dangerously overwrite source_path unless explicitly opted in."""
    src = source_path.resolve()
    dst = output_path.resolve()
    if src == dst and not allow_overwrite_source:
        raise UnsafePathError(
            f"Refusing to overwrite original file '{src}' without explicit opt-in."
        )


@contextmanager
def atomic_output_file(
    source_path: Path,
    output_path: Path,
    allow_overwrite_source: bool = False,
) -> Iterator[Path]:
    """Yield a temporary file path in output_path's directory and atomically move it on success.

    If an exception is raised inside the context, the temporary file is removed and the
    original destination/source remains untouched.
    """
    validate_output_path(source_path, output_path, allow_overwrite_source=allow_overwrite_source)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{output_path.stem}_",
        suffix=f".tmp{output_path.suffix}",
        dir=str(output_path.parent),
    )
    os.close(fd)
    tmp_path = Path(tmp_name)

    try:
        yield tmp_path
        os.replace(tmp_path, output_path)
    except Exception:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise
