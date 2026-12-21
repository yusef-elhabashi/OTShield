# OTShield - Progress Log

Roadmap: the 14 phases of the original project brief. Newest session first.
For the current stopping point and restart commands, read [SESSION_HANDOFF.md](SESSION_HANDOFF.md).

## Phase status

| Phase | Scope | Status |
|---|---|---|
| 1 | Environment preparation | Completed |
| 2 | System design | Completed |
| 3 | Virtual OT lab | Completed |
| 4 | Zones, assets, conduits, topology | Completed |
| 5 | Policy engine | Completed |
| 6 | Policy Enforcement Gateway | Completed |
| 7 | Security analysis (15 checks) | Completed |
| 8 | Validation engine (14 scenarios) | Completed |
| 9 | Database, backup, reset | Completed |
| 10 | Dashboard (11 pages) | Completed |
| 11 | Markdown and PDF reporting | Completed |
| 12 | Testing and hardening | Completed |
| 13 | Final application execution | Completed |
| 14 | Portfolio and LinkedIn delivery | **Partially Completed**: all files built and machine-checked; final review and owner decisions open |

**Latest completed phase: 13. Current phase: 14.**

## Checkpoint - 2026-12-20

Project paused. No code, report or deliverable was changed; only this log and `SESSION_HANDOFF.md` were written.

| Check run on 2026-12-20 | Result |
|---|---|
| Full test suite, 17:13 | 92 of 92 passed, 0 failed, 0 skipped, 81 s |
| Acceptance test, 17:25, in a temporary copy so the demo database was not reset | 26 of 26 passed |
| Validation scenarios, same copy | 14 of 14 passed |
| Policy analysis, same copy | 4 findings on the baseline: 1 Medium, 2 Low, 1 Info |
| All 11 dashboard pages in headless Edge, same copy | No exceptions |
| `.\start.bat --no-browser` in the real folder, then `run.py --stop` | HTTP 200 after 9 s; all ports closed afterwards |
| Delivered video, fully decoded | 5400 frames, 180.00 s, 1920x1080, 30 fps |
| 33 copied files in `final_delivery/` compared with their sources | Identical |

These runs were not written to `reports/`. The reports there are still the runs of 2026-12-19, which match the
delivered files.

Open problems found: no automated test covers the video assembly fix, and `media/OTShield_Project_Demo.mp4` is an
unplayable leftover. Both are described in the handoff.

## Session 2 - 2026-12-19

State found at the start:

- `docs/PROGRESS_LOG.md` and `docs/SESSION_HANDOFF.md` did not exist. The checkpoint requested at the end of
  session 1 was interrupted before anything was written. This log was reconstructed from the files, logs, reports
  and the session 1 transcript.
- The folder is not a Git repository.
- Phases 1 to 13 were built. Phase 14 had stopped in the last step of `scripts/make_video.py`.
- Baseline test run before any change: 74 passed. (The stored report said 73; one test was added after it.)

Fixed:

| Problem | Cause | Change |
|---|---|---|
| Demo video never finished | FFmpeg 9.0.2 deadlocks when the narration mix and the subtitle burn-in share one filter graph. Each half alone finishes in seconds. | `make_video.py` now encodes audio and video separately, then muxes. Every FFmpeg call has a timeout. `--assemble-only` repeats just this step. |
| `run.py --stop` could kill an unrelated program | It force-killed the stored PID without checking that the PID still belonged to the dashboard | The process command line is checked first |
| A second OTShield copy on the same port was treated as this project's lab | A plain ping was accepted as proof | `control.is_running()` now requires the lab's own token |
| No clear message when port 8501 was taken | Not checked | `run.py` reports it and names the override variables |
| Ports could not be changed per run | Config file only | `OTSHIELD_DASHBOARD_PORT`, `OTSHIELD_GATEWAY_PORT`, `OTSHIELD_DEVICE_PORT_BASE` |
| Screenshots 09 and 10 were the same image | The page was too short to scroll between them | 10 now shows the decision record on the Connection Logs page |
| Screenshots 12 and 13 were missing | Never implemented | Added to `capture_screenshots.py` |

Five tests were added in `tests/integration/test_launcher_safety.py`.

Added later in the same session (00:11 to 00:23; reconstructed on 2026-12-20 from the files and the transcript):

- Public demo mode (`OTSHIELD_PUBLIC_DEMO=1`) in `dashboard/app.py`, with 13 tests in `test_public_mode.py`.
- Fix in `virtual_lab/runner.py`: a clean shutdown left a stale `data/lab_state.json`, because Windows refuses to delete
  an open file. `test_lab_process_start_validate_stop` was extended first, failed, and passed after the fix.
- PDF headings no longer separate from the text below them (`reporting/renderers.py`).
- `capture_screenshots.py --reports-only`, `make_carousel.py` and `build_delivery.py`.
- README, CONTRIBUTING, security review, policy evaluation, and the LinkedIn, GitHub, demo and video documents.
- Recorded results: 92/92 tests (00:21), 26/26 acceptance items (00:23), 14/14 scenarios. `build_delivery.py` ended OK.

The session was interrupted during the visual check of the video frames and carousel slides, before any conclusion was
written. A follow-up request at 00:45 (add tests for the launcher and video assembly fixes, then work through the remaining
checklist items) was interrupted before any work was done.

## Session 1 - 2026-12-18

Built phases 1 to 13 from scratch: package under `src/otshield`, launcher, PowerShell scripts, test suite, acceptance
test, reports. Started phase 14: 12 screenshots, two diagrams, all eight video segments and the narration.
Recorded results at the time: 73/73 tests, 26/26 acceptance items.
