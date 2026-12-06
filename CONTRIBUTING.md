# Contributing

Thanks for helping. The project is deliberately built so that **one check = one file**. You can add a useful check without understanding the rest of the codebase.

## Adding a check

1. Create `preflight/checks/your_check.py`.
2. Give it three module-level names:

   ```python
   from ..i18n import t
   from ..models import Finding, Severity

   TITLE = "Your check name"
   DESCRIPTION = "One line explaining what this check does."

   def run() -> list[Finding]:
       return [
           Finding(
               title=t("your_check.finding_title"),
               detail=t("your_check.finding_detail"),
               severity=Severity.WARNING,
               fix=t("your_check.fix"),
               fix_url="https://example.com/longer-guide",
           )
       ]
   ```

3. Add every user-facing string to both catalogs in `preflight/i18n.py`. Use a
   `check.<id>.title` and `check.<id>.description` key for the check itself.
4. Register it in `preflight/registry.py` by importing the module and adding one
   `Check(...)` entry with those translation keys.
5. Add a test under `tests/`.
6. Update the checks table in `README.md` and `docs/checks.md`.
7. Add a plain-English guide in `docs/guides/` if the finding needs more than a
   one-line fix.

A complete walkthrough lives in [docs/adding-a-check.md](docs/adding-a-check.md).

## Localising a check

English is the source language. `preflight/i18n.py` holds both catalogs, and
`t("key", name=value)` fills placeholders such as `{count}`. Rules:

- Add the key to **both** `en` and `es`. `tests/test_i18n.py` checks that the key
  sets and placeholders match.
- Keep product names, command names, and URLs unchanged.
- Use neutral Spanish. Prefer "equipo" for a computer and "comprobación" for a
  check.
- Never build a sentence by concatenating translated fragments. Put the whole
  sentence in one catalog entry with placeholders.
- If a plugin uses a plain English string instead of a key, the translator
  returns it unchanged. That is supported but it will not be translated.

## Publishing a check as a plugin

Third-party checks are discovered through the `preflight.checks` Python
entry-point group, so they can live in their own repository. See
[docs/adding-a-check.md](docs/adding-a-check.md#publishing-a-check-as-a-plugin)
for the supported return shapes. A broken plugin is reported on stderr and
ignored; it never stops the built-in checks.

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
