# Tests

Needs Python and Playwright: `pip install playwright && playwright install chromium`.

- `python tests/qa.py`: functional regression (47 checks, two simulated devices, mocked GitHub)
- `python tests/vapt.py`: security attack suite (13 cases)
