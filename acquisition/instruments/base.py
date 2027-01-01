"""The contract each instrument adapter must satisfy."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol


class Stepper(Protocol):
    def step(self) -> None: ...

    def return_to_origin(self) -> None: ...

    def close(self) -> None: ...


class Spectrometer(Protocol):
    def collect(self, label: str) -> None: ...

    def export(self, path: Path) -> Path:
        """Write the collected spectrum and return the path actually written."""
        ...

    def clear(self) -> None: ...

    def close(self) -> None: ...


class Camera(Protocol):
    def capture(self, path: Path) -> Path:
        """Save one frame and return the path actually written."""
        ...

    def close(self) -> None: ...