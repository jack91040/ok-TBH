# Packaging and Release

## Release Files

- `.github/workflows/build.yml`: watches `v*` tags, runs tests, inlines ok-script, builds with PyAppify, verifies installers, and creates a GitHub Release.
- `.github/workflows/docs.yml`: builds and deploys the MkDocs site to GitHub Pages.
- `pyappify.yml`: defines the app name, entry point, icon, Python version, and update repositories (China / Global profiles).
- `pyproject.toml`: defines the Qt and documentation dependency profiles; `web` is a desktop compatibility alias.
- `requirements.txt`: compiled installation lock; `requirements-web.txt` includes the same lock for compatibility.
- `deploy.txt`: reserved sync list for a dedicated update repository (sync is currently disabled).
- `test_http_setup.py`: verifies the setup, HTTP setup, and portable packages after build and launches the HTTP wrapper.

## Build Workflow

Pushing a `v*` tag runs `build.yml`:

1. Configure Git identity and check out the repository (including LFS).
2. Install Python 3.12 and locked dependencies (`pip install --no-deps -r requirements.txt`).
3. `python -m ok.update.inline_ok_requirements --tag <tag>` inlines ok-script into the source to speed up updates.
4. Run every `tests/*.py` file.
5. `ok-oldking/pyappify-action` packages the app with `package_update: true`, producing installers and the HTTP update manifest.
6. `python test_http_setup.py pyappify_dist` verifies the installers and launches the HTTP wrapper.
7. `softprops/action-gh-release` creates the Release and uploads `pyappify_dist/*`.

## Release Artifacts

Each profile (Global / China) produces three files:

- `tbh-auto-win32-<Profile>-setup-<version>.exe`: full installer with Python dependencies bundled.
- `tbh-auto-win32-<Profile>-setup-<version>-http-update.exe`: HTTP installer that needs no Git or pip and updates from a GitHub ZIP.
- `tbh-auto-win32-<Profile>-full-<tag>.zip`: portable archive; extract and run `tbh-auto.exe` or `tbh-auto.cmd`, and update with `tbh-auto-updater.cmd`.

Both Global and China point `git_url` to the source repository and update from GitHub; CNB and MirrorChyan are not configured.

## Push a Version Tag

Commit and push your changes, then create a tag matching `v*`:

```bash
git add .
git commit -m "Release v0.1.0"
git push origin HEAD
git tag v0.1.0
git push origin v0.1.0
```

GitHub Actions runs the tests, packages the EXE, and creates a matching GitHub Release. Before releasing, confirm that **Settings → Actions → General** workflow permissions allow write access (`build.yml` declares `permissions: contents: write`).

## Documentation Site

Pushing `main` or manually running the `Docs` workflow builds the documentation and deploys it to GitHub Pages; first set **Settings → Pages → Source** to **GitHub Actions**.

## Lock Files

After changing dependencies, recompile the locks with the project virtual environment:

```powershell
python -m piptools compile --extra qt --strip-extras --no-header --output-file requirements.txt pyproject.toml
python -m piptools compile --extra docs --strip-extras --no-header --output-file requirements-docs.txt pyproject.toml
```

The Qt lock is installed with `--no-deps`. ok-script 3 uses `ok-pyside-minimal`;
no manual removal of PySide6 dependencies is needed. Keep
`requirements-web.txt` as an include of `requirements.txt`.
