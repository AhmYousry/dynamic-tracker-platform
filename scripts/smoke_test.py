"""End-to-end smoke test + demo seeder.

Drives the full public API against a *running* server, exercising every major
module and leaving demo data behind. Use it to confirm a deployment works and
to populate a fresh database for manual exploration.

Usage:
    # 1. Bring the stack up (applies migrations automatically)
    docker compose up --build -d
    # 2. Run the smoke test
    python -m scripts.smoke_test
    #    or against a custom host:
    BASE_URL=http://localhost:8000 python -m scripts.smoke_test

Exit code is 0 if every check passes, 1 otherwise. It only uses user-scoped
endpoints, so no admin bootstrap is required (template/category creation, which
is admin-only, is intentionally skipped).
"""

from __future__ import annotations

import asyncio
import os
import sys
import uuid
from datetime import date, datetime, timezone
from typing import Any

import httpx

BASE_URL = os.environ.get("BASE_URL", "http://localhost:8000")
API = "/api/v1"

# ── tiny check harness ───────────────────────────────────────────────────────

_PASSED = 0
_FAILED = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global _PASSED, _FAILED
    # ASCII-only output — Windows consoles (cp1252) can't print ✓/✗ or ANSI.
    mark = "PASS" if ok else "FAIL"
    line = f"  [{mark}] {name}"
    if detail and not ok:
        line += f"  ->  {detail}"
    print(line)
    if ok:
        _PASSED += 1
    else:
        _FAILED += 1


def section(title: str) -> None:
    print(f"\n== {title} ==")


def _field_id(tracker: dict[str, Any], name: str) -> str:
    return next(f["id"] for f in tracker["fields"] if f["field_name"] == name)


async def main() -> int:
    suffix = uuid.uuid4().hex[:8]
    creds = {
        "email": f"demo_{suffix}@example.com",
        "username": f"demo_{suffix}",
        "password": "correct-horse-battery-staple",
    }
    today = datetime.now(timezone.utc).date().isoformat()

    async with httpx.AsyncClient(base_url=BASE_URL, timeout=30.0) as client:
        # ── Health ──────────────────────────────────────────────────────────
        section("Health")
        r = await client.get("/health")
        check("GET /health", r.status_code == 200, r.text)
        r = await client.get("/health/ready")
        check(
            "GET /health/ready (db + redis)",
            r.status_code == 200 and r.json()["status"] == "ok",
            r.text,
        )

        # ── Auth ────────────────────────────────────────────────────────────
        section("Auth")
        r = await client.post(f"{API}/auth/register", json=creds)
        check("register", r.status_code == 201, r.text)

        r = await client.post(
            f"{API}/auth/login",
            json={"identifier": creds["email"], "password": creds["password"]},
        )
        check("login", r.status_code == 200, r.text)
        token = r.json()["access_token"]
        H = {"Authorization": f"Bearer {token}"}

        r = await client.get(f"{API}/auth/me", headers=H)
        check("me", r.status_code == 200 and r.json()["username"] == creds["username"])

        # ── Tracker + fields ────────────────────────────────────────────────
        section("Trackers")
        tracker_payload = {
            "name": "Daily Health",
            "icon": "heart",
            "color": "#e11d48",
            "fields": [
                {"field_name": "Weight", "field_type": "number", "unit": "kg", "required": True},
                {"field_name": "Workout", "field_type": "boolean"},
                {"field_name": "Wake time", "field_type": "time"},
                {
                    "field_name": "Mood",
                    "field_type": "select",
                    "options_json": {"options": ["great", "ok", "low"]},
                },
            ],
        }
        r = await client.post(f"{API}/trackers", json=tracker_payload, headers=H)
        check("create custom tracker", r.status_code == 201, r.text)
        tracker = r.json()
        tid = tracker["id"]
        weight_f = _field_id(tracker, "Weight")
        workout_f = _field_id(tracker, "Workout")
        wake_f = _field_id(tracker, "Wake time")
        mood_f = _field_id(tracker, "Mood")

        r = await client.get(f"{API}/trackers?search=Health", headers=H)
        check("list / search trackers", r.status_code == 200 and r.json()["total"] >= 1)

        # ── Entries (drives streaks) ────────────────────────────────────────
        section("Entries")
        samples = [
            {"Weight": 72.5, "Workout": True, "Wake time": "07:15:00", "Mood": "great"},
            {"Weight": 72.1, "Workout": False, "Wake time": "08:00:00", "Mood": "ok"},
            {"Weight": 71.8, "Workout": True, "Wake time": "06:50:00", "Mood": "great"},
        ]
        created = 0
        for s in samples:
            body = {
                "values": [
                    {"field_id": weight_f, "value": s["Weight"]},
                    {"field_id": workout_f, "value": s["Workout"]},
                    {"field_id": wake_f, "value": s["Wake time"]},
                    {"field_id": mood_f, "value": s["Mood"]},
                ]
            }
            r = await client.post(f"{API}/trackers/{tid}/entries", json=body, headers=H)
            if r.status_code == 201:
                created += 1
        check(f"create {len(samples)} entries", created == len(samples))

        # Validation: invalid select value rejected
        r = await client.post(
            f"{API}/trackers/{tid}/entries",
            json={"values": [{"field_id": mood_f, "value": "euphoric"}]},
            headers=H,
        )
        check("entry validation rejects bad select", r.status_code == 422)

        r = await client.get(f"{API}/trackers/{tid}/entries", headers=H)
        check("list entries", r.status_code == 200 and r.json()["total"] == created)

        # ── Analytics ───────────────────────────────────────────────────────
        section("Analytics")
        r = await client.get(
            f"{API}/trackers/{tid}/analytics/fields/{weight_f}?view=daily", headers=H
        )
        ok = r.status_code == 200 and r.json()["result"]["kind"] == "number"
        check("number analytics (avg/min/max/trend/growth)", ok, r.text)

        r = await client.get(
            f"{API}/trackers/{tid}/analytics/fields/{workout_f}?view=weekly", headers=H
        )
        check("boolean analytics (distribution)", r.json()["result"]["kind"] == "boolean")

        r = await client.get(
            f"{API}/trackers/{tid}/analytics/fields/{wake_f}?view=monthly", headers=H
        )
        check("time analytics (heatmap)", r.json()["result"]["kind"] == "time")

        r = await client.get(
            f"{API}/trackers/{tid}/analytics/fields/{mood_f}?view=daily", headers=H
        )
        check("category analytics (select)", r.json()["result"]["kind"] == "category")

        r = await client.get(f"{API}/trackers/{tid}/analytics/overview?view=daily", headers=H)
        check("analytics overview", r.status_code == 200 and r.json()["total_entries"] == created)

        # ── Streaks ─────────────────────────────────────────────────────────
        section("Streaks")
        r = await client.get(f"{API}/trackers/{tid}/streak/current", headers=H)
        check("current streak", r.status_code == 200 and r.json()["current_streak"] >= 1)
        r = await client.get(f"{API}/trackers/{tid}/streak/longest", headers=H)
        check("longest streak", r.status_code == 200 and r.json()["longest_streak"] >= 1)
        r = await client.get(f"{API}/trackers/{tid}/streak/badges", headers=H)
        ok = any(b["code"] == "first_entry" and b["earned"] for b in r.json())
        check("badges (first_entry earned)", ok)

        # ── Goals ───────────────────────────────────────────────────────────
        section("Goals")
        r = await client.post(
            f"{API}/trackers/{tid}/goals",
            json={
                "aggregation": "count",
                "target_value": 1,
                "target_type": "daily",
                "start_date": today,
            },
            headers=H,
        )
        check("create goal", r.status_code == 201, r.text)
        goal_id = r.json()["id"]
        r = await client.get(f"{API}/goals/{goal_id}/progress", headers=H)
        check("goal progress", r.status_code == 200 and r.json()["is_achieved"] is True, r.text)
        r = await client.get(f"{API}/goals/{goal_id}/statistics", headers=H)
        check("goal statistics", r.status_code == 200)

        # ── Reminders ───────────────────────────────────────────────────────
        section("Reminders")
        r = await client.post(
            f"{API}/reminders",
            json={"title": "Log your weight", "reminder_time": "09:00:00", "repeat_type": "daily"},
            headers=H,
        )
        check("create reminder", r.status_code == 201, r.text)
        rid = r.json()["id"]
        check("reminder scheduled", r.json()["next_fire_at"] is not None)
        r = await client.post(f"{API}/reminders/{rid}/disable", headers=H)
        check("disable reminder", r.json()["enabled"] is False)

        # ── Favorites ───────────────────────────────────────────────────────
        section("Favorites")
        r = await client.put(f"{API}/trackers/{tid}/favorite", headers=H)
        check("add favorite", r.status_code == 200 and r.json()["is_favorite"] is True)
        r = await client.get(f"{API}/favorites", headers=H)
        check("list favorites", any(t["id"] == tid for t in r.json()))

        # ── Dashboard widgets ───────────────────────────────────────────────
        section("Dashboard widgets")
        r = await client.get(f"{API}/dashboard/widget-types", headers=H)
        check("widget-types catalog", r.status_code == 200 and len(r.json()) >= 5)
        r = await client.post(
            f"{API}/dashboard/widgets",
            json={"widget_type": "tracker_summary", "configuration_json": {"tracker_id": tid}},
            headers=H,
        )
        check("add widget", r.status_code == 201, r.text)
        wid = r.json()["id"]
        r = await client.put(
            f"{API}/dashboard/widgets/reorder", json={"ordered_ids": [wid]}, headers=H
        )
        check("reorder widgets", r.status_code == 200)

        # ── Settings ────────────────────────────────────────────────────────
        section("Settings")
        r = await client.patch(f"{API}/settings/theme", json={"theme": "dark"}, headers=H)
        check("update theme", r.status_code == 200 and r.json()["theme"] == "dark")
        r = await client.patch(
            f"{API}/settings/profile",
            json={"display_name": "Demo User", "timezone": "Europe/Berlin"},
            headers=H,
        )
        check("update profile", r.status_code == 200 and r.json()["timezone"] == "Europe/Berlin")
        r = await client.get(f"{API}/settings", headers=H)
        check("aggregate settings", r.status_code == 200 and r.json()["theme"] == "dark")

        # ── Archive / restore ───────────────────────────────────────────────
        section("Archive")
        r = await client.post(f"{API}/trackers/{tid}/archive", headers=H)
        check("archive tracker", r.json()["is_archived"] is True)
        r = await client.get(f"{API}/trackers?archived=true", headers=H)
        check("archived filter", any(t["id"] == tid for t in r.json()["items"]))
        r = await client.post(f"{API}/trackers/{tid}/restore", headers=H)
        check("restore tracker", r.json()["is_archived"] is False)

    # ── Summary ─────────────────────────────────────────────────────────────
    print(f"\nResult: {_PASSED} passed, {_FAILED} failed")
    if _FAILED == 0:
        print(f"Demo user: {creds['email']}  /  {creds['password']}")
    return 0 if _FAILED == 0 else 1


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except httpx.ConnectError:
        print(
            f"Could not reach {BASE_URL}. "
            "Is the server running?  ->  docker compose up -d",
            file=sys.stderr,
        )
        sys.exit(2)
