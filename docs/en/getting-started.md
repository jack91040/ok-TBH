# Quick Start

## 1. Get the Repository

Clone this project:

```bash
git clone https://github.com/jack91040/ok-TBH.git
cd ok-TBH
```

## 2. Install Python 3.12 and Project Dependencies

Install [Python 3.12.10](https://www.python.org/downloads/release/python-31210/), then run:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
$PypiIndex = "https://pypi.org/simple/"
python -m pip install --index-url $PypiIndex --upgrade pip
```

Install the Qt desktop UI dependencies (ok-script `3.0.27b7`):

```powershell
python -m pip install --index-url $PypiIndex --no-deps --upgrade -r requirements.txt
```

The lock files provide reproducible installations and are recommended for daily
development. To resolve the latest compatible dependencies directly from
`pyproject.toml`, use:

```powershell
python -m pip install --index-url $PypiIndex ".[qt]"
```

The official PyPI index endpoint for pip is `https://pypi.org/simple/`, not the
website root `https://pypi.org/`. Using the website root can report
`No matching distribution found` even when the package exists.

Administrator privileges are normally unnecessary. If the target game runs as administrator, launch the automation app at the same privilege level or capture and input may not work.

## 3. Run

Start the target game (`TaskBarHero.exe`), then run Debug mode:

```powershell
.\.venv\Scripts\python.exe main_debug.py
```

Enable the tasks you need (Auto Chest / Auto Stash / Auto Synth) in the GUI and press the start hotkey.

## 4. Run Tests

Offline detection tests (no game window needed):

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_tbh_detect
```

You can also run `run_tests.ps1` to execute every test file under `tests/`.

## Next Steps

1. Review the app name, runtime target, icons, and update repositories in [App configuration](configuration.md).
2. Learn how the three tasks are structured and extended in [Task development](tasks.md).
3. After validation, push a tag as described in [Packaging and release](release.md).
