# App and Runtime Target Configuration

## App Settings

Key settings in `src/config.py`:

- `gui_title`: application window title (`TBH Auto`).
- `gui_icon`: GUI icon path.
- `config_folder` / `screenshots_folder`: task configuration and screenshot folders.
- `links`: project, support, and community links.
- `trigger_tasks`: background task registrations (Auto Chest / Auto Stash / Auto Synth).
- `onetime_tasks`: empty in this project; the OCR-dependent `DiagnosisTask` is not registered.
- `template_matching`: template matching settings; `template_folder` points to `assets/templates` (exported from the COCO annotations in `ok_templates/`).

## Runtime Target

This project only configures a native Windows window:

```python
'windows': {
    'exe': ['TaskBarHero.exe'],
    'hwnd_class': 'UnityWndClass',
    'interaction': ['Pynput'],
    'capture_method': ['WGC', 'BitBlt_RenderFull', 'BitBlt'],
    'require_bg': True,
    'check_hdr': False,
    'force_no_hdr': False,
},
```

Notes:

- TBH is a transparent Unity window and background message clicks do not work; real mouse/keyboard input (`Pynput`) requires foreground focus, which `BaseTBHTask` handles.
- The window is not 16:9 (1940x1784 at 2x zoom), so `supported_resolution` is not set; detection coordinates are calibrated at the 1940x1784 reference resolution and scaled to the actual frame size at runtime.
- The game's in-game "Settings → Graphics → Window Zoom" has five levels (1x / 1.25x / 1.5x / 2x / 3x), producing 970x892 / 1212x1115 / 1455x1338 / 1940x1784 / 2910x2676 windows; detection and click coordinates scale proportionally across all five. In some zoom × system DPI combinations the game shifts the whole rendered view horizontally inside the window; `tbh_detect.layout_offset` measures that shift from the bottom combat strip's left edge, and both detection regions and click points compensate for it (clicks outside the frame are skipped).
- `start_timeout` controls the startup wait; `custom_tasks` stays enabled so custom task scripts can be created in the GUI.

## Runtime Patches

`src/patches.py` is applied by `apply_all()` at startup in `main.py` / `main_debug.py`:

- Forces `keep_on_top=True` on the mouse input class so foreground switching is not covered.
- Replaces the BitBlt capture implementation: `PrintWindow` draws into a compatible memory DC before copying the frame, preventing the transparent window from flashing black on every capture.

## Replace Icons

Replace `icons/icon.png` and `icons/icon.ico`. Keeping the filenames avoids extra configuration. If they change, update their paths in `src/config.py` and `pyappify.yml`.

## Update Repositories

Edit the app name, profile names, and `git_url` values in `pyappify.yml`:

- Both Global and China profiles currently point `git_url` to the source repository `https://github.com/jack91040/ok-TBH.git`, with GitHub as the update source.
- For production, use a separate lightweight update repository; when switching, update `git_url` in `pyappify.yml` and the sync targets and secrets in `.github/workflows/build.yml`.
