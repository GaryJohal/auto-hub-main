"""
fetch_calendar_events.py
------------------------
Fetches Microsoft 365 calendar events for service call audit users
defined in data/servicecall_organizer.json, then resolves each event's
joinUrl to a Teams online meeting record.

Steps:
  1. Load user list from servicecall_organizer.json
  2. Call /calendarView?startDateTime=...&endDateTime=... for each user
  3. Post-filter: isCancelled == False
  4. Deduplicate across users by event ID
  5. Save events to data/calendar_events_{date}.json
  6. For each event with a joinUrl, call
       /users/{organizer_id}/onlineMeetings?$filter=JoinWebUrl eq '{url}'
     to resolve the Teams meeting ID and metadata
  7. Save enriched meetings to data/calendar_meetings_{date}.json

Usage (standalone):
    python fetch_calendar_events.py --date 2026-03-27

Import:
    from fetch_calendar_events import fetch_all_events
    result = fetch_all_events("2026-03-27")
    # result keys: date, total_events, events, total_meetings, meetings
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()

DATA_DIR = Path(__file__).parent / "data"
ORGANIZERS_FILE = DATA_DIR / "servicecall_organizer.json"
GRAPH_BASE = "https://graph.microsoft.com/v1.0"


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

def _get_graph_token() -> str:
    tenant_id = os.environ["AZ_TENANT_ID"]
    client_id = os.getenv("GRAPH_CLIENT_ID") or os.environ["AZ_CLIENT_ID"]
    client_secret = os.getenv("GRAPH_CLIENT_SECRET") or os.environ["AZ_CLIENT_SECRET"]

    url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
    payload = {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
        "scope": "https://graph.microsoft.com/.default",
    }
    with httpx.Client(timeout=30) as client:
        resp = client.post(url, data=payload)
        resp.raise_for_status()
    return resp.json()["access_token"]


# ---------------------------------------------------------------------------
# Fetch events for a single user via calendarView
# ---------------------------------------------------------------------------

def fetch_events_for_user(user_id: str, user_upn: str, date_str: str, token: str) -> list[dict]:
    """
    Fetch calendar events for `user_id` on `date_str` using /calendarView.
    startDateTime = {date}T00:00:00Z, endDateTime = {next_date}T00:00:00Z.
    Handles @odata.nextLink pagination automatically.
    """
    # Build the day window — e.g. 2026-03-27T00:00:00Z to 2026-03-28T00:00:00Z
    from datetime import timedelta
    next_date = (datetime.fromisoformat(date_str) + timedelta(days=1)).strftime("%Y-%m-%d")
    start_dt = f"{date_str}T00:00:00Z"
    end_dt   = f"{next_date}T00:00:00Z"

    url = f"{GRAPH_BASE}/users/{user_id}/calendarView"
    params = {
        "startDateTime": start_dt,
        "endDateTime":   end_dt,
        "$select": "id,subject,bodyPreview,isCancelled,isOnlineMeeting,start,end,attendees,organizer,onlineMeeting",
        "$top": 50,
    }
    headers = {"Authorization": f"Bearer {token}"}

    print(f"  [{user_upn}] GET /calendarView?startDateTime={start_dt}&endDateTime={end_dt}")

    all_events: list[dict] = []
    with httpx.Client(timeout=30) as client:
        resp = client.get(url, headers=headers, params=params)
        resp.raise_for_status()
        data = resp.json()
        all_events.extend(data.get("value", []))

        next_url = data.get("@odata.nextLink")
        while next_url:
            resp = client.get(next_url, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            all_events.extend(data.get("value", []))
            next_url = data.get("@odata.nextLink")

    print(f"    Returned by Graph: {len(all_events)} event(s)")
    return all_events


# ---------------------------------------------------------------------------
# Resolve joinUrl → Teams online meeting
# ---------------------------------------------------------------------------

def resolve_meeting(join_url: str, organizer_id: str, token: str) -> dict | None:
    """
    Given a Teams joinUrl, call /users/{organizer_id}/onlineMeetings?$filter=JoinWebUrl eq '...'
    and return the first matching meeting record, or None if not found.
    """
    url = f"{GRAPH_BASE}/users/{organizer_id}/onlineMeetings"
    params = {"$filter": f"JoinWebUrl eq '{join_url}'"}
    headers = {"Authorization": f"Bearer {token}"}

    with httpx.Client(timeout=30) as client:
        resp = client.get(url, headers=headers, params=params)
        resp.raise_for_status()

    meetings = resp.json().get("value", [])
    return meetings[0] if meetings else None


def fetch_meetings_for_events(events: list[dict], organizer_id: str, token: str) -> list[dict]:
    """
    For each event that has a joinUrl, resolve the Teams meeting record.
    Returns a list of enriched dicts combining event metadata + meeting data.
    Skips events without a joinUrl or where the meeting cannot be resolved.
    """
    meetings: list[dict] = []

    for event in events:
        join_url = event.get("joinUrl")
        if not join_url:
            print(f"    [no joinUrl] {event.get('subject', event['id'])[:60]}")
            continue

        print(f"    Resolving meeting for: {event.get('subject', '')[:60]}")
        try:
            meeting = resolve_meeting(join_url, organizer_id, token)
        except Exception as exc:
            print(f"      ERROR: {exc}")
            continue

        if not meeting:
            print(f"      No meeting found for joinUrl")
            continue

        meetings.append({
            "event_id":      event["id"],
            "event_subject": event.get("subject"),
            "event_start":   event.get("start"),
            "event_end":     event.get("end"),
            "event_organizer": event.get("organizer"),
            "join_url":      join_url,
            "meeting_id":    meeting.get("id"),
            "meeting_subject": meeting.get("subject"),
            "meeting_start": meeting.get("startDateTime"),
            "meeting_end":   meeting.get("endDateTime"),
            "participants":  meeting.get("participants"),
        })
        print(f"      meeting_id: {meeting.get('id')}")

    return meetings


# ---------------------------------------------------------------------------
# Fetch recordings and transcripts for resolved meetings
# ---------------------------------------------------------------------------

def _get_meeting_recordings(meeting_id: str, organizer_id: str, token: str) -> list[dict]:
    """
    GET /users/{organizer_id}/onlineMeetings/{meeting_id}/recordings
    Returns list of recording metadata (no content download).
    """
    url = f"{GRAPH_BASE}/users/{organizer_id}/onlineMeetings/{meeting_id}/recordings"
    headers = {"Authorization": f"Bearer {token}"}
    with httpx.Client(timeout=30) as client:
        resp = client.get(url, headers=headers)
        if resp.status_code == 404:
            return []
        resp.raise_for_status()
    return resp.json().get("value", [])


def _get_meeting_transcripts(meeting_id: str, organizer_id: str, token: str) -> list[dict]:
    """
    GET /users/{organizer_id}/onlineMeetings/{meeting_id}/transcripts
    Returns list of transcript metadata (no content download).
    """
    url = f"{GRAPH_BASE}/users/{organizer_id}/onlineMeetings/{meeting_id}/transcripts"
    headers = {"Authorization": f"Bearer {token}"}
    with httpx.Client(timeout=30) as client:
        resp = client.get(url, headers=headers)
        if resp.status_code == 404:
            return []
        resp.raise_for_status()
    return resp.json().get("value", [])


def fetch_recordings_and_transcripts(meetings: list[dict], organizer_id: str, token: str) -> list[dict]:
    """
    For each resolved meeting, fetch recordings and transcripts metadata.
    Returns one result dict per meeting — no binary content is downloaded.
    """
    results: list[dict] = []

    for m in meetings:
        meeting_id = m["meeting_id"]
        subject    = m.get("event_subject") or m.get("meeting_subject") or meeting_id

        print(f"  [{subject[:55]}]")

        try:
            recordings  = _get_meeting_recordings(meeting_id, organizer_id, token)
            transcripts = _get_meeting_transcripts(meeting_id, organizer_id, token)
        except Exception as exc:
            print(f"    ERROR: {exc}")
            results.append({
                "meeting_id":    meeting_id,
                "event_subject": subject,
                "event_start":   m.get("event_start"),
                "recordings":    [],
                "transcripts":   [],
                "error":         str(exc),
            })
            continue

        print(f"    recordings : {len(recordings)}")
        print(f"    transcripts: {len(transcripts)}")

        results.append({
            "meeting_id":    meeting_id,
            "event_subject": subject,
            "event_start":   m.get("event_start"),
            "join_url":      m.get("join_url"),
            "recordings":  [
                {
                    "id":                r.get("id"),
                    "createdDateTime":   r.get("createdDateTime"),
                    "recordingContentUrl": r.get("recordingContentUrl"),
                }
                for r in recordings
            ],
            "transcripts": [
                {
                    "id":              t.get("id"),
                    "createdDateTime": t.get("createdDateTime"),
                    "transcriptContentUrl": t.get("transcriptContentUrl"),
                }
                for t in transcripts
            ],
        })

    return results


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def fetch_all_events(date_str: str) -> dict:
    """
    Fetch calendarView events for all users in servicecall_organizer.json,
    filter to isCancelled == False, deduplicate by event ID, and save to
    data/calendar_events_{date_str}.json.

    Returns the full result dict (also written to disk).
    """
    print(f"\n[Calendar] Fetching events for {date_str}\n")

    if not ORGANIZERS_FILE.exists():
        raise FileNotFoundError(f"Organizer list not found: {ORGANIZERS_FILE}")

    with open(ORGANIZERS_FILE, "r", encoding="utf-8") as f:
        organizers: list[dict] = json.load(f)

    # The organizer whose onlineMeetings we query to resolve joinUrls.
    # DESManagement is always the meeting organizer.
    organizer_entry = next(
        (u for u in organizers if u["upn"].lower() == "desmanagement@itbd.net"),
        organizers[0],
    )
    organizer_id = organizer_entry["id"]

    token = _get_graph_token()

    seen_ids: set[str] = set()
    matched_events: list[dict] = []
    per_user_stats: list[dict] = []

    for user in organizers:
        user_id: str = user["id"]
        user_upn: str = user["upn"]

        raw_events = fetch_events_for_user(user_id, user_upn, date_str, token)

        user_total   = len(raw_events)
        user_matched = 0

        for event in raw_events:
            # Skip cancelled events
            if event.get("isCancelled") is True:
                print(f"    [cancelled] {event.get('subject', event['id'])[:60]}")
                continue

            # Deduplicate — same event appears in both users' calendars
            event_id: str = event["id"]
            if event_id in seen_ids:
                print(f"    [duplicate] {event.get('subject', event_id)[:60]}")
                continue
            seen_ids.add(event_id)

            join_url = (event.get("onlineMeeting") or {}).get("joinUrl")

            matched_events.append({
                "id":             event_id,
                "subject":        event.get("subject"),
                "bodyPreview":    event.get("bodyPreview"),
                "isCancelled":    event.get("isCancelled"),
                "isOnlineMeeting": event.get("isOnlineMeeting"),
                "start":          event.get("start"),
                "end":            event.get("end"),
                "organizer":      event.get("organizer"),
                "attendees": [
                    {
                        "type":         a.get("type"),
                        "emailAddress": a.get("emailAddress"),
                    }
                    for a in event.get("attendees", [])
                ],
                "joinUrl":           join_url,
                "fetched_from_user": user_upn,
            })
            user_matched += 1

        print(f"    {user_upn}: {user_total} total → {user_matched} active (not cancelled)")
        per_user_stats.append({
            "user":          user_upn,
            "total_fetched": user_total,
            "matched":       user_matched,
        })

    # Save events
    events_file = DATA_DIR / f"calendar_events_{date_str}.json"
    events_payload = {
        "date":           date_str,
        "fetched_at":     datetime.now(timezone.utc).isoformat(),
        "total_events":   len(matched_events),
        "per_user_stats": per_user_stats,
        "events":         matched_events,
    }
    with open(events_file, "w", encoding="utf-8") as f:
        json.dump(events_payload, f, indent=2, ensure_ascii=False)
    print(f"\n[Calendar] {len(matched_events)} event(s) saved → {events_file.name}")
    for evt in matched_events:
        start_str = (evt.get("start") or {}).get("dateTime", "")[:16].replace("T", " ")
        print(f"  • {evt.get('subject', '')[:60]}  ({start_str})")

    # Resolve joinUrls → Teams meeting IDs
    print(f"\n[Meetings] Resolving {len(matched_events)} event(s) via /onlineMeetings ...")
    meetings = fetch_meetings_for_events(matched_events, organizer_id, token)

    meetings_file = DATA_DIR / f"calendar_meetings_{date_str}.json"
    meetings_payload = {
        "date":           date_str,
        "fetched_at":     datetime.now(timezone.utc).isoformat(),
        "total_meetings": len(meetings),
        "meetings":       meetings,
    }
    with open(meetings_file, "w", encoding="utf-8") as f:
        json.dump(meetings_payload, f, indent=2, ensure_ascii=False)
    print(f"[Meetings] {len(meetings)} meeting(s) resolved → {meetings_file.name}")

    # Fetch recordings + transcripts for every resolved meeting
    print(f"\n[Recordings] Fetching recordings & transcripts for {len(meetings)} meeting(s) ...")
    recordings_data = fetch_recordings_and_transcripts(meetings, organizer_id, token)

    recordings_file = DATA_DIR / f"calendar_recordings_{date_str}.json"
    recordings_payload = {
        "date":              date_str,
        "fetched_at":        datetime.now(timezone.utc).isoformat(),
        "total_meetings":    len(meetings),
        "total_recordings":  sum(len(r["recordings"]) for r in recordings_data),
        "total_transcripts": sum(len(r["transcripts"]) for r in recordings_data),
        "results":           recordings_data,
    }
    with open(recordings_file, "w", encoding="utf-8") as f:
        json.dump(recordings_payload, f, indent=2, ensure_ascii=False)
    print(f"[Recordings] Saved → {recordings_file.name}")

    return {
        **events_payload,
        "total_meetings":    len(meetings),
        "meetings":          meetings,
        "total_recordings":  recordings_payload["total_recordings"],
        "total_transcripts": recordings_payload["total_transcripts"],
        "recordings_data":   recordings_data,
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    _date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for _arg in sys.argv[1:]:
        if _arg.startswith("--date="):
            _date = _arg.split("=", 1)[1]

    _result = fetch_all_events(_date)
    print(f"\nTotal events found: {_result['total_events']}")
