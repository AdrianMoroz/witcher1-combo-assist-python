"""Write local user data atomically, preserving the previous file on failure."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import BinaryIO


@contextmanager
def atomic_binary_writer(path: Path) -> Iterator[BinaryIO]:
    """Write beside the destination, then replace it after closing the file."""
    temporary_path = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False, suffix=".tmp") as file:
            temporary_path = Path(file.name)
            yield file
        temporary_path.replace(path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
