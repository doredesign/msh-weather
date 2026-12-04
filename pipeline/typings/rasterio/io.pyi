from types import TracebackType
from typing import Self

from rasterio import Dataset

class MemoryFile:
    def __init__(self, file_or_bytes: bytes | None = None) -> None: ...
    def open(self) -> Dataset: ...
    def __enter__(self) -> Self: ...
    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None: ...
