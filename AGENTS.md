# tbh-auto Agent Guide

Taskbar Hero (TBH) automation app built on ok-script 3 (`ok-script==3.0.27b7`).
Windows-only target: `TaskBarHero.exe` (window class `UnityWndClass`, frame ~1940x1784).

## Quick commands

Use the project interpreter `.venv/Scripts/python.exe` from the repository root.

```powershell
.\.venv\Scripts\python.exe main_debug.py                      # Debug GUI (applies src/patches.py)
.\.venv\Scripts\python.exe -m unittest tests.test_tbh_detect  # Offline detection tests
.\run_tests.ps1                                               # All tests under tests/
.\.venv\Scripts\python.exe -m mkdocs build --strict           # Documentation check
```

## Layout

- `src/config.py`: app config, window target, `trigger_tasks` registration, `template_matching`.
- `src/patches.py`: startup patches (keep-on-top input, memory-DC BitBlt capture to avoid transparent-window flicker).
- `src/tasks/BaseTBHTask.py`: shared capture, foreground switching, depot/synth flows, cross-task state flags.
- `src/tasks/AutoChestTask.py`, `AutoStashTask.py`, `AutoSynthTask.py`: independent TriggerTasks; Auto Chest drives detection and publishes chest-area state for the other two.
- `src/tasks/tbh_detect.py`: pure detection functions (reference coordinates 1940x1784, scaled to actual frame size).
- `ok_templates/`: original screenshots + `coco_annotations.json`; `assets/templates/`: exported split templates used by `template_matching`.
- `tests/`: offline unit tests; `docs/` (zh) and `docs/en/` (en); `pyappify.yml` and `.github/workflows/` for release.

## Conventions

- Do not use Computer Use tools for target capture/interaction; use ok-script APIs or the local MCP server (`python -m ok mcp --config src.config:config`).
- Named image features go through the ok-script pipeline: annotate full screenshots in `ok_templates/` with `CocoTemplateStore`, export with `FeatureSet.generate_templates` into `assets/templates/`, and match by feature name. Do not add hand-cropped runtime templates or parallel `cv2.matchTemplate` loaders.
- TBH needs real foreground input (`Pynput`) and the memory-DC capture patch; background PostMessage clicks do not work.
- After changing task code, run `python -m compileall src tests` and the offline tests.

## ok-script setup

When asked to install, configure, or repair ok-script or its Python environment,
read https://raw.githubusercontent.com/ok-oldking/ok-script/master/docs/agent-setup.md
and follow the relevant setup skills before changing the environment.
Use this project's virtual environment and preserve its dependency constraints.
After installation, generate .agents/skills/ok-script-develop/SKILL.md in the
current workspace using the setup-env template, preserving any existing custom skill.
After installation, offer to create an automation project and ask for missing
game/app details. Give each project its own subfolder, config, and start scripts.
