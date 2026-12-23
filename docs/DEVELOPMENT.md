# Development guide

## Dev environment

### Linux (Debian, Ubuntu, Zorin)

```bash
sudo apt install python3-venv python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
pip install -e ".[dev]"
nerdstalker
python -m pytest -q
```

On older systems (Ubuntu 22.04 based) `gir1.2-webkit2-4.0` also works. The venv needs `--system-site-packages` so it can see the system PyGObject.

### Windows

Use Python 3.12. pywebview needs pythonnet on Windows and the newest pythonnet release we found supports Python below 3.14.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
nerdstalker
python -m pytest -q
```

The Microsoft WebView2 Runtime must be installed (it ships with Windows 11).

## Project layout

- `src/nerdstalker/fetch.py`: GitHub API calls
- `src/nerdstalker/cache.py`: SQLite layer, data in `~/.nerdstalker/`
- `src/nerdstalker/aggregate.py`: pure aggregation functions
- `src/nerdstalker/render.py`: fills the HTML templates, escapes all data
- `src/nerdstalker/report.py`: the pipeline. It fetches everything into memory first and writes the cache in one transaction
- `src/nerdstalker/app.py`: pywebview shell, the `Api` class exposed to JavaScript, a job dict per username
- `src/nerdstalker/logs.py`: rotating log file and exception hooks
- `src/nerdstalker/templates/`: `app.html` (main window), `report.html`, `compare.html`
- `packaging/linux/`: `.deb` build script
- `packaging/windows/`: PyInstaller spec, Inno Setup script, PowerShell test scripts

## Smoke test hook

Setting `NERDSTALKER_SMOKE_TEST=1` makes the app open its window, wait until the page has loaded and the Python to JavaScript bridge answers, and then exit with code 0 (success) or 1 (failure). `NERDSTALKER_SMOKE_OUT=<file>` also writes the result lines to a file, which is needed for the windowed Windows build. CI uses this on every platform.

```bash
NERDSTALKER_SMOKE_TEST=1 nerdstalker; echo $?
```

## Building packages

### Linux `.deb`

```bash
./packaging/linux/build_deb.sh
sudo apt install ./dist/nerdstalker_<version>_all.deb
```

The package bundles only pure Python dependencies (pinned in `packaging/linux/vendor-requirements.txt`) and uses the system GTK, WebKit and `requests`. The build fails if a compiled extension sneaks in, because that would tie the package to one Python version. Bundling the GTK stack is what broke the earlier AppImage on newer distributions.

### Windows

```powershell
pip install . pyinstaller
pyinstaller --noconfirm --clean --distpath dist-win --workpath build-win packaging\windows\nerdstalker.spec
```

The installer needs Inno Setup 6 and Microsoft's WebView2 bootstrapper saved as `packaging\windows\MicrosoftEdgeWebview2Setup.exe` (download it from https://go.microsoft.com/fwlink/p/?LinkId=2124703 and check its signature):

```powershell
ISCC.exe /DAppVersion=0.1.5 packaging\windows\installer.iss
```

CI does all of this on every push, including a silent install, a smoke test of the installed app, and an uninstall (`packaging/windows/test_installer.ps1`).

## Continuous integration

`.github/workflows/ci.yml` runs on every push and pull request:

1. Unit tests and a `.deb` build on Ubuntu 24.04
2. A smoke test of the `.deb` in clean containers: Ubuntu 22.04 and 24.04, Debian 12 and 13, plus variants that only have WebKit 4.0
3. On Windows Server 2022 and 2025: unit tests, PyInstaller build, smoke test of the exe, installer build, install, smoke test of the installed app, uninstall

CI cannot test a Windows 10 machine without WebView2 installed. That case needs a real machine.

## Releasing

1. Bump `version` in `pyproject.toml` and commit.
2. Tag and push: `git tag -a v<version> -m "..."` then `git push origin v<version>`
3. `.github/workflows/release.yml` checks that the tag matches the package version, reruns the full CI, and publishes it as the latest release with the `.deb`, the Windows installer and `SHA256SUMS.txt`.

## Known limitations

- Report pages load Chart.js from a CDN, so they need internet
- The GitHub token is stored unencrypted in the local SQLite database
- Windows installers are not code signed, so SmartScreen warns on first run
- Only Debian family Linux is packaged
