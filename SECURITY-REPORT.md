# VAPT report – Password Vault and Maker

**Date:** 16 December 2026  **Target:** `index.html`, `app.js`, `sw.js` (commit after 6f6fce6)  **Type:** grey-box, self-assessment

## Summary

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
| I-03 | A token holder can still delete or roll back the gist copy | Info | Mitigated |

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
