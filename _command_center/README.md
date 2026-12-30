# Command center

`/command-center/` is a static page whose contents are encrypted (PBKDF2-SHA256 + AES-GCM) and decrypted in the browser.

To update: edit your plaintext content file (kept outside this repo), then run
`CC_PASSWORD='...' node _command_center/encrypt.mjs path/to/content.json` and commit `command-center/data.json`.

The repo is public: never commit the plaintext or the password.
