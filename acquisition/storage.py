"""Run directory layout, deterministic file names, and the run manifest."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

MANIFEST_FIELDS = ("cycle", "index", "elapsed_s", "status", "spectrum", "image", "error")


@dataclass(frozen=True)
class Record:
    cycle: int
    index: int
    elapsed_s: int
    status: str
    spectrum: Path | None = None
    image: Path | None = None
    error: str = ""


class RunStorage:
    """Owns the run directory and appends one manifest row per acquisition.

    Reusing a run directory appends to the existing manifest, so give each run its
    own `run_dir` unless you intend to merge them.
    """

    def __init__(self, run_dir: Path, base_name: str) -> None:
        self.run_dir = Path(run_dir)
        self.base_name = base_name
        self.spectra_dir = self.run_dir / "spectra"
        self.images_dir = self.run_dir / "images"
        self.manifest_path = self.run_dir / "manifest.csv"
        for directory in (self.spectra_dir, self.images_dir):
            directory.mkdir(parents=True, exist_ok=True)
        if not self.manifest_path.exists():
            with self.manifest_path.open("w", newline="", encoding="utf-8") as handle:
                csv.DictWriter(handle, fieldnames=MANIFEST_FIELDS).writeheader()

    def spectrum_path(self, cycle: int, index: int, elapsed_s: int) -> Path:
        stem = f"{self.base_name}spc_{cycle:03d}{index:03d}_t{elapsed_s}s"
        return self.spectra_dir / f"{stem}.spc"

    def image_path(self, cycle: int, index: int, elapsed_s: int) -> Path:
        stem = f"{self.base_name}img_{cycle:03d}{index:03d}_t{elapsed_s}s"
        return self.images_dir / f"{stem}.tif"

    def record(self, record: Record) -> None:
        """Append one row and flush it, so a crash keeps everything acquired so far."""
        row = {
            "cycle": record.cycle,
            "index": record.index,
            "elapsed_s": record.elapsed_s,
            "status": record.status,
            "spectrum": self._relative(record.spectrum),
            "image": self._relative(record.image),
            "error": record.error,
        }
        with self.manifest_path.open("a", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=MANIFEST_FIELDS)
            writer.writerow(row)
            handle.flush()

    def _relative(self, path: Path | None) -> str:
        if path is None:
            return ""
        try:
            return Path(path).relative_to(self.run_dir).as_posix()
        except ValueError:
            return str(path)