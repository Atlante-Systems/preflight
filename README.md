<p align="center">
  <img src="assets/icon.png" alt="Preflight icon" width="112" height="112">
</p>

<h1 align="center">Preflight</h1>

<p align="center">
  A small, read-only health check for your computer.<br>
  One command. No account. No cloud. No internet.
</p>

---

## 100% local. 100% offline.

**Preflight never connects to the internet.**

There is no telemetry, no analytics, no account, no cloud, no update check, and no upload of any kind. Everything runs on your machine using the operating system's own local data and Preflight's built-in support calendar.

You can unplug the network cable, disable Wi-Fi, or run it in an air-gapped room — the results are identical.

It is also **read-only**: Preflight never installs updates, deletes files, changes settings, or modifies the registry. It looks, and writes one report.

> **One clarification:** the `update_posture` check asks your operating system what updates it *already knows about*. Preflight itself makes no network request. Your OS may have its own background update activity — that is the OS, not Preflight.

## Download

Grab the latest build from **[Releases](https://github.com/Atlante-Systems/preflight/releases/latest)**. No Python required.

### Windows

| File | What it is |
|---|---|
| `Preflight-0.2.0-setup.exe` | Installer. Adds Start Menu and optional desktop shortcuts. Per-user install, no admin required. |
| `preflight.exe` | Portable single file. Double-click it and the report opens. |

Double-clicking either one runs every check, writes `preflight-report.md` next to the executable, and opens the report in Notepad.

### Linux

| File | What it is |
|---|---|
| `Preflight-v0.2.0-x86_64.AppImage` | Portable AppImage. |

```bash
chmod +x Preflight-v0.2.0-x86_64.AppImage
./Preflight-v0.2.0-x86_64.AppImage
```

On Ubuntu 24.04 and newer you may need `sudo apt install libfuse2t64`, or run it with `--appimage-extract-and-run`.

### Verify your download

Every release includes `SHA256SUMS.txt`. Check it before running:

```powershell
Get-FileHash .\preflight.exe -Algorithm SHA256
```

```bash
sha256sum -c SHA256SUMS.txt
```

## Why this exists

Most people find out their laptop is in trouble when it is already too late: an unsupported OS, a failing disk, 40 startup apps, updates that have been pending for months. None of that is hard to check — it is just scattered across four places.

Preflight puts it in one place, makes no changes, needs no account, and explains what each result means in plain English.

## What it checks

| ID | Check | What it looks for |
|---|---|---|
| `os_support` | Operating system support | Unsupported Windows 10 / old Ubuntu, Mint, Debian releases |
| `disk_health` | Disk health | SMART health, low free space on all mounted drives |
| `startup_load` | Startup load | Too many auto-start apps and services |
| `update_posture` | Update posture | Pending Windows Update / apt / software updates |

Every finding has a severity (`OK`, `INFO`, `WARNING`, `CRITICAL`) and, where useful, a plain-English fix.

## Use it from a terminal

If you prefer the command line — or want to automate it — the same binary is a normal CLI:

```powershell
preflight list
preflight check -o report.md
preflight check --only os_support,disk_health
preflight check --skip update_posture --format txt
preflight check --fail-on critical
```

`--fail-on` makes the process exit with code `1`, which is useful in scripts.

## Run from source

You need Python 3.10 or newer. Preflight has **zero runtime dependencies**.

```bash
git clone https://github.com/Atlante-Systems/preflight.git
cd preflight
python -m preflight check -o report.md
```

Or install it as a command:

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -e .
preflight check
```

On Windows you can also double-click `run-preflight.bat`.

## Build the executable yourself

Build dependencies are separate from runtime dependencies:

```bash
python -m pip install -r requirements-build.txt
python assets/make_icon.py
python -m PyInstaller --noconfirm --clean preflight.spec
```

That produces `dist/preflight.exe` on Windows and `dist/preflight` on Linux.

**Windows installer** (requires [Inno Setup](https://jrsoftware.org/isinfo.php) 6 or 7):

```powershell
& "C:\Program Files\Inno Setup 7\ISCC.exe" installer\preflight.iss
```

Output: `dist/Preflight-0.2.0-setup.exe`.

**Linux AppImage:** the release workflow builds one automatically. To do it locally, assemble `AppDir` as shown in `.github/workflows/release.yml`, then run `appimagetool AppDir Preflight-x86_64.AppImage`.

### Code signing

The release workflow signs the Windows executable and installer **if** these repository secrets exist:

- `SIGNING_CERTIFICATE_BASE64` — a base64-encoded `.pfx`
- `SIGNING_CERTIFICATE_PASSWORD` — its password

Without a certificate the builds are unsigned, and Windows SmartScreen may show a warning. The workflow is ready; it just needs a certificate to be added.

## Example report

```markdown
# Preflight report

- **Host:** DESKTOP-EXAMPLE
- **Platform:** Windows 11 (build 26100)
- **Generated:** 2026-12-03 18:42 UTC
- **Overall:** NEEDS ATTENTION

## Summary

| Severity | Count |
|---|---:|
| CRITICAL | 0 |
| WARNING | 1 |
| INFO | 0 |
| OK | 3 |

## Checks

### Disk health - WARNING

- **WARNING - Low free space on C:\**
  - Detail: 7.4 GB free of 256.0 GB (3%) on C:\.
  - Fix: Clear temporary files or move large files to another drive before it fills up.
```

## Roadmap

- [x] **v0.1** — four core checks, shareable reports, Windows launcher
- [x] **v0.2** — standalone `.exe` and AppImage, installer, icon, offline-first docs
- [ ] **v0.3** — more checks: backups, encryption, admin rights, browser extensions
- [ ] **v0.4** — HTML reports, JSON export, diff between runs, fleet summaries
- [ ] **v0.5** — community contributions, plugin checks, docs site
- [ ] **v1.0** — stable schema, signed builds, macOS parity

See [ROADMAP.md](ROADMAP.md) for the full plan and exit criteria for each milestone.

## Contributing

The project is designed to grow one check at a time. See [CONTRIBUTING.md](CONTRIBUTING.md) — a new check is a single file with a `run()` function. Good first issues are labelled and ready to pick up.

## License

MIT — see [LICENSE](LICENSE). Use it, fork it, learn from it.

---

**Atlante Systems** · Software development & IT consultancy · <https://github.com/Atlante-Systems>
