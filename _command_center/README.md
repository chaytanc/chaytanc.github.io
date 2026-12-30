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
