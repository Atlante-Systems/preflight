[Español](disk-encryption.es.md)

# Full-disk encryption

**What Preflight checks:** whether the system disk is encrypted at rest. It only
reads status. It never turns encryption on, off, or changes a recovery key.

Encryption protects your files if the system is lost or stolen. Without it, anyone
who removes the disk can read everything.

## Windows

Most modern Windows 11 systems support **device encryption**, even on Home.

1. Open **Settings > Privacy & security > Device encryption**.
2. If it is available, turn it on and follow the prompts.
3. Save the recovery key somewhere safe. A Microsoft account can store it, or
   print it and keep it offline.

On Windows Pro, use **Manage BitLocker** from the Start menu for more control.
Preflight may need an elevated terminal to read BitLocker status on some systems.
If it reports that status could not be read, check the setting manually.

## Linux

Full-disk encryption is usually chosen during installation. Retrofitting it to a
running system is risky, so plan it carefully.

- Check the root device with `lsblk -f` and `findmnt -n -o SOURCE /`.
- If the root source is under `/dev/mapper/`, it is probably encrypted.
- LUKS is the standard Linux disk-encryption format.
- Ubuntu, Fedora, and Linux Mint offer **Encrypt the new installation** during
  setup.

Before reinstalling, back up your files. Encrypting a disk can make data
unrecoverable if the passphrase or recovery key is lost.

## macOS

1. Open **System Settings > Privacy & Security > FileVault**.
2. Click **Turn On FileVault**.
3. Store the recovery key safely. Do not keep it only on the same Mac.

FileVault encrypts the startup disk and is enabled by default on many new Macs.

## After encryption is on

- Save the recovery key somewhere separate from the system.
- Test that you can boot and log in normally.
- Do not disable encryption just because a backup tool is slow. Fix the tool.

## What "unknown" means

Preflight could not read the encryption state. That is not the same as "off".
Open the operating system's encryption page and check directly.
