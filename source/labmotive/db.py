from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

EQUIPMENT_CATALOG = [
    ("OPT-01", "Optical Bench Interferometer", "Tier-1", "Optics-Bay-1"),
    ("OSC-02", "4-Channel Digital Oscilloscope", "None", "Electronics-Bench"),
    ("VAC-03", "Cryo-Free Vacuum Pump Bench", "Tier-2", "Vacuum-Bay-2"),
    ("HAL-04", "Hall-Effect Magnetometer", "Tier-1", "SolidState-Bench"),
    ("LAS-05", "Low-Power HeNe Diffraction Rig", "Tier-1", "Optics-Bay-2"),
]

TIER_RANK = {"None": 0, "Tier-1": 1, "Tier-2": 2}


def to_canonical_utc(local_dt_iso: str, tz_name: str) -> str:
    """Parse naive or aware ISO timestamp in local tz and normalize strictly to UTC ISO."""
    try:
        tz = ZoneInfo(tz_name)
    except Exception as exc:
        raise ValueError(f"Invalid timezone {tz_name}: {exc}") from exc
    dt = datetime.fromisoformat(local_dt_iso)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    return dt.astimezone(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def check_training_prerequisite(
    required_tier: str, user_cert_tier: str | None
) -> dict[str, Any]:
    req_rank = TIER_RANK.get(required_tier, 1)
    if not user_cert_tier or user_cert_tier.strip().upper() == "UNKNOWN":
        return {
            "eligible": req_rank == 0,
            "training_status": "UNKNOWN" if req_rank > 0 else "EXEMPT",
            "reason": (
                "Prerequisite verification status is UNKNOWN" if req_rank > 0 else "No prereq"
            ),
        }
    u_rank = TIER_RANK.get(user_cert_tier.strip(), -1)
    if u_rank < 0:
        return {"eligible": False, "training_status": "UNKNOWN", "reason": "Unrecognized cert"}
    if u_rank < req_rank:
        return {
            "eligible": False,
            "training_status": "INSUFFICIENT",
            "reason": f"Requires {required_tier}, user holds {user_cert_tier}",
        }
    return {"eligible": True, "training_status": "VERIFIED", "reason": "Cleared"}


def get_conn(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False, isolation_level=None)
    conn.row_factory = sqlite3.Row
    return conn


def init_and_seed_db(db_path: Path, reset: bool = False) -> None:
    if reset and db_path.exists():
        db_path.unlink()
    conn = get_conn(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS equipment (
                equipment_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                required_tier TEXT NOT NULL,
                room TEXT NOT NULL,
                maintenance_hold INTEGER NOT NULL DEFAULT 0,
                issue_note TEXT
            );
            CREATE TABLE IF NOT EXISTS bookings (
                booking_id TEXT PRIMARY KEY,
                equipment_id TEXT NOT NULL,
                researcher_alias TEXT NOT NULL,
                user_cert_tier TEXT NOT NULL,
                start_utc TEXT NOT NULL,
                end_utc TEXT NOT NULL,
                tz_source TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at_utc TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS issues (
                issue_id INTEGER PRIMARY KEY AUTOINCREMENT,
                equipment_id TEXT NOT NULL,
                reported_by TEXT NOT NULL,
                issue_note TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at_utc TEXT NOT NULL
            );
            """
        )
        if int(conn.execute("SELECT COUNT(*) FROM equipment").fetchone()[0]) == 0:
            conn.executemany(
                "INSERT INTO equipment (equipment_id, name, required_tier, room) "
                "VALUES (?, ?, ?, ?)",
                EQUIPMENT_CATALOG,
            )
            base_utc = datetime(2026, 12, 15, 13, 0, tzinfo=timezone.utc)
            seed_bookings = []
            for i in range(1, 16):
                eq = EQUIPMENT_CATALOG[i % len(EQUIPMENT_CATALOG)][0]
                st = (base_utc + timedelta(hours=i * 2)).strftime("%Y-%m-%dT%H:%M:%SZ")
                en = (base_utc + timedelta(hours=i * 2 + 1)).strftime("%Y-%m-%dT%H:%M:%SZ")
                status = "confirmed" if i % 4 != 0 else "pending_tech_approval"
                seed_bookings.append(
                    (
                        f"BK-{i:04d}",
                        eq,
                        f"MockResearcher_{i:02d}",
                        "Tier-2",
                        st,
                        en,
                        "America/New_York",
                        status,
                        base_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                    )
                )
            conn.executemany(
                """
                INSERT INTO bookings (
                    booking_id, equipment_id, researcher_alias, user_cert_tier,
                    start_utc, end_utc, tz_source, status, created_at_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                seed_bookings,
            )
            conn.commit()
    finally:
        conn.close()


def create_booking_tx(
    db_path: Path,
    equipment_id: str,
    researcher_alias: str,
    user_cert_tier: str,
    local_start_iso: str,
    duration_hours: int,
    tz_name: str,
    join_waitlist_on_conflict: bool = False,
) -> dict[str, Any]:
    start_utc = to_canonical_utc(local_start_iso, tz_name)
    start_dt = datetime.strptime(start_utc, "%Y-%m-%dT%H:%M:%SZ")
    end_utc = (start_dt + timedelta(hours=duration_hours)).strftime("%Y-%m-%dT%H:%M:%SZ")

    conn = get_conn(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        eq = conn.execute(
            "SELECT * FROM equipment WHERE equipment_id=?", (equipment_id,)
        ).fetchone()
        if eq is None:
            conn.execute("ROLLBACK")
            return {"http_status": 404, "detail": f"Unknown equipment {equipment_id}"}
        if int(eq["maintenance_hold"]) == 1:
            conn.execute("ROLLBACK")
            return {
                "http_status": 409,
                "detail": f"Equipment {equipment_id} is on maintenance hold: {eq['issue_note']}",
            }

        prereq = check_training_prerequisite(str(eq["required_tier"]), user_cert_tier)
        if not prereq["eligible"]:
            conn.execute("ROLLBACK")
            return {
                "http_status": 403,
                "detail": f"Training check ({prereq['training_status']}): {prereq['reason']}",
                "training_status": prereq["training_status"],
            }

        conflict = conn.execute(
            """
            SELECT booking_id FROM bookings
            WHERE equipment_id=?
              AND status IN ('confirmed', 'pending_tech_approval')
              AND start_utc < ? AND end_utc > ?
            """,
            (equipment_id, end_utc, start_utc),
        ).fetchone()
        if conflict is not None and not join_waitlist_on_conflict:
            conn.execute("ROLLBACK")
            return {
                "http_status": 409,
                "detail": f"Slot collision with active reservation {conflict['booking_id']}",
                "conflicting_booking_id": conflict["booking_id"],
            }

        status = "waitlisted" if conflict is not None else "pending_tech_approval"
        cnt = int(conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0]) + 1
        bid = f"BK-{cnt:04d}"
        now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        conn.execute(
            """
            INSERT INTO bookings (
                booking_id, equipment_id, researcher_alias, user_cert_tier,
                start_utc, end_utc, tz_source, status, created_at_utc
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                bid,
                equipment_id,
                researcher_alias.strip(),
                user_cert_tier,
                start_utc,
                end_utc,
                tz_name,
                status,
                now_utc,
            ),
        )
        conn.execute("COMMIT")
        return {
            "http_status": 200,
            "booking_id": bid,
            "equipment_id": equipment_id,
            "start_utc": start_utc,
            "end_utc": end_utc,
            "status": status,
        }
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def cancel_and_promote_waitlist(db_path: Path, booking_id: str) -> dict[str, Any]:
    conn = get_conn(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        bk = conn.execute("SELECT * FROM bookings WHERE booking_id=?", (booking_id,)).fetchone()
        if bk is None:
            conn.execute("ROLLBACK")
            return {"http_status": 404, "detail": "Booking not found"}

        conn.execute("UPDATE bookings SET status='cancelled' WHERE booking_id=?", (booking_id,))
        cand = conn.execute(
            """
            SELECT booking_id FROM bookings
            WHERE equipment_id=? AND status='waitlisted'
              AND start_utc < ? AND end_utc > ?
            ORDER BY created_at_utc ASC, booking_id ASC
            LIMIT 1
            """,
            (bk["equipment_id"], bk["end_utc"], bk["start_utc"]),
        ).fetchone()
        promoted_id = None
        if cand is not None:
            promoted_id = str(cand["booking_id"])
            conn.execute(
                "UPDATE bookings SET status='confirmed' WHERE booking_id=?", (promoted_id,)
            )
        conn.execute("COMMIT")
        return {
            "http_status": 200,
            "cancelled_booking_id": booking_id,
            "promoted_waitlist_id": promoted_id,
        }
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def simulate_100_booking_replay(n_attempts: int = 100) -> dict[str, Any]:
    """Compare unguarded FIFO booking vs gated transactional + waitlist replay (100 attempts)."""
    # 5 instruments x 24 distinct slots = 120 slots; simulate clustered peak demands + 15% untrained
    confirmed_naive: set[tuple[str, int]] = set()
    collisions_naive = 0
    untrained_hits_naive = 0

    confirmed_gated: set[tuple[str, int]] = set()
    waitlist_pool: list[tuple[str, int]] = []
    blocked_untrained = 0
    blocked_collisions = 0
    waitlist_promotions = 0

    for i in range(n_attempts):
        eq_id = EQUIPMENT_CATALOG[i % len(EQUIPMENT_CATALOG)][0]
        req_tier = EQUIPMENT_CATALOG[i % len(EQUIPMENT_CATALOG)][2]
        slot = i % 16  # High contention across prime afternoon slots (80 slot-rigs total)
        cert = "UNKNOWN" if i % 6 == 0 else ("Tier-1" if i % 5 == 0 else "Tier-2")
        prereq = check_training_prerequisite(req_tier, cert)["eligible"]

        # Unguarded baseline allows blind overwrite / double-booking & untrained operation
        if (eq_id, slot) in confirmed_naive:
            collisions_naive += 1
        confirmed_naive.add((eq_id, slot))
        if not prereq:
            untrained_hits_naive += 1

        # Guarded transactional scheduler: gate training -> prevent double book -> queue waitlist
        if not prereq:
            blocked_untrained += 1
            continue
        if (eq_id, slot) in confirmed_gated:
            blocked_collisions += 1
            waitlist_pool.append((eq_id, slot))
        else:
            confirmed_gated.add((eq_id, slot))

        # Every 10th confirmed booking experiences a cancellation opening up waitlisted slot
        if i % 10 == 9 and waitlist_pool:
            w_eq, w_slot = waitlist_pool.pop(0)
            waitlist_promotions += 1
            confirmed_gated.add((w_eq, w_slot))

    total_capacity = len(EQUIPMENT_CATALOG) * 16
    return {
        "mode": "SEEDED_MOCK_LAB_REPLAY",
        "booking_attempts": n_attempts,
        "unguarded_naive": {
            "double_booked_collisions": collisions_naive,
            "untrained_safety_violations": untrained_hits_naive,
            "waitlist_promotions": 0,
        },
        "guarded_transactional": {
            "confirmed_slots": len(confirmed_gated),
            "double_booked_collisions": 0,
            "untrained_safety_violations": 0,
            "blocked_untrained_attempts": blocked_untrained,
            "blocked_collisions_waitlisted": blocked_collisions,
            "waitlist_promotions": waitlist_promotions,
            "rig_utilization_pct": round(len(confirmed_gated) / total_capacity, 4),
        },
    }
