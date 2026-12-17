[Español](backup-status.es.md)

# Backup status

**What Preflight checks:** whether backup software is configured. It does not
read your files and cannot prove that a backup is complete.

A backup is your only defence against a failed disk, theft, or ransomware. The
goal is simple: at least one copy of your important files on a different device,
and a way to restore it.

## Windows

1. Open **Settings > System > Storage > Advanced storage settings > Backup options**.
2. Turn on **File History**, or install a backup app you trust.
3. Choose an external drive or a network location.
4. Run a backup, then restore one small test file. A backup you have never
   restored is only a hope.

File History is free and built in. Backblaze, Acronis, Macrium, Duplicati, and
Veeam Agent are common alternatives. Preflight only notices that an app is
installed. It cannot confirm that a job ran.

## Linux

Pick one and configure it:

- **Timeshift** for system snapshots on Linux Mint and Ubuntu.
- **deja-dup** for simple file backups on GNOME.
- **restic** or **borg** for encrypted, scriptable backups.
- **Back In Time** for a simple graphical snapshot tool.

Run one backup and restore a test file. Keep the backup destination offline or
on a different system, not on the same disk.

## macOS

1. Open **System Settings > General > Time Machine**.
2. Click **Add Backup Disk** and choose an external drive.
3. Turn on **Show Time Machine in menu bar** so you can see the last backup.
4. Use **Enter Time Machine** to restore a test file.

## If you cannot set up a backup today

Start with the files you cannot recreate: documents, photos, tax records, and
password manager exports. Copy them to an external drive. Then improve the
process when you have time.

## What "unknown" means

If Preflight says backup status could not be determined, it did not find a
configuration it recognised. That is not proof that no backup exists. Check the
app or service you use directly.
