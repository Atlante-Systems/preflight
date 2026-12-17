[Español](router-defaults.es.md)

# Router defaults

**What Preflight checks:** the default gateway address. It does **not** connect to
the router, open the admin page, log in, or try a password.

Preflight cannot know whether your router still uses the factory password. It can
only remind you to check. That reminder matters because an attacker on your Wi-Fi
or on the internet may be able to reach the router's admin page.

## Find your router

Preflight prints the gateway address, usually something like `192.168.1.1` or
`192.168.0.1`. Open that address in a browser. If it does not load, check the
sticker on the router or the manual for the correct address.

## Check the admin password

1. Open the router admin page in a browser.
2. Log in. If the password is still `admin`, `password`, or printed on the box,
   change it now.
3. Use a long, unique passphrase. Store it in your password manager.
4. Change the Wi-Fi password too, especially if it is still the factory default.
5. Turn off remote administration from the internet if you do not need it.
6. Install router firmware updates when the manufacturer offers them.

## Do not lock yourself out

- Write down the new admin password before you save the change.
- Keep the router manual and the ISP support number nearby.
- If the router belongs to your internet provider, ask them before changing
  settings you do not understand.

## What Preflight will never do

Preflight will not guess a password, try a login, scan ports, or change router
settings. The check is a reminder, not a probe. This keeps the tool safe to run
on networks you do not own.
