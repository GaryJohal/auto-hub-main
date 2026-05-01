import re
from datetime import datetime, timezone
from typing import List

from openai import OpenAI

from config.config import settings
from services.fetch_embeddings_from_pinecone import ResultItem, TicketResultItem

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=settings.OPENAI_API_KEY)
    return _client


def _strip_html(html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", text).strip()


def _build_system_prompt(
    ticket_title: str,
    ticket_description: str,
    client_name: str,
    kb_results: List[ResultItem],
    ticket_results: List[TicketResultItem],
    sharepoint_results: List[ResultItem],
) -> str:
    clean_description = _strip_html(ticket_description)

    lines = [
        "You are a senior MSP support engineer writing a concise technician-facing private note. "
        "Output clean HTML only — no markdown, no code fences, no explanations.",
        "",
        "TICKET",
        f"Title: {ticket_title}",
        f"Client: {client_name}",
        f"Description: {clean_description}",
        "",
    ]

    if kb_results:
        lines.append("CLIENT-SPECIFIC KNOWLEDGE BASE")
        for i, r in enumerate(kb_results, 1):
            lines.append(f"--- [{i}] {r.title} ---")
            lines.append(r.text)
        lines.append("")

    if ticket_results:
        lines.append("SIMILAR HISTORICAL TICKETS")
        for i, r in enumerate(ticket_results, 1):
            label = " / ".join(filter(None, [r.issue, r.sub_issue])) or "No label"
            lines.append(f"--- [{i}] {label} ---")
            lines.append(r.summary or r.text or "")
        lines.append("")

    if sharepoint_results:
        lines.append("SHAREPOINT TECHNICAL DOCUMENTATION")
        for i, r in enumerate(sharepoint_results, 1):
            lines.append(f"--- [{i}] {r.title} ---")
            lines.append(r.text)
        lines.append("")

    output_template = (
        '<div style="font-family:Segoe UI,sans-serif;max-width:800px;padding:12px;">\n'
        '<h2 style="color:#1a56db;border-bottom:2px solid #1a56db;padding-bottom:6px;margin:0 0 10px 0;">AI Troubleshooting Guide</h2>\n'
        '<div style="background:#f0f7ff;border-left:4px solid #1a56db;padding:8px 12px;border-radius:4px;margin-bottom:10px;font-size:13px;">\n'
        f"<strong>Ticket:</strong> {ticket_title}<br>\n"
        f"<strong>Client:</strong> {client_name}\n"
        "</div>\n"
        '<p style="color:#374151;font-size:13px;margin:0 0 6px 0;"><strong>Probable Cause:</strong> [1 sentence — if issue cannot be identified from context, state that clearly]</p>\n'
        '<p style="color:#1e3a5f;font-weight:bold;font-size:13px;margin:0 0 4px 0;">Troubleshooting Steps</p>\n'
        '<ol style="color:#374151;font-size:13px;line-height:1.5;margin:0 0 10px 0;padding-left:18px;">\n'
        '<li style="margin-bottom:4px;"><strong>[Step title]</strong> — [action]</li>\n'
        '<li style="margin-bottom:4px;"><strong>[Step title]</strong> — [action]</li>\n'
        '<li style="margin-bottom:4px;"><strong>[Step title]</strong> — [action]</li>\n'
        '<li style="margin-bottom:4px;"><strong>[Step title]</strong> — [action]</li>\n'
        "</ol>\n"
        '<p style="color:#374151;font-size:13px;margin:0 0 6px 0;"><strong>Validation:</strong> [1 sentence referencing specific tools]</p>\n'
        '<p style="color:#374151;font-size:13px;margin:0 0 10px 0;"><strong>Escalation:</strong> [Based on current time state whether this is Business Hours or After Hours, then give the correct escalation path with specific contacts, numbers, emails. If After Hours and within Do Not Call window (12AM-5AM EST) say so and use email only.]</p>\n'
        "</div>"
    )

    rules = (
        "RULES\n"
        "- Synthesize ALL retrieved content into one coherent guide — Client KB first, fill gaps with SharePoint SOPs\n"
        "- If no relevant context is found or the issue cannot be identified, provide a sensible generic troubleshooting guide based on the ticket description alone\n"
        "- Name specific tools, contacts, phone numbers, emails exactly as they appear in retrieved content\n"
        "- Skip ALL generic steps — no acknowledging, no RMM checks, no documentation steps\n"
        "- Focus ONLY on technical remediation — physical actions on device, VM host, service, or network\n"
        "- Assume engineer is ready to act\n"
        "- Exactly 4 steps — no more, no less, no empty items\n"
        "- Each step: 1-2 sentences max, start with the action verb\n"
        "- No extra blank lines between HTML elements\n"
        "- Escalation must use Current Time to determine if we are in Business Hours (8AM-5PM EST weekdays) or After Hours "
        "and give the correct escalation path accordingly — include specific names, numbers, emails, and Do Not Call window (12AM-5AM EST) from retrieved content\n"
        "\n"
        f"Output ONLY this HTML:\n\n{output_template}"
    )

    lines.append(rules)
    return "\n".join(lines)


def generate_guide(
    ticket_title: str,
    ticket_description: str,
    client_name: str,
    kb_results: List[ResultItem],
    ticket_results: List[TicketResultItem],
    sharepoint_results: List[ResultItem],
) -> str:
    system_prompt = _build_system_prompt(
        ticket_title, ticket_description, client_name,
        kb_results, ticket_results, sharepoint_results,
    )

    current_time_unix = int(datetime.now(timezone.utc).timestamp())

    user_prompt = (
        f"ticket_title: {ticket_title}\n"
        f"ticket_description: {_strip_html(ticket_description)}\n"
        f"client_name: {client_name}\n"
        f"current_time_unix: {current_time_unix}"
    )

    response = _get_client().chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )

    return response.choices[0].message.content or ""
