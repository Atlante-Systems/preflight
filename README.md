# Preflight

A small, read-only health check for your computer.

One command tells you whether your operating system is still supported, your disks look healthy, your startup is overloaded, and your updates are pending — then writes a short Markdown report you can actually read, paste, or send to someone who can help.

Maintained by **Atlante Systems** — software development and IT consultancy.

## Why this exists

Most people find out their laptop is in trouble when it is already too late: an unsupported OS, a failing disk, 40 startup apps, updates that have been pending for months. None of that is hard to check — it is just scattered across four places.

Preflight puts it in one place, makes no changes, needs no account, and explains what each result means in plain English.

## Quick start

You need Python 3.10 or newer. No third-party packages are required.

**Windows**

```powershell
git clone https://github.com/Atlante-Systems/preflight.git
cd preflight
py -m venv .venv
.venv\Scripts\activate
pip install -e .
preflight check -o report.md
```

**Linux / macOS**

```bash
git clone https://github.com/Atlante-Systems/preflight.git
cd preflight
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
preflight check -o report.md
```

You can also run it without installing:

```bash
python -m preflight check
```

Run `preflight list` to see the available checks, and `preflight check --help` for options.

## What it checks

| ID | Check | What it looks for |
|---|---|---|
| `os_support` | Operating system support | Unsupported Windows 10 / old Ubuntu, Mint, Debian releases |
| `disk_health` | Disk health | SMART failures, low free space on all mounted drives |
| `startup_load` | Startup load | Too many auto-start apps and services |
| `update_posture` | Update posture | Pending Windows Update / apt / software updates |

Every finding has a severity (`OK`, `INFO`, `WARNING`, `CRITICAL`) and, where useful, a plain-English fix and a link to a longer guide.

Preflight is **read-only**. It does not install updates, delete files, change settings, or phone home.

## Example output

```markdown
# Preflight report

- **Host:** TINKERBELL
- **Platform:** Windows 11 (build 26100)
- **Generated:** 2026-12-03 18:42 UTC
- **Overall:** NEEDS ATTENTION

## Summary

| Severity | Count |
|---|---:|
| OK | 2 |
| INFO | 0 |
| WARNING | 2 |
| CRITICAL | 0 |

## Checks

### Operating system support — OK

- **Windows 11 is still supported.** Windows 11 build 26100 is a current release.

### Disk health — WARNING

- **Low free space on C:\.** 7.4 GB free of 256 GB (3%). Windows needs headroom for updates.
  Fix: Empty the recycle bin, run Disk Cleanup, or move large files to another drive.
```

## Roadmap

- [x] **v0.1** — four core checks, shareable reports, Windows launcher
- [ ] **v0.2** — standalone `.exe` and AppImage builds so no Python is needed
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
