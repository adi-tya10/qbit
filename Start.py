"""Local launcher. Only Python's standard library is needed to start setup."""

import argparse
import hashlib
import ipaddress
import os
import platform
import socket
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP = ROOT / "app"
DATA = ROOT / "data"
ENV = APP / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
NETWORKS = [
    ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
]


def can_bind(ip):
    # Hostname resolution can include obsolete VPN or disconnected adapters.
    try:
        with socket.socket() as probe:
            probe.bind((ip, 0))
            return True
    except OSError:
        return False


def lan_options():
    addresses = []
    # Consult the routing table without sending any packets.
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("192.0.2.1", 80))
            addresses.append(sock.getsockname()[0])
    except OSError:
        pass
    try:
        addresses.extend(
            x[4][0]
            for x in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
        )
    except OSError:
        pass
    return [
        x
        for x in dict.fromkeys(addresses)
        if any(ipaddress.ip_address(x) in network for network in NETWORKS)
        and can_bind(x)
    ]


def select_address(mode):
    if mode is None:
        print("\n  1   This laptop only\n  2   Play with phones on trusted Wi-Fi\n")
        while True:
            choice = input("Choose 1 or 2 [1]  ").strip() or "1"
            if choice in ("1", "2"):
                mode = "local" if choice == "1" else "wifi"
                break
    if mode == "local":
        return "127.0.0.1"
    ips = lan_options()
    if not ips:
        raise SystemExit(
            "No private Wi-Fi address found. Connect to Wi-Fi or a private hotspot and try again."
        )
    if len(ips) == 1:
        return ips[0]
    for i, addr in enumerate(ips, 1):
        print(i, addr)
    while True:
        pick = input("Select this computer's Wi-Fi address [1]  ").strip() or "1"
        if pick.isdecimal() and 1 <= int(pick) <= len(ips):
            return ips[int(pick) - 1]


def setup():
    req = APP / "requirements.txt"
    stamp = ENV / "buzzerly-ready"
    signature = hashlib.sha256(
        req.read_bytes()
        + str((sys.version_info[:2], platform.machine(), ROOT)).encode()
    ).hexdigest()
    if PYTHON.exists() and stamp.exists() and stamp.read_text() == signature:
        return
    print(
        "Setting up Buzzerly for this folder. This only runs on first launch.",
        flush=True,
    )
    venv.EnvBuilder(with_pip=True).create(ENV)
    offline = (
        sys.platform == "win32"
        and sys.version_info[:2] == (3, 12)
        and platform.machine().lower() in {"amd64", "x86_64"}
        and sys.maxsize > 2**32
    )
    flags = ["--no-index", "--find-links", str(APP / "windows")] if offline else []
    subprocess.run(
        [
            str(PYTHON),
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--quiet",
            *flags,
            "-r",
            str(req),
        ],
        check=True,
    )
    subprocess.run([str(PYTHON), "-m", "pip", "check"], check=True)
    stamp.write_text(signature)


def main():
    if sys.version_info < (3, 12):
        raise SystemExit("Install Python 3.12 (64-bit) and run again.")
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", nargs="?", choices=["local", "wifi"])
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.getenv("PORT", "8000")),
        help="Port to run Buzzerly on (default: 8000).",
    )
    args = parser.parse_args()
    if not (1 <= args.port <= 65535):
        raise SystemExit("Port must be between 1 and 65535.")
    port = args.port
    print("\n  BUZZERLY    Live Quiz")
    addr = select_address(args.mode)
    with socket.socket() as probe:
        try:
            if os.name != "nt":
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            probe.bind((addr, port))
        except OSError:
            raise SystemExit(
                f"Port {port} is unavailable. Close any process using it or pass --port <number>."
            )
    setup()
    DATA.mkdir(exist_ok=True)
    env = dict(
        os.environ,
        DATA_DIR=str(DATA),
        ALLOWED_HOSTS="localhost,127.0.0.1," + addr,
        BIND=addr,
        PORT=str(port),
        ADMIN_USER="admin",
        BUZZ_OPEN="0" if args.no_browser else "1",
        BUZZ_LAUNCH="1",
        BUZZ_DEMO="1",
        HTTPS="0",
        PYTHONUTF8="1",
        PYTHONUNBUFFERED="1",
    )
    for key in ("ADMIN_PASSWORD", "SECRET_KEY", "PYTHONHOME", "PYTHONPATH"):
        env.pop(key, None)
    cmd = [str(PYTHON), str(APP / "start.py")]
    if os.name == "nt":
        return subprocess.call(cmd, env=env, cwd=APP)
    os.execve(str(PYTHON), cmd, env)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
    except (OSError, subprocess.CalledProcessError) as e:
        print("Setup failed.", e)
        print("Use Python 3.12 x64. Other versions need internet for the first launch.")
        sys.exit(1)
