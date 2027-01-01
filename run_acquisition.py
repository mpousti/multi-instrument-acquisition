#!/usr/bin/env python3
"""Run an acquisition schedule from a TOML config file."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from acquisition.config import load_config
from acquisition.instruments import build_instruments
from acquisition.schedule import AcquisitionRunner
from acquisition.storage import RunStorage


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path, help="TOML config, see config.example.toml")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=args.log_level.upper(),
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger = logging.getLogger("acquisition")

    config = load_config(args.config)
    stepper, spectrometer, camera = build_instruments(config)
    storage = RunStorage(config.run_dir, config.base_name)
    logger.info("mode=%s run_dir=%s", config.mode, storage.run_dir)

    summary = AcquisitionRunner(config, stepper, spectrometer, camera, storage).run()
    logger.info(
        "completed=%d failed=%d aborted=%s", summary.completed, summary.failed, summary.aborted
    )
    if summary.aborted:
        logger.error("run stopped early: %s", summary.reason)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())