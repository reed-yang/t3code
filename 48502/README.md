# PR 48502 evidence files

| File | Contents |
| --- | --- |
| `base-tasks.png` | Settings → Scheduled tasks on `32b4ca1e3f`. |
| `head-tasks.png` | Same view on `4dd3513b59`. |
| `base-workflows.png` | Workflows → All on base. |
| `head-workflows.png` | Workflows → All on head, with the run selected to show its result. |
| `base-rows.txt`, `head-rows.txt` | Selected SQL columns and returned rows at creation, after the offline edits, and at two post-restart observations 21 seconds apart. |
| `base-transitions.txt`, `head-transitions.txt` | Read-only observations across startup. Each tuple is `[title, run_count, last_run_status, last_run_error, next_run_at]`; only changes are printed. |
| `transcript.txt` | UTC timestamps, server and frontend PIDs, database-path checks, browser version, filtered UI text and shutdown checks. The DOM text is a filter, not a full transcription of the screenshots. |
| `observe.py` | Real-clock driver, isolated server configuration, agent-free daily workflow definition, offline SQL edits, observation queries and teardown. |
| `create-tasks.mjs` | Input to the tested commit’s `scheduledTasks.upsert` RPC. |
| `capture.mjs` | Playwright browser sign-in and capture of the two app views. |
| `README.md` | This inventory. |

To rerun privately, use fresh detached checkouts of the two commits with `vp i` in each, an empty scratch directory, and a separate output directory containing the three driver files. Unset inherited `T3CODE_*` variables. Set `CHROME` and `PLAYWRIGHT_BROWSERS_PATH` to a locally installed headless Chromium and its cache. Run `python3 -I /path/to/output/observe.py "$RT" "$BASE_WORKTREE" "$HEAD_WORKTREE"`. The runner creates `base` and `head` under `$RT`; it copies the RPC helper into each worktree’s `scripts/` for module resolution. Remove both checkouts and the scratch directory after the driver exits. The screenshots are unmodified 1280 × 850 web app captures. No raw databases, credentials or provider transcripts are included.
