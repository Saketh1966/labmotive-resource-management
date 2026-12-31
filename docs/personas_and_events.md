# Personas & Event Taxonomy — LabMotive

> **Disclosure**: Personas synthesized for specification; **`0` live human interviews conducted.**

## Personas
| Persona | Role | Need | Core Guardrail |
|---|---|---|---|
| **S. Lin (Synthetic)** | Physics Grad Student (`researcher`) | Book calibrated optical/oscilloscope bench without surprise collisions | Local-to-UTC timezone conversion + transparent `UNKNOWN` training prompt |
| **K. Brooks (Synthetic)** | Lab Technician (`lab_tech`) | Prevent untrained usage, isolate broken rigs, auto-fill cancelled hours | Technician approval queue + waitlist auto-promotion + maintenance holds |

## Telemetry Event Taxonomy
| Event Name | Trigger | Fields |
|---|---|---|
| `slot_booking_confirmed` | Transactional booking committed in UTC | `booking_id`, `equipment_id`, `start_utc`, `tz_source` |
| `booking_collision_blocked` | Overlapping UTC slot rejected (`409`) | `equipment_id`, `requested_start_utc` |
| `training_gate_blocked` | `UNKNOWN` or missing certification prevented booking (`403`) | `researcher_alias`, `equipment_id`, `training_status` |
| `waitlist_auto_promoted` | Cancelled slot triggered waitlist promotion | `promoted_booking_id`, `equipment_id` |
| `equipment_issue_reported` | Rig placed on `maintenance_hold` | `equipment_id`, `issue_note` |
