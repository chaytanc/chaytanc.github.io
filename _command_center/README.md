# Command center

`/command-center/` is a static page whose contents are encrypted (PBKDF2-SHA256 + AES-GCM) and decrypted in the browser.

To update: edit your plaintext content file (kept outside this repo), then run
`CC_PASSWORD='...' node _command_center/encrypt.mjs path/to/content.json` and commit `command-center/data.json`.

The repo is public: never commit the plaintext or the password.

## Public data

The numbers and headlines are not secret. `.github/workflows/command-center.yml` runs `fetch.py` every six hours and writes `metrics.json` and `state.json` to the `command-data` branch, which the page reads.

- `searches.json`: the headline searches for each trend.
- `outlets.json`: the hand-set outlet ratings.

Adding a trend takes an entry in `searches.json`, any new series in `fetch.py`, and the trend's name, question and charts in the encrypted content, under the same key.

- `trending` in `metrics.json` and `headlines.json`: rising US searches (Google Trends RSS) and the most read English Wikipedia articles (Wikimedia page view API), shown under Mood and culture.

## Hand-entered numbers and signs of change

- `BY_HAND` in `fetch.py` holds figures with no free feed. Add a row when the publisher releases a new one.
- "Signs of change" live in the encrypted content, per trend: a number crossing a line, or a headline matching a pattern.
- Maps: `MAPS` in `fetch.py` lists each one; shapes are in `command-center/maps.json` (from the us-atlas and world-atlas packages).
- Keys in `searches.json` starting with `q_` belong to the My questions tab, not to a trend.

The smart filter's headlines alone are also written to `headlines.json` on the `command-data` branch:
https://raw.githubusercontent.com/chaytanc/chaytanc.github.io/command-data/headlines.json
