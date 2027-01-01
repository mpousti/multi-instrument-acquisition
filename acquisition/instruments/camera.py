"""Camera adapter: an IDS uEye through Micro-Manager (untested), or a simulated stand-in."""

from __future__ import annotations

import logging
from pathlib import Path

from ..config import CameraConfig

logger = logging.getLogger(__name__)


def _load_imaging():
    try:
        import numpy
        from PIL import Image
    except ImportError as exc:  # pragma: no cover - depends on the environment
        raise RuntimeError("camera capture needs numpy and Pillow: pip install numpy Pillow") from exc
    return numpy, Image


class MicroManagerCamera:
    """Captures frames with Micro-Manager. Needs `MMCorePy` from a Micro-Manager install.

    UNTESTED: written against the calls in the original 2016 script, never executed
    against the camera from this repository.
    """

    def __init__(self, config: CameraConfig) -> None:
        try:
            import MMCorePy
        except ImportError as exc:  # pragma: no cover - hardware-only path
            raise RuntimeError(
                "hardware mode needs MMCorePy from a Micro-Manager installation"
            ) from exc
        self._mmc = MMCorePy.CMMCore()
        self._mmc.loadDevice(config.device_name, config.device_type, config.device_label)
        self._mmc.initializeAllDevices()
        self._mmc.setCameraDevice(config.device_name)
        self._mmc.setProperty(config.device_name, "PixelType", config.pixel_type)
        self._mmc.setProperty(config.device_name, "Exposure", config.exposure_ms)
        self._mmc.setProperty(config.device_name, "Gain", config.gain)
        logger.info("camera %s initialised", config.device_label)

    def capture(self, path: Path) -> Path:
        _, image_module = _load_imaging()
        self._mmc.snapImage()
        frame = self._mmc.getImage()
        path.parent.mkdir(parents=True, exist_ok=True)
        # The original used scipy.misc.toimage, removed in SciPy 1.2.
        image_module.fromarray(frame).save(path)
        return path

    def close(self) -> None:
        self._mmc.unloadAllDevices()


class SimulatedCamera:
    """Writes a synthetic 8-bit grayscale frame instead of capturing one."""

    def __init__(self, shape: tuple[int, int] = (480, 640), seed: int = 0) -> None:
        self._shape = shape
        self._seed = seed
        self._generator = None

    def capture(self, path: Path) -> Path:
        numpy, image_module = _load_imaging()
        if self._generator is None:
            self._generator = numpy.random.default_rng(self._seed)
        rows, cols = self._shape
        gradient = numpy.linspace(0.0, 60.0, cols, dtype=numpy.float32)[None, :]
        frame = numpy.repeat(gradient, rows, axis=0)
        frame += self._generator.normal(0.0, 2.0, size=self._shape)
        frame = numpy.clip(frame, 0, 255).astype(numpy.uint8)
        path.parent.mkdir(parents=True, exist_ok=True)
        image_module.fromarray(frame).save(path)
        return path

    def close(self) -> None:
        pass