# VAPT report – Password Vault and Maker

**Date:** 16 December 2026  **Target:** `index.html`, `app.js`, `sw.js`  **Type:** grey-box, self-assessment, two rounds

## Summary

**Round 1** (after commit 6f6fce6):
Six weaknesses were found. One was **High**: someone holding the GitHub sync token could make a device throw away its own vault and lock its owner out. All six are fixed. A re-test of 13 attack cases came back clean, and a 47-check functional regression suite still passes.

| ID | Finding | Severity | Status |
|---|---|---|---|
| V-01 | Fake "master password changed" in the gist replaces the local vault and locks the owner out | High | Fixed |
| V-02 | Clickjacking: the app works inside another site's iframe | Medium | Fixed |
| V-03 | Browser offered to save the master password and entry passwords | Medium | Fixed |
| V-04 | Future-dated delete marker in a backup or gist kills an entry for good | Medium | Fixed |
| V-05 | Imports and gist data accepted unknown keys and malformed vault records | Low | Fixed |
| V-06 | No size limit on imported backups or gist content (memory DoS) | Low | Fixed |
| I-01 | All projects on `hugetries.github.io` share one origin and localStorage | Info | Accepted, see notes |
| I-02 | `style-src 'unsafe-inline'` in the CSP | Info | Accepted |
| I-03 | A token holder can still delete or roll back the gist copy | Info | Mitigated, see round 2 |

## Scope and method

- **In scope:** the client app, local storage, backup import/export, and GitHub Gist sync.
- **Out of scope:** GitHub's own infrastructure.
- **Tools:** Chrome driven by Playwright, a mocked GitHub API that plays the attacker, and a manual code review.
- **Attacker models:**
  1. A malicious website trying to frame the app.
  2. Someone who stole the GitHub token, so they can read and write the gist but don't know the master password.
  3. Someone who hands the user a crafted backup file.
  4. Another page on the same origin.

## Findings

### V-01 Fake password change wipes the local vault (High)
**Attack:** with the token, the attacker rewrote the gist's `vault` record with a new salt, `prev` set to the victim's salt, and a far-future `t`. On the next sync, the device treated this as a real master-password change. It replaced its local store with the attacker's data and locked, and the owner's real password no longer worked. The result is loss of local data, plus a way to trick the owner into typing their master password against the attacker's vault.
**Fix:** a remote password change is no longer applied until the user proves it by unlocking with the **new** password. Until then the remote copy is held in memory only, and the device's own vault stays untouched. If the user's existing password still opens the device, it unlocks normally and sync is **paused** with a warning. Before the app ever replaces local data, it saves a copy of the previous store (`pwvault-prev-v1`).
**Re-test:** the local vault was kept, and the owner unlocked normally.

### V-02 Clickjacking (Medium)
**Attack:** an attacker page loaded the app in an `<iframe>`, and it was fully usable. GitHub Pages can't send `X-Frame-Options`, and the CSP `frame-ancestors` directive is ignored when it's set in a meta tag.
**Fix:** the page body is hidden by default and only shown after a check that the app is not inside a frame (`top === self`).
**Re-test:** the framed copy shows nothing.

### V-03 Browser saving secrets (Medium)
**Issue:** the password fields had `autocomplete="current-password"` / `"new-password"`. That invited Chrome to save the **master password** into the Google password manager, outside the vault.
**Fix:** every secret field now uses `autocomplete="off"`.

### V-04 Permanent delete via future timestamp (Medium)
**Attack:** a backup or gist with `{"del":true,"t":9e15}` for an entry wins every later merge, so the entry can never be restored or edited.
**Fix:** every timestamp coming in from storage, backups or GitHub is clamped to at most 5 minutes in the future.

### V-05 Unvalidated input (Low)
**Issue:** imported and synced data accepted any keys (`zzz`, `constructor`) and vault records with an invalid salt or iteration count, which could lock the user out. Prototype pollution was attempted (`__proto__`) and **did not work**.
**Fix:** a strict schema check, `sanitize()`, now runs on everything the app loads. It only allows the ids `vault`, `mkkey` and `e-…`, requires base64url ciphertext fields within size limits, and requires a salt of 16+ bytes and an iteration count between 100,000 and 10,000,000.

### V-06 Oversized input (Low)
**Fix:** backups and gist content over 5 MB are refused.

## Checks that passed

- **Stored XSS:** payloads in the site, username, note, password and search fields did not run. All data is written with `textContent`, and the only `innerHTML` use is for static icons.
- **Token handling:** the token is sent only to `api.github.com` and is never stored in plain text. Gist raw content is fetched without the token.
- **Storage:** localStorage contains no readable sites, usernames, passwords, keys or tokens.
- **Gist contents:** only ciphertext.
- **No third-party requests:** fonts are self-hosted, and the CSP has `default-src 'none'`.
- **Locking:** wrong master passwords are throttled after 3 tries. The vault locks as soon as the app is left (`visibilitychange` / `pagehide`). Shown passwords hide after 20 seconds and the clipboard is cleared after 30 seconds.

## Notes on accepted risks

- **I-01 Shared origin:** every GitHub Pages project of this account runs on `hugetries.github.io`, so all of them can read and change this app's localStorage. The data is encrypted, but another project could delete or corrupt it. Only publish trusted code under this account, or move the app to its own domain.
- **I-02 Inline styles:** inline `<style>` is allowed for layout. No user content is ever inserted as HTML, so CSS injection has no entry point.
- **I-03 Gist integrity:** a token holder can't read anything, but they can still delete the gist or roll it back. Keep the token private, give it an expiry date, and keep an exported backup.

## Reproduce

The attack suite (`vapt.py`) and the regression suite (`qa4.py`) run in Playwright against a mocked GitHub API.

## Addendum – two-step login (TOTP)

Added later the same day: a TOTP second step (RFC 6238, SHA-1, 6 digits, 30 seconds, ±1 step allowed) with 8 single-use recovery codes.

- **How it's stored:** the secret and the recovery-code hashes (SHA-256) are encrypted with the vault key and synced like any other record.
- **Tested:** 23 checks. Codes were verified against an independent implementation (pyotp), and the QR code was decoded with OpenCV. The checks also covered:
  - wrong-code throttling;
  - single-use recovery codes;
  - the code step on a newly synced device;
  - leaving the app during the code step.
- **Attacks blocked:**
  - **Forged "2FA off" through the gist:** a token holder cannot turn two-step login off. Turning it off needs a proof encrypted with the vault key, and records without that proof are ignored.
  - **Forged secret through the gist:** a token holder cannot swap in their own secret either. A record that doesn't decrypt with the vault key is ignored.

**Limitation (by design):** this vault has no server, so the second step is enforced by the app rather than by the encryption. It stops someone who knows the master password from opening the vault **in the app** without your phone, for example someone who saw you type it. It does **not** stop someone who has both the master password and a copy of the encrypted data, such as the gist, from decrypting it offline. A long, unique master password is still the main protection.

## Round 2 – record integrity and two-step login

**Date:** 16 December 2026, after commit b3d39ed.  **Focus:** what someone holding the GitHub token can do with *old but genuine* encrypted records (the gist keeps a revision history), and whether one-time codes can be reused.

| ID | Finding | Severity | Status |
|---|---|---|---|
| V-07 | Rollback: an old copy of a password, re-dated, replaced the current one | Medium | Fixed |
| V-08 | Swap: an entry's encrypted record copied under another entry's id was accepted | Medium | Fixed |
| V-09 | Replayed old 2FA record restored **revoked recovery codes** | Medium | Fixed |
| V-10 | Replayed old "2FA off" record switched two-step login off again | Medium | Fixed |
| V-11 | A delete record with no proof deleted entries on every device | Low | Fixed |
| V-12 | A 6-digit code could be used again within its 30-second window | Low | Fixed |

**Root cause (V-07 to V-11):** the record's timestamp and id sat **outside** the encryption. An attacker couldn't read or forge contents, but they could take any genuine ciphertext from the gist history, give it a newer timestamp or another id, and it won the sync merge.

**Fixes:**
- **Record binding:** every record is now encrypted with AES-GCM *additional authenticated data* = `id|timestamp`. Change the id or the time and decryption fails.
- **Integrity check on sync:** every record that arrives from GitHub and differs from the local copy is decrypted and checked first. Failures are ignored, and the user gets a notice ("Ignored N records … failed the integrity check").
- **Signed deletes:** a delete now carries a proof (`"del"` encrypted and bound to `id|timestamp`). Deletes without a valid proof are rejected.
- **One-time codes:** each accepted 6-digit code's time step is remembered, and the same or an older step is refused.
- **Migration:** vaults from the previous version are re-encrypted into the bound format the first time they're unlocked, and marked with a new check value (`vault-ok-v2`). From then on, unbound records are always refused. An upgrade test confirms that entries, the make-password key, two-step login and recovery codes all survive.

**Re-test:** all 6 attacks failed. The full regression came back clean, 98 checks in total: 47 functional, 23 two-step, 13 round-1 attacks, 6 round-2 attacks and 9 upgrade checks.

**Also found during the re-test:** the new check value broke **Change master password** for new vaults (it rejected the correct current password). The functional suite caught it, and it was fixed before release.

**Remaining limits:**
- **Deleting the gist:** a token holder can still delete the whole gist or stop sync. Devices keep their own copy, and backups remain the safety net.
- **Clock differences:** timestamps more than 5 minutes in the future are rejected, so a device whose clock is far ahead may have its changes ignored. Phones set the time automatically.
- **Android clipboard history:** Gboard's clipboard history may keep copied passwords. The app can't control that, so turn the history off in Gboard settings if it matters to you.

## Round 3 – storage and account changes

**Date:** 16 December 2026, after commit 90e414d.  **Focus:** who can get hold of the encrypted copy, and how hard it is to take over the vault from an unlocked device.

| ID | Finding | Severity | Status |
|---|---|---|---|
| V-13 | The synced copy lived in a *secret gist*, which anyone with its link can download without logging in. That gave an attacker the "encrypted copy" half of an offline password-guessing attack. | Medium | Fixed |
| V-14 | **Change master password** needed only the current master password, even with two-step login on. Someone who saw the master password and picked up an unlocked device could lock the owner out. | Medium | Fixed |

**Fixes:**
- **V-13:** sync now uses one file in a **private repository**. It is read and written through the GitHub Contents API with a fine-grained token limited to that repository (Contents: read and write). The app checks the repository is private on every sync. It refuses to connect to a public one and pauses uploads if the repository is made public later. Concurrent writes from two devices are detected (HTTP 409), merged and retried. Users of the old gist sync see a notice linking to the old gist so they can delete it.
- **V-14:** the master-password card is only shown inside an unlocked vault. When two-step login is on, the change also needs a valid authenticator code or recovery code, and nothing is changed if the code is wrong.

**Also changed:** Make password moved into the Add/Edit panel, so every made password is stored with its site and username. The plain text and length are kept inside the encrypted entry, and the entry is tagged *Made from key*.

**Re-test:** 138 checks pass in total:
- 47 functional;
- 23 two-step;
- 13 round-1 attacks;
- 6 round-2 attacks;
- 9 upgrade;
- 21 private-repository and master-password checks;
- 19 make-password checks.

## Round 4 – what the lock screen gives away

| ID | Finding | Severity | Status |
|---|---|---|---|
| V-15 | The lock screen confirmed a correct master password before asking for the 6-digit code ("Master password accepted. One more step"). Someone guessing passwords could tell when they had found the right one. | Medium | Fixed |
| V-16 | Different errors for a wrong password and a wrong code, and wording that described the setup (vault, master password, two-step, GitHub, backups) | Low | Fixed |
| V-17 | Text typed on the lock screen stayed there after leaving the app | Low | Fixed |

**Fixes:**
- **V-15:** sign-in is now one form. When two-step login is on, the password and the verification code are entered together and checked together.
- **V-16:** any failure shows the same message: "Sign-in failed. Check your details and try again." The lock screen is titled **Sign in** and mentions nothing else. Sync from GitHub and Restore backup are now under **Other options**, which only appears on a device that has no vault yet.
- **V-17:** leaving the app clears the sign-in form.

**Note:** the app's code is public on GitHub, so how it works is not a secret. Its security rests on the master password, the code and the encryption, not on hiding the design. These changes stop the screen from helping someone who is guessing.

**Re-test:** 145 checks pass.

## Round 5 – on-device accounts

Sign-in is now **username + password** (+ verification code). Each account has its own vault, sync settings and one-time-code state on the device.

| Check | Result |
|---|---|
| Account storage is named by `SHA-256("pwvault-acct-v1|" + username)`, so storage keys and data never contain usernames | Pass |
| An unknown username gives the same message, and takes about the same time (a dummy key derivation is run), as a wrong password | Pass |
| One account's password does not open another account | Pass |
| New accounts derive the key from `username + "\n" + password`, so a copy of the data placed under another username does not open even with the right password | Pass |
| The slow-down after failed sign-ins is shared by all usernames, so cycling through usernames doesn't avoid it | Pass |
| Sync settings and tokens are per account | Pass |
| A vault from before accounts becomes an account on its first sign-in; the old storage keys are removed | Pass |

**Accepted:** creating an account with a username that already exists on the device is refused, so someone holding the device can test whether one exact username exists there. They still need the password, the code and the slow key derivation to get in.

**Re-test:** 169 checks pass.

## Round 6 – plain text + account key

Sign-in now needs **username + plain text + account key**. The account key is 160 random bits, shown once as `XXXX-XXXX-…`, offered as a download and never written to the device. New vault keys are derived from `username \n plain text \n key` with PBKDF2-SHA256 (600,000 rounds).

| Check | Result |
|---|---|
| Nothing is saved until the user confirms they stored the key; Cancel or leaving the app removes the key from the screen and creates nothing | Pass |
| The key never appears in device storage, after creating, after signing in, or after changing it | Pass |
| Missing key, wrong key, or old key after a change: all give the generic "Sign-in failed" | Pass |
| A synced copy downloaded to a new device opens only with plain text **and** key | Pass |
| Changing plain text and key needs the current plain text, current key and 2FA code; the old combination stops working | Pass |
| The key file contains the key but not the username | Pass |

**Effect:** the plain text can be easy to remember. Guessing it offline is no longer possible without the key, which can't be guessed (2^160 possibilities).

**Trade-off:** a lost key cannot be recovered. Accounts created before this change keep working with a password only until the user switches.

**Re-test:** 204 checks pass.

## Round 7 – devices & sign-ins

Each device writes one encrypted record per account when it signs in. It holds the browser and OS name, the time zone, first and last sign-in, the last 10 sign-in times, and failed sign-in attempts made on that device since its previous sign-in. Records travel through sync. A kick-out is an encrypted, id- and time-bound `x-<device>` record. A device that finds a valid kick record for itself removes the account (vault, sync settings, device id) and locks.

| Check | Result |
|---|---|
| Device names and time zones are not readable in the GitHub copy | Pass |
| Failed attempts on a device are reported after its next successful sign-in | Pass |
| A kicked device is signed out and the account is removed from it on its next sync; it can no longer sign in | Pass |
| A forged kick record (not encrypted with the vault key) is ignored | Pass |
| The current device can't kick itself; a kick needs two taps | Pass |
| **Remove this account from this device** also removes the device id (bug found and fixed in this round) | Pass |

**Limits:**
- **Location** is the device's time zone only. City or GPS location would need a third-party service or location permission.
- **Kicking needs the device to sync again.** A device that never comes online keeps its old copy, which still needs the plain text and key to open. Changing the plain text and key makes that copy useless with the new credentials.

**Re-test:** 221 checks pass.
