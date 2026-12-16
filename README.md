# Password Vault and Maker

Encrypted password vault and password maker. Each password gets its own AES-256 key, locked by your master password. Works offline as an installable app on phone and laptop.

**Open the app:** https://hugetries.github.io/password-vault-and-maker/

## Features

- **Vault** – save site, username, password and a note. Search, copy, show, edit and delete.
- **Two layers of encryption** – every password is encrypted with its own random AES-256-GCM key, and every key is encrypted again with a key derived from your master password (PBKDF2-SHA256, 600,000 rounds).
- **Make password** – an easy plain text plus your saved key always produces the same strong password (PBKDF2-SHA256). Nothing to store per site.
- **Auto-lock** after 5 minutes idle, or 1 minute after the app goes to the background.
- **Encrypted backup** – export a file and restore it on another device. It only opens with your master password.
- **Installable and offline** – a Progressive Web App with a service worker.

## How data is stored

Everything stays on your device in the browser's local storage. Only encrypted data is stored; sites, usernames, notes and passwords are never saved in plain text, and nothing is sent to any server.

There is **no master password reset**. If you forget it, the vault cannot be opened. Export backups regularly, because clearing the browser's site data deletes the vault on that device.

## Install

- **Android:** open the link above in Chrome and tap **Install app** (or ⋮ → Add to Home screen).
- **Windows:** open the link in Chrome or Edge and click the install icon in the address bar.

## Files

| File | Purpose |
|---|---|
| `index.html` | The whole app (HTML, CSS, JavaScript, Web Crypto API) |
| `manifest.json` | App name, icons and colours for installing |
| `sw.js` | Service worker for offline use |
| `icon-192.png`, `icon-512.png` | App icons |

## Disclaimer

A personal learning project. It has not had a professional security audit.
