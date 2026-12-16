# Password Vault and Maker

An encrypted password manager that runs in your browser and installs like an app on Android and Windows. Every password has its own AES-256 key, every key is locked by your master password, and there is no server: your data stays on your devices, plus an encrypted copy on your own GitHub if you turn on sync.

**Open the app:** https://hugetries.github.io/password-vault-and-maker/

## Features

| | |
|---|---|
| **Vault** | Save a site, username, password and note for each account. Search, copy, show, edit and delete. |
| **Make password** | An easy plain text (like `gmail andrew`) plus your saved key always gives the same strong password. |
| **Two-step login** | Optional. After the master password, enter a 6-digit code from Google Authenticator or another authenticator app. Comes with 8 one-time recovery codes. |
| **GitHub sync** | Keeps your phone and laptop the same through a secret gist on your GitHub account. Only encrypted data is uploaded. |
| **Backup file** | Export an encrypted file and import it on any device. It only opens with your master password. |
| **Works offline** | Installable Progressive Web App with a service worker. |

## Getting started

1. Open the link above in **Chrome** and tap **Install app**. If that button doesn't show, use **⋮ → Add to Home screen**. On Windows, use Chrome or Edge and click the install icon in the address bar.
2. **Create your vault** with a master password of at least 12 characters. A phrase of 4 or more random words works well. **There is no reset**: if you forget it, nobody can open the vault.
3. Add your passwords with **Add password**, or tap **Generate** for a strong random one.

### Make password
Open **Make password** and press **Generate new key** once; the key is saved in your vault. After that, type a plain text for each site (`gmail andrew`, `shopee andrew` …) and copy the result. The same plain text gives the same password on every device.

### Sync between phone and laptop
1. Create a GitHub token at [github.com/settings/tokens/new](https://github.com/settings/tokens/new?scopes=gist&description=Password%20vault%20sync). Tick only **gist** and choose an expiry date.
2. **First device:** unlock → **Sync & security** → paste the token → **Connect and sync**.
3. **Other device:** on the **Create your vault** screen tap **Sync from GitHub**, paste the same token, then unlock with your master password.

The app syncs after every change, when you open it, and every minute while it's open.

### Two-step login
Unlock → **Sync & security** → **Turn on two-step login**. Then scan the QR code (or type the setup key), enter the 6-digit code, and **save the 8 recovery codes** somewhere safe. From then on, every unlock asks for a code, on all your synced devices.

## Security

| Protection | Details |
|---|---|
| Encryption | Each password has its own random **AES-256-GCM** key. The keys, sites, usernames and notes are encrypted with a key derived from the master password (**PBKDF2-SHA256, 600,000 rounds**). |
| Tamper-proof records | Each record is bound to its own id and timestamp. An old copy, a copy moved to another entry, or a delete that wasn't made with your key is rejected, even if it comes from your own GitHub gist. |
| No outside code | A strict Content-Security-Policy and self-hosted fonts mean the app talks only to GitHub's API. It won't run inside another site's frame (clickjacking protection). |
| Two-step login | TOTP (RFC 6238). Each code works only once, and recovery codes are single-use. |
| Wrong guesses | After 3 wrong master passwords or codes, you wait 5 s, then longer each time, up to 5 minutes. |
| Less exposure | Locks **as soon as you leave the app** and after 5 minutes without use. Shown passwords hide after 20 s and the clipboard clears 30 s after a copy. |
| Your devices | Master and entry passwords are never offered to the browser's password saver. **Wipe this device** removes everything from one device. |

Two rounds of VAPT found 10 weaknesses, and all are fixed. The details are in [SECURITY-REPORT.md](SECURITY-REPORT.md).

**Know the limits:**
- **Two-step login is enforced by the app, not by the encryption.** It stops someone who knows your master password from opening the vault in the app, but not someone who also has a copy of your encrypted data.
- **Anyone with your GitHub token can delete the gist,** though they can't read or quietly change it. Keep the token private and keep a backup file.
- **Every project you publish on `hugetries.github.io` shares this app's browser storage,** so only publish code you trust there.

## Tests

98 automated checks in [`tests/`](tests/), run with Playwright against a mocked GitHub API:

| Suite | Checks | What it covers |
|---|---|---|
| `qa.py` | 47 | Everyday use on two devices: vault, make password, sync, backup, lock, master password change, wipe |
| `twostep.py` | 23 | Two-step login (codes checked against pyotp, QR code decoded with OpenCV) |
| `vapt.py` | 13 | Round 1 attacks: XSS, clickjacking, malicious backups, fake password change, token leaks |
| `vapt_round2.py` | 6 | Round 2 attacks: rollback, record swap, unsigned delete, recovery-code replay, 2FA-off replay, code reuse |
| `upgrade_from_previous.py` | 9 | A vault made with the previous version still opens and upgrades safely |

## Files

| File | Purpose |
|---|---|
| `index.html` | Page layout and styles |
| `app.js` | All app logic (Web Crypto API, sync, backup, two-step login) |
| `sw.js` | Service worker for offline use |
| `manifest.json` | App name, icons and colours for installing |
| `vendor/qrcode.js` | QR code generator for two-step setup (qrcode-generator 2.0.4, MIT) |
| `fonts/` | Self-hosted Manrope and JetBrains Mono (SIL Open Font License) |
| `icon-192.png`, `icon-512.png` | App icons |
| `SECURITY-REPORT.md` | VAPT report |
| `tests/` | Automated test and attack suites |

## Disclaimer

A personal learning project by a cybersecurity student. It has been self-tested but has not had an independent professional security audit.
