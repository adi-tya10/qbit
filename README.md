# Qbit

**Real-time live quizzes engineered for the room — not the account funnel.**

Qbit is a lightweight, production-ready live quiz platform built with **Django, Channels, Uvicorn, SQLite (WAL), and React**. A host creates a quiz, opens a lobby, and displays a QR code. Participants scan, enter a name, and answer on a full-screen 4-quadrant buzzer pad synchronized over WebSockets — with server-enforced locking, instant scoring, and a smooth Top 5 leaderboard after every round.

---

## Why Qbit Is Built Different

Most quiz platforms compete on feature checklists — animated mascots, cluttered dashboards, mandatory sign-ups, subscription walls, and heavy cloud infrastructure. Qbit takes the opposite approach. Its advantages are **architectural and experiential**, not cosmetic:

| Dimension | Typical Live Quiz Apps | Qbit |
|---|---|---|
| **Friction** | Accounts, emails, avatars, onboarding modals, cookies, upsells before round one | Open Studio, create, share QR, enter a name, play |
| **Operational footprint** | Requires Redis, Postgres, background workers, multi-service orchestration | **One single ASGI process** (`workers=1`) with SQLite in WAL mode — runs comfortably inside **512 MB RAM** |
| **Answer integrity** | Client-side timers or optimistic unlocks that let players double-tap or game latency | **Server-authoritative clocks and SQLite `IMMEDIATE` transactions** — every first tap (right or wrong) is permanently locked until the round timer ends |
| **Room focus (Host & Player)** | Busy chrome, ads, floating animations, competing alerts, text-heavy phone screens | Distraction-free projector stage (question + options always fit in one viewport with zero scroll) and a pure full-screen color+symbol buzzer pad on phones |
| **Fairness & clarity** | Early round-ending jumps or ambiguous feedback mid-round | Round stays open for the full timer; phones show a calm locked state, then minimal green/red + sound feedback and score when time expires |
| **Failure isolation** | One broken room state can stall a shared worker loop | Per-game expiration and broadcast isolation — one failing room never blocks active lobbies or WebSockets |
| **Deployability** | Vendor-locked or requires complex Docker/Compose setup | Ships with pre-built frontend assets, runs **offline on Windows** (Python 3.12 wheels bundled), or deploys to **Render Free Tier** in minutes |

---

## Core Flow

1. **Create** — Open `/studio`, add questions (2–4 options, optional image, custom marks & timer, optional speed bonus). Autosave is built in.
2. **Host** — Start a live session to generate a unique 6-digit PIN and scannable QR code.
3. **Join** — Participants scan the QR code, enter a name (no login, no avatar picker), and appear live in the lobby. Up to **200 concurrent players** per room.
4. **Play** — Host starts the round. The question and options remain pinned cleanly on the projector while phones show a full-screen 2×2 colored symbol pad (`Triangle`, `Diamond`, `Circle`, `Square`).
5. **Score & Rank** — Every answer locks immediately (whether correct or incorrect) with no early reveal. When the timer ends, phones show minimal **Correct / Incorrect** feedback with sound and updated score, while the host transitions smoothly to an animated **Top 5 leaderboard** for 5 seconds before advancing automatically.
6. **Report** — At final standings, view full question-level accuracy, player breakdowns, and export a formula-safe **CSV** report (`Qbit-<id>.csv`).

---

## Architecture

```text
Browser (Host Studio / Projector / Mobile Pad)
   │  HTTP (REST + pre-built static assets via WhiteNoise)
   │  WebSocket (/ws/<game-id>)
   ▼
Uvicorn (1 worker, asyncio event loop)
   ├── Django HTTP Views (CSRF, validation, reports, media)
   ├── Channels AsyncWebsocketConsumer (live room registry & broadcast)
   ├── Dedicated single-thread room DB executor (no lock thrashing)
   └── SQLite (WAL mode, IMMEDIATE transactions, strict CHECK constraints)
```

- **Backend:** Django 5.2, Channels 4.3, Uvicorn, WhiteNoise, Pillow
- **Frontend:** React 19, TypeScript, Vite, Framer Motion, Lucide Icons, `qrcode.react`
- **Database:** SQLite with `WAL` journaling and `IMMEDIATE` transactions (no Redis, no external DB daemon required)
- **Memory profile:** Designed to stay well inside **512 MB RAM** on free cloud instances (tested up to 200 concurrent players)

---

## Deploy on Render (Free 512 MB Tier)

This repository includes a ready-to-use [`render.yaml`](render.yaml) and [`Procfile`](Procfile).

### Option A — Blueprint Deploy (Recommended)
1. Sign in to [Render](https://render.com) and click **New + → Blueprint**.
2. Connect this repository (`adi-tya10/qbit`).
3. Review the configuration loaded from `render.yaml` and click **Apply**.

### Option B — Manual Web Service
| Setting | Value |
|---|---|
| **Runtime** | `Python 3` |
| **Build Command** | `pip install --no-cache-dir -r app/requirements.txt` |
| **Start Command** | `python app/start.py` |
| **Instance Type** | `Free` (0.1 CPU, 512 MB RAM) |
| **Health Check Path** | `/api/health` |

**Environment Variables:**
```env
PYTHON_VERSION=3.12.8
DATA_DIR=/tmp/buzzerly-data
HTTPS=1
BUZZ_DEMO=1
BUZZ_OPEN=0
BUZZ_LAUNCH=0
WEB_CONCURRENCY=1
PYTHONOPTIMIZE=1
PYTHONUNBUFFERED=1
```

`ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` automatically trust Render's `RENDER_EXTERNAL_HOSTNAME`.

> **Free-tier operational notes:**
> - Free Render services sleep after inactivity; open your URL ~2 minutes before a live event to warm it up.
> - `/tmp/buzzerly-data` is ephemeral across restarts/redeploys; export your **CSV report** after each session.
> - Keep `/studio` private when running without an authentication layer; share only the **QR code** or `/?pin=XXXXXX` link with participants.

---

## Run Locally

### Requirements
- **Python 3.12+** (Windows x64 Python 3.12 includes bundled offline wheels inside `app/windows/`)
- Node.js is **only** needed if modifying frontend source files (`app/web/src/`) — the production build is already committed in `app/web/dist/`

### Start Commands

**Windows:**
```powershell
.\Start.bat
```
Or run directly without the interactive menu:
```powershell
# Local laptop only (http://127.0.0.1:8000)
python Start.py local

# Trusted Wi-Fi / hotspot mode (QR code for phones)
python Start.py wifi

# Custom port if 8000 is occupied
python Start.py wifi --port 8090
```

**macOS / Linux:**
```sh
python3.12 Start.py local
python3.12 Start.py wifi
```

---

## Frontend Development

```sh
cd app/web
npm ci
npm run build
```

Restart the Python server after rebuilding so WhiteNoise indexes the updated hashed assets.

---

## Testing

Run the Django test suite (19 tests covering schema constraints, lobby capacity/locking, scoring, tie-breaking, validation, and CSV export):

```powershell
$env:DATA_DIR = (Resolve-Path .\data).Path
$env:SECRET_KEY = "test-only-key"
.\app\.venv\Scripts\python.exe .\app\manage.py test api
```

---

## Further Documentation

- [Architecture Notes](docs/architecture.md)
- [Development Guide](docs/development.md)
- [QA Results](docs/QA.md)
