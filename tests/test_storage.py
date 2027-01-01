"""File naming and manifest behaviour."""

from __future__ import annotations

import tempfile
from pathlib import Path

from acquisition.storage import Record, RunStorage


def test_file_names_encode_cycle_index_and_elapsed_time():
    with tempfile.TemporaryDirectory() as tmp:
        storage = RunStorage(Path(tmp) / "run", "bio_")
        spectrum = storage.spectrum_path(cycle=1, index=2, elapsed_s=60)
        image = storage.image_path(cycle=1, index=2, elapsed_s=60)

        assert spectrum.name == "bio_spc_001002_t60s.spc"
        assert image.name == "bio_img_001002_t60s.tif"
        assert spectrum.parent == storage.spectra_dir
        assert image.parent == storage.images_dir


def test_manifest_rows_use_paths_relative_to_the_run_directory():
    with tempfile.TemporaryDirectory() as tmp:
        storage = RunStorage(Path(tmp) / "run", "bio_")
        storage.record(
            Record(
                cycle=1,
                index=1,
                elapsed_s=0,
                status="ok",
                spectrum=storage.spectra_dir / "a.spc",
                image=storage.images_dir / "a.tif",
            )
        )
        storage.record(
            Record(
                cycle=1,
                index=2,
                elapsed_s=60,
                status="failed",
                error="TimeoutError: no response",
            )
        )

        lines = storage.manifest_path.read_text(encoding="utf-8").strip().splitlines()
        assert lines[0] == "cycle,index,elapsed_s,status,spectrum,image,error"
        assert lines[1] == "1,1,0,ok,spectra/a.spc,images/a.tif,"
        assert lines[2] == "1,2,60,failed,,,TimeoutError: no response"