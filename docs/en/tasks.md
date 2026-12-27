# Task Development

## Task Structure

The three tasks are independent background trigger tasks (`TriggerTask`), each with its own enable switch and settings:

- `src/tasks/AutoChestTask.py`: Auto Chest. Captures frames to detect the chest area and presses `Space` in foreground for the brown chest; while enabled it publishes the chest-area state for the other two tasks.
- `src/tasks/AutoStashTask.py`: Auto Stash. On `INVEN FULL`, stashes into the material depot or normal depots according to `has_material_depot`, and hands over to Auto Synth when needed.
- `src/tasks/AutoSynthTask.py`: Auto Synth. In the cube, clears -> auto-fills -> merges, polls the result, and reopens on timeout.

Shared capabilities live in `src/tasks/BaseTBHTask.py`: frame capture, foreground switching, depot/cube panel handling, material/normal depot stash flows, the synth flow, and cross-task state flags (`_synth_pending`, `_stash_pending`, `_chest_state`).

Detection consists of pure functions in `src/tasks/tbh_detect.py` (RGB ndarray input, coordinates calibrated at 1940x1784 and scaled to the actual frame size). It does not depend on the ok framework, so it is easy to test offline.

## Create and Register Tasks

A task class typically sets its name, description, defaults, and config descriptions in `__init__()` and implements automation in `run()`. The current registration in `src/config.py` is:

```python
'trigger_tasks': [
    ["src.tasks.AutoChestTask", "AutoChestTask"],
    ["src.tasks.AutoStashTask", "AutoStashTask"],
    ["src.tasks.AutoSynthTask", "AutoSynthTask"],
],
```

One-time tasks use the `onetime_tasks` list. This project does not register ok-script's built-in `DiagnosisTask` because it depends on OCR configuration and the project does not use OCR.

Follow the foreground-click and frame-capture approach of `BaseTBHTask` when adding tasks: TBH is a transparent Unity window, real input (Pynput) requires foreground focus, and background message clicks do not work. The capture chain is patched; see [App configuration](configuration.md).

## Common Capabilities

- `default_config` for task setting defaults, `config_type` for widget types, and `config_description` for setting help.
- `self.info_set()` to show task state in the GUI and `self.log_info(..., notify=True)` to send notifications.
- `self.config.get(...)` to read user settings.
- Tasks share detection results via `publish_chest_state()` / `get_chest_state()` so Auto Stash / Auto Synth do not capture frames on their own and cause screen flicker.

## AI-Assisted Development

The repository includes these Agent Skills under `.agents/skills/`:

- `ok-script-develop`: development entry point that locates the installed ok-script package's `develop` and other skills.
- `ok-script-tasks`: create, modify, and register task classes.
- `ok-script-codegen`: generate automation logic from descriptions or screenshots.
- `ok-script-i18n`: synchronize translations for task names, descriptions, and settings.

## Verify

```powershell
python main_debug.py
python -m unittest tests.test_tbh_detect
```

Place additional tests under `tests/`; the release workflow runs every test file in that directory.
