# OTShield - Session Handoff

Checkpoint: 2026-12-20. Read this first, then [PROGRESS_LOG.md](PROGRESS_LOG.md) for history.
**The application is built and working. Do not recreate it or repeat phases 1 to 13.**

## 1. Where the project stands

| | |
|---|---|
| Latest completed phase | 13, Final application execution |
| Current phase | 14, Portfolio and LinkedIn delivery: **Partially Completed** |
| Last development work | 2026-12-19 00:23, `scripts/build_delivery.py` finished with status OK |
| Exact stopping point | The visual check of the video frames and carousel slides was interrupted with no conclusion recorded |
| Half-finished code | None found: no TODO markers, and all tests pass |
| Version control | **None.** The folder is not a Git repository, so there is no history to roll back to |

OTShield models an OT network as zones, conduits and policies, enforces the policies at a TCP gateway on loopback, and
proves each allow or deny with a real connection. Python 3.11, Streamlit, SQLite, Windows only. See the
[README](../README.md).

## 2. Next task

**Add an automated test for the video assembly fix.** The owner asked for the launcher and video fixes "with tests". The
launcher has five; the video has none.

- Code: `assemble()` in `scripts/make_video.py`. It encodes audio and video separately because the bundled FFmpeg 9.0.2
  hung when both shared one filter graph.
- Suggested file: `tests/integration/test_video_assembly.py`. Point `WORK`, `OUTDIR`, `SEGMENTS` and `TOTAL` at a
  temporary folder with two short generated clips and WAV files, and replace `load_metrics` with fixed values. The last
  segment must keep the id `s7_conclusion`.
- Check that it finishes within a timeout, that the result has the right duration and an audio track, and that a locked
  target file leaves the finished video in `media/work` (the `PermissionError` branch).
- Not known: whether short clips reproduce the original hang. Try the old single-graph form once before relying on that.

Adding a test changes the total from 92, and that number appears in the reports, carousel, video closing card and LinkedIn
texts. Afterwards run the full rebuild in section 7.

## 3. Remaining tasks, in order

| # | Task | Status | Needs the owner? |
|---|---|---|---|
| 1 | Test for the video assembly (section 2) | Not Completed | No |
| 2 | Replace the broken `media/OTShield_Project_Demo.mp4`; the rebuild in section 7 does this | Not Completed | No |
| 3 | Finish the visual review: video frames, subtitles, 10 carousel slides, PDF pages | Partially Completed | No |
| 4 | Listen to the narration and check subtitle timing | Not Completed | Yes, a person must listen |
| 5 | Add a `LICENSE` file. `pyproject.toml` says MIT | Not Completed | Yes: licence and name |
| 6 | Create the Git repository and publish: `docs/portfolio/github/GITHUB_UPLOAD_GUIDE.md` | Not Completed | Yes |
| 7 | Publish on LinkedIn: `docs/portfolio/linkedin/LINKEDIN_MEDIA_GUIDE.md` | Not Completed | Yes |
| 8 | Public demo: close the "Required" items in `docs/portfolio/demo/PUBLIC_DEMO_SECURITY_REVIEW.md` | Partially Completed | Yes |

For task 3, the narration track has pauses of 9 to 11 seconds starting near 0:56, 1:20 and 2:30. Decide whether they
feel too long.

## 4. Completed features

- Virtual OT lab: 9 simulated assets, 5 zones, 12 TCP services, loopback only
- Policy engine: priorities, deny wins at equal priority, default deny, decision trace
- Policy Enforcement Gateway with source identification and full logging
- 14 validation scenarios, each confirmed by the destination's own receipt
- 15 policy analysis checks
- SQLite storage with backup, restore, reset and audit log
- 11-page dashboard, plus a restricted public mode (`OTSHIELD_PUBLIC_DEMO=1`)
- Markdown and PDF technical report
- Launcher with safe start and stop, and port overrides
- Delivery package in `final_delivery/`: report, 180-second video, 14 screenshots, 10-slide carousel, LinkedIn, GitHub and
  demo documents, diagrams

## 5. Test results

| Check | Run on 2026-12-20 | Recorded in `reports/` (2026-12-19) |
|---|---|---|
| Automated tests | **92 of 92 passed**, 0 failed, 0 skipped | 92 of 92 |
| - unit / integration / end to end | 41 / 34 / 17 | 41 / 34 / 17 |
| Acceptance test | **26 of 26 passed** (in a temporary copy) | 26 of 26 |
| Validation scenarios | **14 of 14 passed** (in a temporary copy) | 14 of 14 |
| Dashboard pages without exceptions | **11 of 11** (in a temporary copy) | Not recorded |
| Start and stop in the real folder, port 8501 | **Passed** | Passed on port 8511 |

No test is failing. The 2026-12-20 runs were deliberately not written to `reports/`, so the reports still match
`final_delivery/`.

Not tested: `scripts\setup.ps1` on a clean machine (not run at this checkpoint), Python 3.12, any Windows version other
than 11, and any hosting provider.

### Unresolved issues

| Issue | Effect | Action |
|---|---|---|
| `media/OTShield_Project_Demo.mp4` (1.3 MB) is a leftover of the FFmpeg hang and cannot be played | Someone could pick up the wrong file | Use `final_delivery/video/OTShield_Project_Demo.mp4`. The file was locked on 2026-12-19 and no longer is, so the rebuild will replace it |
| The video assembly has no automated test | The hang could return unnoticed | Section 2 |
| `use_container_width` is used 27 times in `dashboard/app.py` | Works on the pinned Streamlit 1.68.0, which warns that it will be removed | Replace with `width='stretch'` before upgrading Streamlit |
| `run.py --stop` sometimes prints "lab was not running (stale state file removed)" after a good stop | Cosmetic: the launcher had already stopped the lab, and all ports were closed | Optional wording fix |
| Dependencies not scanned for known vulnerabilities | Unknown | Run `pip-audit` before any public hosting |

The 4 findings from the policy analysis (F-001 to F-004) are expected output for the baseline, not defects.

## 6. Commands to restart

Use **PowerShell**. Start every session with:

```powershell
Set-Location D:\OTShield
```

Check the environment:

```powershell
.venv\Scripts\python.exe run.py --check
```

Start the dashboard and lab, then open <http://localhost:8501>. Ctrl+C stops both:

```powershell
.\start.bat
```

Stop them from another window:

```powershell
.venv\Scripts\python.exe run.py --stop
```

Run the tests without touching the recorded reports:

```powershell
.venv\Scripts\python.exe -m pytest -p no:cacheprovider -q tests
```

Only if `.venv` is missing or damaged, rebuild it (needs Python 3.11 or 3.12 and Internet access):

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```

If port 8501 is taken, set other ports in the same window before starting:

```powershell
$env:OTSHIELD_DASHBOARD_PORT="8511"; $env:OTSHIELD_GATEWAY_PORT="47110"; $env:OTSHIELD_DEVICE_PORT_BASE="47300"
```

## 7. Full rebuild of results and deliverables

Needed after any change to code or tests, because documents and media quote the recorded numbers. Run in this order, with
the app stopped. **The second command resets the demo database** (it takes a backup in `data/backups` first), so the third
must follow it to restore the 14 scenario results.

```powershell
.venv\Scripts\python.exe scripts\run_tests.py
```

```powershell
.venv\Scripts\python.exe scripts\acceptance_test.py
```

```powershell
.venv\Scripts\python.exe run.py --validate
```

```powershell
.venv\Scripts\python.exe run.py --analyze
```

```powershell
.venv\Scripts\python.exe run.py --stop
```

```powershell
.venv\Scripts\python.exe scripts\capture_screenshots.py --reports-only
```

```powershell
.venv\Scripts\python.exe scripts\make_video.py --assemble-only
```

```powershell
.venv\Scripts\python.exe scripts\make_carousel.py
```

```powershell
.venv\Scripts\python.exe scripts\build_delivery.py
```

If the dashboard's appearance changed, start the app and run `capture_screenshots.py` and `make_video.py` without options
instead. This sequence last ran on 2026-12-19; it was not repeated at this checkpoint.

**Keep `media/work/`.** It holds the recorded clips and narration that `--assemble-only` needs, and Git ignores it.

## 8. Important files

| File | Role | Last session |
|---|---|---|
| `run.py`, `start.bat` | Launcher | `run.py` modified |
| `config/lab_config.json` | Ports and lab settings | |
| `src/otshield/core/baseline.py` | Zones, assets, policies, scenarios | |
| `src/otshield/policies/engine.py` | Allow or deny decision | |
| `src/otshield/gateway/gateway.py` | Enforcement and logging | Modified |
| `src/otshield/virtual_lab/control.py`, `runner.py` | Lab process start, stop, identity | Modified |
| `src/otshield/validation/engine.py` | Scenario runner | |
| `src/otshield/analysis/analyzer.py` | 15 checks | |
| `src/otshield/database/db.py`, `schema.py` | SQLite access | |
| `src/otshield/dashboard/app.py`, `common.py` | Dashboard, public mode | Modified |
| `src/otshield/reporting/renderers.py` | PDF and Markdown output | Modified |
| `src/otshield/utils/paths.py` | Paths, port overrides | Modified |
| `tests/integration/test_launcher_safety.py`, `test_public_mode.py` | 18 tests | Created |
| `tests/integration/test_process_and_reports.py` | Clean shutdown check | Modified |
| `scripts/acceptance_test.py`, `capture_screenshots.py`, `make_video.py` | Acceptance, media | Modified |
| `scripts/make_carousel.py`, `build_delivery.py` | Carousel, delivery package | Created |
| `README.md`, `CONTRIBUTING.md`, `docs/*.md`, `docs/portfolio/` | Documentation | Created or rewritten |
| `data/database/otshield.db` | Demo database, holds the 14 of 14 results | Runtime data |
| `final_delivery/` | Generated copies. Edit the sources, then rebuild | Generated |

At this checkpoint only `docs/PROGRESS_LOG.md` and `docs/SESSION_HANDOFF.md` were written.

## 9. Rules that still apply

From the owner's original brief, which is not stored in this folder. It is the first message of the Claude Code session
"OTShield industrial network segmentation platform".

- Nothing is published or deployed (GitHub, LinkedIn, public demo) without the owner's explicit approval.
- Windows-native only: no Linux or Docker requirement. Dependencies stay in `.venv`.
- Loopback only. No scanning, no real devices, no Windows Firewall changes.
- Never invent results. Numbers in documents come from recorded runs.
- Use the statuses Completed, Partially Completed, Not Completed, Blocked, and give the reason and next action.
- Update `PROGRESS_LOG.md` and this file as work continues.
