# tbh-auto

English | [中文](README.md)

Taskbar Hero (TBH) automation tool built on the [ok-script](https://github.com/ok-oldking/ok-script) shell, with GUI, config UI, tests, EXE packaging and update workflows.

## Features (three independent TriggerTasks)

- **Auto Chest**: detect the brown chest in background frames and press `Space` in foreground; ignores `INVEN FULL`.
- **Auto Stash**: on `INVEN FULL`, open Tab menu -> depot; order depends on the "has material depot" option:
  - **With Material Depot** (a **paid DLC** feature, not in the base game): stash materials first — click "depot < bag" once (auto-sorts into all category tabs); if still full, hand over to Auto Synth.
  - **Normal depots only** (no DLC, at most 2 pages): Auto Synth runs first; if still full, stash page by page — click number tab (1, 2, ...) -> "depot < bag", skipping full pages (49/49).
- **Auto Synth**: in the cube, loop "clear grid arrow -> auto-fill -> merge"; polls once per second up to 15s, reopens the cube on timeout; stops when auto-fill has fewer than 9 items.

Coordinates are calibrated at 1940x1784 and scaled to the actual frame size. Detection lives in `src/tasks/tbh_detect.py` (pure functions, offline-testable).

**Detection driving**: while Auto Chest is enabled it captures frames and publishes the chest-area state for the other two tasks; Auto Stash / Auto Synth only read that state every second and do not capture frames themselves (they wait until the first result). If Auto Chest is turned off, they fall back to capturing and detecting frames on their own, so each task still works independently.

## Run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --index-url https://pypi.org/simple/ --no-deps -r requirements.txt
.\.venv\Scripts\python.exe main_debug.py
.\.venv\Scripts\python.exe -m unittest tests.test_tbh_detect
```

## Repo and remaining setup

Source repo: <https://github.com/jack91040/ok-TBH>. Pushing a `v*` tag builds all installers/portable ZIPs and creates the Release. Still pending (does not block a first release): CNB repo (then point China `git_url` in `pyappify.yml` to CNB and uncomment Sync Repositories in `build.yml`), a separate `ok-TBH-update` repo, Secrets `CNB_TOKEN` / `OK_GH` / `MirrorChyanUploadToken`, and the real MirrorChyan rid (placeholder `tbh-auto`). Mirror uploads are skipped automatically while `MirrorChyanUploadToken` is unset.
