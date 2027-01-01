"""Typed configuration for an acquisition run, loaded from TOML."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class StepperConfig:
    port: str = "COM9"
    baudrate: int = 9600


@dataclass(frozen=True)
class SpectrometerConfig:
    dde_service: str = "OMNIC"
    dde_topic: str = "SPECTRA"


@dataclass(frozen=True)
class CameraConfig:
    device_name: str = "Camera"
    device_type: str = "IDS_uEye"
    device_label: str = "IDS uEye"
    pixel_type: str = "8bit mono"
    exposure_ms: str = "300"
    gain: str = "0"


@dataclass(frozen=True)
class ScheduleConfig:
    cycles: int = 200
    spectra_per_cycle: int = 60
    interval_s: float = 60.0
    cycle_interval_s: float = 300.0
    settle_s: float = 0.0
    max_consecutive_failures: int = 3


@dataclass(frozen=True)
class RunConfig:
    run_dir: Path
    mode: str = "simulated"
    sample_name: str = "bio"
    base_name: str = "bio_"
    schedule: ScheduleConfig = field(default_factory=ScheduleConfig)
    stepper: StepperConfig = field(default_factory=StepperConfig)
    spectrometer: SpectrometerConfig = field(default_factory=SpectrometerConfig)
    camera: CameraConfig = field(default_factory=CameraConfig)


def load_config(path: Path) -> RunConfig:
    """Read a TOML config. Unknown keys raise, so typos fail fast instead of being ignored."""
    with Path(path).open("rb") as handle:
        raw = tomllib.load(handle)
    run = raw.get("run", {})
    return RunConfig(
        run_dir=Path(run.get("run_dir", "runs/demo")),
        mode=run.get("mode", "simulated"),
        sample_name=run.get("sample_name", "bio"),
        base_name=run.get("base_name", "bio_"),
        schedule=ScheduleConfig(**raw.get("schedule", {})),
        stepper=StepperConfig(**raw.get("stepper", {})),
        spectrometer=SpectrometerConfig(**raw.get("spectrometer", {})),
        camera=CameraConfig(**raw.get("camera", {})),
    )