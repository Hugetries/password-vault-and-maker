# Tests

Needs Python and Playwright: `pip install playwright && playwright install chromium`.

- `python tests/qa.py`: functional regression (47 checks, two simulated devices, mocked GitHub)
- `python tests/vapt.py`: security attack suite (13 cases)
- `python tests/twostep.py`: two-step login (23 checks; codes checked against pyotp, QR decoded with OpenCV). Needs `pip install pyotp opencv-python numpy`
