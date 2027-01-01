# Developer notes

The normal Windows entry is Start.bat. The equivalent command on Linux or macOS is `python3.12 Start.py` from the extracted directory. You can use `python3.12 Start.py local` or `python3.12 Start.py wifi` to skip the menu. Add `--no-browser` on a headless machine. The first setup creates a virtual environment in app/.venv, then runs migrations, creates admin and imports a C quiz into data/db.sqlite3. The web build ships with the app. Node is only needed when changing frontend source.

## Password reset

Stop the server. From the extracted folder, run these commands in Windows PowerShell. The reset changes the SQLite account. The initial password file remains unchanged and can be removed once the password is rotated.

```powershell
$env:DATA_DIR = (Resolve-Path .\data).Path
.\app\.venv\Scripts\python.exe .\app\manage.py changepassword admin
```

On Linux or macOS run `DATA_DIR="$PWD/data" app/.venv/bin/python app/manage.py changepassword admin`.

## Storage and recovery

Keep the data directory private. To move to a new computer, stop Buzzerly, copy the entire data directory into a fresh extract and run Start.bat. Do not copy .venv. The data directory holds the app key, initial login details, SQLite database and any related journal files. The initial password is generated locally. Questions and results survive a reboot. Rejoin requires the same browser, saved play URL and origin. Changing the host's Wi-Fi address can prevent token recovery. Keep the laptop awake and retain its address for the entire session.

This edition has one worker for Django HTTP and Channels WebSockets. The IP counters and join notification queue are local to that worker. No additional daemon is required. Never run multiple instances against the same data directory. Use the private local network for practice and verify the actual network before a live event. Public hosting requires a separate HTTPS deployment with proxy configuration and an access review.

## Reproduce checks

The Python and browser tests are separate from the normal launcher. The combined suite uses temporary data and requires port 8080 to be free. Run these commands from app/ with Python 3.12 on Linux.

```sh
python3.12 -m venv .qa
. .qa/bin/activate
python -m pip install -r requirements-test.txt
python -m playwright install --with-deps chromium
python tests/qa.py
```

Use CHROMIUM to specify an existing Chromium binary if required. The runner emits result JSON and temporary browser screenshots under app/data. This directory is separate from the main data directory. For an individual Django test, set a test-only SECRET_KEY before running manage.py. The app does not store test credentials in the distributed ZIP.

For UI edits, use Node 24, run `npm ci` then `npm run build` inside app/web and restart the launcher. The vite development server proxies the API and WebSocket endpoints to local port 8080.

## Defaults

Time defaults to 15 seconds per question. Full marks are awarded for a correct answer. The speed option multiplies marks by one minus half the fraction of time elapsed, rounded to hundredths. Incorrect and unanswered responses score zero. Ties use lower cumulative time over submitted answers, then join order. The basic name filter can be extended with BLOCK_WORDS as a comma-separated environment variable. Host removal remains available in the lobby.
