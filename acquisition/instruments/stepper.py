"""Stepper motor adapter: real serial hardware (untested), or a simulated stand-in."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)

# Opaque command frames captured from the original 2016 script. They were never
# documented, so verify them against the controller's manual before driving real
# hardware: sending an unknown frame to a motor is not a safe experiment.
RETURN_TO_ORIGIN_FRAME = b"\x01\x04\x00\x00\x00\x00\x00\x00\x05"
STEP_FRAME = b"\x01\x04\x01\x00\x00\x00\x65\x90\xfb"


class SerialStepper:
    """Drives the motor over a serial port. Needs `pyserial`.

    UNTESTED: written against the calls in the original 2016 script, never executed
    against the motor from this repository.
    """

    def __init__(self, port: str, baudrate: int) -> None:
        try:
            import serial
        except ImportError as exc:  # pragma: no cover - hardware-only path
            raise RuntimeError("hardware mode needs pyserial: pip install pyserial") from exc
        self._serial = serial.Serial(port, baudrate)
        logger.info("stepper connected on %s at %d baud", port, baudrate)

    def step(self) -> None:
        self._serial.write(STEP_FRAME)

    def return_to_origin(self) -> None:
        self._serial.write(RETURN_TO_ORIGIN_FRAME)

    def close(self) -> None:
        self._serial.close()


class SimulatedStepper:
    """Counts steps instead of moving anything, so the schedule runs without hardware."""

    def __init__(self) -> None:
        self.position = 0
        self.steps = 0

    def step(self) -> None:
        self.position += 1
        self.steps += 1
        logger.info("simulated step -> position %d", self.position)

    def return_to_origin(self) -> None:
        self.position = 0
        logger.info("simulated return to origin")

    def close(self) -> None:
        pass