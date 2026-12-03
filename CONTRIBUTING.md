# Contributing

Thanks for helping. The project is deliberately built so that **one check = one file**. You can add a useful check without understanding the rest of the codebase.

## Adding a check

1. Create `preflight/checks/your_check.py`.
2. Give it three module-level names:

   ```python
   from ..models import Finding, Severity

   TITLE = "Your check name"
   DESCRIPTION = "One line explaining what this check does."

   def run() -> list[Finding]:
       return [
           Finding(
               title="Something worth reporting",
               detail="What it means, in plain English.",
               severity=Severity.WARNING,
               fix="What the user can safely do about it.",
               fix_url="https://example.com/longer-guide",
           )
       ]
   ```

3. Register it in `preflight/registry.py` by importing the module and adding one `Check(...)` entry.
4. Add a test under `tests/`.
5. Update the checks table in `README.md`.
6. Add a plain-English guide in `docs/guides/` if the finding needs more than a one-line fix.

## Rules for checks

- **Read-only.** Never write files, change settings, install anything, or reboot.
- **No third-party packages.** Standard library only, so the tool works anywhere.
- **No shell=True.** Use `platform_utils.run_command()` with an argument list.
- **Always give a timeout** to commands. A hung command should not hang the report.
- **Degrade gracefully.** If a feature is unavailable (no `smartctl`, no permission), return an `INFO` finding explaining why. Never crash the whole report.
- **Explain severity.** `CRITICAL` means security or data loss risk; `WARNING` means worth fixing; `OK` and `INFO` are self-explanatory.
- **Write for a non-technical person.** The report is often read by someone who does not work in IT.

## Running the tests

```bash
python -m unittest discover -s tests -v
```

## Pull requests

Keep each PR to one check or one fix. Add a short note in `CHANGELOG.md` under "Unreleased" if the change is user-visible.

## Ideas

Open an issue using the **Check idea** template, or pick up one labelled `good first issue`.
