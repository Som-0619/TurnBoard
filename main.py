"""
TurnBoard — Short-Term Rental Cleaning Turnover Scheduler powered by Claude MCP.
Zero AI inside. Zero AI API keys. Claude reads messy guest messages; TurnBoard runs the turnover.
"""

from __future__ import annotations

import json
import os
import secrets
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

DB_PATH = os.environ.get("TURNBOARD_DB", os.path.join(os.path.dirname(__file__), "turnboard.db"))

app = FastAPI(title="TurnBoard", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Mcp-Session-Id"],
)


# ---------------------------------------------------------------------------
# Database & Helpers
# ---------------------------------------------------------------------------

def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS turnovers (
                id TEXT PRIMARY KEY,
                share_token TEXT UNIQUE NOT NULL,
                property_name TEXT NOT NULL,
                unit_address TEXT DEFAULT '',
                checkout_date TEXT NOT NULL,
                checkout_time TEXT DEFAULT '11:00',
                next_checkin_time TEXT DEFAULT '15:00',
                assigned_cleaner TEXT DEFAULT '',
                priority TEXT DEFAULT 'normal',
                status TEXT DEFAULT 'scheduled',
                guest_notes TEXT DEFAULT '',
                access_code TEXT DEFAULT '',
                tasks TEXT NOT NULL,
                issues TEXT DEFAULT '[]',
                created_via TEXT DEFAULT 'manual',
                completed_at TEXT DEFAULT '',
                completed_by TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
        count = conn.execute("SELECT COUNT(*) FROM turnovers").fetchone()[0]
        if count == 0:
            seed_sample_turnovers(conn)


def normalize_tasks(raw_tasks: list[dict[str, Any]]) -> list[dict[str, Any]]:
    normalized = []
    for t in raw_tasks:
        tid = str(t.get("id") or f"tk_{uuid.uuid4().hex[:8]}")
        normalized.append(
            {
                "id": tid,
                "room": str(t.get("room") or "General").strip(),
                "label": str(t.get("label") or "Cleaning task").strip(),
                "required": bool(t.get("required", True)),
                "done": bool(t.get("done", False)),
            }
        )
    return normalized


def row_to_turnover(row: sqlite3.Row, base_url: str = "") -> dict[str, Any]:
    tasks = json.loads(row["tasks"] or "[]")
    issues = json.loads(row["issues"] or "[]")
    done_count = sum(1 for t in tasks if t.get("done"))
    total_count = len(tasks)
    progress_pct = round((done_count / total_count) * 100) if total_count else 0
    base_url = base_url.rstrip("/")
    return {
        "id": row["id"],
        "share_token": row["share_token"],
        "property_name": row["property_name"],
        "unit_address": row["unit_address"] or "",
        "checkout_date": row["checkout_date"],
        "checkout_time": row["checkout_time"] or "11:00",
        "next_checkin_time": row["next_checkin_time"] or "15:00",
        "assigned_cleaner": row["assigned_cleaner"] or "",
        "priority": row["priority"] or "normal",
        "status": row["status"] or "scheduled",
        "guest_notes": row["guest_notes"] or "",
        "access_code": row["access_code"] or "",
        "tasks": tasks,
        "issues": issues,
        "done_count": done_count,
        "total_count": total_count,
        "progress_pct": progress_pct,
        "created_via": row["created_via"] or "manual",
        "completed_at": row["completed_at"] or "",
        "completed_by": row["completed_by"] or "",
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "cleaner_url": f"{base_url}/t/{row['share_token']}" if base_url else f"/t/{row['share_token']}",
        "edit_url": f"{base_url}/?job={row['id']}" if base_url else f"/?job={row['id']}",
    }


def seed_sample_turnovers(conn: sqlite3.Connection) -> None:
    ts = now_iso()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%d")

    tasks_1 = [
        {"id": "tk_s1a", "room": "Bedroom", "label": "Strip & replace king bed linens + extra pillows", "required": True, "done": True},
        {"id": "tk_s1b", "room": "Bathroom", "label": "Sanitize shower glass, sink & restock 4 towels", "required": True, "done": True},
        {"id": "tk_s1c", "room": "Kitchen", "label": "Refill coffee pods, sugar & wipe fridge shelves", "required": True, "done": False},
        {"id": "tk_s1d", "room": "Living Room", "label": "Vacuum balcony rug & check AC remote batteries", "required": True, "done": False},
        {"id": "tk_s1e", "room": "Baby Setup", "label": "Place travel crib near window for incoming family", "required": False, "done": False},
    ]
    conn.execute(
        """
        INSERT INTO turnovers (id, share_token, property_name, unit_address, checkout_date, checkout_time, next_checkin_time, assigned_cleaner, priority, status, guest_notes, access_code, tasks, issues, created_via, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "tb_demo01",
            "indiranagar-loft-4b",
            "Indiranagar Sky Loft #4B",
            "12th Main, Indiranagar, Bengaluru",
            today,
            "11:00",
            "15:00",
            "Meera K.",
            "urgent",
            "in_progress",
            "Outgoing guest left early at 10:15 AM. Incoming family with 1-year-old needs early check-in at 3 PM sharp.",
            "4829#",
            json.dumps(tasks_1),
            json.dumps([{"id": "iss_demo1", "text": "Bathroom hairdryer plug feels loose — left note for electrician", "reported_by": "Meera K.", "created_at": ts}]),
            "claude_mcp",
            ts,
            ts,
        ),
    )

    tasks_2 = [
        {"id": "tk_s2a", "room": "Bedroom", "label": "Fresh queen linens & steam curtains", "required": True, "done": True},
        {"id": "tk_s2b", "room": "Kitchen", "label": "Dishwasher emptied & tea station restocked", "required": True, "done": True},
        {"id": "tk_s2c", "room": "Entryway", "label": "Test smart lock battery & replace welcome card", "required": True, "done": True},
    ]
    conn.execute(
        """
        INSERT INTO turnovers (id, share_token, property_name, unit_address, checkout_date, checkout_time, next_checkin_time, assigned_cleaner, priority, status, guest_notes, access_code, tasks, issues, created_via, completed_at, completed_by, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "tb_demo02",
            "koramangala-studio-2a",
            "Koramangala Garden Studio #2A",
            "4th Block, Koramangala, Bengaluru",
            tomorrow,
            "10:30",
            "14:00",
            "Ravi S.",
            "normal",
            "ready",
            "Long-stay corporate guest checking in tomorrow. Leave Wi-Fi card on desk.",
            "7190#",
            json.dumps(tasks_2),
            "[]",
            "claude_mcp",
            ts,
            "Ravi S.",
            ts,
            ts,
        ),
    )
    conn.commit()


def create_turnover_record(data: dict[str, Any], created_via: str = "manual", base_url: str = "") -> dict[str, Any]:
    job_id = f"tb_{uuid.uuid4().hex[:8]}"
    share_token = secrets.token_urlsafe(6).lower().replace("_", "-")
    tasks = normalize_tasks(data.get("tasks") or [])
    if not tasks:
        tasks = normalize_tasks([
            {"room": "Bedroom", "label": "Change bed linens & pillowcases", "required": True},
            {"room": "Bathroom", "label": "Sanitize bathroom & replace towels", "required": True},
            {"room": "Kitchen", "label": "Clean counters, sink & restock essentials", "required": True},
        ])
    checkout_date = data.get("checkout_date") or datetime.now(timezone.utc).strftime("%Y-%m-%d")
    priority = str(data.get("priority") or "normal").lower()
    if priority not in ("normal", "urgent"):
        priority = "normal"
    ts = now_iso()

    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO turnovers (
                id, share_token, property_name, unit_address, checkout_date,
                checkout_time, next_checkin_time, assigned_cleaner, priority,
                status, guest_notes, access_code, tasks, issues, created_via,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'scheduled', ?, ?, ?, '[]', ?, ?, ?)
            """,
            (
                job_id,
                share_token,
                str(data.get("property_name") or "Rental Unit").strip(),
                str(data.get("unit_address") or "").strip(),
                str(checkout_date),
                str(data.get("checkout_time") or "11:00").strip(),
                str(data.get("next_checkin_time") or "15:00").strip(),
                str(data.get("assigned_cleaner") or "").strip(),
                priority,
                str(data.get("guest_notes") or "").strip(),
                str(data.get("access_code") or "").strip(),
                json.dumps(tasks),
                created_via,
                ts,
                ts,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM turnovers WHERE id = ?", (job_id,)).fetchone()
    return row_to_turnover(row, base_url=base_url)


def update_turnover_record(job_id: str, data: dict[str, Any], base_url: str = "") -> dict[str, Any]:
    with get_conn() as conn:
        existing = conn.execute("SELECT * FROM turnovers WHERE id = ?", (job_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail=f"Turnover '{job_id}' not found")

        property_name = str(data["property_name"]).strip() if data.get("property_name") is not None else existing["property_name"]
        unit_address = str(data["unit_address"]).strip() if data.get("unit_address") is not None else existing["unit_address"]
        checkout_date = str(data["checkout_date"]).strip() if data.get("checkout_date") is not None else existing["checkout_date"]
        checkout_time = str(data["checkout_time"]).strip() if data.get("checkout_time") is not None else existing["checkout_time"]
        next_checkin_time = str(data["next_checkin_time"]).strip() if data.get("next_checkin_time") is not None else existing["next_checkin_time"]
        assigned_cleaner = str(data["assigned_cleaner"]).strip() if data.get("assigned_cleaner") is not None else existing["assigned_cleaner"]
        priority = str(data["priority"]).lower() if data.get("priority") is not None else existing["priority"]
        if priority not in ("normal", "urgent"):
            priority = existing["priority"]
        status = str(data["status"]).lower() if data.get("status") is not None else existing["status"]
        if status not in ("scheduled", "in_progress", "ready"):
            status = existing["status"]
        guest_notes = str(data["guest_notes"]).strip() if data.get("guest_notes") is not None else existing["guest_notes"]
        access_code = str(data["access_code"]).strip() if data.get("access_code") is not None else existing["access_code"]
        tasks = json.dumps(normalize_tasks(data["tasks"])) if data.get("tasks") is not None else existing["tasks"]

        ts = now_iso()
        conn.execute(
            """
            UPDATE turnovers
            SET property_name=?, unit_address=?, checkout_date=?, checkout_time=?,
                next_checkin_time=?, assigned_cleaner=?, priority=?, status=?,
                guest_notes=?, access_code=?, tasks=?, updated_at=?
            WHERE id=?
            """,
            (
                property_name, unit_address, checkout_date, checkout_time,
                next_checkin_time, assigned_cleaner, priority, status,
                guest_notes, access_code, tasks, ts, job_id
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM turnovers WHERE id = ?", (job_id,)).fetchone()
    return row_to_turnover(row, base_url=base_url)


def get_base_url(request: Request) -> str:
    forwarded_proto = request.headers.get("x-forwarded-proto")
    forwarded_host = request.headers.get("x-forwarded-host")
    if forwarded_proto and forwarded_host:
        return f"{forwarded_proto}://{forwarded_host}"
    return str(request.base_url).rstrip("/")


init_db()


# ---------------------------------------------------------------------------
# Pydantic Models
# ---------------------------------------------------------------------------

class TaskIn(BaseModel):
    id: Optional[str] = None
    room: str = "General"
    label: str
    required: bool = True
    done: bool = False


class TurnoverCreateIn(BaseModel):
    property_name: str
    unit_address: str = ""
    checkout_date: str = ""
    checkout_time: str = "11:00"
    next_checkin_time: str = "15:00"
    assigned_cleaner: str = ""
    priority: str = "normal"
    guest_notes: str = ""
    access_code: str = ""
    tasks: list[TaskIn] = Field(default_factory=list)


class TurnoverUpdateIn(BaseModel):
    property_name: Optional[str] = None
    unit_address: Optional[str] = None
    checkout_date: Optional[str] = None
    checkout_time: Optional[str] = None
    next_checkin_time: Optional[str] = None
    assigned_cleaner: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    guest_notes: Optional[str] = None
    access_code: Optional[str] = None
    tasks: Optional[list[TaskIn]] = None


class ToggleTaskIn(BaseModel):
    done: bool


class IssueIn(BaseModel):
    text: str
    reported_by: str = "Cleaner"


class CompleteTurnoverIn(BaseModel):
    completed_by: str = "Cleaner"


# ---------------------------------------------------------------------------
# REST API
# ---------------------------------------------------------------------------

@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "service": "turnboard", "ai_inside": False}


@app.get("/api/turnovers")
def api_list_turnovers(request: Request) -> dict[str, Any]:
    base_url = get_base_url(request)
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM turnovers ORDER BY updated_at DESC").fetchall()
    jobs = [row_to_turnover(r, base_url=base_url) for r in rows]
    summary = {
        "total_jobs": len(jobs),
        "ready_count": sum(1 for j in jobs if j["status"] == "ready"),
        "urgent_count": sum(1 for j in jobs if j["priority"] == "urgent" and j["status"] != "ready"),
        "open_issues": sum(len(j["issues"]) for j in jobs),
        "mcp_created_count": sum(1 for j in jobs if j["created_via"] == "claude_mcp"),
    }
    return {"turnovers": jobs, "summary": summary}


@app.get("/api/turnovers/{job_id}")
def api_get_turnover(job_id: str, request: Request) -> dict[str, Any]:
    base_url = get_base_url(request)
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM turnovers WHERE id = ?", (job_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Turnover not found")
    return row_to_turnover(row, base_url=base_url)


@app.post("/api/turnovers", status_code=201)
def api_create_turnover(payload: TurnoverCreateIn, request: Request) -> dict[str, Any]:
    return create_turnover_record(payload.model_dump(), created_via="manual", base_url=get_base_url(request))


@app.put("/api/turnovers/{job_id}")
def api_update_turnover(job_id: str, payload: TurnoverUpdateIn, request: Request) -> dict[str, Any]:
    data = {k: v for k, v in payload.model_dump().items() if v is not None}
    return update_turnover_record(job_id, data, base_url=get_base_url(request))


@app.delete("/api/turnovers/{job_id}")
def api_delete_turnover(job_id: str) -> dict[str, Any]:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM turnovers WHERE id = ?", (job_id,))
        conn.commit()
    if cur.rowcount == 0:
        raise HTTPException(status_code=404, detail="Turnover not found")
    return {"deleted": True, "id": job_id}


# Public Cleaner Checklist API (no login needed!)
@app.get("/api/public/{share_token}")
def api_public_turnover(share_token: str, request: Request) -> dict[str, Any]:
    base_url = get_base_url(request)
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM turnovers WHERE share_token = ?", (share_token,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Turnover link not found")
    return row_to_turnover(row, base_url=base_url)


@app.post("/api/public/{share_token}/tasks/{task_id}")
def api_toggle_task(share_token: str, task_id: str, payload: ToggleTaskIn, request: Request) -> dict[str, Any]:
    base_url = get_base_url(request)
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM turnovers WHERE share_token = ?", (share_token,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Turnover link not found")
        tasks = json.loads(row["tasks"] or "[]")
        found = False
        for t in tasks:
            if t["id"] == task_id:
                t["done"] = bool(payload.done)
                found = True
        if not found:
            raise HTTPException(status_code=404, detail="Task not found")
        new_status = row["status"]
        if new_status == "scheduled" and any(t["done"] for t in tasks):
            new_status = "in_progress"
        ts = now_iso()
        conn.execute(
            "UPDATE turnovers SET tasks=?, status=?, updated_at=? WHERE id=?",
            (json.dumps(tasks), new_status, ts, row["id"]),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM turnovers WHERE id = ?", (row["id"],)).fetchone()
    return row_to_turnover(updated, base_url=base_url)


@app.post("/api/public/{share_token}/issues")
def api_report_issue(share_token: str, payload: IssueIn, request: Request) -> dict[str, Any]:
    base_url = get_base_url(request)
    text = payload.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail="Issue description is required")
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM turnovers WHERE share_token = ?", (share_token,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Turnover link not found")
        issues = json.loads(row["issues"] or "[]")
        ts = now_iso()
        issues.append({
            "id": f"iss_{uuid.uuid4().hex[:6]}",
            "text": text,
            "reported_by": payload.reported_by.strip() or "Cleaner",
            "created_at": ts,
        })
        conn.execute(
            "UPDATE turnovers SET issues=?, updated_at=? WHERE id=?",
            (json.dumps(issues), ts, row["id"]),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM turnovers WHERE id = ?", (row["id"],)).fetchone()
    return row_to_turnover(updated, base_url=base_url)


@app.post("/api/public/{share_token}/complete")
def api_complete_turnover(share_token: str, payload: CompleteTurnoverIn, request: Request) -> dict[str, Any]:
    base_url = get_base_url(request)
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM turnovers WHERE share_token = ?", (share_token,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Turnover link not found")
        ts = now_iso()
        by_name = payload.completed_by.strip() or row["assigned_cleaner"] or "Cleaner"
        conn.execute(
            "UPDATE turnovers SET status='ready', completed_at=?, completed_by=?, updated_at=? WHERE id=?",
            (ts, by_name, ts, row["id"]),
        )
        conn.commit()
        updated = conn.execute("SELECT * FROM turnovers WHERE id = ?", (row["id"],)).fetchone()
    return row_to_turnover(updated, base_url=base_url)


# ---------------------------------------------------------------------------
# MCP (Model Context Protocol) — Streamable HTTP JSON-RPC 2.0 Endpoint
# ---------------------------------------------------------------------------

MCP_TOOLS = [
    {
        "name": "create_turnover",
        "description": (
            "Create a live short-term rental cleaning turnover checklist in TurnBoard from a guest checkout message "
            "or host note. Returns the host dashboard edit URL and the mobile-friendly cleaner link."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "property_name": {"type": "string", "description": "Rental unit name, e.g. 'Beach Villa #3'"},
                "unit_address": {"type": "string", "description": "Optional street address or neighborhood"},
                "checkout_date": {"type": "string", "description": "Date in YYYY-MM-DD format"},
                "checkout_time": {"type": "string", "description": "Guest checkout time, e.g. '11:00'", "default": "11:00"},
                "next_checkin_time": {"type": "string", "description": "Next guest check-in time, e.g. '15:00'", "default": "15:00"},
                "assigned_cleaner": {"type": "string", "description": "Cleaner name if known"},
                "priority": {"type": "string", "enum": ["normal", "urgent"], "default": "normal"},
                "guest_notes": {"type": "string", "description": "Special notes from outgoing/incoming guests (pets, crib, stain, early check-in)"},
                "access_code": {"type": "string", "description": "Door lock / lockbox code for cleaner"},
                "tasks": {
                    "type": "array",
                    "description": "Room-by-room cleaning and restocking tasks",
                    "items": {
                        "type": "object",
                        "properties": {
                            "room": {"type": "string", "default": "General"},
                            "label": {"type": "string"},
                            "required": {"type": "boolean", "default": True},
                        },
                        "required": ["label"],
                    },
                },
            },
            "required": ["property_name", "tasks"],
        },
    },
    {
        "name": "list_turnovers",
        "description": "List all scheduled, in-progress, and ready turnovers in TurnBoard with progress and issue counts.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "get_turnover",
        "description": "Fetch full details of a turnover job including checklist items and any reported maintenance issues.",
        "inputSchema": {
            "type": "object",
            "properties": {"job_id": {"type": "string", "description": "Turnover ID, e.g. tb_demo01"}},
            "required": ["job_id"],
        },
    },
    {
        "name": "update_turnover",
        "description": "Update an existing turnover job's schedule, cleaner, priority, notes, status, or task list.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "job_id": {"type": "string"},
                "property_name": {"type": "string"},
                "checkout_date": {"type": "string"},
                "checkout_time": {"type": "string"},
                "next_checkin_time": {"type": "string"},
                "assigned_cleaner": {"type": "string"},
                "priority": {"type": "string", "enum": ["normal", "urgent"]},
                "status": {"type": "string", "enum": ["scheduled", "in_progress", "ready"]},
                "guest_notes": {"type": "string"},
                "access_code": {"type": "string"},
                "tasks": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "room": {"type": "string"},
                            "label": {"type": "string"},
                            "required": {"type": "boolean"},
                            "done": {"type": "boolean"},
                        },
                        "required": ["label"],
                    },
                },
            },
            "required": ["job_id"],
        },
    },
]


def handle_mcp_tool_call(name: str, arguments: dict[str, Any], base_url: str) -> dict[str, Any]:
    if name == "create_turnover":
        job = create_turnover_record(arguments, created_via="claude_mcp", base_url=base_url)
        summary = (
            f"Turnover created in TurnBoard!\n"
            f"- ID: {job['id']}\n"
            f"- Property: {job['property_name']}\n"
            f"- Window: {job['checkout_date']} · {job['checkout_time']} → {job['next_checkin_time']}\n"
            f"- Priority: {job['priority'].upper()} | Tasks: {job['total_count']}\n"
            f"- Edit in Host Dashboard: {job['edit_url']}\n"
            f"- Share with Cleaner (no login needed): {job['cleaner_url']}"
        )
        return {
            "content": [
                {"type": "text", "text": summary},
                {"type": "text", "text": json.dumps(job, indent=2)},
            ],
            "isError": False,
        }

    if name == "list_turnovers":
        with get_conn() as conn:
            rows = conn.execute("SELECT * FROM turnovers ORDER BY updated_at DESC").fetchall()
        jobs = [row_to_turnover(r, base_url=base_url) for r in rows]
        lines = [
            f"• {j['id']} | {j['property_name']} | {j['checkout_date']} {j['checkout_time']}→{j['next_checkin_time']} "
            f"| {j['status']} ({j['done_count']}/{j['total_count']} tasks, {len(j['issues'])} issues) | {j['cleaner_url']}"
            for j in jobs
        ]
        return {"content": [{"type": "text", "text": "Turnovers in TurnBoard:\n" + ("\n".join(lines) or "(none)")}], "isError": False}

    if name == "get_turnover":
        jid = str(arguments.get("job_id", "")).strip()
        with get_conn() as conn:
            row = conn.execute("SELECT * FROM turnovers WHERE id = ?", (jid,)).fetchone()
        if not row:
            return {"content": [{"type": "text", "text": f"Turnover '{jid}' not found."}], "isError": True}
        return {"content": [{"type": "text", "text": json.dumps(row_to_turnover(row, base_url=base_url), indent=2)}], "isError": False}

    if name == "update_turnover":
        jid = str(arguments.get("job_id", "")).strip()
        patch = {k: v for k, v in arguments.items() if k != "job_id"}
        try:
            j = update_turnover_record(jid, patch, base_url=base_url)
        except HTTPException as exc:
            return {"content": [{"type": "text", "text": exc.detail}], "isError": True}
        return {
            "content": [{"type": "text", "text": f"Updated turnover {j['id']} ({j['property_name']}). Status: {j['status']}. Cleaner link: {j['cleaner_url']}"}],
            "isError": False,
        }

    return {"content": [{"type": "text", "text": f"Unknown tool: {name}"}], "isError": True}


@app.post("/mcp")
async def mcp_endpoint(request: Request) -> Response:
    base_url = get_base_url(request)
    session_id = request.headers.get("mcp-session-id") or uuid.uuid4().hex
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})

    is_batch = isinstance(body, list)
    messages = body if is_batch else [body]
    responses = []

    for msg in messages:
        if not isinstance(msg, dict):
            continue
        method = msg.get("method", "")
        msg_id = msg.get("id")
        params = msg.get("params") or {}

        if msg_id is None and method.startswith("notifications/"):
            continue

        if method == "initialize":
            responses.append({
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "protocolVersion": params.get("protocolVersion") or "2025-03-26",
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": "TurnBoard MCP", "version": "1.0.0"},
                },
            })
        elif method == "ping":
            responses.append({"jsonrpc": "2.0", "id": msg_id, "result": {}})
        elif method == "tools/list":
            responses.append({"jsonrpc": "2.0", "id": msg_id, "result": {"tools": MCP_TOOLS}})
        elif method == "tools/call":
            try:
                res = handle_mcp_tool_call(params.get("name", ""), params.get("arguments") or {}, base_url=base_url)
                responses.append({"jsonrpc": "2.0", "id": msg_id, "result": res})
            except Exception as exc:
                responses.append({"jsonrpc": "2.0", "id": msg_id, "result": {"content": [{"type": "text", "text": f"Error: {exc}"}], "isError": True}})
        else:
            responses.append({"jsonrpc": "2.0", "id": msg_id, "error": {"code": -32601, "message": f"Method not found: {method}"}})

    headers = {"Mcp-Session-Id": session_id}
    if not responses:
        return Response(status_code=202, headers=headers)
    return JSONResponse(content=responses if is_batch else responses[0], headers=headers)


@app.get("/mcp")
def mcp_info(request: Request) -> dict[str, Any]:
    base_url = get_base_url(request)
    return {
        "name": "TurnBoard MCP Server",
        "protocol": "MCP Streamable HTTP (JSON-RPC 2.0)",
        "endpoint": f"{base_url}/mcp",
        "ai_inside": False,
        "tools": [t["name"] for t in MCP_TOOLS],
        "claude_setup": {
            "claude_ai": f"Settings -> Connectors -> Add custom connector -> URL: {base_url}/mcp",
            "claude_desktop": {
                "mcpServers": {
                    "turnboard": {"command": "npx", "args": ["-y", "mcp-remote", f"{base_url}/mcp"]}
                }
            },
        },
    }


# ---------------------------------------------------------------------------
# Web UI — Host Operations Dashboard (/) and Mobile Cleaner Checklist (/t/{token})
# ---------------------------------------------------------------------------

DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>TurnBoard — Rental Cleaning Turnovers Powered by Claude MCP</title>
  <style>
    :root {
      --bg: #f6f8f7;
      --card: #ffffff;
      --ink: #0f172a;
      --muted: #64748b;
      --line: #e2e8f0;
      --teal: #0f766e;
      --teal-hover: #115e59;
      --teal-soft: #f0fdfa;
      --amber: #b45309;
      --amber-soft: #fffbeb;
      --red: #b91c1c;
      --red-soft: #fef2f2;
      --indigo: #4338ca;
      --indigo-soft: #eef2ff;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
      background: var(--bg); color: var(--ink); line-height: 1.45;
    }
    header { background: #fff; border-bottom: 1px solid var(--line); position: sticky; top: 0; z-index: 20; }
    .nav {
      max-width: 1220px; margin: 0 auto; padding: 14px 20px;
      display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap;
    }
    .brand { display: flex; align-items: center; gap: 10px; font-weight: 800; font-size: 18px; letter-spacing: -0.02em; }
    .brand-mark {
      width: 30px; height: 30px; border-radius: 8px; background: var(--teal); color: #fff;
      display: grid; place-items: center; font-weight: 800; font-size: 15px;
    }
    .badge-zero {
      font-size: 11px; font-weight: 600; color: var(--teal); background: var(--teal-soft);
      border: 1px solid #99f6e4; padding: 2px 9px; border-radius: 999px;
    }
    .actions { display: flex; gap: 8px; align-items: center; }
    button, .btn {
      font: inherit; font-size: 13px; font-weight: 600; border-radius: 8px; padding: 8px 14px;
      cursor: pointer; border: 1px solid var(--line); background: #fff; color: var(--ink);
      text-decoration: none; display: inline-flex; align-items: center; gap: 6px;
    }
    button:hover, .btn:hover { background: #f1f5f9; }
    .btn-primary { background: var(--teal); border-color: var(--teal); color: #fff; }
    .btn-primary:hover { background: var(--teal-hover); }
    .btn-mcp { background: var(--indigo-soft); border-color: #c7d2fe; color: var(--indigo); }
    .btn-danger { color: var(--red); border-color: #fecaca; }
    .btn-danger:hover { background: var(--red-soft); }

    .container { max-width: 1220px; margin: 0 auto; padding: 20px; }
    .kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 18px; }
    @media (max-width: 780px) { .kpis { grid-template-columns: repeat(2, 1fr); } }
    .kpi { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px; }
    .kpi-label { font-size: 12px; color: var(--muted); font-weight: 500; }
    .kpi-value { font-size: 24px; font-weight: 800; margin-top: 4px; letter-spacing: -0.02em; }

    .layout { display: grid; grid-template-columns: 390px 1fr; gap: 18px; align-items: start; }
    @media (max-width: 960px) { .layout { grid-template-columns: 1fr; } }

    .panel { background: var(--card); border: 1px solid var(--line); border-radius: 14px; overflow: hidden; }
    .panel-head {
      padding: 14px 16px; border-bottom: 1px solid var(--line);
      display: flex; align-items: center; justify-content: space-between; gap: 8px;
    }
    .panel-title { font-weight: 700; font-size: 14px; }

    .job-card { padding: 14px 16px; border-bottom: 1px solid var(--line); cursor: pointer; transition: background 0.12s; }
    .job-card:last-child { border-bottom: 0; }
    .job-card:hover { background: #f8fafc; }
    .job-card.active { background: var(--teal-soft); box-shadow: inset 3px 0 0 var(--teal); }
    .jc-top { display: flex; justify-content: space-between; gap: 8px; align-items: flex-start; }
    .jc-title { font-weight: 700; font-size: 14px; }
    .jc-window { font-size: 12px; color: var(--muted); margin-top: 2px; }
    .bar { height: 6px; background: #e2e8f0; border-radius: 999px; overflow: hidden; margin-top: 10px; }
    .bar-fill { height: 100%; background: var(--teal); transition: width 0.2s; }
    .badges { display: flex; gap: 6px; margin-top: 8px; flex-wrap: wrap; align-items: center; }

    .pill { font-size: 11px; font-weight: 650; padding: 2px 8px; border-radius: 999px; }
    .pill-scheduled { background: #f1f5f9; color: #475569; }
    .pill-in_progress { background: var(--amber-soft); color: var(--amber); border: 1px solid #fde68a; }
    .pill-ready { background: var(--teal-soft); color: var(--teal); border: 1px solid #99f6e4; }
    .pill-urgent { background: var(--red-soft); color: var(--red); border: 1px solid #fecaca; }
    .pill-mcp { background: var(--indigo-soft); color: var(--indigo); border: 1px solid #c7d2fe; }
    .pill-issue { background: var(--red-soft); color: var(--red); font-weight: 700; }

    .editor-body { padding: 18px; }
    .empty-state { padding: 54px 24px; text-align: center; color: var(--muted); }
    .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
    .grid-3 { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 12px; }
    @media (max-width: 640px) { .grid-2, .grid-3 { grid-template-columns: 1fr; } }

    label { display: block; font-size: 12px; font-weight: 600; color: #334155; margin-bottom: 4px; }
    input[type="text"], input[type="date"], input[type="time"], select, textarea {
      width: 100%; font: inherit; font-size: 13px; color: var(--ink);
      border: 1px solid var(--line); border-radius: 8px; padding: 8px 10px; background: #fff;
    }
    input:focus, select:focus, textarea:focus { outline: 2px solid #99f6e4; border-color: var(--teal); }
    textarea { resize: vertical; min-height: 60px; }

    .link-bar {
      display: flex; gap: 8px; align-items: center; flex-wrap: wrap;
      background: #f8fafc; border: 1px solid var(--line); border-radius: 10px; padding: 10px 12px; margin-bottom: 16px;
    }
    .link-bar code { font-size: 12px; color: var(--teal); word-break: break-all; flex: 1; }

    .issue-box {
      background: var(--red-soft); border: 1px solid #fecaca; color: #7f1d1d;
      border-radius: 10px; padding: 10px 14px; margin-bottom: 14px; font-size: 13px;
    }
    .ready-box {
      background: var(--teal-soft); border: 1px solid #99f6e4; color: #134e4a;
      border-radius: 10px; padding: 10px 14px; margin-bottom: 14px; font-size: 13px;
    }

    .section-label {
      font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em;
      color: var(--muted); margin: 18px 0 8px; display: flex; justify-content: space-between; align-items: center;
    }
    .tasks-table { width: 100%; border-collapse: collapse; }
    .tasks-table th { text-align: left; font-size: 11px; color: var(--muted); padding: 6px; border-bottom: 1px solid var(--line); }
    .tasks-table td { padding: 6px; border-bottom: 1px solid #f1f5f9; vertical-align: middle; }
    .editor-footer {
      display: flex; justify-content: space-between; align-items: center; gap: 10px;
      padding: 14px 18px; border-top: 1px solid var(--line); background: #f8fafc; flex-wrap: wrap;
    }

    dialog {
      border: 1px solid var(--line); border-radius: 16px; padding: 0; max-width: 580px; width: calc(100% - 28px);
      box-shadow: 0 20px 60px rgba(15,23,42,0.18);
    }
    dialog::backdrop { background: rgba(15,23,42,0.45); }
    .modal-head { padding: 16px 20px; border-bottom: 1px solid var(--line); display: flex; justify-content: space-between; align-items: center; }
    .modal-body { padding: 18px 20px; font-size: 13px; }
    pre { background: #0f172a; color: #e2e8f0; padding: 12px; border-radius: 10px; font-size: 12px; overflow-x: auto; margin: 8px 0 14px; }
    .toast {
      position: fixed; bottom: 20px; right: 20px; background: #0f172a; color: #fff;
      padding: 10px 16px; border-radius: 10px; font-size: 13px; font-weight: 500;
      opacity: 0; transform: translateY(10px); transition: all 0.2s; pointer-events: none; z-index: 50;
    }
    .toast.show { opacity: 1; transform: translateY(0); }
  </style>
</head>
<body>
  <header>
    <div class="nav">
      <div class="brand">
        <div class="brand-mark">T</div>
        <span>TurnBoard</span>
        <span class="badge-zero">0 AI inside · MCP powered</span>
      </div>
      <div class="actions">
        <button class="btn-mcp" onclick="openMcpModal()">Connect Claude (MCP)</button>
        <button class="btn-primary" onclick="createBlankJob()">+ New Turnover</button>
      </div>
    </div>
  </header>

  <main class="container">
    <section class="kpis">
      <div class="kpi"><div class="kpi-label">Active Turnovers</div><div class="kpi-value" id="kpi-total">0</div></div>
      <div class="kpi"><div class="kpi-label">Created by Claude MCP</div><div class="kpi-value" id="kpi-mcp">0</div></div>
      <div class="kpi"><div class="kpi-label">Units Ready for Guest</div><div class="kpi-value" id="kpi-ready">0</div></div>
      <div class="kpi"><div class="kpi-label">Flagged Maintenance Issues</div><div class="kpi-value" id="kpi-issues" style="color:var(--red);">0</div></div>
    </section>

    <div class="layout">
      <section class="panel">
        <div class="panel-head">
          <span class="panel-title">Turnover Queue</span>
          <button onclick="loadJobs()" style="padding:4px 10px;font-size:12px;">Refresh</button>
        </div>
        <div id="job-list"><div class="empty-state">Loading turnovers...</div></div>
      </section>

      <section class="panel" id="editor-panel">
        <div class="empty-state">Select a turnover to edit tasks, assign a cleaner, or copy the live cleaner link.</div>
      </section>
    </div>
  </main>

  <dialog id="mcp-modal">
    <div class="modal-head">
      <strong style="font-size:15px;">Connect Claude to TurnBoard (MCP)</strong>
      <button onclick="document.getElementById('mcp-modal').close()" style="padding:4px 10px;">Close</button>
    </div>
    <div class="modal-body">
      <p style="margin-top:0;color:var(--muted);">
        TurnBoard has <strong>zero AI inside</strong>. Hosts paste messy guest WhatsApp/Airbnb messages into their own Claude plan, and Claude creates live cleaning checklists in TurnBoard via MCP.
      </p>
      <label>Live MCP Endpoint URL</label>
      <div style="display:flex;gap:8px;margin-bottom:14px;">
        <input type="text" id="mcp-url-input" readonly />
        <button class="btn-primary" onclick="copyText(document.getElementById('mcp-url-input').value, 'MCP URL copied!')">Copy</button>
      </div>
      <label>Option A: Claude.ai (Web / Mobile)</label>
      <p style="margin:4px 0 12px;color:#334155;">Go to <strong>Settings → Connectors → Add custom connector</strong> and paste the URL above.</p>
      <label>Option B: Claude Desktop (claude_desktop_config.json)</label>
      <pre id="mcp-config-pre"></pre>
      <label>Demo prompt to paste in Claude:</label>
      <pre>"Create a turnover in TurnBoard for Beach Loft #3 in Goa.
Guest checked out early at 10am and had a golden retriever, so deep-vacuum the sofa.
Next VIP guests arrive at 3pm and need extra coffee pods and 4 fresh bath towels.
Mark it urgent, access code 3041#, assign cleaner Anita."</pre>
    </div>
  </dialog>

  <div class="toast" id="toast"></div>

  <script>
    let jobs = [];
    let selectedId = null;

    function esc(s) {
      return String(s ?? '').replace(/[&<>"']/g, c => ({ '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;' }[c]));
    }
    function toast(msg) {
      const el = document.getElementById('toast');
      el.textContent = msg;
      el.classList.add('show');
      setTimeout(() => el.classList.remove('show'), 2200);
    }
    function copyText(text, msg = 'Copied!') {
      navigator.clipboard.writeText(text).then(() => toast(msg)).catch(() => prompt('Copy this:', text));
    }
    function statusLabel(s) {
      return s === 'in_progress' ? 'In Progress' : s === 'ready' ? 'Ready for Guest' : 'Scheduled';
    }
    function openMcpModal() {
      const mcpUrl = `${window.location.origin}/mcp`;
      document.getElementById('mcp-url-input').value = mcpUrl;
      document.getElementById('mcp-config-pre').textContent = JSON.stringify({
        mcpServers: { turnboard: { command: "npx", args: ["-y", "mcp-remote", mcpUrl] } }
      }, null, 2);
      document.getElementById('mcp-modal').showModal();
    }

    async function loadJobs(keepSelected = true) {
      const res = await fetch('/api/turnovers');
      const data = await res.json();
      jobs = data.turnovers || [];
      document.getElementById('kpi-total').textContent = data.summary.total_jobs;
      document.getElementById('kpi-mcp').textContent = data.summary.mcp_created_count;
      document.getElementById('kpi-ready').textContent = data.summary.ready_count;
      document.getElementById('kpi-issues').textContent = data.summary.open_issues;

      const params = new URLSearchParams(window.location.search);
      const urlJobId = params.get('job');
      if (urlJobId && jobs.some(j => j.id === urlJobId)) selectedId = urlJobId;
      else if (!keepSelected || !selectedId || !jobs.some(j => j.id === selectedId)) selectedId = jobs[0]?.id || null;

      renderList();
      renderEditor();
    }

    function renderList() {
      const list = document.getElementById('job-list');
      if (!jobs.length) {
        list.innerHTML = `<div class="empty-state">No turnovers yet. Connect Claude via MCP or click <strong>+ New Turnover</strong>.</div>`;
        return;
      }
      list.innerHTML = jobs.map(j => `
        <div class="job-card ${j.id === selectedId ? 'active' : ''}" onclick="selectJob('${j.id}')">
          <div class="jc-top">
            <div class="jc-title">${esc(j.property_name)}</div>
            <span class="pill pill-${esc(j.status)}">${statusLabel(j.status)}</span>
          </div>
          <div class="jc-window">${esc(j.checkout_date)} · ${esc(j.checkout_time)} → ${esc(j.next_checkin_time)}${j.assigned_cleaner ? ' · ' + esc(j.assigned_cleaner) : ''}</div>
          <div class="bar"><div class="bar-fill" style="width:${j.progress_pct}%;"></div></div>
          <div class="badges">
            <span style="font-size:11px;color:var(--muted);font-weight:600;">${j.done_count}/${j.total_count} tasks done</span>
            ${j.priority === 'urgent' ? '<span class="pill pill-urgent">Urgent</span>' : ''}
            ${j.created_via === 'claude_mcp' ? '<span class="pill pill-mcp">Claude MCP</span>' : ''}
            ${j.issues.length ? `<span class="pill pill-issue">⚠ ${j.issues.length} issue${j.issues.length>1?'s':''}</span>` : ''}
          </div>
        </div>
      `).join('');
    }

    function selectJob(id) {
      selectedId = id;
      const url = new URL(window.location);
      url.searchParams.set('job', id);
      window.history.replaceState({}, '', url);
      renderList();
      renderEditor();
    }

    function renderEditor() {
      const panel = document.getElementById('editor-panel');
      const j = jobs.find(x => x.id === selectedId);
      if (!j) {
        panel.innerHTML = `<div class="empty-state">Select a turnover to inspect, edit, or share with your cleaner.</div>`;
        return;
      }
      const readyHtml = j.status === 'ready' ? `
        <div class="ready-box"><strong>✓ Unit marked Ready for Guest</strong>${j.completed_by ? ' by ' + esc(j.completed_by) : ''}${j.completed_at ? ' at ' + new Date(j.completed_at).toLocaleString() : ''}.</div>` : '';
      const issueHtml = j.issues.length ? `
        <div class="issue-box">
          <strong>⚠ Flagged Issue${j.issues.length>1?'s':''} from Cleaner:</strong>
          ${j.issues.map(iss => `<div style="margin-top:4px;">• ${esc(iss.text)} <span style="opacity:.75;">(${esc(iss.reported_by)})</span></div>`).join('')}
        </div>` : '';

      panel.innerHTML = `
        <div class="panel-head">
          <div>
            <span class="panel-title">Edit Turnover</span>
            <span style="font-size:12px;color:var(--muted);margin-left:8px;">${esc(j.id)}</span>
            ${j.created_via === 'claude_mcp' ? '<span class="pill pill-mcp" style="margin-left:6px;">Created by Claude</span>' : ''}
          </div>
          <a class="btn" href="${esc(j.cleaner_url)}" target="_blank">Open Cleaner Link ↗</a>
        </div>
        <div class="editor-body">
          ${readyHtml}
          ${issueHtml}
          <div class="link-bar">
            <span style="font-size:12px;font-weight:600;color:var(--muted);">Cleaner Checklist Link (no login):</span>
            <code>${esc(j.cleaner_url)}</code>
            <button onclick="copyText('${esc(j.cleaner_url)}', 'Cleaner link copied!')" style="padding:5px 10px;font-size:12px;">Copy Link</button>
          </div>

          <div class="grid-2">
            <div><label>Property Name</label><input type="text" id="ed-prop" value="${esc(j.property_name)}" /></div>
            <div><label>Unit Address / Area</label><input type="text" id="ed-addr" value="${esc(j.unit_address)}" /></div>
          </div>
          <div class="grid-3" style="margin-top:12px;">
            <div><label>Turnover Date</label><input type="date" id="ed-date" value="${esc(j.checkout_date)}" /></div>
            <div><label>Checkout Time</label><input type="time" id="ed-out" value="${esc(j.checkout_time)}" /></div>
            <div><label>Next Check-in</label><input type="time" id="ed-in" value="${esc(j.next_checkin_time)}" /></div>
          </div>
          <div class="grid-3" style="margin-top:12px;">
            <div><label>Assigned Cleaner</label><input type="text" id="ed-cleaner" value="${esc(j.assigned_cleaner)}" placeholder="e.g. Meera K." /></div>
            <div><label>Door Lock Code</label><input type="text" id="ed-code" value="${esc(j.access_code)}" placeholder="e.g. 4829#" /></div>
            <div>
              <label>Priority & Status</label>
              <div style="display:flex;gap:6px;">
                <select id="ed-priority">
                  <option value="normal" ${j.priority==='normal'?'selected':''}>Normal</option>
                  <option value="urgent" ${j.priority==='urgent'?'selected':''}>Urgent</option>
                </select>
                <select id="ed-status">
                  <option value="scheduled" ${j.status==='scheduled'?'selected':''}>Scheduled</option>
                  <option value="in_progress" ${j.status==='in_progress'?'selected':''}>In Progress</option>
                  <option value="ready" ${j.status==='ready'?'selected':''}>Ready</option>
                </select>
              </div>
            </div>
          </div>

          <div style="margin-top:12px;">
            <label>Guest Notes (for the cleaner)</label>
            <textarea id="ed-notes">${esc(j.guest_notes)}</textarea>
          </div>

          <div class="section-label">
            <span>Checklist Tasks (${j.done_count}/${j.total_count} done)</span>
            <button type="button" onclick="addTaskRow()" style="padding:4px 10px;font-size:12px;">+ Add Task</button>
          </div>
          <table class="tasks-table">
            <thead><tr><th style="width:8%;">Done</th><th style="width:22%;">Room</th><th style="width:62%;">Task</th><th style="width:8%;"></th></tr></thead>
            <tbody id="ed-tasks-body"></tbody>
          </table>
        </div>
        <div class="editor-footer">
          <button class="btn-danger" onclick="deleteJob('${j.id}')">Delete</button>
          <button class="btn-primary" onclick="saveJob()">Save Changes</button>
        </div>
      `;

      const tbody = document.getElementById('ed-tasks-body');
      j.tasks.forEach(t => appendTaskRow(tbody, t));
    }

    function appendTaskRow(tbody, t = { id: '', room: 'General', label: '', done: false, required: true }) {
      const tr = document.createElement('tr');
      tr.dataset.id = t.id || '';
      tr.innerHTML = `
        <td style="text-align:center;"><input type="checkbox" class="tk-done" ${t.done?'checked':''} /></td>
        <td><input type="text" class="tk-room" value="${esc(t.room)}" placeholder="Room" /></td>
        <td><input type="text" class="tk-label" value="${esc(t.label)}" placeholder="Task description" /></td>
        <td><button type="button" onclick="this.closest('tr').remove()" style="padding:5px 8px;color:var(--red);">×</button></td>
      `;
      tbody.appendChild(tr);
    }

    function addTaskRow() {
      const tbody = document.getElementById('ed-tasks-body');
      if (tbody) appendTaskRow(tbody);
    }

    function collectTasks() {
      return [...document.querySelectorAll('#ed-tasks-body tr')].map(tr => ({
        id: tr.dataset.id || undefined,
        done: tr.querySelector('.tk-done').checked,
        room: tr.querySelector('.tk-room').value.trim() || 'General',
        label: tr.querySelector('.tk-label').value.trim() || 'Cleaning task',
        required: true,
      }));
    }

    async function saveJob() {
      if (!selectedId) return;
      const payload = {
        property_name: document.getElementById('ed-prop').value.trim(),
        unit_address: document.getElementById('ed-addr').value.trim(),
        checkout_date: document.getElementById('ed-date').value,
        checkout_time: document.getElementById('ed-out').value,
        next_checkin_time: document.getElementById('ed-in').value,
        assigned_cleaner: document.getElementById('ed-cleaner').value.trim(),
        access_code: document.getElementById('ed-code').value.trim(),
        priority: document.getElementById('ed-priority').value,
        status: document.getElementById('ed-status').value,
        guest_notes: document.getElementById('ed-notes').value.trim(),
        tasks: collectTasks(),
      };
      const res = await fetch(`/api/turnovers/${selectedId}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      });
      if (!res.ok) return toast('Failed to save');
      toast('Turnover updated!');
      await loadJobs(true);
    }

    async function createBlankJob() {
      const res = await fetch('/api/turnovers', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ property_name: 'New Rental Unit', tasks: [{ room: 'Bedroom', label: 'Change linens & vacuum floor' }] }),
      });
      const created = await res.json();
      selectedId = created.id;
      toast('New turnover created');
      await loadJobs(true);
    }

    async function deleteJob(id) {
      if (!confirm('Delete this turnover?')) return;
      await fetch(`/api/turnovers/${id}`, { method: 'DELETE' });
      selectedId = null;
      toast('Deleted');
      await loadJobs(false);
    }

    loadJobs();
  </script>
</body>
</html>
"""

CLEANER_VIEW_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Cleaner Checklist — TurnBoard</title>
  <style>
    :root { --bg:#f1f5f9; --card:#fff; --ink:#0f172a; --muted:#64748b; --line:#e2e8f0; --teal:#0f766e; --teal-soft:#f0fdfa; --red:#b91c1c; --red-soft:#fef2f2; }
    * { box-sizing: border-box; }
    body { margin:0; font-family:-apple-system,BlinkMacSystemFont,"Inter","Segoe UI",Roboto,sans-serif; background:var(--bg); color:var(--ink); padding:18px 14px 48px; }
    .sheet { max-width:520px; margin:0 auto; background:var(--card); border:1px solid var(--line); border-radius:18px; overflow:hidden; box-shadow:0 12px 34px rgba(15,23,42,.08); }
    .top { background:linear-gradient(135deg,#0f766e 0%,#115e59 100%); color:#fff; padding:22px 20px; }
    .eyebrow { font-size:11px; text-transform:uppercase; letter-spacing:.08em; opacity:.8; font-weight:700; }
    h1 { margin:4px 0 6px; font-size:22px; }
    .meta { font-size:13px; opacity:.92; }
    .code-pill { display:inline-block; margin-top:10px; background:rgba(255,255,255,.18); padding:4px 10px; border-radius:8px; font-size:13px; font-weight:700; }
    .body { padding:18px 20px; }
    .prog-wrap { margin-bottom:16px; }
    .prog-top { display:flex; justify-content:space-between; font-size:13px; font-weight:700; margin-bottom:6px; }
    .bar { height:10px; background:#e2e8f0; border-radius:999px; overflow:hidden; }
    .bar-fill { height:100%; background:var(--teal); transition:width .2s; }
    .notes { background:#fffbeb; border:1px solid #fde68a; border-radius:12px; padding:12px 14px; font-size:13px; color:#78350f; margin-bottom:16px; }
    .task {
      display:flex; align-items:flex-start; gap:12px; padding:13px 14px; border:1px solid var(--line);
      border-radius:12px; margin-bottom:9px; cursor:pointer; background:#fff; transition:.12s;
    }
    .task.done { background:var(--teal-soft); border-color:#99f6e4; }
    .task input { width:20px; height:20px; accent-color:var(--teal); margin-top:1px; flex-shrink:0; }
    .t-room { font-size:11px; font-weight:700; text-transform:uppercase; color:var(--teal); letter-spacing:.04em; }
    .t-label { font-size:14px; font-weight:600; margin-top:1px; }
    .task.done .t-label { text-decoration:line-through; color:#64748b; }
    .box { margin-top:18px; border-top:1px solid var(--line); padding-top:16px; }
    label { display:block; font-size:12px; font-weight:700; color:#334155; margin-bottom:5px; }
    input[type="text"], textarea { width:100%; font:inherit; font-size:14px; padding:10px 12px; border:1px solid var(--line); border-radius:10px; margin-bottom:10px; }
    .btn { width:100%; font:inherit; font-size:14px; font-weight:700; border-radius:10px; padding:12px; cursor:pointer; border:0; }
    .btn-ready { background:var(--teal); color:#fff; margin-top:8px; }
    .btn-issue { background:#fff; color:var(--red); border:1px solid #fecaca; }
    .issue-item { background:var(--red-soft); color:#7f1d1d; padding:8px 12px; border-radius:8px; font-size:13px; margin-bottom:8px; }
    .ready-banner { background:var(--teal-soft); border:1px solid #99f6e4; color:#134e4a; padding:14px; border-radius:12px; text-align:center; font-weight:700; margin-top:14px; }
    .footer { text-align:center; font-size:12px; color:var(--muted); margin-top:14px; }
  </style>
</head>
<body>
  <div class="sheet" id="sheet"><div class="body" style="text-align:center;padding:42px;color:var(--muted);">Loading checklist...</div></div>
  <div class="footer">Powered by <strong>TurnBoard</strong> · Live turnover checklist</div>

  <script>
    const TOKEN = "__SHARE_TOKEN__";
    let job = null;
    function esc(s){ return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }

    async function load() {
      const res = await fetch(`/api/public/${TOKEN}`);
      if (!res.ok) {
        document.getElementById('sheet').innerHTML = `<div class="body" style="text-align:center;padding:42px;"><h2>Link not found</h2></div>`;
        return;
      }
      job = await res.json();
      render();
    }

    async function toggleTask(id, done) {
      const res = await fetch(`/api/public/${TOKEN}/tasks/${id}`, {
        method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ done })
      });
      if (res.ok) { job = await res.json(); render(); }
    }

    async function flagIssue() {
      const text = document.getElementById('iss-text').value.trim();
      const by = document.getElementById('cleaner-name').value.trim() || job.assigned_cleaner || 'Cleaner';
      if (!text) return alert('Describe the issue first.');
      const res = await fetch(`/api/public/${TOKEN}/issues`, {
        method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ text, reported_by: by })
      });
      if (res.ok) { job = await res.json(); render(); }
    }

    async function markReady() {
      const by = document.getElementById('cleaner-name').value.trim() || job.assigned_cleaner || 'Cleaner';
      const res = await fetch(`/api/public/${TOKEN}/complete`, {
        method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ completed_by: by })
      });
      if (res.ok) { job = await res.json(); render(); }
    }

    function render() {
      document.getElementById('sheet').innerHTML = `
        <div class="top">
          <div class="eyebrow">${job.priority === 'urgent' ? '⚡ Urgent Turnover' : 'Cleaning Turnover'}</div>
          <h1>${esc(job.property_name)}</h1>
          <div class="meta">${esc(job.checkout_date)} · Out ${esc(job.checkout_time)} → Next guest ${esc(job.next_checkin_time)}</div>
          ${job.unit_address ? `<div class="meta" style="opacity:.82;margin-top:2px;">${esc(job.unit_address)}</div>` : ''}
          ${job.access_code ? `<div class="code-pill">Door Code: ${esc(job.access_code)}</div>` : ''}
        </div>
        <div class="body">
          <div class="prog-wrap">
            <div class="prog-top"><span>Checklist Progress</span><span>${job.done_count}/${job.total_count} (${job.progress_pct}%)</span></div>
            <div class="bar"><div class="bar-fill" style="width:${job.progress_pct}%;"></div></div>
          </div>

          ${job.guest_notes ? `<div class="notes"><strong>Host / Guest Note:</strong><br/>${esc(job.guest_notes)}</div>` : ''}

          ${job.tasks.map(t => `
            <div class="task ${t.done ? 'done' : ''}" onclick="toggleTask('${esc(t.id)}', ${!t.done})">
              <input type="checkbox" ${t.done ? 'checked' : ''} onclick="event.stopPropagation();toggleTask('${esc(t.id)}', this.checked)" />
              <div>
                <div class="t-room">${esc(t.room)}</div>
                <div class="t-label">${esc(t.label)}</div>
              </div>
            </div>
          `).join('')}

          <div class="box">
            <label>Report a Maintenance Issue or Damage (instant alert to host)</label>
            ${job.issues.map(i => `<div class="issue-item">⚠ ${esc(i.text)} — <em>${esc(i.reported_by)}</em></div>`).join('')}
            <input type="text" id="iss-text" placeholder="e.g. Balcony latch loose, coffee machine needs descale" />
            <button class="btn btn-issue" onclick="flagIssue()">⚠ Flag Issue for Host</button>
          </div>

          <div class="box">
            <label>Your Name</label>
            <input type="text" id="cleaner-name" value="${esc(job.assigned_cleaner)}" placeholder="e.g. Meera K." />
            ${job.status === 'ready'
              ? `<div class="ready-banner">✓ Marked Ready for Guest${job.completed_by ? ' by ' + esc(job.completed_by) : ''}</div>`
              : `<button class="btn btn-ready" onclick="markReady()">✓ Mark Unit Ready for Guest</button>`}
          </div>
        </div>
      `;
    }

    load();
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def dashboard_page() -> HTMLResponse:
    return HTMLResponse(content=DASHBOARD_HTML)


@app.get("/t/{share_token}", response_class=HTMLResponse)
def cleaner_page(share_token: str) -> HTMLResponse:
    return HTMLResponse(content=CLEANER_VIEW_HTML.replace("__SHARE_TOKEN__", share_token))
