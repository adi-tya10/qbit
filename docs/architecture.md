# Phase 1 • Buzzerly

A single origin serves the Vite build, REST and native WebSockets. Phones have no admin credentials. Django Channels authenticates each socket against either the admin session cookie and game owner or a random per-game player token. SQLite in WAL mode stores immutable quiz snapshots, state and millisecond deadlines, players, one row per submitted answer and results derived from those records. The Django process keeps short-lived IP counters in local memory and wakes the game loop through a thread-safe join queue. Persistent state wins on reconnect. No correctness, question text, image, marks or option labels travel to phones during play.

## Files

- api/models.py, api/views.py, api/live.py and api/reports.py implement persistence, HTTP, game rules and analytics.
- web/src contains React entry, host tools, live screens and shared visuals. The launcher uses the included web/dist build. web/public holds audio.
- tests contains schema, HTTP, socket, browser and load checks. Paths below are relative to app/ unless stated otherwise.

## Protocol

Connect to /ws/{game UUID}. First send {"type":"host"} with admin cookie or {"type":"player","token":"..."} within five seconds. Only the host may send {"type":"lock","locked":true}, {"type":"remove","player":7}, {"type":"start"}, {"type":"board","idx":0}, {"type":"next","idx":0} or {"type":"cancel"} in the appropriate phase. Phones send {"type":"answer","idx":0,"choice":1}. All indices are zero-based. Either peer may send {"type":"ping","at":123}.

Server frames are state (full role-specific replacement), ack (locked choice), error (message) and pong (echo and server clock). State has phase, idx, count, size, started, deadline and now in Unix ms where applicable. Hosts get roster in lobby, prompt and answer counts during questions, key and distribution on reveal. Players get their own choice and, after close, result and standing. Board and podium include leaders. Use a fresh snapshot after reconnect. Repeated answer submissions cannot replace the committed choice.

## State transitions

Lobby → countdown → question → reveal → board → question (repeat) or podium. Lobby cancellation releases the PIN. The server closes on deadline or a full set of answers. A short IMMEDIATE transaction serializes host transitions with joins and answer writes. Deadline recovery runs independently of connected clients. Invalid phase and stale question commands fail. The client interpolates time for display only.

## SQLite model map

Django migrations are in api/migrations/0001_initial.py. Session and user tables come from django.contrib.sessions and django.contrib.auth.

| Table | Keys and stored fields | Invariant |
|---|---|---|
| api_quiz | id, owner, body, version, updated | Optimistic version check on PUT |
| api_image | UUID, owner, re-encoded JPEG bytes | Host-owned, referenced by image ID |
| api_game | UUID, owner, PIN, quiz snapshot, created, phase, locked, idx, started, deadline | Unique active PIN. Only countdown and question carry deadlines |
| api_player | id, game, name, normalized, avatar, token_hash | Unique normalized name per game and unique token digest |
| api_answer | id, player, idx, choice, correct, cents, ms | One response per player and question |

The immutable JSON snapshot preserves question order, text, image references, marks, limits, options, keys and scoring policy after edits to the source quiz. Reports recompute standings deterministically from persisted answers. A missing row means unanswered. Elapsed time is based on the server's receive timestamp. At equal totals and time, player ID stabilizes ordering.

## Transaction and recovery model

The asynchronous service timestamps input, batches per room and commits answers in one SQLite transaction. Acknowledgement follows commit. The worker rechecks phase, question number, membership, deadline and duplicates. React can lock the tap optimistically and resumes from the server snapshot. A client cannot supply its score or response time. Leaderboard deltas compare this cumulative ranking to the previous one.

An in-process queue carries committed joins from request threads to the event loop. Rate limits reset on server restart. A three-second reconciliation sweep recovers missed lobby messages. The socket registry and answer queues are process-local, so the deployment uses exactly one worker. Each broadcast has a different allowlist for host and phone. The queue drops older pending snapshots for slow sockets. A restart recovers committed answers. A tap that never received an acknowledgement may need resubmission before the server deadline.

## HTTP routes

| Method | Route | Access |
|---|---|---|
| GET | /api/health | Public service check |
| GET, POST, DELETE | /api/account | CSRF bootstrap, login and logout |
| GET, POST | /api/quizzes | Owner library and creation. Duplicate by posting a copy |
| GET, PUT, DELETE | /api/quizzes/{id} | Owner read, versioned save, delete |
| POST, GET | /api/images and /api/images/{uuid} | Owner upload and read |
| GET, POST | /api/games | Owner history and host launch |
| POST | /api/join | Public PIN, name and zero-based avatar |
| GET | /api/reports/{uuid} and /api/reports/{uuid}/csv | Owner of a finished game |

Unsafe HTTP methods require Django CSRF. Get /api/account first, keep the cookies, send the returned csrf token as X-CSRFToken and replace it after login. The socket authenticates through its first frame. Close codes 4400, 4403 and 4408 indicate invalid or excessive input, rejected identity and a handshake timeout respectively.

## Phase-by-phase test checklist

Use the commands in development.md from app/. The combined runner starts an isolated local server, creates a temporary admin and uses disposable databases. The browser and socket scripts can also run individually against a test server when ADMIN_PASSWORD is set.

| Phase | Complete implementation paths | Verification |
|---|---|---|
| 1. Architecture | api/settings.py, api/models.py, api/asgi.py, api/migrations/, api/urls.py | `python manage.py test api.test_schema` checks uniqueness and per-IP rate limiting |
| 2. Studio | api/views.py, api/management/commands/, web/src/Studio.tsx, web/src/shared.tsx | `python manage.py test api.test_editor` checks auth, images, validation, version conflicts, ownership and CRUD |
| 3. Lobby | api/lobby.py, api/live.py, web/src/main.tsx, web/src/Avatar.tsx, web/src/Live.tsx | `python manage.py test api.test_lobby` checks names, locks and limits. `python tests/browser.py` scans the rendered QR and checks both screens |
| 4. Rounds | api/game.py, web/src/Round.tsx | `python manage.py test api.test_game` checks exact time boundaries, scoring, invalid IDs and hidden keys. `python tests/socket_edges.py` checks removal, duplicate taps, timeout, rejoin, bad origin and logout |
| 5. Results | api/reports.py, web/src/Finale.tsx, web/src/Reports.tsx | `python manage.py test api.test_reports` checks report ownership, CSV, missed answers and distribution. The browser test reaches the podium |
| 6. Release | web/src/style.css, web/public/assets/lobby.mp3, ../Start.py, ../Start.bat, start.py, tests/ | `python tests/qa.py` includes restart, browser, timing, 50, 150 and 200 players. Rehearse physical devices separately |

## Design research

Official guides informed the individual host-led session sequence, scoring options, lobby controls and report layout. Buzzerly uses a custom countdown, one pick among accepted choices and fixed marks by default. Team play, playlists and self-paced assignments are outside this release.

- [Creator](https://support.kahoot.com/hc/en-us/articles/115002884788-How-to-make-a-kahoot)
- [Hosting and rejoining](https://support.kahoot.com/hc/en-us/articles/360039422694-How-to-host-a-live-kahoot)
- [Joining](https://support.kahoot.com/hc/en-us/articles/360039890713-Kahoot-join-How-to-join-a-Kahoot-game)
- [Live settings](https://support.kahoot.com/hc/en-us/articles/115016055107-Live-game-settings)
- [Round results](https://support.kahoot.com/hc/en-us/articles/360039900153-Tips-for-hosting-a-live-game)
- [Scoring](https://support.kahoot.com/hc/en-us/articles/115002303908-How-points-work)
- [Reports](https://support.kahoot.com/hc/en-us/articles/360035063054-Kahoot-quiz-reports)

A dedicated thread owns the SQLite connection used for room snapshots, deadlines and answer batches. Host controls and initial socket authorization use Django's connection cleanup. Each broadcast freezes recipients before the database read to avoid checking a just-joined player against a stale roster. The loop wakes on a pending answer and gathers simultaneous taps for 4 ms. Active timer checks run at most 15 ms apart plus processing time. When the worker has no attached sockets, it checks deadlines every 50 ms plus processing time.

## Capacity

One live room accepts up to 200 participants plus the host. The join handler holds an IMMEDIATE SQLite transaction around the roster count and insert. The limit therefore applies even when several phones compete for the last seat. Full lobbies return HTTP 409 for additional names. A reconnect reuses its existing player ID. The room stays full if a phone temporarily disconnects. Host removal releases a seat before the game starts. For a full class, run one game at a time on the host laptop.
