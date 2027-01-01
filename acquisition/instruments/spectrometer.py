"""FTIR spectrometer adapter: OMNIC over DDE (untested), or a simulated stand-in."""

from __future__ import annotations

import json
import logging
import math
import random
from pathlib import Path
from time import sleep

logger = logging.getLogger(__name__)


class OmnicSpectrometer:
    """Drives Thermo OMNIC through its DDE interface.

    Requires the lab's `commDDE` and `commOmnic` modules, which are not part of this
    repository. They are imported lazily so simulated runs never need them.

    UNTESTED: written against the calls in the original 2016 script, never executed
    against the spectrometer from this repository.
    """

    def __init__(self, service: str, topic: str) -> None:
        try:
            import commDDE
            import commOmnic
        except ImportError as exc:  # pragma: no cover - hardware-only path
            raise RuntimeError(
                "hardware mode needs the lab's commDDE and commOmnic modules on PYTHONPATH"
            ) from exc
        self._omnic = commOmnic
        self._client = commDDE.CommDDE(service, topic)
        logger.info("spectrometer connected to %s/%s", service, topic)

    def collect(self, label: str) -> None:
        self._omnic.executeOMNIC(
            self._client, 'Invoke CollectSample "%s" Auto Polling' % label
        )
        while self._omnic.request(self._client, "MenuStatus CollectSample")[:8] == "Disabled":
            sleep(1)

    def export(self, path: Path) -> Path:
        self._omnic.executeOMNIC(self._client, 'Export "%s"' % path)
        return path

    def clear(self) -> None:
        self._omnic.executeOMNIC(self._client, "Select All")
        sleep(10)
        self._omnic.executeOMNIC(self._client, "DeleteSelectedSpectra")

    def close(self) -> None:
        pass


class SimulatedSpectrometer:
    """Writes a synthetic spectrum so the schedule can be exercised without hardware.

    The output is deliberately not a real .spc file: it is JSON, clearly marked as
    simulated, so nobody mistakes it for measurement data.
    """

    def __init__(self, seed: int = 0) -> None:
        self._random = random.Random(seed)
        self._label = ""
        self._collected = 0

    def collect(self, label: str) -> None:
        self._label = label
        self._collected += 1
        logger.info("simulated collection %d (%s)", self._collected, label)

    def export(self, path: Path) -> Path:
        path = path.with_suffix(".sim.json")
        path.parent.mkdir(parents=True, exist_ok=True)
        wavenumbers, intensities = self._synthetic_spectrum()
        payload = {
            "simulated": True,
            "label": self._label,
            "wavenumber_cm1": wavenumbers,
            "intensity": intensities,
        }
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def clear(self) -> None:
        logger.info("simulated clear")

    def close(self) -> None:
        pass

    def _synthetic_spectrum(self) -> tuple[list[int], list[float]]:
        shift = self._random.uniform(-8.0, 8.0)
        noise = self._random.uniform(0.0, 0.01)
        wavenumbers = [400 + 4 * k for k in range(901)]
        intensities = [
            round(
                0.9 * math.exp(-(((w - (1650 + shift)) / 40) ** 2))
                + 0.5 * math.exp(-(((w - (3400 + shift)) / 120) ** 2))
                + noise * self._random.random(),
                5,
            )
            for w in wavenumbers
        ]
        return wavenumbers, intensities