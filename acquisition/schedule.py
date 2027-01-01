"""The acquisition schedule: when to collect, capture, and step."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Callable

from .config import RunConfig
from .instruments.base import Camera, Spectrometer, Stepper
from .storage import Record, RunStorage

logger = logging.getLogger(__name__)

# Sub-second lateness is normal (writing a frame takes a moment), so only warn when
# an acquisition meaningfully overruns its slot.
OVERRUN_TOLERANCE_S = 0.5


@dataclass(frozen=True)
class RunSummary:
    completed: int = 0
    failed: int = 0
    aborted: bool = False
    reason: str = ""


class AcquisitionRunner:
    """Runs cycles of spectra, each followed by a camera frame and one motor step.

    Targets are absolute times, so a slow acquisition delays the schedule instead of
    shifting every later measurement. `sleep` and `now` are injectable so tests can
    run the schedule without waiting.
    """

    def __init__(
        self,
        config: RunConfig,
        stepper: Stepper,
        spectrometer: Spectrometer,
        camera: Camera,
        storage: RunStorage,
        *,
        sleep: Callable[[float], None] = time.sleep,
        now: Callable[[], float] = time.monotonic,
    ) -> None:
        self._config = config
        self._stepper = stepper
        self._spectrometer = spectrometer
        self._camera = camera
        self._storage = storage
        self._sleep = sleep
        self._now = now

    def run(self) -> RunSummary:
        schedule = self._config.schedule
        start = self._now()
        target = start
        completed = 0
        failed = 0
        consecutive_failures = 0
        aborted = False
        reason = ""
        try:
            for cycle in range(1, schedule.cycles + 1):
                for index in range(1, schedule.spectra_per_cycle + 1):
                    self._wait_until(target)
                    elapsed = int(self._now() - start)
                    record = self._acquire(cycle, index, elapsed)
                    self._storage.record(record)
                    if record.status == "ok":
                        completed += 1
                        consecutive_failures = 0
                    else:
                        failed += 1
                        consecutive_failures += 1
                        if consecutive_failures >= schedule.max_consecutive_failures:
                            aborted = True
                            reason = (
                                f"{consecutive_failures} consecutive failures; stopping "
                                "rather than hammering the instruments"
                            )
                            logger.error("%s", reason)
                            return RunSummary(completed, failed, aborted, reason)
                    target += schedule.interval_s
                self._stepper.return_to_origin()
                self._spectrometer.clear()
                target += schedule.cycle_interval_s
        finally:
            self._close_instruments()
        return RunSummary(completed, failed, aborted, reason)

    def _wait_until(self, target: float) -> None:
        remaining = target - self._now()
        if remaining > 0:
            self._sleep(remaining)
        elif remaining < -OVERRUN_TOLERANCE_S:
            logger.warning("schedule overrun by %.1f s", -remaining)

    def _acquire(self, cycle: int, index: int, elapsed: int) -> Record:
        label = f"{self._config.sample_name} - {elapsed} s"
        try:
            self._spectrometer.collect(label)
            spectrum = self._spectrometer.export(
                self._storage.spectrum_path(cycle, index, elapsed)
            )
            if self._config.schedule.settle_s > 0:
                self._sleep(self._config.schedule.settle_s)
            image = self._camera.capture(self._storage.image_path(cycle, index, elapsed))
            self._stepper.step()
            return Record(cycle, index, elapsed, "ok", spectrum, image)
        except Exception as exc:
            logger.exception("acquisition failed at cycle %d, spectrum %d", cycle, index)
            return Record(cycle, index, elapsed, "failed", error=f"{type(exc).__name__}: {exc}")

    def _close_instruments(self) -> None:
        for instrument in (self._stepper, self._spectrometer, self._camera):
            try:
                instrument.close()
            except Exception:
                logger.exception("failed to close %s", type(instrument).__name__)