# Robotic Hand Project

`robotic-hand-project` is a mixed hardware/software repository for controlling a robotic hand over BLE and serial links, with Python tooling, micro:bit scripts, tests, and a Swift companion app.

## What it does

- Provides a Python `vision_app/` layer for BLE communication, serial bridging, gesture handling, smoothing, and command streaming
- Includes micro:bit scripts under `microbit/` for device-side behavior
- Contains tests for imports, serial behavior, gesture logic, smoothing, and smoke coverage
- Includes a Swift file for a hand BLE app prototype

## How it works

The Python side is centered around `vision_app/`:

- `main.py` is the main runtime entry point
- `ble_controller.py`, `ble_send.py`, and the `ble_uart_*` modules handle BLE transport and UART-like messaging
- `gestures.py` converts higher-level input into control intent
- `serial_bridge.py` supports serial-connected control paths
- `smoother.py` stabilizes noisy control signals

The project also includes `tests/` with pytest-based validation around the Python control path, which is a strong sign that this repo has already moved beyond a throwaway prototype.

## Current structure

```text
robotic-hand-project/
├── docs/
├── microbit/
├── tests/
├── vision_app/
├── HandBLEApp.swift
├── microbit_rps_hand.ts
├── pyproject.toml
├── pytest.ini
└── Makefile
```

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

If the editable install is not fully configured for your environment yet, install local requirements from `vision_app/requirements.txt` as needed.

## Run

The exact runtime command depends on which transport you want to use, but the Python app center is `vision_app/main.py`.

Run the test suite:

```bash
pytest
```

## GitHub readiness notes

- The repository already has better structure than most of the Desktop projects.
- Backup files such as `*.bak` and broken-work copies should stay out of Git.
- Local virtual environments and device-specific environment files should not be committed.
