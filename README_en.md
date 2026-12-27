# tbh-auto

English | [中文](README.md)

Taskbar Hero (TBH) automation tool built on the [ok-script](https://github.com/ok-oldking/ok-script) shell, with GUI, config UI, tests, EXE packaging and update workflows.

## Features (three independent TriggerTasks)

- **Auto Chest**: detect the brown chest in background frames and press `Space` in foreground; ignores `INVEN FULL`.
- **Auto Stash**: on `INVEN FULL`, open Tab menu -> depot -> click "depot < bag" once (auto-sorts into all category tabs) -> close menu.
- **Auto Synth**: in the cube, loop "clear grid arrow -> auto-fill -> merge"; polls once per second up to 15s, reopens the cube on timeout; stops when auto-fill has fewer than 9 items.

Coordinates are calibrated at 1940x1784 and scaled to the actual frame size. Detection lives in `src/tasks/tbh_detect.py` (pure functions, offline-testable).

## Run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --index-url https://pypi.org/simple/ --no-deps -r requirements.txt
.\.venv\Scripts\python.exe main_debug.py
.\.venv\Scripts\python.exe -m unittest tests.test_tbh_detect
```

## Packaging / updates

`pyappify.yml` defines Global/China installers; `.github/workflows/build.yml` runs on `v*` tags (tests -> EXE -> Release -> MirrorChyan). Global currently updates from the source repo; China keeps MirrorChyan/CNB placeholders. Replace `YOUR_GITHUB_USER` / `YOUR_CNB_USER` and configure Secrets (`CNB_TOKEN`, `OK_GH`, `MirrorChyanUploadToken`) after the GitHub repo is created.
