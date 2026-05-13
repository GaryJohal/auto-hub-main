"""
threshold_service.py
--------------------
Analyses audit data and applies QA coaching & upsell thresholds.

COACHING THRESHOLD — five trigger types (all use DB config threshold):
  1. Streak   : 3+ consecutive audits below threshold
  2. Volume   : 5+ of the last 15 audits below threshold
  3. Average  : engineer avg below (threshold - 10%) with >= 5 audits
  4. Client   : client has 3+ audited tickets below threshold (client-level coaching)
  5. Bottom   : engineer's avg is ≥15% below the global average (bottom performer)

UPSELL OPPORTUNITY — three detection methods:
  1. Category pattern : client has 3+ audited tickets in a high-signal category
  2. Recommendation   : AI recommendations mention expansion-related keywords
  3. AI Prompt        : GPT-4o analysis using the configurable upsell prompt template

HaloPSA tickets are created as fully formatted HTML for the Service Management board.
All thresholds are idempotent — dedup_key prevents duplicate tickets.
"""

import json
import logging
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from services.agents_service import get_agent_name
from services.halo_service import create_halo_ticket
from services.storage_service import load_audits, load_halo_tickets, save_halo_tickets
from services.ticket_qa_board_service import get_ticket_qa_global_config
from services.ticket_qa_upsell_service import (
    get_coaching_config,
    get_upsell_prompt_template,
    detect_upsell_opportunities,
    build_ticket_from_audit,
)

logger = logging.getLogger("threshold_service")

# ---------------------------------------------------------------------------
# Constants — coaching defaults (overridden by DB config at runtime)
# ---------------------------------------------------------------------------
COACHING_SCORE_THRESHOLD = 80.0     # default; DB value used when available
COACHING_STREAK_MIN      = 3        # consecutive tickets below threshold
COACHING_VOLUME_WINDOW   = 15       # look-back window size
COACHING_VOLUME_MIN      = 5        # min bad tickets inside window
COACHING_AVG_THRESHOLD   = 70.0     # overall avg below this → trigger
COACHING_AVG_MIN_AUDITS  = 5        # min audits required for avg trigger
COACHING_BOTTOM_GAP      = 15.0     # % below global avg to flag as bottom performer

UPSELL_CATEGORY_SIGNALS: dict[str, str] = {
    # Backup & DR → Managed Backup Service
    "Backup>Failed":                "Managed Backup & DR Service",
    "Backup>Warning":               "Managed Backup & DR Service",
    "Backup>":                      "Managed Backup & DR Service",
    # Server / Infrastructure → NOC 24/7 or IMS
    "Server>Offline":               "NOC 24/7 Monitoring",
    "Server>Unexpected Reboot":     "NOC 24/7 Monitoring",
    "Server>DC-DIAG":               "Infrastructure Managed Services",
    "Server>":                      "Infrastructure Managed Services",
    # Disk / Storage
    "Disk>Space Low":               "Infrastructure Managed Services",
    "Disk>":                        "Infrastructure Managed Services",
    # Network → NOC 24/7
    "Network>PING>Down":            "NOC 24/7 Monitoring",
    "Network>":                     "NOC 24/7 Monitoring",
    # Performance → IMS
    "Performance>Memory":           "Infrastructure Managed Services",
    "Performance>CPU":              "Infrastructure Managed Services",
    "Performance>":                 "Infrastructure Managed Services",
    # RMM / Alerts → Digital Dispatcher (AI triage & automation)
    "Alert>":                       "Digital Dispatcher",
    "RMM>":                         "Digital Dispatcher",
    "Monitoring>":                  "NOC 24/7 Monitoring",
    # User / Password → Digital Dispatcher self-service
    "User>New User":                "Digital Dispatcher",
    "User>Leaver":                  "Digital Dispatcher",
    "Password>":                    "Digital Dispatcher",
    # Email / Exchange → Co-Managed Engineers
    "Email>":                       "Co-Managed Engineers",
    "Exchange>":                    "Co-Managed Engineers",
    # Security / Virus → IMS Security
    "Security>":                    "Infrastructure Managed Services",
    "Virus>":                       "Infrastructure Managed Services",
    "Antivirus>":                   "Infrastructure Managed Services",
    # Wireless / VPN
    "Wireless>":                    "Infrastructure Managed Services",
    "VPN>":                         "Infrastructure Managed Services",
}

# Human-readable pitch for each ITBD service line — used in HaloPSA ticket body
UPSELL_SERVICE_PITCH: dict[str, str] = {
    "Managed Backup & DR Service":
        "ITBD's Managed Backup & DR service eliminates recurring backup failures through "
        "proactive monitoring, automated recovery testing, and guaranteed RPO/RTO. "
        "Persistent backup issues in this client's environment signal an opportunity to "
        "move from reactive remediation to a fully managed, auditable backup posture.",
    "NOC 24/7 Monitoring":
        "ITBD's NOC 24/7 service delivers round-the-clock infrastructure monitoring, "
        "cutting MTTR and catching outages before end-users are impacted. The recurring "
        "server and network incidents from this client indicate they would benefit from "
        "continuous eyes-on-glass coverage rather than ticket-driven response.",
    "Infrastructure Managed Services":
        "ITBD's Infrastructure Managed Services (IMS) turns reactive break/fix into "
        "predictable uptime by owning server, storage, and network health proactively. "
        "The pattern of infrastructure issues in this client's tickets suggests a managed "
        "model would reduce ticket volume and improve service stability.",
    "Digital Dispatcher":
        "ITBD's Digital Dispatcher uses AI to auto-classify, route, and resolve common "
        "request types — reducing ticket volume by up to 40% and freeing engineers for "
        "complex work. The recurring alert and request tickets from this client are ideal "
        "candidates for automated triage and self-service deflection.",
    "Co-Managed Engineers":
        "ITBD's Co-Managed Engineer model embeds experienced engineers into the client's "
        "team to accelerate delivery without the overhead of full-time hiring. The volume "
        "and type of tickets from this client suggest a capacity gap that co-managed "
        "resource could close.",
    "QBR Agent":
        "ITBD's QBR Agent automates quarterly business reviews with AI-driven insights, "
        "turning raw PSA data into compelling client-facing presentations. This client's "
        "engagement pattern makes them a strong candidate for structured QBR delivery.",
}

UPSELL_CATEGORY_MIN = 3        # tickets in same category to trigger
UPSELL_REC_KEYWORD_MAP: dict[str, str] = {
    "backup":             "Managed Backup & DR Service",
    "recovery":           "Managed Backup & DR Service",
    "monitor":            "NOC 24/7 Monitoring",
    "proactive":          "NOC 24/7 Monitoring",
    "alert":              "Digital Dispatcher",
    "automat":            "Digital Dispatcher",
    "routing":            "Digital Dispatcher",
    "self-service":       "Digital Dispatcher",
    "additional service": "Co-Managed Engineers",
    "capacity":           "Infrastructure Managed Services",
    "upgrade":            "Infrastructure Managed Services",
    "cloud":              "Infrastructure Managed Services",
    "storage":            "Infrastructure Managed Services",
    "managed service":    "Co-Managed Engineers",
    "expansion":          "Infrastructure Managed Services",
    "network monitoring": "NOC 24/7 Monitoring",
    "security":           "Infrastructure Managed Services",
    "recurring":          "Digital Dispatcher",
}
UPSELL_REC_MIN_HITS = 3        # keyword matches across tickets to trigger per service

DATA_DIR    = Path(__file__).parent.parent / "data"
TICKET_FILE = DATA_DIR / "ticket.json"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _engineer_label(audit: dict) -> str:
    tech = audit.get("technician")
    if tech and tech not in ("Unknown", "", None):
        return tech
    return get_agent_name(audit.get("agent_id"))


def _group_by_agent(audits: list[dict]) -> dict[str, list[dict]]:
    groups: dict[str, list[dict]] = {}
    for a in audits:
        key = str(a.get("agent_id", "unknown"))
        groups.setdefault(key, []).append(a)
    for key in groups:
        groups[key].sort(key=lambda x: x.get("audited_at", ""))
    return groups


def _avg(vals: list[float]) -> float:
    return round(sum(vals) / len(vals), 1) if vals else 0.0


def _grade_color(pct: float) -> str:
    if pct >= 75: return "#16a34a"
    if pct >= 60: return "#2563eb"
    if pct >= 40: return "#d97706"
    return "#dc2626"


def _grade_label(pct: float) -> str:
    if pct >= 90: return "Excellent"
    if pct >= 75: return "Good"
    if pct >= 60: return "Fair"
    if pct >= 40: return "Poor"
    return "Critical"


def _load_ticket_map() -> dict[str, dict]:
    """Return {str(ticket_id): ticket_dict} from ticket.json."""
    if not TICKET_FILE.exists():
        return {}
    data = json.loads(TICKET_FILE.read_text(encoding="utf-8"))
    return {str(t["id"]): t for t in data.get("tickets", [])}


# ---------------------------------------------------------------------------
# Coaching helpers
# ---------------------------------------------------------------------------

def _find_streak_triggers(audits: list[dict], threshold: float = COACHING_SCORE_THRESHOLD) -> list[dict]:
    """Contiguous runs of >= COACHING_STREAK_MIN tickets all below threshold."""
    results, streak_start, streak_buf = [], None, []
    for a in audits:
        if (a.get("percentage") or 0) < threshold:
            if streak_start is None:
                streak_start = a["audit_id"]
            streak_buf.append(a)
        else:
            if len(streak_buf) >= COACHING_STREAK_MIN:
                results.append({"trigger": "streak", "run_start_audit_id": streak_start, "tickets": list(streak_buf)})
            streak_start, streak_buf = None, []
    if len(streak_buf) >= COACHING_STREAK_MIN:
        results.append({"trigger": "streak", "run_start_audit_id": streak_start, "tickets": list(streak_buf)})
    return results


def _find_volume_triggers(audits: list[dict], threshold: float = COACHING_SCORE_THRESHOLD) -> list[dict]:
    """Sliding window: COACHING_VOLUME_MIN+ bad tickets in last COACHING_VOLUME_WINDOW audits."""
    results = []
    if len(audits) < COACHING_VOLUME_WINDOW:
        window = audits
    else:
        window = audits[-COACHING_VOLUME_WINDOW:]
    bad = [a for a in window if (a.get("percentage") or 0) < threshold]
    if len(bad) >= COACHING_VOLUME_MIN:
        results.append({
            "trigger": "volume",
            "run_start_audit_id": window[0]["audit_id"],
            "tickets": bad,
            "window_size": len(window),
        })
    return results


def _find_average_triggers(audits: list[dict], threshold: float = COACHING_AVG_THRESHOLD) -> list[dict]:
    """Overall average below threshold with enough audits."""
    if len(audits) < COACHING_AVG_MIN_AUDITS:
        return []
    avg = _avg([a.get("percentage", 0) for a in audits])
    if avg < threshold:
        return [{
            "trigger": "average",
            "run_start_audit_id": audits[0]["audit_id"],
            "tickets": [a for a in audits if (a.get("percentage") or 0) < threshold + 10],
            "avg_score": avg,
        }]
    return []


def _find_bottom_performer_triggers(
    eng_audits: list[dict], global_avg: float, threshold: float = COACHING_SCORE_THRESHOLD
) -> list[dict]:
    """Engineer avg is ≥ COACHING_BOTTOM_GAP below the global average."""
    if len(eng_audits) < COACHING_AVG_MIN_AUDITS:
        return []
    eng_avg = _avg([a.get("percentage", 0) for a in eng_audits])
    gap = global_avg - eng_avg
    if gap >= COACHING_BOTTOM_GAP:
        bad_tickets = [a for a in eng_audits if (a.get("percentage") or 0) < threshold]
        if not bad_tickets:
            bad_tickets = sorted(eng_audits, key=lambda x: x.get("percentage", 100))[:5]
        return [{
            "trigger": "bottom_performer",
            "run_start_audit_id": eng_audits[0]["audit_id"],
            "tickets": bad_tickets[:15],
            "avg_score": eng_avg,
            "global_avg": global_avg,
        }]
    return []


def _find_client_coaching_triggers(audits: list[dict], threshold: float = COACHING_SCORE_THRESHOLD) -> list[dict]:
    """Per-client: flag clients with 3+ tickets below threshold."""
    client_buckets: dict[str, list[dict]] = defaultdict(list)
    for a in audits:
        if (a.get("percentage") or 0) < threshold:
            client = a.get("client_name", "Unknown")
            client_buckets[client].append(a)

    results = []
    for client, bad_tickets in client_buckets.items():
        if len(bad_tickets) >= 3:
            results.append({
                "trigger": "client_quality",
                "run_start_audit_id": bad_tickets[0]["audit_id"],
                "tickets": sorted(bad_tickets, key=lambda x: x.get("percentage", 100))[:10],
                "client_name": client,
            })
    return results


def _parameter_breakdown(tickets: list[dict]) -> dict[str, dict]:
    """Aggregate per-parameter scores across a set of audit tickets."""
    param_totals: dict[str, list] = defaultdict(list)
    param_meta: dict[str, dict] = {}
    for t in tickets:
        for pid, s in (t.get("scores") or {}).items():
            if s.get("na") or s.get("score") is None:
                continue
            param_totals[pid].append(s["score"])
            param_meta[pid] = {"name": s.get("parameter_name", pid), "max": s.get("max_score", 10)}
    result = {}
    for pid, scores in param_totals.items():
        avg = _avg(scores)
        max_s = param_meta[pid]["max"]
        result[pid] = {
            "name": param_meta[pid]["name"],
            "avg_score": avg,
            "max_score": max_s,
            "pct": round(avg / max_s * 100, 1) if max_s else 0,
            "samples": len(scores),
        }
    return dict(sorted(result.items(), key=lambda x: x[1]["pct"]))


def _unique_recommendations(tickets: list[dict], limit: int = 12) -> list[str]:
    seen, recs = set(), []
    for t in tickets:
        for r in (t.get("recommendations") or []):
            key = r.strip().lower()[:80]
            if key not in seen:
                seen.add(key)
                recs.append(r.strip())
                if len(recs) >= limit:
                    return recs
    return recs


# ---------------------------------------------------------------------------
# HTML builders
# ---------------------------------------------------------------------------

def _html_coaching_ticket(trigger_type: str, engineer_name: str, tickets: list[dict], extra: dict, coaching_threshold: float = COACHING_SCORE_THRESHOLD) -> tuple[str, str]:
    """Return (summary, html_details) for a coaching HaloPSA ticket."""
    pcts  = [t.get("percentage", 0) for t in tickets]
    avg   = _avg(pcts)
    low   = min(pcts)
    high  = max(pcts)
    count = len(tickets)

    trigger_labels = {
        "streak":           f"{count} consecutive tickets below {int(coaching_threshold)}%",
        "volume":           f"{count} of last {extra.get('window_size') or COACHING_VOLUME_WINDOW} tickets below {int(coaching_threshold)}%",
        "average":          f"Overall average score {(extra.get('avg_score') or avg):.1f}% (threshold: {int(COACHING_AVG_THRESHOLD)}%)",
        "bottom_performer": f"Average {(extra.get('avg_score') or avg):.1f}% — {(extra.get('global_avg', 0) - (extra.get('avg_score') or avg)):.0f}% below team average",
        "client_quality":   f"{count} tickets below {int(coaching_threshold)}% for this client",
    }
    # Use the trigger_type if available, fallback to streak label
    trigger_label = trigger_labels.get(trigger_type, trigger_labels["streak"])
    summary = f"QA Coaching Required — {engineer_name} | {trigger_label}"

    params      = _parameter_breakdown(tickets)
    recs        = _unique_recommendations(tickets)
    worst_3     = list(params.items())[:3]

    # --- Ticket rows ---
    ticket_rows = ""
    for t in tickets:
        pct   = t.get("percentage", 0)
        color = _grade_color(pct)
        grade = _grade_label(pct)
        date  = t.get("audited_at", "")[:10]
        title = (t.get("ticket_title") or "")[:70]
        ticket_rows += f"""
        <tr style="border-bottom:1px solid #e5e7eb;">
          <td style="padding:6px 10px;font-family:monospace;color:#6b7280;">#{t['ticket_id']}</td>
          <td style="padding:6px 10px;max-width:280px;overflow:hidden;">{title}</td>
          <td style="padding:6px 10px;text-align:center;font-weight:700;color:{color};">{pct}%</td>
          <td style="padding:6px 10px;text-align:center;">
            <span style="background:{color}22;color:{color};padding:2px 8px;border-radius:4px;font-size:12px;font-weight:600;">{grade}</span>
          </td>
          <td style="padding:6px 10px;color:#6b7280;">{date}</td>
        </tr>"""

    # --- Parameter rows (worst first) ---
    param_rows = ""
    for pid, p in params.items():
        bar_color = _grade_color(p["pct"])
        bar_w     = max(4, int(p["pct"]))
        param_rows += f"""
        <tr style="border-bottom:1px solid #f3f4f6;">
          <td style="padding:6px 10px;font-weight:600;">{pid}</td>
          <td style="padding:6px 10px;">{p['name']}</td>
          <td style="padding:6px 10px;text-align:center;">{p['avg_score']:.1f} / {p['max_score']}</td>
          <td style="padding:6px 10px;min-width:120px;">
            <div style="background:#f3f4f6;border-radius:4px;height:10px;">
              <div style="width:{bar_w}%;background:{bar_color};border-radius:4px;height:10px;"></div>
            </div>
          </td>
          <td style="padding:6px 10px;text-align:center;font-weight:700;color:{bar_color};">{p['pct']}%</td>
        </tr>"""

    # --- Recommendations ---
    rec_items = "".join(f"<li style='margin-bottom:6px;'>{r}</li>" for r in recs)

    # --- Worst parameter callout ---
    worst_callout = ""
    if worst_3:
        worst_callout = "<ul style='margin:8px 0 0 0;padding-left:20px;'>"
        for pid, p in worst_3:
            worst_callout += f"<li><strong>{p['name']}</strong> — avg {p['avg_score']:.1f}/{p['max_score']} ({p['pct']}%)</li>"
        worst_callout += "</ul>"

    html = f"""
<div style="font-family:Arial,sans-serif;color:#1f2937;line-height:1.5;max-width:860px;">

  <!-- Header -->
  <div style="background:#fffbeb;border-left:4px solid #d97706;padding:16px 20px;margin-bottom:20px;border-radius:0 8px 8px 0;">
    <h2 style="margin:0 0 6px 0;color:#b45309;font-size:20px;">&#9888;&#65039; QA Coaching Required</h2>
    <p style="margin:0;font-size:15px;">Engineer <strong>{engineer_name}</strong> has been flagged for coaching intervention.</p>
    <p style="margin:4px 0 0 0;font-size:13px;color:#92400e;"><strong>Trigger:</strong> {trigger_label}</p>
  </div>

  <!-- KPI bar -->
  <table style="width:100%;border-collapse:collapse;margin-bottom:20px;background:#f9fafb;border-radius:8px;overflow:hidden;border:1px solid #e5e7eb;">
    <tr>
      <td style="padding:14px 20px;text-align:center;border-right:1px solid #e5e7eb;">
        <div style="font-size:28px;font-weight:800;color:#1f2937;">{count}</div>
        <div style="font-size:12px;color:#6b7280;">Tickets Flagged</div>
      </td>
      <td style="padding:14px 20px;text-align:center;border-right:1px solid #e5e7eb;">
        <div style="font-size:28px;font-weight:800;color:{_grade_color(avg)};">{avg}%</div>
        <div style="font-size:12px;color:#6b7280;">Average Score</div>
      </td>
      <td style="padding:14px 20px;text-align:center;border-right:1px solid #e5e7eb;">
        <div style="font-size:28px;font-weight:800;color:#dc2626;">{low}%</div>
        <div style="font-size:12px;color:#6b7280;">Lowest Score</div>
      </td>
      <td style="padding:14px 20px;text-align:center;">
        <div style="font-size:28px;font-weight:800;color:#16a34a;">{high}%</div>
        <div style="font-size:12px;color:#6b7280;">Highest Score</div>
      </td>
    </tr>
  </table>

  <!-- Biggest gaps -->
  <div style="margin-bottom:20px;">
    <h3 style="font-size:15px;margin:0 0 8px 0;color:#374151;">&#128201; Biggest Performance Gaps</h3>
    {worst_callout}
  </div>

  <!-- Ticket breakdown -->
  <h3 style="font-size:15px;margin:0 0 8px 0;color:#374151;">&#127913; Flagged Ticket Breakdown</h3>
  <table style="width:100%;border-collapse:collapse;border:1px solid #e5e7eb;border-radius:8px;overflow:hidden;margin-bottom:20px;">
    <thead>
      <tr style="background:#f3f4f6;">
        <th style="padding:8px 10px;text-align:left;font-size:13px;color:#374151;">Ticket</th>
        <th style="padding:8px 10px;text-align:left;font-size:13px;color:#374151;">Title</th>
        <th style="padding:8px 10px;text-align:center;font-size:13px;color:#374151;">Score</th>
        <th style="padding:8px 10px;text-align:center;font-size:13px;color:#374151;">Grade</th>
        <th style="padding:8px 10px;text-align:left;font-size:13px;color:#374151;">Date</th>
      </tr>
    </thead>
    <tbody>{ticket_rows}</tbody>
  </table>

  <!-- Parameter analysis -->
  <h3 style="font-size:15px;margin:0 0 8px 0;color:#374151;">&#128202; QA Parameter Analysis (worst to best)</h3>
  <table style="width:100%;border-collapse:collapse;border:1px solid #e5e7eb;border-radius:8px;overflow:hidden;margin-bottom:20px;">
    <thead>
      <tr style="background:#f3f4f6;">
        <th style="padding:8px 10px;text-align:left;font-size:13px;color:#374151;">ID</th>
        <th style="padding:8px 10px;text-align:left;font-size:13px;color:#374151;">Parameter</th>
        <th style="padding:8px 10px;text-align:center;font-size:13px;color:#374151;">Avg Score</th>
        <th style="padding:8px 10px;text-align:left;font-size:13px;color:#374151;">Progress</th>
        <th style="padding:8px 10px;text-align:center;font-size:13px;color:#374151;">%</th>
      </tr>
    </thead>
    <tbody>{param_rows}</tbody>
  </table>

  <!-- Recommendations -->
  <h3 style="font-size:15px;margin:0 0 8px 0;color:#374151;">&#128172; AI-Generated Recommendations</h3>
  <div style="background:#f0fdf4;border-left:4px solid #16a34a;padding:12px 16px;border-radius:0 8px 8px 0;margin-bottom:20px;">
    <ul style="margin:0;padding-left:20px;">{rec_items}</ul>
  </div>

  <!-- Action items -->
  <h3 style="font-size:15px;margin:0 0 8px 0;color:#374151;">&#9989; Recommended Manager Actions</h3>
  <div style="background:#eff6ff;border-left:4px solid #2563eb;padding:12px 16px;border-radius:0 8px 8px 0;margin-bottom:20px;">
    <ul style="margin:0;padding-left:20px;">
      <li style="margin-bottom:5px;">Schedule a 1-on-1 coaching session with <strong>{engineer_name}</strong> within 5 business days</li>
      <li style="margin-bottom:5px;">Review the top 3 failing parameters with the engineer using this report</li>
      <li style="margin-bottom:5px;">Set a 2-week improvement target: achieve &ge;{int(coaching_threshold)}% average on next 10 audits</li>
      <li style="margin-bottom:5px;">Provide targeted training resources for the weakest parameters</li>
      <li>Re-audit 5 tickets after coaching to verify improvement and close this ticket</li>
    </ul>
  </div>

  <p style="font-size:11px;color:#9ca3af;border-top:1px solid #e5e7eb;padding-top:8px;margin-top:4px;">
    Auto-generated by Digital QA Agent &bull; {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
  </p>
</div>"""

    return summary, html


def _html_upsell_ticket(client_name: str, opportunity: str, tickets_info: list[dict], method: str) -> tuple[str, str]:
    """Return (summary, html_details) for an upsell HaloPSA ticket."""
    summary = f"Upsell Opportunity — {client_name} | {opportunity}"

    ticket_rows = ""
    for t in tickets_info:
        pct   = t.get("pct", 0)
        color = _grade_color(pct)
        ticket_rows += f"""
        <tr style="border-bottom:1px solid #e5e7eb;">
          <td style="padding:6px 10px;font-family:monospace;color:#6b7280;">#{t['ticket_id']}</td>
          <td style="padding:6px 10px;max-width:260px;">{(t.get('title') or '')[:70]}</td>
          <td style="padding:6px 10px;">{t.get('category', '')}</td>
          <td style="padding:6px 10px;text-align:center;font-weight:700;color:{color};">{pct}%</td>
          <td style="padding:6px 10px;color:#6b7280;">{t.get('date', '')[:10]}</td>
        </tr>"""

    recs_raw = [r for t in tickets_info for r in (t.get("recommendations") or [])]
    seen, recs = set(), []
    for r in recs_raw:
        k = r.strip().lower()[:80]
        if k not in seen:
            seen.add(k)
            recs.append(r)
        if len(recs) >= 8:
            break
    rec_items = "".join(f"<li style='margin-bottom:6px;'>{r}</li>" for r in recs)

    method_note = (
        "Recurring category pattern detected across multiple tickets"
        if method == "category"
        else "AI-driven analysis identified service expansion opportunities"
        if method == "ai_prompt"
        else "AI-generated recommendations indicate service expansion opportunities"
    )
    pitch = UPSELL_SERVICE_PITCH.get(opportunity, "")

    html = f"""
<div style="font-family:Arial,sans-serif;color:#1f2937;line-height:1.5;max-width:860px;">

  <!-- Header -->
  <div style="background:#f0fdf4;border-left:4px solid #16a34a;padding:16px 20px;margin-bottom:20px;border-radius:0 8px 8px 0;">
    <h2 style="margin:0 0 6px 0;color:#15803d;font-size:20px;">&#128200; Upsell Opportunity Identified</h2>
    <p style="margin:0;font-size:15px;"><strong>Client:</strong> {client_name}</p>
    <p style="margin:4px 0 0 0;font-size:14px;"><strong>ITBD Service:</strong> <span style="color:#15803d;font-weight:700;">{opportunity}</span></p>
    <p style="margin:4px 0 0 0;font-size:12px;color:#166534;">{method_note}</p>
  </div>
  {"<div style='background:#eff6ff;border-left:4px solid #2563eb;padding:12px 16px;border-radius:0 8px 8px 0;margin-bottom:20px;'><p style='margin:0;font-size:13px;color:#1e40af;'>" + pitch + "</p></div>" if pitch else ""}

  <!-- Summary stats -->
  <table style="width:100%;border-collapse:collapse;margin-bottom:20px;background:#f9fafb;border:1px solid #e5e7eb;border-radius:8px;overflow:hidden;">
    <tr>
      <td style="padding:14px 20px;text-align:center;border-right:1px solid #e5e7eb;">
        <div style="font-size:28px;font-weight:800;color:#1f2937;">{len(tickets_info)}</div>
        <div style="font-size:12px;color:#6b7280;">Supporting Tickets</div>
      </td>
      <td style="padding:14px 20px;text-align:center;">
        <div style="font-size:15px;font-weight:700;color:#15803d;">{opportunity}</div>
        <div style="font-size:12px;color:#6b7280;">Recommended Service</div>
      </td>
    </tr>
  </table>

  <!-- Evidence tickets -->
  <h3 style="font-size:15px;margin:0 0 8px 0;color:#374151;">&#128203; Supporting Evidence Tickets</h3>
  <table style="width:100%;border-collapse:collapse;border:1px solid #e5e7eb;border-radius:8px;overflow:hidden;margin-bottom:20px;">
    <thead>
      <tr style="background:#f3f4f6;">
        <th style="padding:8px 10px;text-align:left;font-size:13px;">Ticket</th>
        <th style="padding:8px 10px;text-align:left;font-size:13px;">Title</th>
        <th style="padding:8px 10px;text-align:left;font-size:13px;">Category</th>
        <th style="padding:8px 10px;text-align:center;font-size:13px;">Audit Score</th>
        <th style="padding:8px 10px;text-align:left;font-size:13px;">Date</th>
      </tr>
    </thead>
    <tbody>{ticket_rows}</tbody>
  </table>

  <!-- AI Recommendations -->
  {"<h3 style='font-size:15px;margin:0 0 8px 0;color:#374151;'>&#128172; AI Recommendations from Audits</h3><div style='background:#eff6ff;border-left:4px solid #2563eb;padding:12px 16px;border-radius:0 8px 8px 0;margin-bottom:20px;'><ul style='margin:0;padding-left:20px;'>" + rec_items + "</ul></div>" if recs else ""}

  <!-- Proposed next steps -->
  <h3 style="font-size:15px;margin:0 0 8px 0;color:#374151;">&#9989; Proposed Next Steps</h3>
  <div style="background:#faf5ff;border-left:4px solid #7c3aed;padding:12px 16px;border-radius:0 8px 8px 0;margin-bottom:20px;">
    <ul style="margin:0;padding-left:20px;">
      <li style="margin-bottom:5px;">Schedule a business review call with <strong>{client_name}</strong> to discuss <strong>{opportunity}</strong></li>
      <li style="margin-bottom:5px;">Prepare a service proposal based on the recurring issues documented in this ticket</li>
      <li style="margin-bottom:5px;">Assign to Account Manager for follow-up within 5 business days</li>
      <li>Log outcome in CRM and update opportunity pipeline</li>
    </ul>
  </div>

  <p style="font-size:11px;color:#9ca3af;border-top:1px solid #e5e7eb;padding-top:8px;margin-top:4px;">
    Auto-generated by Digital QA Agent &bull; {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}
  </p>
</div>"""

    return summary, html


# ---------------------------------------------------------------------------
# Upsell detection
# ---------------------------------------------------------------------------

def _detect_upsell_category(audits: list[dict], ticket_map: dict) -> list[dict]:
    """Group audits by client+category; flag if UPSELL_CATEGORY_MIN+ tickets match a signal category."""
    # Build client -> category -> [audit+ticket] mapping
    buckets: dict[tuple, list] = defaultdict(list)
    for a in audits:
        tid    = str(a.get("ticket_id", ""))
        ticket = ticket_map.get(tid, {})
        cat2   = ticket.get("category_2", "") or ""
        client = a.get("client_name", "Unknown")
        if not cat2:
            continue
        # Match against signal categories
        for pattern, opportunity in UPSELL_CATEGORY_SIGNALS.items():
            if cat2.startswith(pattern):
                buckets[(client, opportunity)].append({
                    "ticket_id": tid,
                    "title": a.get("ticket_title", ""),
                    "category": cat2,
                    "pct": a.get("percentage", 0),
                    "date": a.get("audited_at", "")[:10],
                    "recommendations": a.get("recommendations", []),
                })
                break

    results = []
    for (client, opportunity), items in buckets.items():
        if len(items) >= UPSELL_CATEGORY_MIN:
            results.append({
                "client_name": client,
                "opportunity": opportunity,
                "method": "category",
                "tickets_info": items,
                "dedup_key": f"upsell_cat_{client}_{opportunity}",
            })
    return results


def _detect_upsell_recommendations(audits: list[dict]) -> list[dict]:
    """
    Group audits by client+service; flag when AI recs across multiple tickets
    repeatedly mention keywords mapped to a specific ITBD service line.
    """
    # client -> service -> {count, tickets}
    buckets: dict[tuple, dict] = defaultdict(lambda: {"count": 0, "tickets": []})

    for a in audits:
        recs_text = " ".join(a.get("recommendations") or []).lower()
        client = a.get("client_name", "Unknown")
        ticket_info = {
            "ticket_id": str(a.get("ticket_id", "")),
            "title": a.get("ticket_title", ""),
            "category": "",
            "pct": a.get("percentage", 0),
            "date": a.get("audited_at", "")[:10],
            "recommendations": a.get("recommendations", []),
        }
        seen_services: set[str] = set()
        for keyword, service in UPSELL_REC_KEYWORD_MAP.items():
            if keyword in recs_text and service not in seen_services:
                buckets[(client, service)]["count"] += 1
                buckets[(client, service)]["tickets"].append(ticket_info)
                seen_services.add(service)

    results = []
    for (client, service), data in buckets.items():
        if data["count"] >= UPSELL_REC_MIN_HITS and len(data["tickets"]) >= 2:
            results.append({
                "client_name": client,
                "opportunity": service,
                "method": "recommendations",
                "tickets_info": data["tickets"][:10],
                "dedup_key": f"upsell_rec_{client}_{service}",
            })
    return results


def _detect_upsell_ai(audits: list[dict], ticket_map: dict, existing_keys: set, progress_callback=None) -> list[dict]:
    """
    AI-driven upsell detection using the configurable upsell prompt template.
    Groups audits by client, picks representative tickets, and runs GPT analysis.
    Only returns opportunities that are NOT already in existing_keys.

    Note: Uses audit data directly when full ticket is not available in ticket_map.
    Note: Does NOT modify existing_keys; deduplication is handled by caller.

    OPTIMIZED: Limits clients and tickets to prevent timeout.
    """
    if not get_ticket_qa_global_config().get("upsell_enabled", True):
        logger.info("Upsell detection disabled in Ticket QA global config — skipping AI upsell scan")
        return []

    def _progress(msg: str):
        if progress_callback:
            progress_callback(msg)
        logger.info(f"AI upsell: {msg}")
    
    # Group audits by client
    client_audits: dict[str, list[dict]] = defaultdict(list)
    for a in audits:
        client = a.get("client_name", "Unknown")
        if client and client != "Unknown":
            client_audits[client].append(a)

    results = []
    processed_clients = 0
    max_clients = 10  # Reduced from 20 to prevent timeout
    max_tickets_per_client = 3  # Reduced from 8 to speed up
    
    # Track keys within this function to avoid duplicates within same client
    seen_in_this_run: set[str] = set()
    
    # Sort clients by number of audits (prioritize clients with more data)
    sorted_clients = sorted(client_audits.items(), key=lambda x: -len(x[1]))
    eligible_clients = [(c, a) for c, a in sorted_clients if len(a) >= 2]
    
    _progress(f"Scanning {min(max_clients, len(eligible_clients))} clients for upsell opportunities...")
    
    for client, c_audits in eligible_clients:
        if processed_clients >= max_clients:
            break

        # Pick the most representative tickets (lowest-scoring, most recent)
        sorted_audits = sorted(c_audits, key=lambda x: (x.get("percentage", 100), -len(x.get("audited_at", ""))))
        sample_audits = sorted_audits[:max_tickets_per_client]

        # Collect all opportunities found for this client
        client_opportunities = []
        
        _progress(f"Analysing {client} ({processed_clients + 1}/{min(max_clients, len(eligible_clients))} clients)...")
        
        for sa in sample_audits:
            tid = str(sa.get("ticket_id", ""))
            
            # Try to get ticket from ticket_map, fallback to building from audit
            ticket = ticket_map.get(tid)
            if not ticket:
                # Build pseudo-ticket from audit data (contains rich context)
                ticket = build_ticket_from_audit(sa)

            try:
                ai_result = detect_upsell_opportunities(ticket)
                if ai_result.get("has_opportunities"):
                    for opp in ai_result.get("upsell_opportunities", []):
                        opp_type = opp.get("type", opp.get("service", opp.get("opportunity", "general")))
                        opp_title = opp.get("title", opp_type)
                        dedup_key = f"upsell_ai_{client}_{opp_type}"
                        
                        # Skip if already exists in DB OR already seen in this run
                        if dedup_key in existing_keys or dedup_key in seen_in_this_run:
                            continue
                        
                        # Build ticket info with full AI details
                        ticket_info = {
                            "ticket_id": tid,
                            "title": sa.get("ticket_title", ""),
                            "category": ticket.get("category_2", "") or sa.get("team", ""),
                            "pct": sa.get("percentage", 0),
                            "date": sa.get("audited_at", "")[:10],
                            "recommendations": sa.get("recommendations", []),
                            "ai_reasoning": opp.get("detail", opp.get("reasoning", "")),
                            "ai_confidence": opp.get("confidence", "medium"),
                            "ai_urgency": opp.get("urgency", ""),
                            "ai_value": opp.get("estimated_value", ""),
                            "ai_evidence": opp.get("evidence", ""),
                        }
                        
                        # Check if we already have this opportunity type for this client in current run
                        existing_opp = next((o for o in client_opportunities if o["dedup_key"] == dedup_key), None)
                        if existing_opp:
                            # Add this ticket to existing opportunity
                            existing_opp["tickets_info"].append(ticket_info)
                        else:
                            # New opportunity - mark as seen
                            seen_in_this_run.add(dedup_key)
                            client_opportunities.append({
                                "client_name": client,
                                "opportunity": opp_title,
                                "opportunity_type": opp_type,
                                "method": "ai_prompt",
                                "tickets_info": [ticket_info],
                                "ai_summary": ai_result.get("summary", ""),
                                "dedup_key": dedup_key,
                            })
                        
            except Exception as exc:
                logger.warning(f"AI upsell analysis failed for {client} ticket #{tid}: {exc}")
                continue
        
        results.extend(client_opportunities)
        if client_opportunities:
            processed_clients += 1
            logger.info(f"AI upsell: {client} -> {len(client_opportunities)} opportunities")

    logger.info(f"AI upsell detection: processed {processed_clients} clients, found {len(results)} opportunities")
    return results


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

async def run_thresholds(progress_callback=None) -> dict[str, Any]:
    def _progress(msg: str):
        if progress_callback:
            progress_callback(msg)
        logger.info(f"Progress: {msg}")
    
    _progress("Loading audits...")
    audits          = load_audits()
    existing_alerts = load_halo_tickets()
    existing_keys   = {a.get("dedup_key") for a in existing_alerts}

    new_alerts: list[dict] = []
    coaching_created = upsell_created = 0
    errors: list[dict] = []

    # ── Read coaching threshold from DB config (single source of truth) ──
    try:
        coaching_cfg = get_coaching_config()
        coaching_threshold = coaching_cfg.get("coaching_threshold", COACHING_SCORE_THRESHOLD)
    except Exception:
        coaching_threshold = COACHING_SCORE_THRESHOLD
    logger.info(f"Using coaching threshold from DB: {coaching_threshold}%")

    # Compute global average for bottom-performer detection
    all_pcts = [a.get("percentage", 0) for a in audits]
    global_avg = _avg(all_pcts)

    # ------------------------------------------------------------------ #
    # 1. COACHING — per engineer                                           #
    # ------------------------------------------------------------------ #
    _progress(f"Analysing {len(audits)} audits for coaching triggers...")
    agent_groups = _group_by_agent(audits)
    agent_count = len(agent_groups)
    processed_agents = 0
    
    for agent_id_str, eng_audits in agent_groups.items():
        engineer_name = _engineer_label(eng_audits[0])

        triggers = (
            _find_streak_triggers(eng_audits, coaching_threshold)
            + _find_volume_triggers(eng_audits, coaching_threshold)
            + _find_average_triggers(eng_audits, coaching_threshold - 10)
            + _find_bottom_performer_triggers(eng_audits, global_avg, coaching_threshold)
        )

        for trig in triggers:
            trigger_type = trig["trigger"]
            dedup_key    = f"coaching_{trigger_type}_{agent_id_str}_{trig['run_start_audit_id']}"
            if dedup_key in existing_keys:
                continue

            tickets = trig["tickets"]
            pcts    = [t.get("percentage", 0) for t in tickets]
            halo_summary, halo_details = _html_coaching_ticket(
                trigger_type, engineer_name, tickets,
                {"window_size": trig.get("window_size"), "avg_score": trig.get("avg_score"), "global_avg": trig.get("global_avg", global_avg)},
                coaching_threshold,
            )

            try:
                halo = await create_halo_ticket(halo_summary, halo_details, priority_id=3)
                alert: dict[str, Any] = {
                    "id": str(uuid.uuid4()),
                    "type": "coaching",
                    "trigger_type": trigger_type,
                    "dedup_key": dedup_key,
                    "halo_ticket_id": halo.get("id"),
                    "halo_ticket_ref": halo.get("ref", ""),
                    "run_start_audit_id": trig["run_start_audit_id"],
                    "agent_id": agent_id_str,
                    "agent_name": engineer_name,
                    "streak_length": len(tickets),
                    "ticket_ids": [t["ticket_id"] for t in tickets],
                    "tickets_detail": [
                        {
                            "ticket_id": t["ticket_id"],
                            "title": t.get("ticket_title", ""),
                            "percentage": t.get("percentage", 0),
                            "date": t.get("audited_at", "")[:10],
                            "technician": t.get("technician", ""),
                            "client_name": t.get("client_name", ""),
                            "recommendations": (t.get("recommendations") or [])[:3],
                        }
                        for t in tickets
                    ],
                    "score_range": {"min": min(pcts), "max": max(pcts), "avg": _avg(pcts)},
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "summary": halo_summary,
                }
                new_alerts.append(alert)
                existing_keys.add(dedup_key)
                coaching_created += 1
            except Exception as exc:
                errors.append({"type": "coaching", "agent_id": agent_id_str, "trigger": trigger_type, "error": str(exc)})

    # ------------------------------------------------------------------ #
    # 1b. COACHING — per client (client quality)                           #
    # ------------------------------------------------------------------ #
    _progress(f"Checking client quality triggers ({coaching_created} coaching alerts so far)...")
    client_triggers = _find_client_coaching_triggers(audits, coaching_threshold)
    for trig in client_triggers:
        client_name = trig["client_name"]
        dedup_key = f"coaching_client_{client_name}"
        if dedup_key in existing_keys:
            continue

        tickets = trig["tickets"]
        pcts = [t.get("percentage", 0) for t in tickets]
        engineer_name = f"Client: {client_name}"
        halo_summary, halo_details = _html_coaching_ticket(
            "client_quality", engineer_name, tickets,
            {"window_size": len(tickets), "avg_score": _avg(pcts), "global_avg": global_avg},
            coaching_threshold,
        )
        try:
            halo = await create_halo_ticket(halo_summary, halo_details, priority_id=3)
            alert: dict[str, Any] = {
                "id": str(uuid.uuid4()),
                "type": "coaching",
                "trigger_type": "client_quality",
                "dedup_key": dedup_key,
                "halo_ticket_id": halo.get("id"),
                "halo_ticket_ref": halo.get("ref", ""),
                "run_start_audit_id": trig["run_start_audit_id"],
                "agent_id": "client",
                "agent_name": f"Client: {client_name}",
                "streak_length": len(tickets),
                "ticket_ids": [t["ticket_id"] for t in tickets],
                "tickets_detail": [
                    {
                        "ticket_id": t["ticket_id"],
                        "title": t.get("ticket_title", ""),
                        "percentage": t.get("percentage", 0),
                        "date": t.get("audited_at", "")[:10],
                        "technician": t.get("technician", ""),
                        "client_name": t.get("client_name", ""),
                        "recommendations": (t.get("recommendations") or [])[:3],
                    }
                    for t in tickets
                ],
                "score_range": {"min": min(pcts), "max": max(pcts), "avg": _avg(pcts)},
                "created_at": datetime.now(timezone.utc).isoformat(),
                "summary": halo_summary,
            }
            new_alerts.append(alert)
            existing_keys.add(dedup_key)
            coaching_created += 1
        except Exception as exc:
            errors.append({"type": "coaching", "client": client_name, "trigger": "client_quality", "error": str(exc)})

    # ------------------------------------------------------------------ #
    # 2. UPSELL — AI prompt is the PRIMARY detection method              #
    # ------------------------------------------------------------------ #
    _progress(f"Starting upsell analysis ({coaching_created} coaching alerts created)...")
    ticket_map    = _load_ticket_map()
    upsell_opps   = []

    # ── AI-driven upsell via configurable prompt (PRIMARY METHOD) ──
    # This uses the editable upsell prompt template from the database.
    upsell_prompt = get_upsell_prompt_template()
    if upsell_prompt and upsell_prompt.strip():
        logger.info("Using AI prompt for upsell detection (primary method)")
        ai_opps = _detect_upsell_ai(audits, ticket_map, existing_keys, progress_callback=_progress)
        upsell_opps += ai_opps
    else:
        logger.warning("No upsell prompt configured — falling back to pattern matching")
        # Fallback: use old category/keyword methods if no AI prompt set
        upsell_opps = (
            _detect_upsell_category(audits, ticket_map)
            + _detect_upsell_recommendations(audits)
        )

    _progress(f"Creating HaloPSA tickets for {len(upsell_opps)} upsell opportunities...")
    for opp in upsell_opps:
        dedup_key = opp["dedup_key"]
        if dedup_key in existing_keys:
            continue

        halo_summary, halo_details = _html_upsell_ticket(
            opp["client_name"], opp["opportunity"], opp["tickets_info"], opp["method"]
        )
        try:
            halo = await create_halo_ticket(halo_summary, halo_details, priority_id=2)
            alert = {
                "id": str(uuid.uuid4()),
                "type": "upsell",
                "dedup_key": dedup_key,
                "method": opp["method"],
                "halo_ticket_id": halo.get("id"),
                "halo_ticket_ref": halo.get("ref", ""),
                "client_name": opp["client_name"],
                "opportunity": opp["opportunity"],
                "ticket_count": len(opp["tickets_info"]),
                "ticket_ids": [t["ticket_id"] for t in opp["tickets_info"]],
                "tickets_detail": opp["tickets_info"],
                "ai_summary": opp.get("ai_summary", ""),
                "created_at": datetime.now(timezone.utc).isoformat(),
                "summary": halo_summary,
            }
            new_alerts.append(alert)
            existing_keys.add(dedup_key)
            upsell_created += 1
        except Exception as exc:
            errors.append({"type": "upsell", "client": opp["client_name"], "error": str(exc)})

    _progress(f"Finalizing... ({coaching_created} coaching, {upsell_created} upsell alerts)")
    if new_alerts:
        save_halo_tickets(existing_alerts + new_alerts)

    return {
        "coaching_alerts_created": coaching_created,
        "upsell_alerts_created": upsell_created,
        "total_new_alerts": len(new_alerts),
        "errors": errors,
        "new_alerts": new_alerts,
    }


# ---------------------------------------------------------------------------
# Score recalibration
# ---------------------------------------------------------------------------

def recalibrate_audits() -> dict:
    """
    One-shot recalibration of existing audits.json:

    • P8 (KB Linkage)  — always 0 in this dataset (no KB articles linked
      to any ticket). Mark as N/A so it doesn't artificially inflate the
      denominator and penalise all engineers.

    • P9 (Ticket Tagging) — always 0 in this dataset (no tags used). Same
      treatment as P8.

    • P2 score == 3 (category_1 set, category_2 empty/generic) → bumped to 5
      to give minimum credit for partial categorisation effort.

    Recalculates total_score, max_possible, and percentage for every audit
    touched. Safe to call multiple times (idempotent).
    """
    from services.storage_service import load_audits, save_audits  # local import to avoid circularity

    audits = load_audits()
    if not audits:
        return {"audits_recalibrated": 0, "new_average_percentage": 0}

    updated = 0
    for audit in audits:
        scores = audit.get("scores") or {}
        changed = False

        # P8 — mark N/A if explicitly scored 0 (no KB linked)
        p8 = scores.get("P8")
        if p8 and not p8.get("na") and p8.get("score") is not None and p8.get("score") == 0:
            p8["na"] = True
            p8["score"] = None
            p8["notes"] = "Marked N/A — KB linkage not used in this dataset (matched_kb_id = 0 universally)"
            changed = True

        # P9 — mark N/A if explicitly scored 0 (no tags)
        p9 = scores.get("P9")
        if p9 and not p9.get("na") and p9.get("score") is not None and p9.get("score") == 0:
            p9["na"] = True
            p9["score"] = None
            p9["notes"] = "Marked N/A — ticket tagging not in use in this dataset (ticket_tags universally empty)"
            changed = True

        # P2 — bump minimum from 3 → 5 when category_1 is set
        p2 = scores.get("P2")
        if p2 and not p2.get("na") and p2.get("score") == 3:
            p2["score"] = 5
            changed = True

        if changed:
            total = sum(
                (s.get("max_score") or 0) if s.get("na") else (s.get("score") or 0)
                for s in scores.values()
            )
            max_p = sum(s.get("max_score") or 0 for s in scores.values())
            if max_p > 0:
                audit["total_score"] = total
                audit["max_possible"] = max_p
                audit["percentage"] = round(total / max_p * 100, 1)
            updated += 1

    save_audits(audits)

    percentages = [a.get("percentage", 0) for a in audits]
    new_avg = round(sum(percentages) / len(percentages), 1) if percentages else 0.0

    return {
        "audits_recalibrated": updated,
        "total_audits": len(audits),
        "new_average_percentage": new_avg,
    }
