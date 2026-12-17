[Español](password-manager.es.md)

# Password manager

**What Preflight checks:** whether a dedicated password manager is installed. It
never reads a vault, a master password, or any saved credential.

Reusing a password means one breached website can unlock your email, bank, and
social accounts. A password manager lets every site have a unique password while
you remember only one strong passphrase.

## Pick one

These are common, well-known options:

- **Bitwarden** (open source, free tier, syncs across devices)
- **KeePassXC** (open source, local file, no cloud required)
- **1Password** (paid, polished, family plans)
- **Proton Pass** (from the Proton Mail team)
- **Dashlane**, **NordPass**, **Enpass**, or **Keeper** (paid alternatives)

Use the one that fits how you work. A local KeePassXC database is a good choice if
you do not want cloud sync. A synced manager is easier to use across your
devices.

## Set it up safely

1. Install the app and create a long master passphrase.
2. Turn on two-factor authentication for the password manager account.
3. Import passwords from your browser, then disable browser password saving if
   you want one source of truth.
4. Change the most important passwords first: email, banking, and any account
   that can reset the others.
5. Store the recovery kit or emergency sheet offline, not only on the same system.

## If you do not want a dedicated app

A browser's built-in password manager is better than reusing one password, but it
is tied to that browser and that account. A dedicated manager is easier to audit
and to move between devices.

## What "not detected" means

Preflight did not find a known app. That is a nudge, not an accusation. If you
already use a manager that Preflight does not recognise, you can ignore the
finding. Tell us the name so it can be added to the list.
