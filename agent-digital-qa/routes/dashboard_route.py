from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Query

from services.agents_service import get_agent, get_agent_name
from services.storage_service import (
    count_flagged_audits,
    get_dashboard_summary,
    get_halo_alerts_summary,
    get_partner_summaries,
    get_technician_summaries,
    load_audits_page,
    load_service_call_audits,
    load_service_call_score,
)
from services import cache_service

_CACHE_TTL = 300  # 5 minutes — busted immediately on every new audit write


def _get_cached(key: str):
    return cache_service.get(f"dashboard:{key}")


def _set_cached(key: str, data):
    cache_service.set(f"dashboard:{key}", data, _CACHE_TTL)


def _grade_distribution(audits: list) -> dict:
    dist = {"excellent": 0, "good": 0, "needs_improvement": 0, "poor": 0}
    for a in audits:
        s = a.get("percentage", 0)
        if s >= 90:
            dist["excellent"] += 1
        elif s >= 70:
            dist["good"] += 1
        elif s >= 50:
            dist["needs_improvement"] += 1
        else:
            dist["poor"] += 1
    return dist


router = APIRouter(prefix="/dashboard")


@router.get("")
def get_dashboard(
    board: Optional[str] = Query(default=None),
    days:  int           = Query(default=1, ge=1, le=90),
):
    """
    Returns Redis-cached aggregate stats + first page of recent tickets.
    Aggregates are recomputed only on cache miss (every 5 min or after a new audit write).
    The `days` param scopes all data to the last N days (1 / 7 / 30 / 90).
    """
    since = datetime.now(timezone.utc) - timedelta(days=days)
    summary_key = f"summary:{board}:{days}"
    summary = _get_cached(summary_key)

    if summary is None:
        summary = get_dashboard_summary(team=board, since=since)
        alerts = get_halo_alerts_summary()
        flagged_count = count_flagged_audits()
        summary["halo_alerts"] = {
            "total":                    alerts["total"],
            "coaching_count":           alerts["coaching_count"],
            "upsell_count":             alerts["upsell_count"],
            "flagged_for_project_count": flagged_count,
            "recent":                   alerts["recent"],
        }
        _set_cached(summary_key, summary)

    # Ticket list is always live — first page only, scoped to the same window
    recent_audits = load_audits_page(team=board, page=1, limit=10, since=since)

    return {**summary, "recent_audits": recent_audits}


@router.get("/audits")
def get_paginated_audits(
    board:      Optional[str] = Query(default=None),
    client:     Optional[str] = Query(default=None),
    agent_id:   Optional[int] = Query(default=None),
    technician: Optional[str] = Query(default=None),
    page:       int           = Query(default=1, ge=1),
    limit:      int           = Query(default=10, ge=1, le=100),
):
    """Paginated ticket list — used by all drill-down views."""
    return load_audits_page(
        team=board,
        client=client,
        agent_id=agent_id,
        technician=technician,
        page=page,
        limit=limit,
    )


@router.get("/partners")
def get_partners_dashboard(
    board: Optional[str] = Query(default=None),
    days:  int           = Query(default=1, ge=1, le=90),
):
    since = datetime.now(timezone.utc) - timedelta(days=days)
    cache_key = f"partners:{board}:{days}"
    cached = _get_cached(cache_key)
    if cached is not None:
        return cached

    summaries = get_partner_summaries(team=board, since=since)
    if not summaries:
        return {"total_partners": 0, "total_audits": 0, "average_percentage": 0, "partners": []}

    total_audits = sum(p["total_audits"] for p in summaries)
    avg = round(sum(p["average_percentage"] for p in summaries) / len(summaries), 1)

    result = {
        "total_partners":     len(summaries),
        "total_audits":       total_audits,
        "average_percentage": avg,
        "partners":           summaries,
    }
    _set_cached(cache_key, result)
    return result


@router.get("/technicians")
def get_technicians_dashboard():
    cache_key = "technicians"
    cached = _get_cached(cache_key)
    if cached is not None:
        return cached

    rows = get_technician_summaries()

    technicians = []
    for row in rows:
        agent_id = row["agent_id"]
        label = row["label"]

        # Resolve raw agent_id strings to human-readable names
        if label == str(agent_id) and agent_id is not None:
            resolved = get_agent_name(agent_id)
            if resolved:
                label = resolved

        entry = {
            "label":              label,
            "agent_id":           agent_id,
            "total_audits":       row["total_audits"],
            "average_score":      row["average_score"],
            "grade_distribution": row["grade_distribution"],
        }

        meta = get_agent(agent_id) if agent_id is not None else None
        if meta:
            entry["jobtitle"] = meta.get("jobtitle", "")
            entry["initials"]  = meta.get("initials", "")
            entry["colour"]    = meta.get("colour", "#888888")

        technicians.append(entry)

    total_audits = sum(r["total_audits"] for r in rows)
    all_scores   = [r["average_score"] for r in rows if r.get("average_score") is not None]

    result = {
        "total_technicians":  len(technicians),
        "total_audits":       total_audits,
        "average_percentage": round(sum(all_scores) / len(all_scores), 1) if all_scores else 0.0,
        "technicians":        technicians,
    }
    _set_cached(cache_key, result)
    return result


@router.get("/service-call")
def get_service_call_dashboard():
    calls = load_service_call_audits()
    if not calls:
        return {"collated": None, "calls": []}

    total        = len(calls)
    percentages  = [c.get("percentage", 0) for c in calls]
    avg_pct      = round(sum(percentages) / total, 1)

    grade_dist      = {}
    sentiment_dist  = {}
    auto_fail_count = 0

    for c in calls:
        grade = c.get("grade", "Unknown")
        grade_dist[grade] = grade_dist.get(grade, 0) + 1

        sentiment = (c.get("sentiment_summary") or {}).get("overall", "Unknown")
        sentiment_dist[sentiment] = sentiment_dist.get(sentiment, 0) + 1

        if any(s.get("auto_fail_triggered") for s in c.get("scores", [])):
            auto_fail_count += 1

    collated = {
        "total_calls":          total,
        "average_percentage":   avg_pct,
        "grade_distribution":   grade_dist,
        "sentiment_distribution": sentiment_dist,
        "auto_fail_count":      auto_fail_count,
    }

    sorted_calls = sorted(calls, key=lambda x: x.get("audited_at", ""), reverse=True)
    return {"collated": collated, "calls": sorted_calls}
