import time
from threading import Lock
from typing import Optional

from fastapi import APIRouter, Query

from services.agents_service import get_agent, get_agent_name
from services.storage_service import load_audits, load_halo_tickets, load_service_call_score, load_service_call_audits

# ── In-memory cache for fast reads ───────────────────────────────────────────
_cache: dict = {}
_cache_lock = Lock()
_CACHE_TTL = 30  # seconds - cache results for 30 seconds


def _get_cached(key: str):
    """Get a cached value if still valid."""
    with _cache_lock:
        entry = _cache.get(key)
        if entry and (time.time() - entry["ts"]) < _CACHE_TTL:
            return entry["data"]
    return None


def _set_cached(key: str, data):
    """Set a cached value."""
    with _cache_lock:
        _cache[key] = {"data": data, "ts": time.time()}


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
def get_dashboard(board: Optional[str] = Query(default=None)):
    # Check cache first
    cache_key = f"dashboard:{board}"
    cached = _get_cached(cache_key)
    if cached is not None:
        return cached

    audits = load_audits()
    if board:
        audits = [a for a in audits if (a.get("team") or "Unassigned").strip() == board]
    total = len(audits)

    if total == 0:
        return {
            "total_audits": 0,
            "average_score": 0,
            "average_percentage": 0,
            "recent_audits": [],
            "score_distribution": {"excellent": 0, "good": 0, "needs_improvement": 0, "poor": 0},
            "top_technicians": [],
        }

    scores = [a["percentage"] for a in audits]
    average_percentage = round(sum(scores) / total, 1)
    below_70_count = sum(1 for s in scores if s < 70)

    distribution = {"excellent": 0, "good": 0, "needs_improvement": 0, "poor": 0}
    for s in scores:
        if s >= 90:
            distribution["excellent"] += 1
        elif s >= 70:
            distribution["good"] += 1
        elif s >= 50:
            distribution["needs_improvement"] += 1
        else:
            distribution["poor"] += 1

    # Technician leaderboard
    tech_scores: dict = {}
    for a in audits:
        technician = a.get("technician")
        if technician and technician not in ("Unknown", "", None):
            tech = technician
        else:
            tech = get_agent_name(a.get("agent_id"))
        if tech not in tech_scores:
            tech_scores[tech] = []
        tech_scores[tech].append(a["percentage"])

    top_technicians = sorted(
        [{"technician": t, "average_score": round(sum(s) / len(s), 1), "total_audits": len(s)} for t, s in tech_scores.items()],
        key=lambda x: x["average_score"],
        reverse=True,
    )[:5]

    raw_recent = sorted(audits, key=lambda x: x.get("audited_at", ""), reverse=True)[:10]
    recent_audits = []
    for a in raw_recent:
        technician = a.get("technician")
        resolved = (
            technician if technician and technician not in ("Unknown", "", None)
            else get_agent_name(a.get("agent_id"))
        )
        recent_audits.append({**a, "technician": resolved})

    # HaloPSA alerts summary
    all_alerts = load_halo_tickets()
    coaching_alerts = [a for a in all_alerts if a.get("type") == "coaching"]
    upsell_alerts = [a for a in all_alerts if a.get("type") == "upsell"]
    recent_alerts = sorted(all_alerts, key=lambda x: x.get("created_at", ""), reverse=True)[:5]

    result = {
        "total_audits": total,
        "average_percentage": average_percentage,
        "below_70_count": below_70_count,
        "recent_audits": recent_audits,
        "score_distribution": distribution,
        "top_technicians": top_technicians,
        "halo_alerts": {
            "total": len(all_alerts),
            "coaching_count": len(coaching_alerts),
            "upsell_count": len(upsell_alerts),
            "recent": recent_alerts,
        },
    }
    _set_cached(cache_key, result)
    return result


@router.get("/partners")
def get_partners_dashboard(board: Optional[str] = Query(default=None)):
    # Check cache first
    cache_key = f"partners:{board}"
    cached = _get_cached(cache_key)
    if cached is not None:
        return cached

    audits = load_audits()
    if board:
        audits = [a for a in audits if (a.get("team") or "Unassigned").strip() == board]
    if not audits:
        return {"total_partners": 0, "total_audits": 0, "average_percentage": 0, "partners": []}

    client_map: dict = {}
    for a in audits:
        client = a.get("client_name") or "Unknown"
        if client not in client_map:
            client_map[client] = []
        client_map[client].append(a["percentage"])

    partners = []
    for client, scores in client_map.items():
        dist = {"excellent": 0, "good": 0, "needs_improvement": 0, "poor": 0}
        for s in scores:
            if s >= 90:
                dist["excellent"] += 1
            elif s >= 70:
                dist["good"] += 1
            elif s >= 50:
                dist["needs_improvement"] += 1
            else:
                dist["poor"] += 1
        partners.append({
            "client_name": client,
            "total_audits": len(scores),
            "average_percentage": round(sum(scores) / len(scores), 1),
            "score_distribution": dist,
        })

    partners.sort(key=lambda x: x["total_audits"], reverse=True)

    all_scores = [a["percentage"] for a in audits]
    return {
        "total_partners": len(partners),
        "total_audits": len(audits),
        "average_percentage": round(sum(all_scores) / len(all_scores), 1),
        "partners": partners,
    }


@router.get("/technicians")
def get_technicians_dashboard():
    audits = load_audits()
    if not audits:
        return {"total_technicians": 0, "total_audits": 0, "technicians": []}

    engineers: dict = {}
    for audit in audits:
        technician = audit.get("technician")
        if technician and technician not in ("Unknown", "", None):
            label = technician
            agent_meta = None
        else:
            agent_id = audit.get("agent_id")
            agent_meta = get_agent(agent_id) if agent_id is not None else None
            label = get_agent_name(agent_id) if agent_id is not None else "Unknown"

        if label not in engineers:
            engineers[label] = {"audits": [], "agent_meta": agent_meta}
        engineers[label]["audits"].append(audit)

    technicians_list = []
    for label, data in engineers.items():
        eng_audits = data["audits"]
        meta = data["agent_meta"]
        scores = [a["percentage"] for a in eng_audits if a.get("percentage") is not None]

        entry = {
            "label": label,
            "total_audits": len(eng_audits),
            "average_score": round(sum(scores) / len(scores), 1) if scores else 0.0,
            "grade_distribution": _grade_distribution(eng_audits),
            "audits": sorted(eng_audits, key=lambda x: x.get("audited_at", ""), reverse=True),
        }
        if meta:
            entry["jobtitle"] = meta.get("jobtitle", "")
            entry["initials"] = meta.get("initials", "")
            entry["colour"] = meta.get("colour", "#888888")

        technicians_list.append(entry)

    technicians_list.sort(key=lambda e: e["average_score"], reverse=True)

    all_scores = [a["percentage"] for a in audits if a.get("percentage") is not None]
    return {
        "total_technicians": len(technicians_list),
        "total_audits": len(audits),
        "average_percentage": round(sum(all_scores) / len(all_scores), 1) if all_scores else 0.0,
        "technicians": technicians_list,
    }


@router.get("/service-call")
def get_service_call_dashboard():
    calls = load_service_call_audits()
    if not calls:
        return {"collated": None, "calls": []}

    total = len(calls)
    percentages = [c.get("percentage", 0) for c in calls]
    avg_pct = round(sum(percentages) / total, 1)

    grade_dist = {}
    sentiment_dist = {}
    auto_fail_count = 0

    for c in calls:
        grade = c.get("grade", "Unknown")
        grade_dist[grade] = grade_dist.get(grade, 0) + 1

        sentiment = (c.get("sentiment_summary") or {}).get("overall", "Unknown")
        sentiment_dist[sentiment] = sentiment_dist.get(sentiment, 0) + 1

        if any(s.get("auto_fail_triggered") for s in c.get("scores", [])):
            auto_fail_count += 1

    collated = {
        "total_calls": total,
        "average_percentage": avg_pct,
        "grade_distribution": grade_dist,
        "sentiment_distribution": sentiment_dist,
        "auto_fail_count": auto_fail_count,
    }

    sorted_calls = sorted(calls, key=lambda x: x.get("audited_at", ""), reverse=True)
    return {"collated": collated, "calls": sorted_calls}
