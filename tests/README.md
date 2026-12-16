# Tests

Install: `pip install playwright pyotp opencv-python numpy && playwright install chromium`

Run from the repository root (each suite starts its own local web server and mocks the GitHub API):

| Command | Checks | Notes |
|---|---|---|
| `python tests/qa.py` | 47 | Everyday use on two simulated devices |
| `python tests/twostep.py` | 23 | Two-step login. Takes a few minutes, because each 6-digit code can only be used once and the test waits for new ones |
| `python tests/vapt.py` | 13 | Round 1 attack suite |
| `python tests/vapt_round2.py` | 6 | Round 2 attack suite (rollback, swap, replay, code reuse). Takes a few minutes |
| `python tests/upgrade_from_previous.py` | 9 | Upgrade from release b3d39ed. Needs git |

`PASS`/`SAFE` means the check held; `FAIL`/`VULN` means it didn't.
