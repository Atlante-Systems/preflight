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

You can unplug the network cable, disable Wi-Fi, or run it in an air-gapped room. The results are identical.

It is also **read-only**: Preflight never installs updates, deletes files, changes settings, or modifies the registry. It looks, and writes one report.

> **Two clarifications:**
> - The `update_posture` check asks your operating system what updates it *already knows about*. Preflight itself makes no network request. Your OS may have its own background update activity, and that is the OS, not Preflight.
> - The `router_defaults` check reads your local routing table to find the gateway address. It does not connect to the router, log in, try a password, or scan a port.

## Download

Grab the latest build from **[Releases](https://github.com/Atlante-Systems/preflight/releases/latest)**. No Python required.

### Windows

| File | What it is |
|---|---|
| `Preflight-0.3.0-setup.exe` | Installer. Adds Start Menu and optional desktop shortcuts. Per-user install, no admin required. Built with NSIS. |
| `preflight.exe` | Portable single file. Double-click it and the report opens. |

Double-clicking either one runs every check, writes `preflight-report.md` next to the executable, and opens the report in Notepad. The report stays on your machine.

### Linux

| File | What it is |
|---|---|
| `Preflight-v0.3.0-x86_64.AppImage` | Portable AppImage. |

```bash
chmod +x Preflight-v0.3.0-x86_64.AppImage
./Preflight-v0.3.0-x86_64.AppImage
```

On Ubuntu 24.04 and newer you may need `sudo apt install libfuse2t64`, or run it with `--appimage-extract-and-run`.

### Verify your download

Every release includes `SHA256SUMS.txt`. Download it into the same folder as the file you want to verify, then check the hash:

```powershell
Get-FileHash .\preflight.exe -Algorithm SHA256
```

```bash
sha256sum -c SHA256SUMS.txt --ignore-missing
```

## Why this exists

Most people find out their laptop is in trouble when it is already too late: an unsupported OS, a failing disk, 40 startup apps, updates that have been pending for months. None of that is hard to check. It is just scattered across the system.

Preflight puts it in one place, makes no changes, needs no account, and explains what each result means in plain English.

## What it checks

| ID | Check | What it looks for |
|---|---|---|
| `os_support` | Operating system support | Unsupported Windows 10 or old Ubuntu, Mint, and Debian releases |
| `disk_health` | Disk health | SMART health and low free space on mounted drives |
| `disk_encryption` | Full-disk encryption | BitLocker, LUKS, or FileVault status |
| `backup_status` | Backup status | File History, Time Machine, Timeshift, deja-dup, or a common backup app |
| `startup_load` | Startup load | Too many auto-start apps and services |
| `update_posture` | Update posture | Pending Windows Update, apt, or software updates |
| `local_admin` | Local admin rights | Whether the daily account is an administrator |
| `browser_extensions` | Browser extensions | Installed extensions with broad site or data access |
| `password_manager` | Password manager | Whether a dedicated password manager is installed |
| `router_defaults` | Router defaults | Gateway address and a manual factory-password reminder, with no probing |

Every finding has a severity (`OK`, `INFO`, `WARNING`, `CRITICAL`) and, where useful, a plain-English fix. The six new checks each have a guide in **[docs/guides](docs/guides/)**.

## Use it from a terminal

If you prefer the command line, or want to automate it, the same binary is a normal CLI:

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

**Windows installer** (requires [NSIS](https://nsis.sourceforge.io/) 3):

```powershell
winget install NSIS.NSIS
makensis installer\preflight.nsi
```

Output: `dist/Preflight-0.3.0-setup.exe`.

**Linux AppImage:** the release workflow builds one automatically. To do it locally, assemble `AppDir` as shown in `.github/workflows/release.yml`, then run `appimagetool AppDir Preflight-x86_64.AppImage`.

### Code signing

The release workflow signs the Windows executable and installer **if** these repository secrets exist:

- `SIGNING_CERTIFICATE_BASE64`: a base64-encoded `.pfx`
- `SIGNING_CERTIFICATE_PASSWORD`: its password

Without a certificate the builds are unsigned, and Windows SmartScreen may show a warning. The workflow is ready. It just needs a certificate to be added.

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
| WARNING | 3 |
| INFO | 1 |
| OK | 6 |

## Checks

### Disk health: WARNING

- **WARNING - Low free space on C:\**
  - Detail: 7.4 GB free of 256.0 GB (3%) on C:\.
  - Fix: Clear temporary files or move large files to another drive before it fills up.

### Backup status: WARNING

- **WARNING - No backup configuration was found**
  - Detail: Preflight found no File History configuration and no common backup app.
  - Fix: Turn on File History or install a backup app, then confirm one backup completes.
  - Guide: <https://github.com/Atlante-Systems/preflight/blob/main/docs/guides/backup-status.md>
```

## Roadmap

- [x] **v0.1**: four core checks, shareable reports, Windows launcher
- [x] **v0.2**: standalone `.exe` and AppImage, installer, icon, offline-first docs
- [x] **v0.3**: six new checks, NSIS installer, fix guides for every new finding
- [ ] **v0.4**: HTML reports, JSON export, diff between runs, fleet summaries
- [ ] **v0.5**: community contributions, plugin checks, docs site
- [ ] **v1.0**: stable schema, signed builds, macOS parity

See [ROADMAP.md](ROADMAP.md) for the full plan and exit criteria for each milestone.

## Contributing

The project is designed to grow one check at a time. See [CONTRIBUTING.md](CONTRIBUTING.md). A new check is a single file with a `run()` function. Good first issues are labelled and ready to pick up.

## License

MIT. See [LICENSE](LICENSE). Use it, fork it, learn from it.

---

**Atlante Systems** · Software development and IT consultancy · <https://github.com/Atlante-Systems>
