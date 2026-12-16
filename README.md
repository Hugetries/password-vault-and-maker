# Password Vault and Maker

Encrypted password vault and password maker. Each password gets its own AES-256 key, locked by your master password. Works offline as an installable app on phone and laptop.

**Open the app:** https://hugetries.github.io/password-vault-and-maker/

## Features

- **Vault** – save site, username, password and a note. Search, copy, show, edit and delete.
- **Two layers of encryption** – every password is encrypted with its own random AES-256-GCM key, and every key is encrypted again with a key derived from your master password (PBKDF2-SHA256, 600,000 rounds).
- **Two-step login (optional)** – after the master password, enter a 6-digit code from Google Authenticator or any TOTP app. 8 one-time recovery codes in case you lose your phone. Applies to all synced devices.
- **Make password** – an easy plain text plus your saved key always produces the same strong password (PBKDF2-SHA256). Nothing to store per site.
- **Auto-lock** after 5 minutes idle, or 1 minute after the app goes to the background.
- **GitHub sync** – keeps your phone and laptop in step through a secret gist on your own GitHub account. Only encrypted data is uploaded; your GitHub token is stored on each device, locked with your master password.
- **Encrypted backup** – export a file and restore it on another device. It only opens with your master password.
- **Installable and offline** – a Progressive Web App with a service worker.

## Security

- **Encryption:** each password has its own random AES-256-GCM key; every key (and the site, username and note) is encrypted with a key derived from the master password using PBKDF2-SHA256 with 600,000 rounds.
- **Strict Content-Security-Policy:** only the app's own scripts run, and it talks to nothing except GitHub's API. Fonts are self-hosted, so there are no third-party requests.
- **Master password rules:** at least 12 characters with a strength check. It can be changed later; synced devices are told to unlock with the new one.
- **Slow-down on wrong guesses:** after 3 wrong master passwords the app makes you wait, doubling each time up to 5 minutes. (The real protection is the 600,000-round key derivation.)
- **Less exposure:** locks as soon as you leave the app and after 5 minutes without use, shown passwords hide after 20 seconds, copied passwords are cleared from the clipboard after 30 seconds.
- **Wipe this device:** removes the vault and sync settings from one device without touching GitHub or your other devices.

- **Tested:** see [SECURITY-REPORT.md](SECURITY-REPORT.md) for the VAPT results and [tests/](tests/) for the attack and regression suites.

## How data is stored

Your vault is kept in the browser's local storage on each device. Only encrypted data is stored; sites, usernames, notes and passwords are never saved in plain text. If you turn on sync, the same encrypted data is copied to a secret gist on your GitHub account, and nothing is sent anywhere else.

## Set up sync

1. Create a token at [github.com/settings/tokens/new](https://github.com/settings/tokens/new?scopes=gist&description=Password%20vault%20sync) with only the **gist** scope.
2. On your first device: unlock the vault → **Sync & backup** → paste the token → **Connect and sync**.
3. On your other device: on the **Create your vault** screen tap **Sync from GitHub**, paste the same token, then unlock with your master password.

Changes sync automatically after each save, when the app opens, and every minute while it's open.

There is **no master password reset**. If you forget it, the vault cannot be opened. Export backups regularly, because clearing the browser's site data deletes the vault on that device.

## Install

- **Android:** open the link above in Chrome and tap **Install app** (or ⋮ → Add to Home screen).
- **Windows:** open the link in Chrome or Edge and click the install icon in the address bar.

## Files

| File | Purpose |
|---|---|
| `index.html` | Page layout and styles |
| `app.js` | All app logic (Web Crypto API, sync, backup) |
| `vendor/qrcode.js` | QR code generator for the 2FA setup (MIT, qrcode-generator 2.0.4) |
| `fonts/` | Self-hosted Manrope and JetBrains Mono (SIL Open Font License) |
| `manifest.json` | App name, icons and colours for installing |
| `sw.js` | Service worker for offline use |
| `icon-192.png`, `icon-512.png` | App icons |

## Disclaimer

A personal learning project. It has not had a professional security audit.
