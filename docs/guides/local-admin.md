[Español](local-admin.es.md)

# Local admin rights

**What Preflight checks:** whether the account you use every day is a local
administrator. It reads group membership only.

Being an administrator is convenient. It also means a mistake or a piece of
malware can change system files, install services, and disable protection. A
standard account limits the damage.

## Windows

1. Open **Settings > Accounts > Other users**.
2. Check whether your daily account says **Administrator**.
3. Create a second account with administrator rights for installs and repairs.
4. Change your daily account to **Standard user**.
5. Sign out and back in for the change to take effect.

Keep the administrator account's password somewhere safe. Use it only when
Windows asks for elevation.

## macOS

1. Open **System Settings > Users & Groups**.
2. Check whether your account is listed as **Admin**.
3. Create a second admin account.
4. Change your daily account to **Standard**.
5. Use the admin account when installing software or changing system settings.

## Linux

Check your groups with:

```bash
id -nG
```

If you see `sudo`, `wheel`, or `admin`, your account can become root. Create a
second account for administrative work, then remove your daily account from the
admin group. Keep at least one working admin account before you change anything.

## Why this is worth doing

Most malware runs with the permissions of the user who launched it. A standard
account turns "the attacker owns the system" into "the attacker owns one user's
files", which is still bad but much easier to recover from.

## What "unknown" means

Preflight could not read group membership. Open the operating system's user
settings and check the account type directly.
