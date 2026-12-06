# Roadmap

Preflight grows **one check at a time**. This is the working plan, not a promise of dates. The project is maintained in a few hours a week, so items are ordered by what unblocks the next thing.

Status key: **Done** · **Next** · **Planned** · **Exploring**

---

## v0.1: Foundation (Done)

- [x] Four core checks: OS support, disk health, startup load, update posture
- [x] Markdown and plain-text reports
- [x] Read-only guarantee: no writes, no shell injection, timeouts on every command
- [x] `--only`, `--skip`, `--format`, `--fail-on` options
- [x] Contributor guide, check-idea template, CI on Windows and Linux
- [x] Windows double-click launcher (`run-preflight.bat`)
- [x] Published under the Atlante Systems organisation

**Exit criteria met:** a stranger can clone it, run it, and get a useful report.

---

## v0.2: Make it easy to run (Done)

The biggest barrier was that Python had to be installed. This milestone removed it.

- [x] Standalone Windows `.exe` build (PyInstaller, one file, no Python needed)
- [x] Windows installer with Start Menu and optional shortcuts
- [x] Linux AppImage build
- [x] GitHub Actions release workflow that attaches all binaries plus `SHA256SUMS.txt`
- [x] "Download, double-click, done" section in the README
- [x] Custom application icon for the executable, installer, and shortcuts
- [x] Double-click mode: no arguments opens the graphical app
- [x] Offline-first documentation: no telemetry, no network calls, no account
- [ ] Code signing for the Windows binary: workflow is ready, blocked on a certificate

**Exit criteria met:** someone who has never used a terminal can download one file and get a report.

---

## v0.3: Broaden the checks (Done)

Each of these is a single new file under `preflight/checks/`. All remain read-only.

- [x] **Backup status**: is File History, Time Machine, Timeshift, or deja-dup configured? Presence only, never reads backup contents.
- [x] **Full-disk encryption**: BitLocker, LUKS, or FileVault on or off
- [x] **Browser extension audit**: list installed extensions and flag broad permissions, with a clear "unknown = not judged" rule
- [x] **Local admin rights**: is the daily account an administrator? High-value finding for small businesses.
- [x] **Router defaults**: find the gateway address and prompt a manual factory-password check, with no probing
- [x] **Password manager presence**: is one installed at all? Low-severity nudge.
- [x] A fix guide in `docs/guides/` for every new finding
- [x] Switched the Windows installer from Inno Setup to NSIS, which is free for commercial use
- [x] Added AppStream metadata so Linux software centres can describe the AppImage

**Exit criteria met:** ten checks, each with a tested Windows or Linux path and a plain-English guide.

---

## v0.4: Reports that travel (Done)

A consultant should be able to run Preflight on ten systems and hand over one useful document.

- [x] HTML report with severity colours, print and PDF friendly
- [x] JSON and CSV export for people who want to process results
- [x] Versioned JSON report schema for local tools and later comparisons
- [x] `preflight diff` to compare two reports and show what improved or got worse
- [x] Locally stored baseline snapshot (opt-in, never uploaded)
- [x] Fleet mode: combine reports from several systems into one anonymised summary
- [x] Redaction option for hostnames and drive labels before sharing
- [x] Documented report, baseline, diff, and fleet commands in the README

**Exit criteria met:** a consultant can save a baseline, compare later runs, and combine several systems into one shareable summary without uploading anything.

---

## v0.5: Community and contributors (Done)

- [x] Graphical app (Tkinter) for people who will never touch a terminal
- [x] English and Spanish localisation for the GUI, CLI, reports, and every finding
- [x] Plugin discovery via Python entry points, so checks can live in separate repositories
- [x] Docs site: check catalogue, fix guides, and a "how to add a check" walkthrough
- [x] Issue templates for **false positive** and **unsupported OS** reports
- [x] A `CONTRIBUTORS` file crediting everyone who adds a check
- [x] `good first issue` definitions so new contributors have somewhere to start

**Exit criteria met:** a contributor can read the docs and add a check without asking a question, and the app is usable in English or Spanish without a terminal.

---

## v1.0: Stable (Planned)

- [ ] Freeze the check result schema and keep the report format backward compatible
- [ ] Semantic versioning with published release notes for every tag
- [ ] Signed Windows binary and reproducible Linux packages (`.deb`, Flatpak)
- [ ] `SECURITY.md` and `CODE_OF_CONDUCT.md`
- [ ] macOS check parity so all three platforms behave the same

**Exit criteria:** an IT team can deploy it without asking us questions.

---

## Exploring: no commitment yet

These need a decision before they become roadmap items:

- Scheduled runs with local history ("your disk space over the last 90 days")
- A hosted team dashboard. This would change the project from a local tool into a service, so it needs a separate discussion.
- Deeper macOS support

---

## How to influence this

- **Request a check:** open an issue with the *Check idea* template
- **Vote:** react to an issue or comment with your use case
- **Build one:** see [CONTRIBUTING.md](CONTRIBUTING.md). A check is one file plus a test.
- **Report a wrong result:** open an issue with the finding text and your OS version. False positives are treated as bugs.

Maintained by **Atlante Systems**, software development and IT consultancy.
