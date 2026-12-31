# CV Evidence — LabMotive (`labmotive-resource-management`)

- **Repository**: `https://github.com/Saketh1966/labmotive-resource-management`
- **Implementation Commit SHA**: `4fadd4f12657c48dea104564b4dd29dd7c51b949`
- **Status**: `VERIFIED_SEEDED_PRODUCT`
- **Data Mode & Safety**: `SEEDED_MOCK_LAB_BENCH` (`5` benign undergraduate Physics test-bench rigs, `100` replay attempts; `0` hazardous instructions; **`0` live human interviews conducted**)
- **Verification**:
  - `ruff check .`: 0 errors
  - `pytest -v`: 1/1 passed in 2.39s (`test_training_gate_utc_collisions_waitlist_and_hold`)
  - `scripts/smoke_e2e.py`: `booking_rows=10, plotly_svgs=3, console_errors=0, page_errors=0`

## CV Bullets (<= 115 chars each)
1. `Built transactional SQLite+FastAPI Physics bench scheduler preventing double-bookings in UTC; 0 interviews.`
2. `Cut 100-booking replay collisions (20->0) and untrained runs (13->0) via UNKNOWN prerequisite gate & waitlist.`
3. `Verified ZoneInfo UTC conversion, waitlist promotion on cancel, maintenance holds, 403 RBAC, and Playwright.`
