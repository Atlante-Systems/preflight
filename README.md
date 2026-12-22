<p align="center">
  <img src="assets/icon.png" alt="Preflight icon" width="112" height="112">
</p>

<h1 align="center">Preflight</h1>

<p align="center">
  A small, read-only health check for any system.<br>
  One command. No account. No cloud. No internet.
</p>

---

## 100% local. 100% offline.

**Preflight never connects to the internet.**

There is no telemetry, no analytics, no account, no cloud, no automatic update check, and no upload of any kind. Everything runs on your system using the operating system's own local data and Preflight's built-in support calendar.

Preflight does not check for updates, contact GitHub, or download anything. You install updates yourself from the Releases page. If a future version adds an update button, it will be an explicit, opt-in action, never a background request.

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
| `Preflight-0.5.5-setup.exe` | Installer. Adds Start Menu and optional shortcuts. Per-user install, no admin required. Built with NSIS. |
| `preflight.exe` | Portable single file. Double-click it to open the app. |

Double-clicking either one opens the app, where you can pick a language, run the checks, read the findings, and save an HTML or JSON report. The report stays on your system.

### Linux

| File | What it is |
|---|---|
| `Preflight-v0.5.5-x86_64.AppImage` | Portable AppImage. |

```bash
chmod +x Preflight-v0.5.5-x86_64.AppImage
./Preflight-v0.5.5-x86_64.AppImage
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

Current releases are unsigned. Windows SmartScreen may warn because it cannot verify the publisher. That is not the same as detecting malware. Download only from the official release and verify the SHA256 hash.

## Why this exists

Most people find out their system is in trouble when it is already too late: an unsupported OS, a failing disk, 40 startup apps, updates that have been pending for months. None of that is hard to check. It is just scattered across the operating system.

Preflight puts it in one place, makes no changes, needs no account, and explains what each result means in plain English.

## What it checks

| ID | Check | What it looks for |
|---|---|---|
| `os_support` | Operating system support | Unsupported Windows 10 or old Ubuntu, Mint, and Debian releases |
| `disk_health` | Disk health | SMART health and low free space on mounted drives |
| `disk_encryption` | Full-disk encryption | BitLocker, LUKS, or FileVault status |
| `backup_status` | Backup status | File History, Time Machine, Timeshift, deja-dup, or a common backup app |
| `startup_load` | Startup load | Too many auto-start apps and services |
| `firewall_status` | Firewall status | Whether the built-in firewall is turned on |
| `update_posture` | Update posture | Pending Windows Update, apt, or software updates |
| `local_admin` | Local admin rights | Whether the daily account is an administrator |
| `browser_extensions` | Browser extensions | Installed extensions with broad site or data access |
| `password_manager` | Password manager | Whether a dedicated password manager is installed |
| `router_defaults` | Router defaults | Gateway address and a manual factory-password reminder, with no probing |

Every finding has a severity (`OK`, `INFO`, `WARNING`, `CRITICAL`) and, where useful, a plain-English fix. For guidance on what a result means and how to fix it, see **[docs/guides](docs/guides/)** or the hosted documentation at **<https://atlante-systems.github.io/preflight/>**.

## When a result looks wrong

Preflight reads local configuration. It is not an antivirus, and it cannot see everything. A finding is a prompt to check, not a diagnosis. "Unknown" or "could not be read" means Preflight did not have enough information. It does not mean something is broken.

Common reasons a result can be misleading:

- A backup tool Preflight does not recognise is installed, so the backup check says none was found.
- A password manager is installed but is not on Preflight's list.
- Disk encryption is on, but Windows will not report it without an elevated terminal.
- A browser extension has broad permissions but is trustworthy or unused.
- The router check can find the gateway address, but it cannot know whether the admin password was changed.
- Startup load is high because the apps are intentional.

If a check is wrong, open an issue with your OS version, the check ID, and the finding text. False positives are treated as bugs. You can also exclude a check you do not want:

```bash
preflight check --skip router_defaults
```

A clean report is not a guarantee. Keep backups, install security updates, and use a supported operating system.

## App and languages

The default double-click experience is a Tkinter graphical app, not a local web page or a server. It shows the overall state, the checks, and each finding. Save the current results as HTML or JSON when you are done.

- The language selector switches between **English** and **Spanish**. If results are already on screen, Preflight re-runs the checks so every finding matches the new language.
- Every finding, detail, fix, check title, and report label is translated.
- Exported HTML and JSON reports redact the host and drive names by default. Clear the checkbox to keep them.
- The app is still read-only and offline. It runs the same checks as the CLI.

Language selection also works from the terminal. `--language en` and `--language es` are accepted by `check`, `baseline`, `diff`, `fleet`, `list`, and `gui`. Without a flag, Preflight follows the system language and falls back to English. `PREFLIGHT_LANG=es` sets the default for a session.

```bash
preflight gui
preflight check --language es --format html -o informe.html
```

The translation catalogs are built into the executable. Preflight does not download language files.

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

## Share reports and compare systems

Every report is written locally. Nothing is uploaded, and no account is needed.

Choose a format with `--format`:

```bash
preflight check --format html -o report.html
preflight check --format json -o report.json
preflight check --format csv -o report.csv
```

The HTML report is self-contained and print-friendly, so it can be saved as a PDF from any browser. JSON is the format used for comparisons. CSV opens in a spreadsheet, and its column headers follow the selected language.

Checks run concurrently by default. Set `PREFLIGHT_JOBS=1` to run them one at a time, which is useful when reading progress output or debugging a slow check.

### Baseline and diff

Save a local baseline, then compare a later JSON report against it:

```bash
preflight baseline -o preflight-baseline.json
preflight check --format json -o report.json
preflight diff preflight-baseline.json report.json -o changes.md
```

`preflight diff` accepts the JSON reports produced by `baseline` or `check --format json`. It shows new findings, resolved findings, and severity changes.

### Fleet summary

Combine reports from several systems into one anonymised summary:

```bash
preflight fleet office-system.json home-system.json server.json -o fleet.md
```

Fleet summaries always redact hostnames and common drive or mount labels. For a single report, add `--redact` to `check`, `baseline`, or `diff`.

### Disk usage

Find the largest files and folders on a drive:

```bash
preflight disk-usage --top 50 C:\
preflight disk-usage --top 100 /home --format json -o disk-usage.json
```

The scan runs in the background (in the GUI) and skips symlinks, junctions, pseudo-filesystems, and unreadable paths. Results are ordered from largest to smallest, showing size, type (file or folder), and full path.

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

Output: `dist/Preflight-0.5.5-setup.exe`.

**Linux AppImage:** the release workflow builds one automatically. To do it locally, assemble `AppDir` as shown in `.github/workflows/release.yml`, then run `appimagetool AppDir Preflight-x86_64.AppImage`.

## Example report

```markdown
# Preflight report

- **Host:** SYSTEM-EXAMPLE
- **Platform:** Windows 11 (build 26100)
- **Generated:** 2026-12-05 18:42 UTC
- **Overall:** NEEDS ATTENTION

## Summary

| Severity | Count |
|---|---:|
| CRITICAL | 0 |
| WARNING | 3 |
| INFO | 1 |
| OK | 6 |

## Checks

### Disk health - WARNING

- **WARNING - Low free space on C:\**
  - Detail: 7.4 GB free of 256.0 GB (3%) on C:\.
  - Fix: Clear temporary files or move large files to another drive before it fills up.

### Backup status - WARNING

- **WARNING - No backup configuration was found**
  - Detail: Preflight found no File History configuration and no common backup app.
  - Fix: Turn on File History or install a backup app, then confirm one backup completes.
  - Guide: <https://github.com/Atlante-Systems/preflight/blob/main/docs/guides/backup-status.md>
```

## Roadmap

- [x] **v0.1**: four core checks, shareable reports, Windows launcher
- [x] **v0.2**: standalone `.exe` and AppImage, installer, icon, offline-first docs
- [x] **v0.3**: broader checks, NSIS installer, fix guides for every new finding
- [x] **v0.4**: HTML, JSON, and CSV reports, baseline diff, fleet summaries, redaction
- [x] **v0.5**: graphical app, English and Spanish, plugin checks, docs site, contributor templates
- [ ] **v1.0**: stable schema, signed builds, macOS parity

See [ROADMAP.md](ROADMAP.md) for the full plan and exit criteria for each milestone. The documentation site source lives in [docs/](docs/), including the [check catalogue](docs/checks.md) and the [add-a-check walkthrough](docs/adding-a-check.md).

## Contributing

The project is designed to grow one check at a time. See [CONTRIBUTING.md](CONTRIBUTING.md). A new check is a single file with a `run()` function. Checks can also ship as separate packages through the `preflight.checks` entry point. Good first issues are labelled and ready to pick up, and [CONTRIBUTORS.md](CONTRIBUTORS.md) credits everyone who contributes.

## License

MIT. See [LICENSE](LICENSE). Use it, fork it, learn from it.

---

**Atlante Systems** · Software development and IT consultancy · <https://github.com/Atlante-Systems>
