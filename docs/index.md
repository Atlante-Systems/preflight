---
title: Preflight
---

# Preflight documentation

Preflight is a small, read-only health check for Windows, Linux, and macOS. It
looks at the machine, explains what it found in plain language, and writes one
local report. It never uploads anything.

## Start here

- **[Checks](checks.md)** - every check, what it reports, and how to read it.
- **[Fix guides](guides/)** - plain-English explanations for common findings.
- **[Adding a check](adding-a-check.md)** - a complete walkthrough in one file.
- **[Contributing](https://github.com/Atlante-Systems/preflight/blob/main/CONTRIBUTING.md)** -
  tests, rules, and pull requests.

## Desktop app

The packaged executable opens a Tkinter desktop app when you double-click it.
The app has a language selector (English or Spanish), a **Run checks** button, a
finding list, and buttons to save the HTML or JSON report.

Terminal users keep the full CLI:

```bash
preflight check --format html -o report.html
preflight check --language es --format txt
preflight diff before.json after.json
```

`preflight gui` opens the same desktop app from a terminal or from source.

## Localisation

Preflight ships with English and Spanish catalogs. The GUI, CLI help, reports,
severity labels, check titles, and every finding are translated. Choose a
language with the GUI selector or `--language en|es`. If neither is set,
Preflight follows the system language and falls back to English.

The catalogs are compiled into the executable. No translation file is
downloaded, and no network connection is opened.

## Privacy

There is no telemetry, no account, no cloud, and no automatic update check.
Fleet summaries always hide hostnames and common mount labels. For a single
report, use `--redact` before sharing.
