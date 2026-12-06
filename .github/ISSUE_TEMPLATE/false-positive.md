---
name: False positive
about: A check reported something that is wrong or misleading
title: "[False positive] "
labels: bug
assignees: ''
---

## Which check?

Check ID or name, for example `backup_status` or "Disk health".

## What did Preflight report?

Paste the finding title and detail, or the relevant lines from the report.

## What is actually true?

Tell us what is installed or configured on the machine. A screenshot or a short
command output is welcome, but remove anything private first.

## Your system

- Preflight version:
- Operating system and version:
- Was the check run from the GUI, the CLI, or the packaged executable?

## Did redaction affect the report?

- [ ] The report was redacted with `--redact` or fleet mode
- [ ] The report was not redacted

## Read-only confirmation

- [ ] I did not upload my full report or any personal data
