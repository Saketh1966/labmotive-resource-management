# LabMotive 100-Booking Replay Benchmark (`SEEDED_MOCK_LAB_BENCH`)

> **Safety & Usability Note**: Generic Physics optical/electronic benches only (zero hazardous materials). **`0` live human interviews conducted.**

| Scheduler | Attempts | Collisions | Untrained Blocks | Waitlist Promoted | Util |
|---|---:|---:|---:|---:|---:|
| `unguarded_naive` | `100` | `20` | `0` (violations=13) | `0` | N/A |
| `guarded_transactional` | `100` | `0` | `13` (`0` violations) | `2` | `90.00%` |
