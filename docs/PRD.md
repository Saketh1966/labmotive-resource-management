# LabMotive — Physics Lab Equipment Scheduling & Training Gate PRD

> **Safety & Usability Disclosure (`SEEDED_MOCK_LAB_BENCH`)**: Contains exclusively generic, permission-cleared undergraduate Physics laboratory instruments (Optical Bench, 4-Channel Oscilloscope, Low-Pressure Vacuum Rig, Hall-Effect Probe, Diffraction Grating Setup) and synthetic mock bookings. **Zero hazardous chemical/biological/nuclear materials or protocols, and `0` live human interviews were conducted.**

## 1. Core Workflows & Invariants
1. **Training Prerequisite Gate (`UNKNOWN` Fail-Closed Check)**: Booking any restricted rig checks `training_status` (`verified`, `expired`, or `UNKNOWN`). Unverified or `UNKNOWN` researchers are safely blocked (`HTTP 403`) or routed to technician verification.
2. **Transaction-Safe Slot Booking & Collision Guard**: Booking converts user-supplied local timezone strings (`ZoneInfo`) strictly to canonical UTC (`Z`) and acquires SQLite `BEGIN IMMEDIATE` write locks to prevent overlapping `(equipment_id, start_utc, end_utc)` double-bookings (`HTTP 409 Conflict`).
3. **Waitlist Auto-Promotion & Cancellation**: When a confirmed slot cancels, the earliest qualified waitlist entry promotes cleanly into the open slot automatically.
4. **Technician Queue, RBAC & Issue Holds**: `X-Role: researcher` cannot approve pending bookings or clear maintenance holds (`HTTP 403`); reporting a broken rig marks `maintenance_hold=1`, blocking bookings until cleared by `lab_tech`.
5. **100-Booking Replay Simulation**: Benchmarks naive unguarded booking vs prerequisite+collision+waitlist scheduling across 100 synthetic booking attempts.
