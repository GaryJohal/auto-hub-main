from fastapi import APIRouter

from services.agents_service import get_agent_name
from services.storage_service import load_audits, load_halo_tickets, load_service_call_score, load_service_call_audits

router = APIRouter(prefix="/dashboard")


@router.get("")
def get_dashboard():
    audits = load_audits()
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

    return {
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
