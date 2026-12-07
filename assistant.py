"""Read-only answers about Steady Drywall jobs.

The model only sees a snapshot of the database. This module never inserts,
updates, or deletes rows. When no API key is set, the page says so and the
rest of the app keeps working.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

import jobs

_SYSTEM = (
    "You answer questions for Max at Steady Drywall LLC, a 50/50 partnership "
    "in Montana. Use only the JSON data in the user message. Crew members are "
    "paid a price for each job, not by the hour. A rough hours count is not "
    "pay. Sundays are off, Saturdays are allowed, and 11 AM to 12 PM should be "
    "avoided. You cannot create, edit, or delete anything. If the data does not "
    "say, say you do not see it. Answer in a few short sentences a person can "
    "read on a phone. Do not invent customers, amounts, dates, or phone numbers."
)


def configured() -> dict[str, str] | None:
    """Return the provider settings, or None when Max has not set a key."""
    openai_key = os.environ.get("OPENAI_API_KEY", "").strip()
    if openai_key:
        base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/")
        model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
        return {"key": openai_key, "base": base or "https://api.openai.com/v1", "model": model, "label": "OpenAI"}
    xai_key = os.environ.get("XAI_API_KEY", "").strip()
    if xai_key:
        base = os.environ.get("XAI_BASE_URL", "https://api.x.ai/v1").strip().rstrip("/")
        model = os.environ.get("XAI_MODEL", "grok-3").strip() or "grok-3"
        return {"key": xai_key, "base": base or "https://api.x.ai/v1", "model": model, "label": "xAI"}
    return None


def provider_label() -> str:
    settings = configured()
    if not settings:
        return ""
    return settings["label"]


def snapshot(db: Any) -> dict[str, Any]:
    """Facts the assistant is allowed to see. No passwords and no API keys."""
    start, end = jobs.week_bounds()
    packed = []
    for row in jobs.list_jobs(db)[:80]:
        notes = row["notes"] or ""
        if len(notes) > 400:
            notes = notes[:399].rstrip() + "..."
        packed.append(
            {
                "id": int(row["id"]),
                "customer": row["customer"],
                "customer_phone": row["customer_phone"] or "",
                "job_name": row["job_name"],
                "street_address": row["street_address"],
                "town": row["town"] or "",
                "status": jobs.status_label(row["status"]),
                "crew": row["crew"] or "",
                "start_date": row["start_date"],
                "target_finish": row["target_finish"],
                "appointment_time": row["appointment_time"],
                "hours": row["hours"],
                "labor_mode": row["labor_mode"] or "flat",
                "labor_price": row["amount"],
                "notes": notes,
                "schedule_warnings": jobs.schedule_warnings(row["start_date"], row["appointment_time"]),
                "materials": [jobs.material_to_dict(item) for item in jobs.list_materials(db, int(row["id"]))],
                "crew_pay": [jobs.assignment_to_dict(item) for item in jobs.list_assignments(db, job_id=int(row["id"]))],
                "totals": jobs.costing_for_job(db, row),
            }
        )
    unpaid = []
    for row in jobs.unpaid_invoices(db)[:40]:
        unpaid.append(
            {
                "invoice_number": row["invoice_number"],
                "address": row["address"],
                "amount": row["amount"],
                "status": row["status"],
                "job_id": int(row["job_id"]) if row["job_id"] else None,
            }
        )
    return {
        "today": jobs.today_local().isoformat(),
        "this_week": {"start": start, "end": end},
        "jobs": packed,
        "logistics": jobs.logistics_items(db)[:80],
        "crew": jobs.crew_directory(db),
        "unpaid_invoices": unpaid,
        "unreviewed_count": jobs.unreviewed_count(db),
    }


def answer(db: Any, question: str) -> str:
    settings = configured()
    if not settings:
        raise RuntimeError("AI isn't configured yet.")
    text = (question or "").strip()
    if not text:
        raise ValueError("Ask a question first.")
    return complete(settings, text[:1000], snapshot(db))


def complete(settings: dict[str, str], question: str, data: dict[str, Any]) -> str:
    """Call the chat API. The payload has no tools that can write."""
    payload = {
        "model": settings["model"],
        "temperature": 0,
        "messages": [
            {"role": "system", "content": _SYSTEM},
            {
                "role": "user",
                "content": "Question:\n" + question + "\n\nData:\n" + json.dumps(data, default=str),
            },
        ],
    }
    request = urllib.request.Request(
        f"{settings['base']}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {settings['key']}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            body = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"The assistant request failed ({exc.code}).") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError("The assistant request failed.") from exc
    try:
        content = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("The assistant returned an empty answer.") from exc
    text = str(content or "").strip()
    if not text:
        raise RuntimeError("The assistant returned an empty answer.")
    return text[:4000]
