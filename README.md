# Multi-instrument data acquisition

![tests](https://github.com/mpousti/multi-instrument-acquisition/actions/workflows/tests.yml/badge.svg)

Synchronised acquisition of FTIR spectra, camera frames and stepper-motor positions on a fixed schedule.

This is a modernised version of an early Python prototype I wrote during my PhD (2016) to control the linear-scanning ATR-FTIR system described in the paper below. The original drove a stepper motor over serial, a Thermo OMNIC FTIR spectrometer over DDE, and an IDS uEye camera through Micro-Manager, for 200 cycles of 60 spectra. It worked, but it was unrunnable outside that one machine and one failed call ended a multi-hour run.

## Context

The instrument moves a multibounce Ge ATR crystal on a motorised stage relative to a stationary infrared beam, so spectra can be collected along a linear path across microfluidic channels containing growing *Pseudomonas* sp. biofilms. A co-located microscope gives a second, independent measurement at each position and a check on scan accuracy. Experiments typically ran for two to three days.

A typical published run was 60 scan cycles over about 60 hours — roughly one full pass across the crystal per hour, over a scan range of about 11 mm. Between cycles the stage returned to its initial position, and the control program checked that return by comparing the live camera feed against a stored reference image. The 2016 prototype's own defaults were 200 cycles of 60 spectra.

The Python code here was the prototype. The published system ultimately ran from a compiled LabVIEW program that merged the motor and camera control; this repository is the earlier Python control code, restructured.

**Reference:** Pousti, M.; Joly, M.; Roberge, P.; Abbaszadeh Amirdehi, M.; Bégin-Drolet, A.; Greener, J. *Linear Scanning ATR-FTIR for Chemical Mapping and High-Throughput Studies of Pseudomonas sp. Biofilms in Microfluidic Channels.* Anal. Chem. **2018**, *90* (24), 14475–14483. https://doi.org/10.1021/acs.analchem.8b04279

## Experiment parameters

The published system, for reference. The prototype script only exposes cycles, positions per cycle and the two intervals.

| Parameter | Value |
|---|---|
| Spectrometer | Thermo iS50 FTIR, driven through OMNIC 5.2 |
| Spectra | 64 scans at 4 cm⁻¹ resolution |
| ATR crystal | 24-bounce Ge, 50 × 20 × 3 mm, 45° parallelogram |
| Stage | NEMA23 stepper, belt-driven micrometer (pulley ratio 0.734), sub-micron positioning |
| Scan range | about 11 mm usable (10.7 mm typical, micrometer travel 12.5 mm) |
| Camera | 12-bit 5 MP sensor, 8-bit acquisition via Micro-Manager + µEye |
| Timing | 60 positions per cycle at 60 s intervals in the prototype, about one full pass per hour |
| Run length | 60 cycles, about 60 h typical |

Microfluidic channel designs from Table S1 of the supporting information, all 110 µm high:

| Design | Use | Length (mm) | Width (mm) |
|---|---|---|---|
| (i) | resolution measurements | 10 | 3 |
| (ii) | parallel assays | 20 | 1.5 |
| (iii) | 1-D imaging (linear mapping) | 11 | 3 |

## What it does

Every `interval_s`:

1. collect a spectrum from the FTIR and export it
2. capture one camera frame
3. advance the stepper motor one step

At the end of each cycle the motor returns to origin and the spectrometer's spectrum list is cleared. File names encode cycle, spectrum index and elapsed seconds, and every acquisition is appended to `manifest.csv` as it happens.

## Architecture

```
config.toml ──► AcquisitionRunner ──► Stepper       serial command frames
                     │            ├─► Spectrometer  OMNIC over DDE
                     │            └─► Camera        Micro-Manager
                     ▼
                RunStorage ──► runs/<name>/spectra/*  (spectra)
                          ├─► runs/<name>/images/*   (frames)
                          └─► runs/<name>/manifest.csv
```

The schedule knows nothing about hardware: each instrument is an adapter behind a small protocol, and `build_instruments()` picks real or simulated adapters from the config. That is what makes the whole schedule runnable — and testable — on a laptop.

## Quick start (no hardware)

```bash
pip install -r requirements.txt
python run_acquisition.py config.example.toml
```

The example config uses a short schedule, so the run finishes in seconds and writes:

```
runs/demo/
├── manifest.csv
├── spectra/bio_spc_001001_t0s.sim.json
└── images/bio_img_001001_t0s.tif
```

Simulated spectra are JSON marked `"simulated": true`, not real `.spc` files, so they cannot be mistaken for measurements.

## Hardware mode

Set `mode = "hardware"` in the config. That path needs:

- `pyserial` for the stepper motor
- `MMCorePy` from a Micro-Manager installation for the camera
- the lab's `commDDE` and `commOmnic` modules for OMNIC (not included — they were internal to the lab)
- Windows, because OMNIC is driven over DDE

**These three adapters are untested.** They were written against the calls in the original 2016 script and have never been executed from this repository, because no hardware was available. Treat them as a starting point, not as verified code.

The stepper command frames are opaque byte strings carried over from the original script. **Verify them against the controller's manual before driving real hardware.**

## What changed from the original

| Original (2016) | This version |
|---|---|
| Python 2 `print` statements | Python 3.11+ |
| `scipy.misc.toimage`, removed in SciPy 1.2 | Pillow |
| COM port, paths and timings hard-coded | `config.toml`, unknown keys rejected |
| `sys.exit()` with only `exit` imported (`NameError`) | fixed |
| Busy-wait `while t < v` loop | absolute target times, one `sleep`, overruns logged |
| Any failure ended the whole run | per-acquisition failure isolation, abort after N consecutive failures |
| No record of what was acquired | `manifest.csv`, flushed after every acquisition |
| Stepper commands as bare literals | named constants with a warning |

One behavioural note: the original printed `Attente : 28 s` after each spectrum but never actually slept. `settle_s` (default `0`) makes that pause explicit and optional, so the timing is unchanged unless you ask for it.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The tests cover call ordering, absolute timing without drift, single-failure isolation, the consecutive-failure abort, and overrun handling. They use fake instruments and a fake clock, so the full schedule runs in milliseconds. GitHub Actions runs them on Python 3.11, 3.12 and 3.13 for every push and pull request.

## Limitations

- Simulated mode proves the orchestration, not the instrument protocols.
- `legacy/stepper_ir_camera_2016.py` is the original script with its two personal paths replaced by placeholders. It is Python 2 and does not run; it is there for provenance only.
- The analysis half (background subtraction, peak integration, image processing) is not here yet.
- The published instrument was driven by LabVIEW, so the OMNIC command strings here reflect the earlier prototype, not necessarily the final system.
- The supporting information describes an automated camera-gain algorithm and image-based position correction as future work; neither is implemented here.