"""Start one Django ASGI process. The launcher also uses this in its local venv."""

import os
import secrets
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

import uvicorn

os.chdir(Path(__file__).resolve().parent)
data = Path(os.getenv("DATA_DIR", "data"))
data.mkdir(exist_ok=True, parents=True)


def secret(name, path):
    if os.getenv(name):
        return
    target = data / path
    if not target.exists():
        with open(
            os.open(target, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w"
        ) as f:
            f.write(secrets.token_urlsafe(48 if name == "SECRET_KEY" else 16) + "\n")
    os.environ[name] = target.read_text().strip()


def show_studio(address):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for _ in range(100):
        try:
            opener.open(address + "/api/health", timeout=1).close()
        except OSError:
            time.sleep(0.15)
            continue
        print("\nHost Studio    " + address + "/studio")
        print("Player link    " + address + "/")
        print("Keep this window open. Press Ctrl+C to stop.\n", flush=True)
        if os.getenv("BUZZ_OPEN") == "1":
            webbrowser.open(address + "/studio")
        return


def main():
    first = not (data / "bootstrapped").exists()
    secret("SECRET_KEY", "django-key")
    if first:
        secret("ADMIN_PASSWORD", "initial-password")
    commands = [["migrate", "--noinput", "--verbosity", "0"], ["bootstrap"]]
    if first and os.getenv("BUZZ_DEMO") == "1":
        commands.append(["demoquiz"])
    for cmd in commands:
        subprocess.run([sys.executable, "manage.py", *cmd], check=True)
    (data / "bootstrapped").touch()
    os.environ.pop("ADMIN_PASSWORD", None)
    bind = os.getenv("BIND") or ("0.0.0.0" if os.getenv("RENDER") else "127.0.0.1")
    port = int(os.getenv("PORT", "8000"))
    if os.getenv("BUZZ_LAUNCH") == "1":
        threading.Thread(
            target=show_studio, args=(f"http://{bind}:{port}",), daemon=True
        ).start()
    uvicorn.run(
        "api.asgi:application",
        host=bind,
        port=port,
        workers=1,
        backlog=2048,
        timeout_keep_alive=15,
        access_log=False,
        log_level="warning",
        ws="websockets-sansio",
        ws_per_message_deflate=False,
        ws_max_size=4096,
    )


if __name__ == "__main__":
    main()
