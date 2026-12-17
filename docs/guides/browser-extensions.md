[Español](browser-extensions.es.md)

# Browser extensions

**What Preflight checks:** the extensions installed in Chrome, Edge, Brave,
Chromium, Vivaldi, Opera, and Firefox. It flags extensions that can read or change
data on every site, or that ask for high-value permissions such as cookies,
history, downloads, or debugging.

Unknown or unreadable extensions are **not judged**. Preflight says so in the
report instead of guessing.

## Why broad permissions matter

An extension with access to all sites can read the page you are on. That includes
your email, banking pages, and password reset links. A useful extension can still
be sold to a new owner, or updated with worse behaviour later.

This does not mean every broad extension is malicious. It means it deserves a
deliberate decision.

## Review your extensions

### Chrome, Edge, Brave, Chromium, Vivaldi

1. Open the address bar and go to `chrome://extensions` (or `edge://extensions`,
   `brave://extensions`, `vivaldi://extensions`).
2. Turn on **Developer mode** only if you need it. Turn it off afterwards.
3. For each extension, click **Details** and read **Site access**.
4. Remove anything you do not recognise or no longer use.
5. Prefer **On click** or **On specific sites** instead of **On all sites** when
   the extension still works that way.

### Firefox

1. Open **Add-ons and themes** from the menu.
2. Select **Extensions**.
3. Open each extension's **Permissions** tab.
4. Remove anything you do not recognise or no longer use.

## A simple rule

Keep an extension only if all three are true:

1. You know why it is installed.
2. You used it in the last month.
3. You trust the publisher, or you can limit it to specific sites.

## What "unknown" means

If Preflight could not read an extension manifest, it did not judge it. Open the
browser's extension page and review that extension manually. Unknown does not
mean unsafe, and unflagged does not mean risk-free.
