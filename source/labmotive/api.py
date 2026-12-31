from __future__ import annotations

import json
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import plotly
from fastapi import FastAPI, Header, HTTPException, Response
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import REPO_ROOT, load_config
from .db import (
    cancel_and_promote_waitlist,
    create_booking_tx,
    get_conn,
    init_and_seed_db,
    simulate_100_booking_replay,
)

app = FastAPI(title="LabMotive Physics Equipment Scheduling Workbench", version="0.1.0")
app.mount("/static", StaticFiles(directory=str(REPO_ROOT / "frontend" / "static")), name="static")


class BookingRequest(BaseModel):
    equipment_id: str = Field(min_length=3, max_length=20)
    researcher_alias: str = Field(min_length=2, max_length=50)
    user_cert_tier: str = Field(default="Tier-2")
    local_start_iso: str = Field(default="2026-12-20T14:00:00")
    duration_hours: int = Field(default=1, ge=1, le=4)
    tz_name: str = Field(default="America/New_York")
    join_waitlist_on_conflict: bool = Field(default=False)


class IssueReportRequest(BaseModel):
    equipment_id: str = Field(min_length=3, max_length=20)
    reported_by: str = Field(default="MockResearcher_01")
    issue_note: str = Field(min_length=4, max_length=200)


def _require_tech(role: str) -> None:
    if role.strip().lower() != "lab_tech":
        raise HTTPException(
            status_code=403,
            detail="Forbidden: lab_tech role required for approvals or maintenance release",
        )


def _ensure_ready() -> Path:
    cfg = load_config()
    if not cfg.db_path.exists():
        init_and_seed_db(cfg.db_path, reset=False)
    return cfg.db_path


@lru_cache(maxsize=1)
def _plotly_path() -> Path:
    return Path(plotly.__file__).resolve().parent / "package_data" / "plotly.min.js"


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    return HTMLResponse((REPO_ROOT / "frontend" / "index.html").read_text(encoding="utf-8"))


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    return Response(status_code=204)


@app.get("/assets/plotly.min.js", include_in_schema=False)
def plotly_asset() -> FileResponse:
    return FileResponse(_plotly_path(), media_type="application/javascript")


@app.get("/api/health")
def health() -> dict[str, Any]:
    db_path = _ensure_ready()
    conn = get_conn(db_path)
    try:
        eq_cnt = int(conn.execute("SELECT COUNT(*) FROM equipment").fetchone()[0])
        bk_cnt = int(conn.execute("SELECT COUNT(*) FROM bookings").fetchone()[0])
    finally:
        conn.close()
    return {
        "status": "ok",
        "dataset_mode": "SEEDED_MOCK_LAB_BENCH",
        "hazardous_protocols": 0,
        "human_interviews_conducted": 0,
        "equipment_count": eq_cnt,
        "bookings_count": bk_cnt,
    }


@app.get("/api/summary")
def summary() -> dict[str, Any]:
    db_path = _ensure_ready()
    conn = get_conn(db_path)
    try:
        eqs = [dict(r) for r in conn.execute("SELECT * FROM equipment").fetchall()]
        bks = [
            dict(r)
            for r in conn.execute("SELECT * FROM bookings ORDER BY start_utc ASC").fetchall()
        ]
        issues = [dict(r) for r in conn.execute("SELECT * FROM issues").fetchall()]
    finally:
        conn.close()

    sim = simulate_100_booking_replay(load_config().replay_count)
    return {
        "dataset_mode": "SEEDED_MOCK_LAB_BENCH",
        "human_interviews_conducted": 0,
        "equipment": eqs,
        "bookings": bks[:25],
        "pending_approvals": sum(1 for b in bks if b["status"] == "pending_tech_approval"),
        "waitlisted_count": sum(1 for b in bks if b["status"] == "waitlisted"),
        "open_issues": issues,
        "replay_simulation_100": sim,
    }


@app.post("/api/bookings")
def create_booking(req: BookingRequest) -> dict[str, Any]:
    db_path = _ensure_ready()
    try:
        res = create_booking_tx(
            db_path=db_path,
            equipment_id=req.equipment_id,
            researcher_alias=req.researcher_alias,
            user_cert_tier=req.user_cert_tier,
            local_start_iso=req.local_start_iso,
            duration_hours=req.duration_hours,
            tz_name=req.tz_name,
            join_waitlist_on_conflict=req.join_waitlist_on_conflict,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if res["http_status"] != 200:
        raise HTTPException(status_code=res["http_status"], detail=res)
    return res


@app.post("/api/bookings/{booking_id}/approve")
def approve_booking(
    booking_id: str, x_role: str = Header(default="researcher")
) -> dict[str, Any]:
    _require_tech(x_role)
    db_path = _ensure_ready()
    conn = get_conn(db_path)
    try:
        cur = conn.execute(
            "UPDATE bookings SET status='confirmed' WHERE booking_id=?", (booking_id,)
        )
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Booking not found")
    finally:
        conn.close()
    return {"booking_id": booking_id, "status": "confirmed"}


@app.post("/api/bookings/{booking_id}/cancel")
def cancel_booking(booking_id: str) -> dict[str, Any]:
    db_path = _ensure_ready()
    res = cancel_and_promote_waitlist(db_path, booking_id)
    if res["http_status"] != 200:
        raise HTTPException(status_code=res["http_status"], detail=res["detail"])
    return res


@app.post("/api/issues")
def report_issue(req: IssueReportRequest) -> dict[str, Any]:
    db_path = _ensure_ready()
    conn = get_conn(db_path)
    try:
        cur = conn.execute(
            "UPDATE equipment SET maintenance_hold=1, issue_note=? WHERE equipment_id=?",
            (req.issue_note.strip(), req.equipment_id),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Equipment not found")
        conn.execute(
            """
            INSERT INTO issues (equipment_id, reported_by, issue_note, status, created_at_utc)
            VALUES (?, ?, ?, 'open', ?)
            """,
            (
                req.equipment_id,
                req.reported_by.strip(),
                req.issue_note.strip(),
                datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return {"equipment_id": req.equipment_id, "maintenance_hold": True, "note": req.issue_note}


@app.post("/api/equipment/{equipment_id}/clear-hold")
def clear_hold(
    equipment_id: str, x_role: str = Header(default="researcher")
) -> dict[str, Any]:
    _require_tech(x_role)
    db_path = _ensure_ready()
    conn = get_conn(db_path)
    try:
        cur = conn.execute(
            "UPDATE equipment SET maintenance_hold=0, issue_note=NULL WHERE equipment_id=?",
            (equipment_id,),
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Equipment not found")
        conn.execute("UPDATE issues SET status='resolved' WHERE equipment_id=?", (equipment_id,))
        conn.commit()
    finally:
        conn.close()
    return {"equipment_id": equipment_id, "maintenance_hold": False}


@app.get("/api/simulate-replay")
def get_replay() -> dict[str, Any]:
    return json.loads(json.dumps(simulate_100_booking_replay(load_config().replay_count)))
