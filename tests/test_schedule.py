"""Schedule ordering, timing, and failure handling."""

from __future__ import annotations

import tempfile
from pathlib import Path

from acquisition.config import RunConfig, ScheduleConfig
from acquisition.schedule import AcquisitionRunner
from acquisition.storage import RunStorage


class FakeClock:
    def __init__(self) -> None:
        self.t = 0.0
        self.sleeps: list[float] = []

    def now(self) -> float:
        return self.t

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.t += seconds


class FakeStepper:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def step(self) -> None:
        self.calls.append("step")

    def return_to_origin(self) -> None:
        self.calls.append("origin")

    def close(self) -> None:
        self.calls.append("close")


class FakeSpectrometer:
    def __init__(self, failures: int = 0, slow: tuple[FakeClock, float] | None = None) -> None:
        self.calls: list = []
        self._failures = failures
        self._slow = slow

    def collect(self, label: str) -> None:
        self.calls.append(("collect", label))
        if self._failures > 0:
            self._failures -= 1
            raise TimeoutError("no response")

    def export(self, path: Path) -> Path:
        self.calls.append(("export", path.name))
        if self._slow is not None:
            clock, seconds = self._slow
            clock.t += seconds
        return path

    def clear(self) -> None:
        self.calls.append(("clear",))

    def close(self) -> None:
        self.calls.append("close")


class FakeCamera:
    def __init__(self) -> None:
        self.calls: list = []

    def capture(self, path: Path) -> Path:
        self.calls.append(("capture", path.name))
        return path

    def close(self) -> None:
        self.calls.append("close")


def _runner(tmp, clock, stepper, spectrometer, camera, **schedule):
    config = RunConfig(run_dir=Path(tmp) / "run", schedule=ScheduleConfig(**schedule))
    storage = RunStorage(config.run_dir, config.base_name)
    runner = AcquisitionRunner(
        config, stepper, spectrometer, camera, storage, sleep=clock.sleep, now=clock.now
    )
    return runner, storage


def test_each_spectrum_is_followed_by_a_frame_and_a_step():
    with tempfile.TemporaryDirectory() as tmp:
        clock = FakeClock()
        stepper, spectrometer, camera = FakeStepper(), FakeSpectrometer(), FakeCamera()
        runner, _ = _runner(
            tmp, clock, stepper, spectrometer, camera,
            cycles=2, spectra_per_cycle=2, interval_s=60, cycle_interval_s=300,
        )
        summary = runner.run()

        assert (summary.completed, summary.failed, summary.aborted) == (4, 0, False)
        assert stepper.calls == ["step", "step", "origin", "step", "step", "origin", "close"]
        assert spectrometer.calls[:2] == [
            ("collect", "bio - 0 s"),
            ("export", "bio_spc_001001_t0s.spc"),
        ]
        assert camera.calls[0] == ("capture", "bio_img_001001_t0s.tif")
        assert ("clear",) in spectrometer.calls


def test_schedule_waits_absolute_targets_without_drifting():
    with tempfile.TemporaryDirectory() as tmp:
        clock = FakeClock()
        stepper, spectrometer, camera = FakeStepper(), FakeSpectrometer(), FakeCamera()
        runner, storage = _runner(
            tmp, clock, stepper, spectrometer, camera,
            cycles=2, spectra_per_cycle=2, interval_s=60, cycle_interval_s=300,
        )
        runner.run()

        # first spectrum at t=0, then every 60 s, plus 300 s between cycles
        assert clock.sleeps == [60.0, 360.0, 60.0]
        rows = storage.manifest_path.read_text(encoding="utf-8").strip().splitlines()[1:]
        assert [row.split(",")[2] for row in rows] == ["0", "60", "420", "480"]


def test_one_failure_is_recorded_and_the_run_continues():
    with tempfile.TemporaryDirectory() as tmp:
        clock = FakeClock()
        stepper, camera = FakeStepper(), FakeCamera()
        spectrometer = FakeSpectrometer(failures=1)
        runner, storage = _runner(
            tmp, clock, stepper, spectrometer, camera, cycles=1, spectra_per_cycle=3, interval_s=60
        )
        summary = runner.run()

        assert (summary.completed, summary.failed, summary.aborted) == (2, 1, False)
        rows = storage.manifest_path.read_text(encoding="utf-8").strip().splitlines()[1:]
        assert rows[0].split(",")[3] == "failed"
        assert "TimeoutError" in rows[0]
        assert stepper.calls.count("step") == 2  # the failed acquisition never stepped


def test_run_aborts_after_repeated_failures():
    with tempfile.TemporaryDirectory() as tmp:
        clock = FakeClock()
        stepper, camera = FakeStepper(), FakeCamera()
        spectrometer = FakeSpectrometer(failures=99)
        runner, _ = _runner(
            tmp, clock, stepper, spectrometer, camera,
            cycles=2, spectra_per_cycle=4, interval_s=60, max_consecutive_failures=3,
        )
        summary = runner.run()

        assert (summary.completed, summary.failed, summary.aborted) == (0, 3, True)
        assert "consecutive failures" in summary.reason
        assert stepper.calls == ["close"]  # nothing stepped, motor never sent home


def test_a_slow_acquisition_does_not_produce_a_negative_sleep():
    with tempfile.TemporaryDirectory() as tmp:
        clock = FakeClock()
        stepper, camera = FakeStepper(), FakeCamera()
        spectrometer = FakeSpectrometer(slow=(clock, 90.0))  # every export takes 90 s
        runner, _ = _runner(
            tmp, clock, stepper, spectrometer, camera, cycles=1, spectra_per_cycle=2, interval_s=60
        )
        runner.run()

        assert all(seconds >= 0 for seconds in clock.sleeps)
        assert clock.sleeps == []  # both acquisitions overran their 60 s slot