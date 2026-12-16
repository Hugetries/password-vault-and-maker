# Password Vault and Maker

An encrypted password manager that runs in your browser and installs like an app on Android and Windows. Every password has its own AES-256 key, every key is locked by your master password, and there is no server: your data stays on your devices, plus an encrypted copy in a private repository on your own GitHub if you turn on sync.

**Open the app:** https://hugetries.github.io/password-vault-and-maker/

## Features

| | |
|---|---|
| **Accounts** | Sign in with **username + plain text + account key**. The plain text is easy to remember; the account key is a long random code you keep in a file or on paper, never on the phone. Several people can each have their own vault on one device. |
| **Vault** | Save a site, username, password and note for each account, so you always know which account a password is for. Search, copy, show, edit and delete. |
| **Make password** | Built into **Add password**: an easy plain text (like `gmail andrew`) plus your saved key always gives the same strong password. Entries made this way are tagged **Made from key**. |
| **Two-step login** | Optional. After the master password, enter a 6-digit code from Google Authenticator or another authenticator app. Comes with 8 one-time recovery codes. |
| **GitHub sync** | Keeps your phone and laptop the same through a **private repository** on your GitHub account. Only encrypted data is uploaded. |
| **Backup file** | Export an encrypted file and import it on any device. It only opens with your master password. |
| **Devices & sign-ins** | See which devices signed in to your account, when, their time zone and any failed sign-in attempts. Kick a device out and it's signed out the next time it syncs. Needs GitHub sync. |
| **Works offline** | Installable Progressive Web App with a service worker. |

## Getting started

1. Open the link above in **Chrome** and tap **Install app**. If that button doesn't show, use **⋮ → Add to Home screen**. On Windows, use Chrome or Edge and click the install icon in the address bar.
2. **Create account**: pick a username and a **plain text** you can remember (8+ characters, like `andrew swims at 7`). The app then shows your **account key** (8 groups of 4 letters and numbers). **Download the key file** or write it down, keep it somewhere only you can reach (Google Drive, USB stick, paper), tick *I saved my key* and continue.
3. **Signing in** needs all three: username, plain text and account key. Type the key or tap **Load key file**. The key is never saved on the device. **There is no reset**: lose the plain text or the key and nobody can open the account.
   *Updating from an earlier version?* Sign in with any username you like and your existing password (leave the key empty). Then go to **Sync & security → Change plain text and key** to get an account key.
4. Add your passwords with **Add password**, or tap **Generate** for a strong random one.
5. The phone's **Back** button closes panels and returns to Passwords. On Passwords, press Back twice to lock. Leaving the app also locks it.

### Make password
1. Once: **Sync & security → Make-password key → Generate new key**. The key is saved (encrypted) in your vault and synced.
2. **Add password** → fill in the site and username → under **Or make it from your key**, type a plain text, or tap **Site + username** to use those. The strong password is filled in for you.
3. The same plain text always gives the same password, on any device. Tap the key icon on an entry to see which plain text made it.

### Sync between phone and laptop
1. [Create a repository](https://github.com/new?name=vault-data&visibility=private) named **vault-data** and choose **Private**.
2. Create a [fine-grained token](https://github.com/settings/personal-access-tokens/new): pick an expiry, choose **Only select repositories → vault-data**, and set **Repository permissions → Contents → Read and write**.
3. **First device:** unlock → **Sync & security** tab → paste the token → **Connect and sync**.
4. **Other device:** on **Create account**, type the **same username**, tap **Other options → Sync from GitHub**, paste the same token, then sign in with your plain text and account key.

The app refuses to sync to a public repository and stops uploading if the repository is ever made public. If you used the older secret-gist sync, the app shows a link so you can delete the old gist.

The app syncs after every change, when you open it, and every minute while it's open.

### Two-step login
Unlock → **Sync & security** tab → **Turn on two-step login**. Then scan the QR code (or type the setup key), enter the 6-digit code, and **save the 8 recovery codes** somewhere safe. From then on, every unlock asks for a code, on all your synced devices.

## Security

| Protection | Details |
|---|---|
| Private storage | The synced copy lives in a **private repository** that can only be read with your token, and the token only works on that one repository. |
| Encryption | Each password has its own random **AES-256-GCM** key. The keys, sites, usernames and notes are encrypted with a key derived from the master password (**PBKDF2-SHA256, 600,000 rounds**). |
| Tamper-proof records | Each record is bound to its own id and timestamp. An old copy, a copy moved to another entry, or a delete that wasn't made with your key is rejected, even if it comes from your own GitHub gist. |
| No outside code | A strict Content-Security-Policy and self-hosted fonts mean the app talks only to GitHub's API. It won't run inside another site's frame (clickjacking protection). |
| Two-step login | TOTP (RFC 6238). Each code works only once, and recovery codes are single-use. |
| Account key | A random 160-bit key is mixed with the username and plain text to make the vault key. It is shown once, never stored on the device, and needed at every sign-in, so a stolen phone or a copy of the GitHub data can't be opened with the plain text alone. |
| Accounts | Each account's data is stored under a hashed name, so the device never lists usernames. New accounts mix the username into the encryption key, so a copy of the data also needs the username. An unknown username takes as long to reject as a wrong password. |
| Plain sign-in screen | When locked, the app shows only **Sign in** (username, password and verification code). Every failure says just *Sign-in failed*, never whether the username, password or code was wrong, and the screen doesn't mention GitHub, backups or how the vault works. Anything typed is cleared if you leave the app. |
| Settings only inside the vault | **Sync & security** (sync, backup, two-step login, master password, wipe) only appears after you sign in. |
| Changing plain text and key | Only inside the unlocked vault. Needs the current plain text, the current key and your authenticator code; you get a new key. |
| Wrong guesses | After 3 wrong master passwords or codes, you wait 5 s, then longer each time, up to 5 minutes. |
| Less exposure | Locks **as soon as you leave the app** and after 5 minutes without use. Shown passwords hide after 20 s and the clipboard clears 30 s after a copy. |
| Kicking out devices | A kick is a record encrypted with your vault key, so nobody without your key can forge one. The kicked device removes the account from itself on its next sync. Also change your plain text and key if the device may be in the wrong hands. |
| Your devices | Master and entry passwords are never offered to the browser's password saver. **Remove this account from this device** deletes one account and leaves the others. |

Two rounds of VAPT found 10 weaknesses, and all are fixed. The details are in [SECURITY-REPORT.md](SECURITY-REPORT.md).

**Know the limits:**
- **Two-step login is enforced by the app, not by the encryption.** It stops someone who knows your master password from opening the vault in the app, but not someone who also has a copy of your encrypted data.
- **Anyone with your GitHub token can delete the repository file,** though they can't read or quietly change it. Keep the token private and keep a backup file.
- **Every project you publish on `hugetries.github.io` shares this app's browser storage,** so only publish code you trust there.

## Tests

221 automated checks in [`tests/`](tests/), run with Playwright against a mocked GitHub API:

| Suite | Checks | What it covers |
|---|---|---|
| `qa.py` | 48 | Everyday use on two devices: vault, make password, sync, backup, lock, master password change, wipe |
| `account_key.py` | 30 | Plain text + account key: key screen, key never stored, key file, wrong/missing key, change plain text and key, synced device needs the key |
| `devices.py` | 17 | Devices & sign-ins list, failed-attempt warnings, kick out, forged kick ignored, details encrypted |
| `accounts.py` | 22 | Accounts: separate vaults, no username leaks, same error and timing for unknown usernames, username bound into the key, per-account sync, removing one account |
| `make_in_vault.py` | 27 | Make password inside Add/Edit, site + username, Made-from-key tag, settings only inside the unlocked vault, phone Back button, phone layout |
| `repo_sync.py` | 21 | Private repository sync: public repos refused, conflicts, new device, old-gist notice, protected master password change |
| `twostep.py` | 26 | Two-step login (codes checked against pyotp, QR code decoded with OpenCV) |
| `vapt.py` | 13 | Round 1 attacks: XSS, clickjacking, malicious backups, fake password change, token leaks |
| `vapt_round2.py` | 6 | Round 2 attacks: rollback, record swap, unsigned delete, recovery-code replay, 2FA-off replay, code reuse |
| `upgrade_from_previous.py` | 11 | A vault made with an earlier version opens, becomes an account on first sign-in, and upgrades safely |

## Files

| File | Purpose |
|---|---|
| `index.html` | Page layout and styles |
| `app.js` | All app logic (Web Crypto API, private-repo sync, backup, two-step login) |
| `sw.js` | Service worker for offline use |
| `manifest.json` | App name, icons and colours for installing |
| `vendor/qrcode.js` | QR code generator for two-step setup (qrcode-generator 2.0.4, MIT) |
| `fonts/` | Self-hosted Manrope and JetBrains Mono (SIL Open Font License) |
| `icon-192.png`, `icon-512.png` | App icons |
| `SECURITY-REPORT.md` | VAPT report |
| `tests/` | Automated test and attack suites |

## Disclaimer

A personal learning project by a cybersecurity student. It has been self-tested but has not had an independent professional security audit.
