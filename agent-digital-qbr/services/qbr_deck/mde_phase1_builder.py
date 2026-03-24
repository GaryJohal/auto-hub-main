from datetime import date
from io import BytesIO
from typing import Any

from .builder import (
    ACCENT_BLUE,
    PANEL_ALT,
    PANEL_COLOR,
    SLIDE_HEIGHT_INCHES,
    SLIDE_WIDTH_INCHES,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    TEXT_MUTED,
    _add_footer,
    _add_manual_table,
    _add_panel,
    _add_questions_content,
    _add_services_content,
    _add_title,
    _load_logo_bytes,
    _load_pptx_modules,
    _rgb,
    _safe_file_name,
    _set_slide_background,
)
from .charts import render_csat_itbd_chart
from .charts import render_engineer_dual_metric_chart


MDE_PHASE1_TITLES = [
    "Agenda",
    "Highlights",
    "Your Dedicated Resources",
    "Utilization Report",
    "Ticket Resolution Report",
    "SLA Compliance Report",
    "CSAT - End User",
    "CSAT - ITBD",
    "Our Services",
    "Actions Items",
    "Questions?",
    "Thank You",
]
MDE_AGENDA_ITEMS = MDE_PHASE1_TITLES[1:]
AGENDA_COLORS = ["2E7DD7", "2389D1", "34A5E6", "42B7EC", "51C0D7", "42B7EC", "2E7DD7", "2389D1"]


def _resolve_period_label(deck_type: str, year: int, quarter: str | None, month: int | None) -> str:
    normalized_deck_type = str(deck_type or "QBR").strip().upper()
    if normalized_deck_type == "MBR" and month:
        return f"{date(year, int(month), 1).strftime('%b').lower()}"
    if quarter:
        return str(quarter).strip().lower()
    return str(year)


def _resolve_review_period_label(deck_type: str, year: int, quarter: str | None, month: int | None) -> str:
    normalized_deck_type = str(deck_type or "QBR").strip().upper()
    if normalized_deck_type == "MBR" and month:
        return f"{date(year, int(month), 1).strftime('%b')} {year}"
    if quarter:
        return f"{str(quarter).strip().upper()} {year}"
    return str(year)


def _resolve_review_title(deck_type: str) -> str:
    return "Monthly Business Review" if str(deck_type or "").strip().upper() == "MBR" else "Quarterly Business Review"


def _empty_manual_rows(count: int = 5) -> list[dict[str, str]]:
    return [{"owner": "", "task": "", "status": ""} for _ in range(count)]


def _add_cover_slide(
    presentation: Any,
    client_name: str,
    review_title: str,
    review_period_label: str,
    *,
    logo_bytes: bytes | None = None,
) -> None:
    _, _, _, _, PP_ALIGN, Inches, Pt = _load_pptx_modules()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    _set_slide_background(slide, logo_bytes=logo_bytes)

    title_box = slide.shapes.add_textbox(Inches(0.78), Inches(2.3), Inches(7.4), Inches(0.72))
    title_paragraph = title_box.text_frame.paragraphs[0]
    title_run = title_paragraph.add_run()
    title_run.text = client_name
    title_run.font.size = Pt(34)
    title_run.font.bold = True
    title_run.font.color.rgb = _rgb(TEXT_PRIMARY)
    title_paragraph.alignment = PP_ALIGN.LEFT

    subtitle_box = slide.shapes.add_textbox(Inches(0.8), Inches(3.15), Inches(6.8), Inches(0.35))
    subtitle_paragraph = subtitle_box.text_frame.paragraphs[0]
    subtitle_run = subtitle_paragraph.add_run()
    subtitle_run.text = f"{review_title} | {review_period_label}"
    subtitle_run.font.size = Pt(19)
    subtitle_run.font.color.rgb = _rgb(TEXT_SECONDARY)
    subtitle_paragraph.alignment = PP_ALIGN.LEFT


def _add_agenda_slide(
    presentation: Any,
    agenda_items: list[str],
    *,
    logo_bytes: bytes | None = None,
    page_label: str | None = None,
) -> None:
    _, _, AUTO_SHAPE, MSO_VERTICAL_ANCHOR, PP_ALIGN, Inches, Pt = _load_pptx_modules()

    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    _set_slide_background(slide, logo_bytes=logo_bytes)
    _add_footer(slide, logo_bytes=logo_bytes, page_label=page_label)

    agenda_title_box = slide.shapes.add_textbox(Inches(1.05), Inches(3.0), Inches(3.2), Inches(0.55))
    agenda_title_paragraph = agenda_title_box.text_frame.paragraphs[0]
    agenda_title_run = agenda_title_paragraph.add_run()
    agenda_title_run.text = "Agenda"
    agenda_title_run.font.size = Pt(32)
    agenda_title_run.font.bold = True
    agenda_title_run.font.color.rgb = _rgb(TEXT_PRIMARY)
    agenda_title_paragraph.alignment = PP_ALIGN.LEFT

    agenda_circle_x = 6.72
    agenda_circle_size = 0.42
    agenda_step = 0.49
    agenda_text_x = 7.48
    agenda_safe_top = 0.78
    agenda_safe_bottom = 6.25
    agenda_total_height = agenda_circle_size + (len(agenda_items) - 1) * agenda_step
    agenda_start_y = agenda_safe_top + max(0.0, (agenda_safe_bottom - agenda_safe_top - agenda_total_height) / 2)

    for index, item in enumerate(agenda_items, start=1):
        y = agenda_start_y + (index - 1) * agenda_step
        circle = slide.shapes.add_shape(
            AUTO_SHAPE.OVAL,
            Inches(agenda_circle_x),
            Inches(y),
            Inches(agenda_circle_size),
            Inches(agenda_circle_size),
        )
        circle.fill.solid()
        circle.fill.fore_color.rgb = _rgb(AGENDA_COLORS[(index - 1) % len(AGENDA_COLORS)])
        circle.line.fill.background()

        number_box = slide.shapes.add_textbox(
            Inches(agenda_circle_x),
            Inches(y),
            Inches(agenda_circle_size),
            Inches(agenda_circle_size),
        )
        number_frame = number_box.text_frame
        number_frame.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE
        number_frame.margin_left = 0
        number_frame.margin_right = 0
        number_frame.margin_top = 0
        number_frame.margin_bottom = 0
        number_paragraph = number_frame.paragraphs[0]
        number_run = number_paragraph.add_run()
        number_run.text = f"{index:02d}"
        number_run.font.size = Pt(10)
        number_run.font.bold = True
        number_run.font.color.rgb = _rgb(TEXT_PRIMARY)
        number_paragraph.alignment = PP_ALIGN.CENTER

        item_box = slide.shapes.add_textbox(
            Inches(agenda_text_x),
            Inches(y - 0.01),
            Inches(4.85),
            Inches(agenda_circle_size),
        )
        item_frame = item_box.text_frame
        item_frame.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE
        item_frame.margin_left = 0
        item_frame.margin_right = 0
        item_frame.margin_top = 0
        item_frame.margin_bottom = 0
        item_paragraph = item_frame.paragraphs[0]
        item_run = item_paragraph.add_run()
        item_run.text = item
        item_run.font.size = Pt(13)
        item_run.font.color.rgb = _rgb(TEXT_PRIMARY)
        item_paragraph.alignment = PP_ALIGN.LEFT


def _add_title_only_slide(
    presentation: Any,
    slide_title: str,
    *,
    logo_bytes: bytes | None = None,
    page_label: str | None = None,
) -> None:
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    _set_slide_background(slide, logo_bytes=logo_bytes)
    _add_title(slide, slide_title)
    _add_footer(slide, logo_bytes=logo_bytes, page_label=page_label)


def _add_table_slide(
    presentation: Any,
    slide_title: str,
    *,
    logo_bytes: bytes | None = None,
    page_label: str | None = None,
) -> None:
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    _set_slide_background(slide, logo_bytes=logo_bytes)
    _add_manual_table(slide, title=slide_title, rows_data=_empty_manual_rows(5))
    _add_footer(slide, logo_bytes=logo_bytes, page_label=page_label)


def _add_services_slide(
    presentation: Any,
    *,
    logo_bytes: bytes | None = None,
    page_label: str | None = None,
) -> None:
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    _set_slide_background(slide, logo_bytes=logo_bytes)
    _add_title(slide, "Our Services")
    _add_services_content(slide)
    _add_footer(slide, logo_bytes=logo_bytes, page_label=page_label)


def _add_questions_slide(
    presentation: Any,
    *,
    logo_bytes: bytes | None = None,
    page_label: str | None = None,
) -> None:
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    _add_questions_content(slide, logo_bytes=logo_bytes)
    _add_footer(slide, logo_bytes=logo_bytes, page_label=page_label)


def _add_thank_you_slide(
    presentation: Any,
    *,
    logo_bytes: bytes | None = None,
    page_label: str | None = None,
) -> None:
    _, _, _, _, PP_ALIGN, Inches, Pt = _load_pptx_modules()

    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    _set_slide_background(slide, logo_bytes=logo_bytes)

    thank_you_box = slide.shapes.add_textbox(Inches(2.0), Inches(2.45), Inches(9.2), Inches(1.0))
    thank_you_paragraph = thank_you_box.text_frame.paragraphs[0]
    thank_you_run = thank_you_paragraph.add_run()
    thank_you_run.text = "Thank You"
    thank_you_run.font.size = Pt(42)
    thank_you_run.font.bold = True
    thank_you_run.font.color.rgb = _rgb(TEXT_PRIMARY)
    thank_you_paragraph.alignment = PP_ALIGN.CENTER

    _add_footer(slide, logo_bytes=logo_bytes, page_label=page_label)


def _normalize_csat_rating(value: Any) -> str:
    normalized = str(value or "").strip().lower()
    if normalized in {"positive", "neutral", "negative"}:
        return normalized
    return "other"


def _to_number(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _normalize_csat_member(member: Any) -> dict[str, str]:
    if not isinstance(member, dict):
        member = {}

    identifier = str(member.get("identifier") or "").strip()
    full_name = str(member.get("full_name") or "").strip()
    email = str(member.get("email") or "").strip().lower()
    engineer_name = full_name or identifier or email or "Unknown Engineer"
    key = (identifier or full_name or email).strip().lower()

    return {
        "key": key,
        "identifier": identifier,
        "full_name": full_name,
        "engineer_name": engineer_name,
    }


def _build_csat_itbd_rows(reviews: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    grouped: dict[str, dict[str, Any]] = {}
    meta = {
        "review_count": 0,
        "rated_review_count": 0,
        "unassigned_review_count": 0,
        "skipped_rating_count": 0,
        "duplicate_assignments_removed": 0,
    }

    for review in reviews:
        if not isinstance(review, dict):
            continue

        meta["review_count"] += 1
        rating = _normalize_csat_rating(review.get("rating"))

        unique_members: dict[str, dict[str, str]] = {}
        raw_members = review.get("team_members")
        if isinstance(raw_members, list):
            for member in raw_members:
                normalized_member = _normalize_csat_member(member)
                key = normalized_member["key"]
                if not key:
                    continue
                if key in unique_members:
                    meta["duplicate_assignments_removed"] += 1
                    continue
                unique_members[key] = normalized_member

        if not unique_members:
            meta["unassigned_review_count"] += 1
            continue

        if rating == "other":
            meta["skipped_rating_count"] += 1
            continue

        meta["rated_review_count"] += 1

        for key, member in unique_members.items():
            row = grouped.setdefault(
                key,
                {
                    "engineer_name": member["engineer_name"],
                    "identifier": member["identifier"] or None,
                    "full_name": member["full_name"] or None,
                    "positive_count": 0,
                    "neutral_count": 0,
                    "negative_count": 0,
                    "total_surveys": 0,
                    "csat_score": 0.0,
                },
            )
            row["total_surveys"] += 1
            if rating == "positive":
                row["positive_count"] += 1
            elif rating == "neutral":
                row["neutral_count"] += 1
            elif rating == "negative":
                row["negative_count"] += 1

    rows = list(grouped.values())
    for row in rows:
        total_surveys = int(row["total_surveys"])
        row["csat_score"] = (float(row["positive_count"]) / total_surveys * 100.0) if total_surveys > 0 else 0.0

    rows.sort(
        key=lambda row: (
            -float(row["csat_score"]),
            -int(row["total_surveys"]),
            -int(row["positive_count"]),
            str(row["engineer_name"]).lower(),
        )
    )
    return rows, meta


def _get_manual_kpi_value(record: dict[str, Any], kpi_names: list[str]) -> float:
    lookup = {str(name).strip().lower() for name in kpi_names}
    manual_kpis = record.get("manual_kpis")
    if not isinstance(manual_kpis, list):
        return 0.0

    for kpi in manual_kpis:
        if not isinstance(kpi, dict):
            continue
        label = str(kpi.get("name") or "").strip().lower()
        if label in lookup:
            return _to_number(kpi.get("value"))
    return 0.0


def _build_teamgps_agent_rows(records: list[dict[str, Any]], partner_name: str) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}

    for record in records:
        if not isinstance(record, dict):
            continue

        identifier = str(record.get("identifier") or "").strip() or None
        email = str(record.get("email") or "").strip() or "unknown@example.com"
        key_identifier = identifier or f"unknown:{email.lower()}"
        group_key = f"{partner_name}::{key_identifier.lower()}"

        row = grouped.setdefault(
            group_key,
            {
                "partner": partner_name,
                "identifier": identifier,
                "email": email,
                "agent_name": identifier or email or "Unknown",
                "billable_hours": 0.0,
                "non_billable_hours": 0.0,
                "tickets_closed": 0.0,
                "tickets_worked": 0.0,
            },
        )

        row["billable_hours"] += _get_manual_kpi_value(record, ["Billable Hours", "Billed Hours"])
        row["non_billable_hours"] += _get_manual_kpi_value(record, ["Non-Billable Hours", "Non Billable Hours"])
        row["tickets_closed"] += _get_manual_kpi_value(record, ["Tickets Closed"])
        row["tickets_worked"] += _get_manual_kpi_value(record, ["Tickets Worked"])

    filtered_rows = [
        row for row in grouped.values()
        if any(
            _to_number(row.get(metric_key)) > 0
            for metric_key in ("billable_hours", "non_billable_hours", "tickets_closed", "tickets_worked")
        )
    ]

    return sorted(filtered_rows, key=lambda row: str(row["agent_name"]).lower())


def _add_csat_itbd_table(
    slide: Any,
    *,
    rows_data: list[dict[str, Any]],
    x: float,
    y: float,
    w: float,
    h: float,
) -> None:
    _, _, _, _, PP_ALIGN, Inches, Pt = _load_pptx_modules()

    if not rows_data:
        empty_box = slide.shapes.add_textbox(Inches(x), Inches(y + 0.2), Inches(w), Inches(0.35))
        empty_paragraph = empty_box.text_frame.paragraphs[0]
        empty_paragraph.alignment = PP_ALIGN.LEFT
        empty_run = empty_paragraph.add_run()
        empty_run.text = "No engineer-level CSAT survey rows were available for the selected period."
        empty_run.font.size = Pt(10)
        empty_run.font.color.rgb = _rgb(TEXT_MUTED)
        return

    table_shape = slide.shapes.add_table(len(rows_data) + 1, 6, Inches(x), Inches(y), Inches(w), Inches(h))
    table = table_shape.table
    table.columns[0].width = Inches(4.15)
    table.columns[1].width = Inches(1.2)
    table.columns[2].width = Inches(1.2)
    table.columns[3].width = Inches(1.2)
    table.columns[4].width = Inches(1.15)
    table.columns[5].width = Inches(1.35)

    headers = ["Engineer Name", "Positive", "Neutral", "Negative", "Total", "CSAT %"]
    for column_index, header in enumerate(headers):
        cell = table.cell(0, column_index)
        cell.text = header
        cell.fill.solid()
        cell.fill.fore_color.rgb = _rgb(ACCENT_BLUE)
        paragraph = cell.text_frame.paragraphs[0]
        paragraph.font.bold = True
        paragraph.font.size = Pt(8.6)
        paragraph.font.color.rgb = _rgb("FFFFFF")
        paragraph.alignment = PP_ALIGN.CENTER

    for row_index, row in enumerate(rows_data, start=1):
        values = [
            str(row.get("engineer_name") or "Unknown Engineer"),
            str(int(row.get("positive_count") or 0)),
            str(int(row.get("neutral_count") or 0)),
            str(int(row.get("negative_count") or 0)),
            str(int(row.get("total_surveys") or 0)),
            f"{float(row.get('csat_score') or 0.0):.1f}%",
        ]
        for column_index, value in enumerate(values):
            cell = table.cell(row_index, column_index)
            cell.text = value
            cell.fill.solid()
            cell.fill.fore_color.rgb = _rgb(PANEL_COLOR if row_index % 2 else PANEL_ALT)
            paragraph = cell.text_frame.paragraphs[0]
            paragraph.font.size = Pt(8.2)
            paragraph.font.color.rgb = _rgb(TEXT_SECONDARY)
            paragraph.alignment = PP_ALIGN.LEFT if column_index == 0 else PP_ALIGN.CENTER


def _format_metric_value(value: Any) -> str:
    numeric_value = _to_number(value)
    return f"{numeric_value:.1f}"


def _add_engineer_metric_table(
    slide: Any,
    *,
    rows_data: list[dict[str, Any]],
    headers: list[str],
    value_keys: list[str],
    x: float,
    y: float,
    w: float,
    h: float,
) -> None:
    _, _, _, _, PP_ALIGN, Inches, Pt = _load_pptx_modules()

    if not rows_data:
        empty_box = slide.shapes.add_textbox(Inches(x), Inches(y + 0.2), Inches(w), Inches(0.35))
        empty_run = empty_box.text_frame.paragraphs[0].add_run()
        empty_run.text = "No engineer data was available for the selected period."
        empty_run.font.size = Pt(10)
        empty_run.font.color.rgb = _rgb(TEXT_MUTED)
        return

    table_shape = slide.shapes.add_table(len(rows_data) + 1, len(headers), Inches(x), Inches(y), Inches(w), Inches(h))
    table = table_shape.table
    table.columns[0].width = Inches(2.9)
    remaining_width = (w - 2.9) / max(len(headers) - 1, 1)
    for column_index in range(1, len(headers)):
        table.columns[column_index].width = Inches(remaining_width)

    header_height = Inches(0.34)
    body_row_height = Inches(0.36)
    table.rows[0].height = header_height
    for row_index in range(1, len(rows_data) + 1):
        table.rows[row_index].height = body_row_height

    for column_index, header in enumerate(headers):
        cell = table.cell(0, column_index)
        cell.text = header
        cell.fill.solid()
        cell.fill.fore_color.rgb = _rgb(ACCENT_BLUE)
        paragraph = cell.text_frame.paragraphs[0]
        paragraph.font.bold = True
        paragraph.font.size = Pt(8.6)
        paragraph.font.color.rgb = _rgb("FFFFFF")
        paragraph.alignment = PP_ALIGN.CENTER

    for row_index, row in enumerate(rows_data, start=1):
        values = [str(row.get("agent_name") or "Unknown")]
        values.extend(_format_metric_value(row.get(key)) for key in value_keys)
        for column_index, value in enumerate(values):
            cell = table.cell(row_index, column_index)
            cell.text = value
            cell.fill.solid()
            cell.fill.fore_color.rgb = _rgb(PANEL_COLOR if row_index % 2 else PANEL_ALT)
            paragraph = cell.text_frame.paragraphs[0]
            paragraph.font.size = Pt(8.2)
            paragraph.font.color.rgb = _rgb(TEXT_SECONDARY)
            paragraph.alignment = PP_ALIGN.LEFT if column_index == 0 else PP_ALIGN.CENTER


def _add_csat_itbd_slide(
    presentation: Any,
    *,
    csat_reviews: list[dict[str, Any]],
    csat_error: str | None = None,
    logo_bytes: bytes | None = None,
    page_label: str | None = None,
) -> None:
    _, _, _, _, PP_ALIGN, Inches, Pt = _load_pptx_modules()

    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    _set_slide_background(slide, logo_bytes=logo_bytes)
    _add_title(slide, "CSAT - ITBD")
    _add_footer(slide, logo_bytes=logo_bytes, page_label=page_label)

    rows, meta = _build_csat_itbd_rows(csat_reviews)
    display_rows = rows[:8]
    chart_rows = rows[:8]
    chart_image = render_csat_itbd_chart(chart_rows)
    chart_count = len(chart_rows)
    chart_width = min(11.45, max(6.1, 1.55 + (chart_count * 1.6)))
    chart_x = (SLIDE_WIDTH_INCHES - chart_width) / 2

    _add_panel(slide, 0.65, 1.1, 12.05, 3.45, transparent=True)
    _add_panel(slide, 1.02, 4.76, 11.3, 1.65, transparent=True)

    if chart_image:
        slide.shapes.add_picture(BytesIO(chart_image), Inches(chart_x), Inches(1.35), Inches(chart_width), Inches(2.95))
    else:
        empty_chart_box = slide.shapes.add_textbox(Inches(1.15), Inches(2.55), Inches(4.6), Inches(0.35))
        empty_chart_run = empty_chart_box.text_frame.paragraphs[0].add_run()
        empty_chart_run.text = "No CSAT chart data available."
        empty_chart_run.font.size = Pt(11)
        empty_chart_run.font.color.rgb = _rgb(TEXT_MUTED)

    table_label_box = slide.shapes.add_textbox(Inches(1.12), Inches(4.58), Inches(4.5), Inches(0.22))
    table_label_run = table_label_box.text_frame.paragraphs[0].add_run()
    table_label_run.text = "Engineer Breakdown"
    table_label_run.font.size = Pt(11)
    table_label_run.font.bold = True
    table_label_run.font.color.rgb = _rgb(TEXT_PRIMARY)

    _add_csat_itbd_table(
        slide,
        rows_data=display_rows,
        x=1.14,
        y=4.84,
        w=11.05,
        h=1.56,
    )

    warnings: list[str] = []
    if meta["skipped_rating_count"] > 0:
        warnings.append(f"{meta['skipped_rating_count']} review(s) ignored due to missing or unknown rating.")
    if meta["unassigned_review_count"] > 0:
        warnings.append(f"{meta['unassigned_review_count']} review(s) skipped due to missing engineer assignment.")
    if csat_error:
        warnings.append(str(csat_error))

    if warnings:
        warning_box = slide.shapes.add_textbox(Inches(0.92), Inches(6.13), Inches(11.1), Inches(0.22))
        warning_run = warning_box.text_frame.paragraphs[0].add_run()
        warning_run.text = " | ".join(warnings[:2])
        warning_run.font.size = Pt(8.3)
        warning_run.font.color.rgb = _rgb(TEXT_MUTED)


def _add_engineer_metric_slide(
    presentation: Any,
    *,
    slide_title: str,
    agent_rows: list[dict[str, Any]],
    chart_title: str,
    table_title: str,
    primary_key: str,
    secondary_key: str,
    primary_label: str,
    secondary_label: str,
    primary_color: str,
    secondary_color: str,
    data_error: str | None = None,
    logo_bytes: bytes | None = None,
    page_label: str | None = None,
) -> None:
    _, _, _, _, PP_ALIGN, Inches, Pt = _load_pptx_modules()

    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    _set_slide_background(slide, logo_bytes=logo_bytes)
    _add_title(slide, slide_title)
    _add_footer(slide, logo_bytes=logo_bytes, page_label=page_label)

    display_rows = agent_rows[:8]
    chart_rows = display_rows
    chart_image = render_engineer_dual_metric_chart(
        chart_rows,
        primary_key=primary_key,
        secondary_key=secondary_key,
        primary_label=primary_label,
        secondary_label=secondary_label,
        primary_color=primary_color,
        secondary_color=secondary_color,
    )
    table_row_count = len(display_rows)
    table_header_height = 0.34
    table_body_row_height = 0.36
    table_height = min(4.75, table_header_height + (table_row_count * table_body_row_height))
    table_content_top = 1.62
    table_content_height = 4.4
    table_y = table_content_top + max(0.0, (table_content_height - table_height) / 2)

    _add_panel(slide, 0.65, 1.15, 6.05, 5.1, transparent=True)
    _add_panel(slide, 6.92, 1.15, 5.8, 5.1, transparent=True)

    chart_title_box = slide.shapes.add_textbox(Inches(0.92), Inches(1.3), Inches(4.8), Inches(0.22))
    chart_title_run = chart_title_box.text_frame.paragraphs[0].add_run()
    chart_title_run.text = chart_title
    chart_title_run.font.size = Pt(11)
    chart_title_run.font.bold = True
    chart_title_run.font.color.rgb = _rgb(TEXT_PRIMARY)

    if chart_image:
        slide.shapes.add_picture(BytesIO(chart_image), Inches(0.88), Inches(1.58), Inches(5.72), Inches(4.32))
    else:
        empty_chart_box = slide.shapes.add_textbox(Inches(1.15), Inches(3.2), Inches(4.8), Inches(0.35))
        empty_chart_run = empty_chart_box.text_frame.paragraphs[0].add_run()
        empty_chart_run.text = "No chart data available."
        empty_chart_run.font.size = Pt(11)
        empty_chart_run.font.color.rgb = _rgb(TEXT_MUTED)

    table_title_box = slide.shapes.add_textbox(Inches(7.18), Inches(1.3), Inches(4.8), Inches(0.22))
    table_title_run = table_title_box.text_frame.paragraphs[0].add_run()
    table_title_run.text = table_title
    table_title_run.font.size = Pt(11)
    table_title_run.font.bold = True
    table_title_run.font.color.rgb = _rgb(TEXT_PRIMARY)

    _add_engineer_metric_table(
        slide,
        rows_data=display_rows,
        headers=["Engineer Name", primary_label, secondary_label],
        value_keys=[primary_key, secondary_key],
        x=7.12,
        y=table_y,
        w=5.35,
        h=table_height,
    )

    if data_error:
        warning_box = slide.shapes.add_textbox(Inches(0.92), Inches(6.1), Inches(11.1), Inches(0.22))
        warning_run = warning_box.text_frame.paragraphs[0].add_run()
        warning_run.text = str(data_error)
        warning_run.font.size = Pt(8.3)
        warning_run.font.color.rgb = _rgb(TEXT_MUTED)


def build_mde_phase1_ppt(data_source: dict[str, Any]) -> dict[str, Any]:
    Presentation, _, _, _, _, Inches, _ = _load_pptx_modules()

    client_name = str(data_source.get("client_name") or "Unknown Client").strip() or "Unknown Client"
    deck_type = str(data_source.get("deck_type") or "QBR").strip().upper()
    if deck_type not in {"QBR", "MBR"}:
        deck_type = "QBR"

    year = int(data_source.get("year") or date.today().year)
    quarter = str(data_source.get("quarter") or "").strip().upper() or None
    month = data_source.get("month")
    review_period_label = str(data_source.get("review_period_label") or "").strip()
    if not review_period_label:
        review_period_label = _resolve_review_period_label(deck_type, year, quarter, month)
    review_title = str(data_source.get("review_title") or "").strip() or _resolve_review_title(deck_type)
    csat_reviews = [
        review for review in (data_source.get("csat_reviews") or [])
        if isinstance(review, dict)
    ]
    teamgps_records = [
        record for record in (data_source.get("teamgps_records") or [])
        if isinstance(record, dict)
    ]
    csat_error = str(data_source.get("csat_error") or "").strip() or None
    teamgps_error = str(data_source.get("teamgps_error") or "").strip() or None
    teamgps_agent_rows = _build_teamgps_agent_rows(teamgps_records, client_name)

    period_slug = str(data_source.get("period_slug") or "").strip().lower()
    if not period_slug:
        period_slug = _resolve_period_label(deck_type, year, quarter, month)

    client_slug = _safe_file_name(client_name)
    file_name = f"{client_slug}-{deck_type.lower()}-{year}-{period_slug}.pptx"

    presentation = Presentation()
    presentation.slide_width = Inches(SLIDE_WIDTH_INCHES)
    presentation.slide_height = Inches(SLIDE_HEIGHT_INCHES)
    logo_bytes = _load_logo_bytes()

    _add_cover_slide(
        presentation,
        client_name,
        review_title,
        review_period_label,
        logo_bytes=logo_bytes,
    )
    _add_footer(presentation.slides[0], logo_bytes=logo_bytes, page_label="01")
    _add_agenda_slide(presentation, MDE_AGENDA_ITEMS, logo_bytes=logo_bytes, page_label="02")

    for index, slide_title in enumerate(MDE_AGENDA_ITEMS, start=3):
        if slide_title in {"Highlights", "Actions Items"}:
            _add_table_slide(
                presentation,
                slide_title,
                logo_bytes=logo_bytes,
                page_label=f"{index:02d}",
            )
        elif slide_title == "Our Services":
            _add_services_slide(
                presentation,
                logo_bytes=logo_bytes,
                page_label=f"{index:02d}",
            )
        elif slide_title == "Questions?":
            _add_questions_slide(
                presentation,
                logo_bytes=logo_bytes,
                page_label=f"{index:02d}",
            )
        elif slide_title == "Utilization Report":
            _add_engineer_metric_slide(
                presentation,
                slide_title=slide_title,
                agent_rows=teamgps_agent_rows,
                chart_title="Billable vs Non-Billable Hours",
                table_title="Engineer Breakdown",
                primary_key="billable_hours",
                secondary_key="non_billable_hours",
                primary_label="Billable",
                secondary_label="Non-Billable",
                primary_color="#2FA8FF",
                secondary_color="#D4B483",
                data_error=teamgps_error,
                logo_bytes=logo_bytes,
                page_label=f"{index:02d}",
            )
        elif slide_title == "Ticket Resolution Report":
            _add_engineer_metric_slide(
                presentation,
                slide_title=slide_title,
                agent_rows=teamgps_agent_rows,
                chart_title="Tickets Closed vs Tickets Worked",
                table_title="Engineer Breakdown",
                primary_key="tickets_closed",
                secondary_key="tickets_worked",
                primary_label="Closed",
                secondary_label="Worked",
                primary_color="#10B981",
                secondary_color="#2FA8FF",
                data_error=teamgps_error,
                logo_bytes=logo_bytes,
                page_label=f"{index:02d}",
            )
        elif slide_title == "CSAT - ITBD":
            _add_csat_itbd_slide(
                presentation,
                csat_reviews=csat_reviews,
                csat_error=csat_error,
                logo_bytes=logo_bytes,
                page_label=f"{index:02d}",
            )
        elif slide_title == "Thank You":
            _add_thank_you_slide(
                presentation,
                logo_bytes=logo_bytes,
                page_label=f"{index:02d}",
            )
        else:
            _add_title_only_slide(
                presentation,
                slide_title,
                logo_bytes=logo_bytes,
                page_label=f"{index:02d}",
            )

    output_buffer = BytesIO()
    presentation.save(output_buffer)

    return {
        "content": output_buffer.getvalue(),
        "file_name": file_name,
        "deck_type": deck_type,
        "client_slug": client_slug,
        "slide_count": len(presentation.slides),
        "review_period_label": review_period_label,
    }
