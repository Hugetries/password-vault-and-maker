# Tests

Install: `pip install playwright pyotp opencv-python numpy && playwright install chromium`

Run from the repository root (each suite starts its own local web server; `ghmock.py` plays GitHub). Set `CHROME=/path/to/chrome` to use your own Chrome:

| Command | Checks | Notes |
|---|---|---|
| `python tests/qa.py` | 48 | Everyday use on two simulated devices |
| `python tests/account_key.py` | 30 | Plain text + account key sign-in |
| `python tests/accounts.py` | 22 | On-device accounts |
| `python tests/devices.py` | 17 | Devices & sign-ins, kick out |
| `python tests/make_in_vault.py` | 27 | Make password inside Add/Edit |
| `python tests/repo_sync.py` | 21 | Private-repository sync and protected master-password change. Takes a minute or two |
| `python tests/twostep.py` | 26 | Two-step login. Takes a few minutes, because each 6-digit code can only be used once and the test waits for new ones |
| `python tests/vapt.py` | 13 | Round 1 attack suite |
| `python tests/vapt_round2.py` | 6 | Round 2 attack suite (rollback, swap, replay, code reuse). Takes a few minutes |
| `python tests/upgrade_from_previous.py` | 11 | Upgrade from release b3d39ed. Needs git |

`PASS`/`SAFE` means the check held; `FAIL`/`VULN` means it didn't.
