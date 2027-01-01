"""Instrument adapters and the factory that selects real or simulated hardware."""

from __future__ import annotations

from ..config import RunConfig
from .base import Camera, Spectrometer, Stepper
from .camera import MicroManagerCamera, SimulatedCamera
from .spectrometer import OmnicSpectrometer, SimulatedSpectrometer
from .stepper import SerialStepper, SimulatedStepper

__all__ = [
    "Camera",
    "MicroManagerCamera",
    "OmnicSpectrometer",
    "SerialStepper",
    "SimulatedCamera",
    "SimulatedSpectrometer",
    "SimulatedStepper",
    "Spectrometer",
    "Stepper",
    "build_instruments",
]


def build_instruments(config: RunConfig) -> tuple[Stepper, Spectrometer, Camera]:
    """Return one adapter per instrument for the configured mode."""
    if config.mode == "simulated":
        return SimulatedStepper(), SimulatedSpectrometer(), SimulatedCamera()
    if config.mode == "hardware":
        return (
            SerialStepper(config.stepper.port, config.stepper.baudrate),
            OmnicSpectrometer(config.spectrometer.dde_service, config.spectrometer.dde_topic),
            MicroManagerCamera(config.camera),
        )
    raise ValueError(f"unknown run mode {config.mode!r}; use 'simulated' or 'hardware'")