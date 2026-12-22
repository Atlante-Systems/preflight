---
title: Checks
---

# Check catalogue

Every check is read-only. When a check cannot read a value it reports `INFO`
with an explanation instead of guessing or crashing.

| ID | Check | What it reports | Typical severity |
|---|---|---|---|
| `os_support` | Operating system support | Unsupported Windows 10 or old Ubuntu, Mint, and Debian releases | `CRITICAL` when support has ended |
| `disk_health` | Disk health | SMART health and free space on mounted drives | `CRITICAL` below 5 GB or 5% free |
| `disk_encryption` | Full-disk encryption | BitLocker, LUKS, or FileVault status | `WARNING` when the system disk is unencrypted |
| `backup_status` | Backup status | File History, Time Machine, Timeshift, deja-dup, or a common backup app | `WARNING` when no configuration is found |
| `startup_load` | Startup load | Apps and services that start automatically | `WARNING` above 15 entries |
| `firewall_status` | Firewall status | Windows Defender Firewall profiles, ufw or firewalld, or the macOS Application Firewall | `WARNING` when the firewall is off |
| `update_posture` | Update posture | Pending Windows Update, apt, or macOS updates | `WARNING`, `CRITICAL` above 10 Windows updates |
| `local_admin` | Local admin rights | Whether the daily account is an administrator | `WARNING` when it is |
| `browser_extensions` | Browser extensions | Installed extensions with broad site or data access | `WARNING` for broad permissions |
| `password_manager` | Password manager | Whether a dedicated password manager is installed | `INFO` when none is found |
| `router_defaults` | Router defaults | Gateway address and a manual factory-password reminder | `INFO`; it never connects |

## Severity levels

| Level | Meaning |
|---|---|
| `CRITICAL` | Security or data-loss risk. Act soon. |
| `WARNING` | Worth fixing when you can. |
| `INFO` | Useful context, or a check that could not read a value. |
| `OK` | Checked and fine. |

A clean report is not a guarantee. Keep backups, install security updates, and
use a supported operating system.

## Running one check

```bash
preflight check --only os_support,disk_health
preflight check --skip router_defaults
preflight list
```

## Adding your own

Community checks can live in a separate package. See
[Adding a check](adding-a-check.md) for the built-in route and the plugin route.
