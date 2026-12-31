from __future__ import annotations

from fastapi.testclient import TestClient

from source.labmotive.api import app
from source.labmotive.config import load_config
from source.labmotive.db import init_and_seed_db, to_canonical_utc


def test_training_gate_utc_collisions_waitlist_and_hold() -> None:
    cfg = load_config()
    init_and_seed_db(cfg.db_path, reset=True)
    client = TestClient(app)

    r_h = client.get("/api/health")
    assert r_h.status_code == 200
    assert r_h.json()["hazardous_protocols"] == 0
    assert r_h.json()["human_interviews_conducted"] == 0

    # 1. Cross-timezone conversion check: 15:00 EST (-05:00) == 20:00Z
    assert to_canonical_utc("2026-12-20T15:00:00", "America/New_York") == "2026-12-20T20:00:00Z"
    assert to_canonical_utc("2026-12-20T12:00:00", "America/Los_Angeles") == "2026-12-20T20:00:00Z"

    # 2. UNKNOWN training prerequisite blocks booking Tier-2 Cryo Vacuum Bench (403)
    r_unk = client.post(
        "/api/bookings",
        json={
            "equipment_id": "VAC-03",
            "researcher_alias": "UntrainedUser",
            "user_cert_tier": "UNKNOWN",
            "local_start_iso": "2026-12-24T10:00:00",
            "tz_name": "UTC",
        },
    )
    assert r_unk.status_code == 403
    assert r_unk.json()["detail"]["training_status"] == "UNKNOWN"

    # 3. Same UTC slot from NY & LA -> first books, second hits 409 collision, then waitlists
    r_ok = client.post(
        "/api/bookings",
        json={
            "equipment_id": "OPT-01",
            "researcher_alias": "UserNY",
            "user_cert_tier": "Tier-2",
            "local_start_iso": "2026-12-25T15:00:00",
            "tz_name": "America/New_York",
        },
    )
    assert r_ok.status_code == 200
    bid1 = r_ok.json()["booking_id"]

    r_col = client.post(
        "/api/bookings",
        json={
            "equipment_id": "OPT-01",
            "researcher_alias": "UserLA",
            "user_cert_tier": "Tier-2",
            "local_start_iso": "2026-12-25T12:00:00",
            "tz_name": "America/Los_Angeles",
        },
    )
    assert r_col.status_code == 409

    r_wl = client.post(
        "/api/bookings",
        json={
            "equipment_id": "OPT-01",
            "researcher_alias": "UserLA",
            "user_cert_tier": "Tier-2",
            "local_start_iso": "2026-12-25T12:00:00",
            "tz_name": "America/Los_Angeles",
            "join_waitlist_on_conflict": True,
        },
    )
    assert r_wl.status_code == 200 and r_wl.json()["status"] == "waitlisted"
    bid_wl = r_wl.json()["booking_id"]

    # 4. Researcher barred from tech approve (403); lab_tech approves -> cancel promotes waitlist!
    r_ap_403 = client.post(f"/api/bookings/{bid1}/approve", headers={"X-Role": "researcher"})
    assert r_ap_403.status_code == 403
    r_ap_200 = client.post(f"/api/bookings/{bid1}/approve", headers={"X-Role": "lab_tech"})
    assert r_ap_200.status_code == 200

    r_can = client.post(f"/api/bookings/{bid1}/cancel")
    assert r_can.status_code == 200 and r_can.json()["promoted_waitlist_id"] == bid_wl

    # 5. Issue reporting locks rig (409) until cleared by lab_tech
    r_iss = client.post(
        "/api/issues",
        json={"equipment_id": "OSC-02", "issue_note": "Probe channel 2 drift"},
    )
    assert r_iss.status_code == 200
    r_hold = client.post(
        "/api/bookings",
        json={
            "equipment_id": "OSC-02",
            "researcher_alias": "UserX",
            "user_cert_tier": "Tier-2",
            "local_start_iso": "2026-12-28T10:00:00",
            "tz_name": "UTC",
        },
    )
    assert r_hold.status_code == 409
    r_cl_403 = client.post(
        "/api/equipment/OSC-02/clear-hold", headers={"X-Role": "researcher"}
    )
    assert r_cl_403.status_code == 403
    r_cl_200 = client.post(
        "/api/equipment/OSC-02/clear-hold", headers={"X-Role": "lab_tech"}
    )
    assert r_cl_200.status_code == 200
