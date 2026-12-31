# LabMotive — Physics Lab Equipment Scheduling & Training Gate Workbench

> **Safety & Mock Bench Disclosure (`SEEDED_MOCK_LAB_BENCH`)**: Features exclusively benign undergraduate Physics lab instruments (`OPT-01` Interferometer, `OSC-02` 4-Ch Oscilloscope, `VAC-03` Cryo-Free Vacuum Rig, `HAL-04` Hall-Effect Magnetometer, `LAS-05` HeNe Diffraction Rig). **Zero hazardous chemical/biological/nuclear materials or protocols, and `0` live human interviews were conducted** (`docs/usability_plan.md`).

## Key Capabilities & 100-Booking Replay Simulation
- **Guardrails (`source/labmotive/`)**:
  - `UNKNOWN` / insufficient training tier fail-closed prerequisite gate (`check_training_prerequisite`, `HTTP 403`).
  - Canonical UTC normalization via `ZoneInfo` (`to_canonical_utc`) + SQLite `BEGIN IMMEDIATE` overlapping-window collision guard (`HTTP 409`).
  - Waitlist auto-promotion upon reservation cancellation (`cancel_and_promote_waitlist`), technician RBAC approval queue (`HTTP 403` for `researcher`), and equipment issue reporting (`maintenance_hold`).
- **100-Booking Replay Simulation (`SEEDED_MOCK_LAB_REPLAY`)**:

| Scheduler | Attempts | Collisions | Untrained Blocks | Waitlist Promoted | Utilization |
|---|---:|---:|---:|---:|---:|
| `unguarded_naive` | `100` | `20` | `0` (`13` violations) | `0` | N/A |
| `guarded_transactional` | `100` | `0` | `13` (`0` violations) | `2` | `90.00%` |

- **Product Specs (`docs/`)**: [PRD.md](docs/PRD.md), [personas_and_events.md](docs/personas_and_events.md), [rice_prioritization.md](docs/rice_prioritization.md), [usability_plan.md](docs/usability_plan.md).

## Quickstart & Verification
```bash
python -m venv .venv && .\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python scripts\run_seed_and_report.py
.\.venv\Scripts\python -m ruff check . && .\.venv\Scripts\python -m pytest -v
.\.venv\Scripts\uvicorn source.labmotive.api:app --port 8023
```
