---
title: Adding a check
---

# Adding a check

A check is one Python file with a `run()` function. It should answer one
question for a non-technical reader, stay read-only, and finish even when a
command is missing.

This walkthrough adds a check that reports whether a firewall is enabled.

## 1. Create the file

Create `preflight/checks/firewall.py`:

```python
from ..i18n import t
from ..models import Finding, Severity

TITLE = "Firewall"
DESCRIPTION = "Checks whether the built-in firewall is enabled."


def run() -> list[Finding]:
    return [
        Finding(
            title="Firewall status was not checked",
            detail="This check is a community placeholder.",
            severity=Severity.INFO,
            fix="Open your firewall settings and check the status manually.",
            fix_url="https://example.com/firewall-guide",
        )
    ]
```

Real checks import helpers such as `IS_WINDOWS` and `run_command` from
`preflight/platform_utils.py`, and call `t()` for every user-facing string.

## 2. Register it

Open `preflight/registry.py` and add one entry to the built-in list:

```python
Check("firewall", "check.firewall.title", "check.firewall.description", firewall.run)
```

Add the matching `check.firewall.title` and `check.firewall.description` keys to
both catalogs in `preflight/i18n.py`.

## 3. Test it

Create `tests/test_firewall.py` with one test per severity path. Mock the
platform helpers instead of relying on the system running the test.

```bash
python -m unittest discover -s tests -v
```

## 4. Document it

- Add a row to the table in `README.md` and `docs/checks.md`.
- Add a plain-English guide under `docs/guides/` when the fix needs more than a
  sentence.
- Add a `CHANGELOG.md` line under the unreleased section.

## Rules to keep

- Read-only. Never change settings, delete files, install packages, or reboot.
- Standard library only.
- Pass argument lists to `run_command()`. Never use `shell=True`.
- Give every command a timeout.
- Return an `INFO` finding when a value cannot be read. Never raise for a normal
  unsupported platform.
- Explain the severity in the detail text.
- Use `i18n.t()` for finding titles so JSON snapshots get a language-independent key. Pass an explicit `key=` for findings built without `t()`.

## Publishing a check as a plugin

A check can live in its own package instead of this repository. Expose it
through the `preflight.checks` entry-point group:

```toml
[project.entry-points."preflight.checks"]
firewall = "my_preflight_checks.firewall"
```

That module defines `TITLE`, `DESCRIPTION`, and `run()`, exactly like a built-in
check. Pointing at a `preflight.registry.Check` object or at a bare `run`
function also works.

The entry point can return:

- a `preflight.registry.Check`
- a module with a `CHECKS` list
- a module with `run`, `TITLE`, and `DESCRIPTION`
- a list of any of the above
- a dict with `check_id`, `title`, `description`, and `run`

A broken plugin is reported on stderr and ignored. It never stops the built-in
checks. Titles and descriptions can be plain strings or translation keys; plain
strings are shown unchanged.

## Checklist for a pull request

- [ ] One check or one fix per pull request
- [ ] Tests cover OK, WARNING, CRITICAL, and an unreadable path
- [ ] Strings added to both English and Spanish catalogs
- [ ] README and `docs/checks.md` updated
- [ ] Guide added when the fix needs explanation
- [ ] `python -m unittest discover -s tests -v` passes
