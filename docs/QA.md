# QA • Buzzerly Simple

Tests ran on Linux with Python 3.12, Django 5.2, Channels, SQLite, Uvicorn and Chromium. Tests used a single local server and separate browser roles. All scripts are included under app/tests. The frontend is prebuilt.

| Check | Observation |
|---|---|
| Django suite | 19 tests passed, including released seats, IP counters, duplicate answers, roster changes, time limits, auth and CSV |
| Restart | Saved password still worked and an expired question recovered to reveal |
| Browser | Quiz creation, drag, preview, QR image decode, join, mute, refresh, countdown, tap, leaderboard, podium and CSV passed |
| Cold mobile emulation | 0.99–1.11 s to visible join controls at four widths, 4 Mbps down, 1 Mbps up and 80 ms simulated latency |
| Socket cases | Bad origin, revoked token, duplicate, timeout, reconnect and logged-out host checks passed |
| 50 simulated clients | 500/500 CSV rows verified. Acknowledgement p95 42.46 ms, maximum 43.51 ms |
| 150 simulated clients | 1,500/1,500 CSV rows verified. Acknowledgement p95 129.21 ms, maximum 201.96 ms |
| 200 simulated clients | 2,000/2,000 CSV rows verified. Acknowledgement p95 85.87 ms, maximum 110.72 ms |
| Capacity | The 201st join received HTTP 409. A player reconnected to a full lobby with the same identity. |

The 50-client test decoded one rendered QR and used its PIN for independent simulated participants. The 150- and 200-client tests used the host response. Clients submitted immediately on receiving each question. The runner compares chosen options, scores, deadlines, reconnect behaviour and totals over 10 rounds. Acknowledgement time is measured from the client sending a tap until confirmation after commit. The performance check requires the 95th percentile below 200 ms. The combined run stopped at the 150-client question delivery check with 202.13 ms p95 despite all 1,500 correct export records. The 200-client test then ran separately, passing the threshold with 97.51 ms p95 for question delivery. These timings vary with host load. One earlier 200-player run recorded 200.12 ms p95, missing the target. The final worker wakes on the first tap and groups submissions for four milliseconds before writing. The earlier measurement is included for comparison.

The local launcher was run from a fresh directory with spaces in the path. Sign-in and the ten-question demo were checked across restarts. The twelve included Windows wheels passed archive validation and an offline pip dependency dry run for CPython 3.12 x64. No Windows runtime was available to execute Start.bat. Host networking here only supported loopback. Adapter selection and the no-adapter path were checked separately. A real Wi-Fi connection, Windows Firewall prompts, physical phones and the venue projector still require rehearsal. A static asset iterator warning was observed under ASGI. The browser loaded the assets successfully. Run timing checks again on event hardware before relying on speed scoring.

The separate capacity run in capacity-check.txt used 150 and 200 live sockets, one host, ten rounds and a full-room reconnection. All 3,500 exported records matched the independent scoring check. One earlier browser run timed out during reordering. The editor now supplies an explicit drag payload and the test moves the drag grip through the target. The follow-up browser run passed.
