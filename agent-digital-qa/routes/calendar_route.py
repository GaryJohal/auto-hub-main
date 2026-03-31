from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from fetch_calendar_events import fetch_all_events

router = APIRouter(prefix="/api/calendar")


class FetchEventsRequest(BaseModel):
    date: str  # YYYY-MM-DD


@router.post("/fetch-events")
async def fetch_events(body: FetchEventsRequest):
    """
    Fetch calendar events for both service call users on the given date,
    then resolve each joinUrl to a Teams meeting record.
    Saves calendar_events_{date}.json and calendar_meetings_{date}.json.
    """
    try:
        result = fetch_all_events(body.date)
        return JSONResponse({
            "status":            "ok",
            "date":              result["date"],
            "fetched_at":        result["fetched_at"],
            "total_events":      result["total_events"],
            "per_user_stats":    result["per_user_stats"],
            "events":            result["events"],
            "total_meetings":    result["total_meetings"],
            "meetings":          result["meetings"],
            "total_recordings":  result["total_recordings"],
            "total_transcripts": result["total_transcripts"],
            "recordings_data":   result["recordings_data"],
        })
    except FileNotFoundError as exc:
        return JSONResponse({"status": "error", "message": str(exc)}, status_code=500)
    except Exception as exc:
        return JSONResponse({"status": "error", "message": str(exc)}, status_code=500)
