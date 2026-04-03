from datetime import date
from io import BytesIO
from pathlib import Path
import os
import re
from typing import Any
import httpx

from .charts import (
    render_backup_success_chart,
    render_inventory_distribution_chart,
    render_patch_compliance_chart,
    render_sla_chart,
    render_team_volume_chart,
    render_workbook_icon,
)


OUTPUT_ROOT = Path(__file__).resolve().parents[2] / "generated" / "qbr-decks"
PUBLIC_ROOT = Path(__file__).resolve().parents[2] / "public"
DECK_TYPE_TITLES = {
    "QBR": "Quarterly Business Review",
    "MBR": "Monthly Business Review",
}
SLIDE_WIDTH_INCHES = 13.333
SLIDE_HEIGHT_INCHES = 7.5
ACCENT_BLUE = "2FA8FF"
ACCENT_TEAL = "2AB7A9"
ACCENT_GOLD = "D4B483"
ACCENT_CORAL = "EF8A7A"
ACCENT_GREEN = "B7D34B"
BG_COLOR = "16324F"
PANEL_COLOR = "173049"
PANEL_ALT = "1B3854"
PANEL_BORDER = "2A577A"
GLASS_BORDER = PANEL_BORDER
TEXT_PRIMARY = "F8FAFC"
TEXT_SECONDARY = "DDE7F0"
TEXT_MUTED = "A9BED1"
FOOTER_TEXT = "© IT By Design, Inc. 2026"
DEFAULT_LOGO_URL = "https://itbd.net/logos/itbd.png"
_LOGO_CACHE: dict[str, bytes | None] = {}
_BACKGROUND_CACHE: bytes | None = None
_PUBLIC_IMAGE_CACHE: dict[str, bytes | None] = {}
SERVICES_CONTENT = [
    {
        "category": "White Label Talent",
        "name": "MDE",
        "description": (
            "Our MSP trained engineers offer a solution for you to scale. "
            "All engineers complete a 60-day MSP Way Bootcamp and come to you ready to work!"
        ),
        "image": "mde-logo.png",
    },
    {
        "category": "Shared Services",
        "name": "NOC",
        "description": "Flexible options for NOC, SOC, Helpdesk, RMM and Professional Services support.",
        "image": "one-stop.png",
    },
    {
        "category": "Optimize Talent",
        "name": "Team GPS",
        "description": (
            "Create an employee experience that makes your entire team more loyal, motivated, "
            "and excited about performing every day."
        ),
        "image": "team-gps.png",
    },
    {
        "category": "Develop Talent",
        "name": "Build IT",
        "description": (
            "Peer groups and training, offered virtually or in person, all combined to provide "
            "top-notch professional development and leadership training."
        ),
        "image": "build-it.png",
    },
]
ITBD_SITES_MAP_IMAGE = "itbd-sites.webp"
QUESTIONS_IMAGE = "itbd-questions.png"
ITBD_LOCATIONS_CONTENT = [
    {
        "name": "NJ, USA",
        "type": "Headquarters",
        "country": "United States",
        "address": "PO Box 149, Marlboro, NJ 07746, United States",
        "image": "/images/locations/location_01.png",
    },
    {
        "name": "Chandigarh, India",
        "type": "Office",
        "country": "India",
        "address": "Plot No-13 A 3rd Floor, Rajiv Gandhi IT Park, Chandigarh, 160101",
        "image": "/images/locations/location_02.png",
    },
    {
        "name": "Noida, India",
        "type": "Office",
        "country": "India",
        "address": "Plot No-1C, 6th Floor, Windsor Grand, Sector 126, Noida, Uttar Pradesh, 201301",
        "image": "/images/locations/location_03.png",
    },
    {
        "name": "New Delhi, India",
        "type": "Office",
        "country": "India",
        "address": "6th Floor, Plot No. C117, Arise Tower, Naraina, Delhi 110028",
        "image": "/images/locations/location_04.png",
    },
    {
        "name": "Philippines",
        "type": "Office",
        "country": "Philippines",
        "address": (
            "Penthouse 02, Philplans Corporate Center, 1021 Triangle Drive, Bonifacio Global City, "
            "Taguig City 1634, Philippines"
        ),
        "image": "/images/locations/location_05.png",
    },
]
PATCH_STATUS_CONFIG = [
    {"key": "fully_patched", "label": "Fully Patched", "accent": ACCENT_GREEN, "chart_color": "#b7d34b"},
    {"key": "approved_pending", "label": "Approved Pending", "accent": ACCENT_BLUE, "chart_color": "#2cb3e6"},
    {"key": "install_error", "label": "Install Error", "accent": ACCENT_CORAL, "chart_color": "#ef8a7a"},
    {"key": "reboot_required", "label": "Reboot Required", "accent": ACCENT_GOLD, "chart_color": "#d4b483"},
    {"key": "no_data", "label": "No Data", "accent": "7DD3FC", "chart_color": "#7dd3fc"},
    {"key": "no_policy", "label": "No Policy", "accent": "94A3B8", "chart_color": "#94a3b8"},
]


def _load_pptx_modules():
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE
    from pptx.enum.text import MSO_VERTICAL_ANCHOR, PP_ALIGN
    from pptx.util import Inches, Pt

    return Presentation, RGBColor, MSO_AUTO_SHAPE_TYPE, MSO_VERTICAL_ANCHOR, PP_ALIGN, Inches, Pt


def _rgb(rgb_hex: str):
    _, RGBColor, _, _, _, _, _ = _load_pptx_modules()
    return RGBColor.from_string(rgb_hex.replace("#", ""))


def _safe_file_name(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", "-", value.lower().strip())
    return normalized.strip("-") or "client"


def _to_number(value: Any) -> float:
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return 0.0
    return numeric


def _format_inventory_value(inventory_data: dict[str, Any] | None) -> str:
    if not isinstance(inventory_data, dict):
        return "N/A"
    if inventory_data.get("inventory_count") is None:
        return "N/A"
    count = _to_number(inventory_data.get("inventory_count"))
    return f"{int(count)}" if float(count).is_integer() else f"{count:.1f}"


def _normalize_inventory_rows(inventory_data: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not isinstance(inventory_data, dict):
        return []
    raw_rows = inventory_data.get("rows")
    if not isinstance(raw_rows, list):
        return []
    return [row for row in raw_rows if isinstance(row, dict)]


def _format_inventory_cell(value: Any, *, numeric: bool = False) -> str:
    if value in (None, ""):
        return "0" if numeric else "-"
    if numeric:
        numeric_value = _to_number(value)
        return f"{int(numeric_value)}" if float(numeric_value).is_integer() else f"{numeric_value:.1f}"
    return str(value)


def _normalize_row_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value or "").strip().lower())


def _get_inventory_value(row: dict[str, Any], expected_key: str) -> Any:
    """Case/space-insensitive key lookup so HaloPSA key variations don't break extraction."""
    normalized_expected = _normalize_row_key(expected_key)
    for key, value in row.items():
        if _normalize_row_key(str(key)) == normalized_expected:
            return value
    return None


def _build_inventory_distribution(rows_data: list[dict[str, Any]]) -> dict[str, int]:
    """Return device counts aggregated by cleaned asset type for ALL types, sorted desc."""
    counts: dict[str, int] = {}
    for row in rows_data:
        device_count = int(_to_number(_get_inventory_value(row, "Device Count")))
        raw_type = _get_inventory_value(row, "Asset Type Name (Asset Type)")
        label = _clean_asset_type(raw_type) if raw_type else "Other"
        counts[label] = counts.get(label, 0) + device_count
    # Sort descending by count so the pie chart shows largest slices first
    return dict(sorted(counts.items(), key=lambda kv: kv[1], reverse=True))



def _pct(count: Any, total: Any) -> float:
    total_number = _to_number(total)
    if total_number <= 0:
        return 0.0
    return round((_to_number(count) / total_number) * 100, 1)


def _build_patch_status_rows(patch_data: dict[str, Any] | None) -> list[dict[str, Any]]:
    patch_payload = patch_data if isinstance(patch_data, dict) else {}
    raw_breakdown = patch_payload.get("breakdown") if isinstance(patch_payload.get("breakdown"), dict) else {}
    details_text = str(patch_payload.get("compliance_details") or "")

    status_rows: list[dict[str, Any]] = []
    for config in PATCH_STATUS_CONFIG:
        raw_value = raw_breakdown.get(config["key"])
        if raw_value is None:
            match = re.search(rf"{re.escape(config['label'])}\s*:\s*(\d+)", details_text, re.IGNORECASE)
            raw_value = match.group(1) if match else 0

        status_rows.append(
            {
                "key": config["key"],
                "label": config["label"],
                "value": int(_to_number(raw_value)),
                "accent": config["accent"],
                "color": config["chart_color"],
            }
        )

    if any(row["value"] for row in status_rows):
        return status_rows

    compliant_count = int(_to_number(patch_payload.get("compliant_count")))
    missing_count = int(_to_number(patch_payload.get("missing_count")))
    fallback_rows: list[dict[str, Any]] = []
    for config in PATCH_STATUS_CONFIG:
        if config["key"] == "fully_patched":
            value = compliant_count
        elif config["key"] == "approved_pending":
            value = missing_count
        else:
            value = 0
        fallback_rows.append(
            {
                "key": config["key"],
                "label": config["label"],
                "value": value,
                "accent": config["accent"],
                "color": config["chart_color"],
            }
        )
    return fallback_rows


def _format_patch_details(status_rows: list[dict[str, Any]]) -> str:
    return ", ".join(
        f"{row['label']}: {int(_to_number(row['value']))}"
        for row in status_rows
    )


def _build_priority_map(priority_rows: list[dict[str, Any]]) -> dict[str, dict[str, dict[str, float]]]:
    mapped: dict[str, dict[str, dict[str, float]]] = {}
    for row in priority_rows:
        priority_number = int(_to_number(row.get("Priority") or 0))
        priority = f"P{priority_number}" if priority_number else "P0"
        sla_type = str(row.get("SLAType") or "").lower()
        type_key = "Resolution" if "resolution" in sla_type else "Response"
        bucket = mapped.setdefault(priority, {}).setdefault(type_key, {})
        bucket["previous_percent"] = _pct(
            row.get("PreviousQtrCount"),
            row.get("previousQuarterTotalTickets"),
        )
        bucket["current_percent"] = _pct(
            row.get("CurrentQuarterCount"),
            row.get("currentQuarterTotalTickets"),
        )
        bucket["previous_count"] = _to_number(row.get("PreviousQtrCount"))
        bucket["current_count"] = _to_number(row.get("CurrentQuarterCount"))
        bucket["previous_total"] = _to_number(row.get("previousQuarterTotalTickets"))
        bucket["current_total"] = _to_number(row.get("currentQuarterTotalTickets"))
    return mapped


def _build_sla_chart_payload(priority_rows: list[dict[str, Any]]) -> dict[str, Any]:
    priority_map = _build_priority_map(priority_rows)
    ordered_priorities = [priority for priority in ("P1", "P2", "P3", "P4") if priority in priority_map]
    response_current: list[float] = []
    resolution_current: list[float] = []
    response_previous: list[float] = []
    resolution_previous: list[float] = []

    for priority in ordered_priorities:
        response = priority_map.get(priority, {}).get("Response", {})
        resolution = priority_map.get(priority, {}).get("Resolution", {})
        response_current.append(float(response.get("current_percent") or 0))
        resolution_current.append(float(resolution.get("current_percent") or 0))
        response_previous.append(float(response.get("previous_percent") or 0))
        resolution_previous.append(float(resolution.get("previous_percent") or 0))

    return {
        "labels": ordered_priorities,
        "response_current": response_current,
        "resolution_current": resolution_current,
        "response_previous": response_previous,
        "resolution_previous": resolution_previous,
        "priority_map": priority_map,
    }


def _build_sla_summary_points(priority_rows: list[dict[str, Any]]) -> list[str]:
    if not priority_rows:
        return ["No SLA data was available for the selected quarter."]

    best_label = "N/A"
    best_value = -1.0
    worst_label = "N/A"
    worst_value = 101.0
    current_total = 0.0
    previous_total = 0.0

    for row in priority_rows:
        priority_number = int(_to_number(row.get("Priority") or 0))
        priority = f"P{priority_number}" if priority_number else "P?"
        sla_type = str(row.get("SLAType") or "SLA")
        current_percent = _pct(row.get("CurrentQuarterCount"), row.get("currentQuarterTotalTickets"))
        previous_total += _to_number(row.get("previousQuarterTotalTickets"))
        current_total += _to_number(row.get("currentQuarterTotalTickets"))

        label = f"{priority} {sla_type}"
        if current_percent > best_value:
            best_value = current_percent
            best_label = label
        if current_percent < worst_value:
            worst_value = current_percent
            worst_label = label

    delta = current_total - previous_total
    change_label = "increased" if delta > 0 else "decreased" if delta < 0 else "held steady"

    return [
        f"• Strongest current-quarter SLA performance was {best_label} at {best_value:.1f}%.",
        f"• The lowest current-quarter adherence was {worst_label} at {worst_value:.1f}%, which should be the first focus area.",
        f"• Overall ticket volume {change_label} by {abs(delta):.0f} tickets compared with the previous quarter.",
    ]


def _build_team_summary_points(team_rows: list[dict[str, Any]]) -> tuple[list[str], dict[str, str]]:
    if not team_rows:
        return ["No team-wise ticket data was available for the selected quarter."], {}

    team_name_mapping = {
        "MSP Business Helpdesk": "Helpdesk",
        "NOC RMM Critical": "RMM Critical",
        "NOC RMM Urgent": "RMM Urgent",
        "Backups": "Backups"
    }
    
    normalized_rows = []
    for row in team_rows:
        current_count = _to_number(row.get("ticket_count_current"))
        previous_count = _to_number(row.get("ticket_count_previous"))
        original_team_name = row.get("team") or "Unknown"
        short_team_name = team_name_mapping.get(original_team_name, original_team_name)
        
        row["team"] = short_team_name
        
        normalized_rows.append(
            {
                "team": short_team_name,
                "current": current_count,
                "previous": previous_count,
                "delta": current_count - previous_count,
            }
        )

    highest_volume = max(normalized_rows, key=lambda item: item["current"])
    largest_increase = max(normalized_rows, key=lambda item: item["delta"])
    largest_decrease = min(normalized_rows, key=lambda item: item["delta"])

    insights = [
        f"• {highest_volume['team']} carried the highest current-quarter ticket load with {highest_volume['current']:.0f} tickets.",
    ]
    if largest_increase["delta"] > 0:
        insights.append(
            f"• {largest_increase['team']} saw the largest increase (+{largest_increase['delta']:.0f}), indicating demand concentration in that queue."
        )
    if largest_decrease["delta"] < 0:
        insights.append(
            f"• {largest_decrease['team']} had the sharpest reduction ({largest_decrease['delta']:.0f}), which may reflect improved stability or lower request intake."
        )
        
    metrics = {
        "highest_volume_team": highest_volume["team"],
        "highest_volume_count": f"{highest_volume['current']:.0f}",
        "largest_increase_team": largest_increase["team"] if largest_increase["delta"] > 0 else "N/A",
        "largest_increase_count": f"+{largest_increase['delta']:.0f}" if largest_increase["delta"] > 0 else "N/A",
        "largest_decrease_team": largest_decrease["team"] if largest_decrease["delta"] < 0 else "N/A",
        "largest_decrease_count": f"{largest_decrease['delta']:.0f}" if largest_decrease["delta"] < 0 else "N/A",
    }
    return insights, metrics


def _empty_manual_rows(count: int = 5) -> list[dict[str, str]]:
    return [{"owner": "", "task": "", "status": ""} for _ in range(count)]


def _load_logo_bytes() -> bytes | None:
    logo_url = os.getenv("ITBD_LOGO_URL", DEFAULT_LOGO_URL).strip()
    if not logo_url:
        return None
    if logo_url in _LOGO_CACHE:
        return _LOGO_CACHE[logo_url]
    try:
        response = httpx.get(logo_url, timeout=20.0)
        response.raise_for_status()
        _LOGO_CACHE[logo_url] = response.content
    except Exception:
        _LOGO_CACHE[logo_url] = None
    return _LOGO_CACHE[logo_url]


def _load_public_image_bytes(image_name: str | None) -> bytes | None:
    if not image_name:
        return None
    if image_name in _PUBLIC_IMAGE_CACHE:
        return _PUBLIC_IMAGE_CACHE[image_name]

    image_path = PUBLIC_ROOT / image_name
    if not image_path.is_file():
        _PUBLIC_IMAGE_CACHE[image_name] = None
        return None

    try:
        image_bytes = image_path.read_bytes()
        if image_path.suffix.lower() != ".webp":
            _PUBLIC_IMAGE_CACHE[image_name] = image_bytes
            return image_bytes

        from PIL import Image

        with Image.open(BytesIO(image_bytes)) as source_image:
            converted = BytesIO()
            normalized = source_image.convert("RGBA")
            normalized.save(converted, format="PNG")
        converted_bytes = converted.getvalue()
        _PUBLIC_IMAGE_CACHE[image_name] = converted_bytes
        return converted_bytes
    except Exception:
        _PUBLIC_IMAGE_CACHE[image_name] = None
        return None


def _fit_image_within_box(
    image_bytes: bytes,
    *,
    box_w: float,
    box_h: float,
    padding: float = 0.06,
) -> tuple[float, float]:
    try:
        from PIL import Image

        with Image.open(BytesIO(image_bytes)) as image:
            image_w, image_h = image.size
    except Exception:
        return max(box_w - (padding * 2), 0.0), max(box_h - (padding * 2), 0.0)

    if image_w <= 0 or image_h <= 0:
        return max(box_w - (padding * 2), 0.0), max(box_h - (padding * 2), 0.0)

    available_w = max(box_w - (padding * 2), 0.0)
    available_h = max(box_h - (padding * 2), 0.0)
    scale = min(available_w / image_w, available_h / image_h)
    return image_w * scale, image_h * scale


def _build_gradient_background() -> bytes | None:
    global _BACKGROUND_CACHE
    if _BACKGROUND_CACHE is not None:
        return _BACKGROUND_CACHE

    try:
        import numpy as np
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        _BACKGROUND_CACHE = None
        return None

    width = 1333
    height = 750
    left = np.array([0x16, 0x73, 0x6D], dtype=float) / 255.0
    right = np.array([0x18, 0x2B, 0x53], dtype=float) / 255.0

    x = np.linspace(0.0, 1.0, width)
    gradient = np.zeros((height, width, 3), dtype=float)
    for channel in range(3):
        gradient[:, :, channel] = left[channel] * (1 - x) + right[channel] * x

    y = np.linspace(0.0, 1.0, height)[:, None]
    vignette = 0.92 - 0.18 * y
    gradient *= vignette[:, :, None]
    gradient = np.clip(gradient, 0, 1)

    figure = plt.figure(figsize=(13.333, 7.5), dpi=100)
    axis = figure.add_axes([0, 0, 1, 1])
    axis.imshow(gradient, aspect="auto")
    axis.axis("off")

    buffer = BytesIO()
    figure.savefig(buffer, format="png", dpi=100, bbox_inches="tight", pad_inches=0)
    plt.close(figure)
    _BACKGROUND_CACHE = buffer.getvalue()
    return _BACKGROUND_CACHE


def _add_top_logo(slide, logo_bytes: bytes | None) -> None:
    _, _, _, _, _, Inches, Pt = _load_pptx_modules()
    if logo_bytes:
        slide.shapes.add_picture(BytesIO(logo_bytes), Inches(11.05), Inches(0.22), Inches(1.85), Inches(0.62))
        return

    logo_box = slide.shapes.add_textbox(Inches(10.85), Inches(0.25), Inches(1.95), Inches(0.4))
    logo_paragraph = logo_box.text_frame.paragraphs[0]
    logo_run = logo_paragraph.add_run()
    logo_run.text = "IT BY\nDESIGN"
    logo_run.font.size = Pt(13)
    logo_run.font.bold = True
    logo_run.font.color.rgb = _rgb(ACCENT_BLUE)


def _set_slide_background(slide, *, logo_bytes: bytes | None = None) -> None:
    background_bytes = _build_gradient_background()
    if background_bytes:
        _, _, _, _, _, Inches, _ = _load_pptx_modules()
        slide.shapes.add_picture(
            BytesIO(background_bytes),
            0,
            0,
            Inches(SLIDE_WIDTH_INCHES),
            Inches(SLIDE_HEIGHT_INCHES),
        )
    else:
        fill = slide.background.fill
        fill.solid()
        fill.fore_color.rgb = _rgb(BG_COLOR)

    _add_top_logo(slide, logo_bytes)


def _add_footer(slide, *, logo_bytes: bytes | None = None, page_label: str | None = None) -> None:
    _, _, AUTO_SHAPE, _, PP_ALIGN, Inches, Pt = _load_pptx_modules()
    if logo_bytes:
        slide.shapes.add_picture(BytesIO(logo_bytes), Inches(0.52), Inches(6.78), Inches(0.72), Inches(0.26))
    else:
        footer_logo_box = slide.shapes.add_textbox(Inches(0.5), Inches(6.78), Inches(0.9), Inches(0.24))
        footer_logo_paragraph = footer_logo_box.text_frame.paragraphs[0]
        footer_logo_run = footer_logo_paragraph.add_run()
        footer_logo_run.text = "IT BY\nDESIGN"
        footer_logo_run.font.size = Pt(6)
        footer_logo_run.font.bold = True
        footer_logo_run.font.color.rgb = _rgb(ACCENT_BLUE)

    line = slide.shapes.add_shape(
        AUTO_SHAPE.RECTANGLE,
        Inches(1.4),
        Inches(6.90),
        Inches(9.1),
        Inches(0.03),
    )
    line.fill.solid()
    line.fill.fore_color.rgb = _rgb(ACCENT_BLUE)
    line.line.fill.background()

    footer_box = slide.shapes.add_textbox(Inches(11.0), Inches(6.82), Inches(1.9), Inches(0.2))
    footer_paragraph = footer_box.text_frame.paragraphs[0]
    footer_run = footer_paragraph.add_run()
    footer_run.text = FOOTER_TEXT
    footer_run.font.size = Pt(9)
    footer_run.font.color.rgb = _rgb(TEXT_PRIMARY)
    footer_paragraph.alignment = PP_ALIGN.RIGHT

    if page_label:
        page_box = slide.shapes.add_textbox(Inches(10.5), Inches(6.82), Inches(0.4), Inches(0.2))
        page_paragraph = page_box.text_frame.paragraphs[0]
        page_run = page_paragraph.add_run()
        page_run.text = page_label
        page_run.font.size = Pt(9)
        page_run.font.color.rgb = _rgb(TEXT_MUTED)
        page_paragraph.alignment = PP_ALIGN.RIGHT


def _add_title(slide, title: str, subtitle: str | None = None) -> None:
    _, _, _, _, PP_ALIGN, Inches, Pt = _load_pptx_modules()
    title_box = slide.shapes.add_textbox(Inches(0.65), Inches(0.38), Inches(10.8), Inches(0.45))
    title_paragraph = title_box.text_frame.paragraphs[0]
    title_run = title_paragraph.add_run()
    title_run.text = title
    title_run.font.size = Pt(24)
    title_run.font.bold = True
    title_run.font.color.rgb = _rgb(TEXT_PRIMARY)
    title_paragraph.alignment = PP_ALIGN.LEFT

    if subtitle:
        subtitle_box = slide.shapes.add_textbox(Inches(0.68), Inches(0.82), Inches(11.0), Inches(0.26))
        subtitle_paragraph = subtitle_box.text_frame.paragraphs[0]
        subtitle_run = subtitle_paragraph.add_run()
        subtitle_run.text = subtitle
        subtitle_run.font.size = Pt(10)
        subtitle_run.font.color.rgb = _rgb(TEXT_MUTED)
        subtitle_paragraph.alignment = PP_ALIGN.LEFT


def _add_panel(slide, x: float, y: float, w: float, h: float, *, fill_color: str = PANEL_COLOR, radius: bool = True, transparent: bool = False) -> None:
    _, _, AUTO_SHAPE, _, _, Inches, Pt = _load_pptx_modules()
    shape_type = AUTO_SHAPE.ROUNDED_RECTANGLE if radius else AUTO_SHAPE.RECTANGLE
    panel = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    
    if transparent:
        panel.fill.background()
    else:
        panel.fill.solid()
        panel.fill.fore_color.rgb = _rgb(fill_color)
        
    panel.line.fill.background()


def _add_metric_card(slide, *, x: float, y: float, w: float, h: float, label: str, value: str, accent: str) -> None:
    _, _, AUTO_SHAPE, _, PP_ALIGN, Inches, Pt = _load_pptx_modules()
    _add_panel(slide, x, y, w, h)

    accent_bar = slide.shapes.add_shape(AUTO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(0.08), Inches(h))
    accent_bar.fill.solid()
    accent_bar.fill.fore_color.rgb = _rgb(accent)
    accent_bar.line.fill.background()

    label_box = slide.shapes.add_textbox(Inches(x + 0.18), Inches(y + 0.12), Inches(w - 0.3), Inches(0.18))
    label_paragraph = label_box.text_frame.paragraphs[0]
    label_run = label_paragraph.add_run()
    label_run.text = label
    label_run.font.size = Pt(9)
    label_run.font.color.rgb = _rgb(TEXT_MUTED)
    label_paragraph.alignment = PP_ALIGN.LEFT

    value_box = slide.shapes.add_textbox(Inches(x + 0.18), Inches(y + 0.36), Inches(w - 0.3), Inches(0.33))
    value_paragraph = value_box.text_frame.paragraphs[0]
    value_run = value_paragraph.add_run()
    value_run.text = value
    value_run.font.size = Pt(18)
    value_run.font.bold = True
    value_run.font.color.rgb = _rgb(TEXT_PRIMARY)
    value_paragraph.alignment = PP_ALIGN.LEFT


def _add_compact_metric_card(
    slide,
    *,
    x: float,
    y: float,
    w: float,
    h: float,
    label: str,
    value: str,
    accent: str,
) -> None:
    _, _, AUTO_SHAPE, MSO_VERTICAL_ANCHOR, PP_ALIGN, Inches, Pt = _load_pptx_modules()
    _add_panel(slide, x, y, w, h)

    accent_bar = slide.shapes.add_shape(AUTO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(0.06), Inches(h))
    accent_bar.fill.solid()
    accent_bar.fill.fore_color.rgb = _rgb(accent)
    accent_bar.line.fill.background()

    label_box = slide.shapes.add_textbox(Inches(x + 0.14), Inches(y + 0.045), Inches(w - 0.22), Inches(0.14))
    label_frame = label_box.text_frame
    label_frame.word_wrap = True
    label_frame.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE
    label_frame.margin_top = 0
    label_frame.margin_bottom = 0
    label_paragraph = label_frame.paragraphs[0]
    label_run = label_paragraph.add_run()
    label_run.text = label
    label_run.font.size = Pt(7.5)
    label_run.font.color.rgb = _rgb(TEXT_MUTED)
    label_paragraph.alignment = PP_ALIGN.LEFT

    value_box = slide.shapes.add_textbox(Inches(x + 0.14), Inches(y + 0.205), Inches(w - 0.22), Inches(0.20))
    value_frame = value_box.text_frame
    value_frame.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE
    value_frame.margin_top = 0
    value_frame.margin_bottom = 0
    value_frame.margin_left = 0
    value_frame.margin_right = 0
    value_paragraph = value_frame.paragraphs[0]
    value_run = value_paragraph.add_run()
    value_run.text = value
    value_run.font.size = Pt(13)
    value_run.font.bold = True
    value_run.font.color.rgb = _rgb(TEXT_PRIMARY)
    value_paragraph.alignment = PP_ALIGN.LEFT


def _add_bullets(slide, lines: list[str], *, x: float, y: float, w: float, h: float, font_size: int = 12) -> None:
    _, _, _, _, PP_ALIGN, Inches, Pt = _load_pptx_modules()
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.word_wrap = True
    first = True
    for line in lines:
        paragraph = frame.paragraphs[0] if first else frame.add_paragraph()
        first = False
        paragraph.text = line
        paragraph.level = 0
        paragraph.bullet = True
        paragraph.font.size = Pt(font_size)
        paragraph.font.color.rgb = _rgb(TEXT_SECONDARY)
        paragraph.alignment = PP_ALIGN.LEFT
        paragraph.space_after = Pt(12)


def _add_resources_content(slide) -> None:
    _, _, AUTO_SHAPE, _, PP_ALIGN, Inches, Pt = _load_pptx_modules()
    resources = [
        {"name": "Sage Khatri", "position": "TTL", "email": "sage.khatri@itbd.net", "mobile": "(212) 888-1919", "image": "sage-khatri.png"},
        {"name": "Gary Johal", "position": "Sr. SDM", "email": "gjohal@itbd.net", "mobile": "(212) 888-1919 x3130", "image": "gary-johal.png"},
        {"name": "Sameer Shukla", "position": "Director | Service Delivery", "email": "sameer.shukla@itbd.net", "mobile": "(212) 888-1919 x3316", "image": "sameer-shukla.webp"},
        {"name": "Steve Saini", "position": "VP & Head | India Operations", "email": "ssaini@itbd.net", "mobile": "(646) 293-0504 x3102", "image": "steve-saini.webp"},
        {"name": "Javid Khan", "position": "CTO", "email": "jkhan@itbd.net", "mobile": "(212) 888-1919 x2101", "image": "javid-khan.webp"},
    ]
    
    start_x = 1.05
    start_y = 4.05
    gap_x = 2.15
    gap_y = 0.62
    
    for i, person in enumerate(resources):
        x = start_x + i * gap_x
        y = start_y - i * gap_y
        frame_x = x + 0.35
        frame_y = y
        frame_size = 1.3
        border_color = ACCENT_GREEN if i % 2 == 0 else ACCENT_TEAL

        headshot_bytes = _load_public_image_bytes(person.get("image"))
        if headshot_bytes:
            slide.shapes.add_picture(
                BytesIO(headshot_bytes),
                Inches(frame_x + 0.03),
                Inches(frame_y + 0.03),
                Inches(1.24),
                Inches(1.24),
            )

        frame = slide.shapes.add_shape(
            AUTO_SHAPE.RECTANGLE,
            Inches(frame_x),
            Inches(frame_y),
            Inches(frame_size),
            Inches(frame_size),
        )
        if headshot_bytes:
            frame.fill.background()
        else:
            frame.fill.solid()
            frame.fill.fore_color.rgb = _rgb(PANEL_ALT)
        frame.line.color.rgb = _rgb(border_color)
        frame.line.width = Pt(3)
        
        name_box = slide.shapes.add_textbox(Inches(x), Inches(y + 1.4), Inches(2.0), Inches(0.25))
        name_paragraph = name_box.text_frame.paragraphs[0]
        name_paragraph.alignment = PP_ALIGN.CENTER
        name_run = name_paragraph.add_run()
        name_run.text = person["name"]
        name_run.font.size = Pt(13)
        name_run.font.bold = True
        name_run.font.color.rgb = _rgb(TEXT_PRIMARY)
        
        pos_box = slide.shapes.add_textbox(Inches(x), Inches(y + 1.65), Inches(2.0), Inches(0.45))
        pos_frame = pos_box.text_frame
        pos_frame.word_wrap = True
        pos_paragraph = pos_frame.paragraphs[0]
        pos_paragraph.alignment = PP_ALIGN.CENTER
        pos_run = pos_paragraph.add_run()
        pos_run.text = person["position"]
        pos_run.font.size = Pt(10)
        pos_run.font.color.rgb = _rgb(TEXT_MUTED)
        
        line = slide.shapes.add_shape(AUTO_SHAPE.RECTANGLE, Inches(x + 0.2), Inches(y + 2.15), Inches(1.6), Inches(0.01))
        line.fill.solid()
        line.fill.fore_color.rgb = _rgb(GLASS_BORDER)
        line.line.fill.background()
        
        contact_box = slide.shapes.add_textbox(Inches(x - 0.2), Inches(y + 2.2), Inches(2.4), Inches(0.4))
        contact_frame = contact_box.text_frame
        contact_frame.word_wrap = True
        
        email_paragraph = contact_frame.paragraphs[0]
        email_paragraph.alignment = PP_ALIGN.CENTER
        email_run = email_paragraph.add_run()
        email_run.text = person["email"]
        email_run.font.size = Pt(9)
        email_run.font.color.rgb = _rgb(TEXT_SECONDARY)
        
        mob_paragraph = contact_frame.add_paragraph()
        mob_paragraph.alignment = PP_ALIGN.CENTER
        mob_run = mob_paragraph.add_run()
        mob_run.text = person["mobile"]
        mob_run.font.size = Pt(9)
        mob_run.font.bold = True
        mob_run.font.color.rgb = _rgb(TEXT_PRIMARY)


def _add_service_card(
    slide,
    *,
    x: float,
    y: float,
    w: float,
    h: float,
    category: str,
    name: str,
    description: str,
    accent: str,
    image: str | None = None,
) -> None:
    _, _, AUTO_SHAPE, _, PP_ALIGN, Inches, Pt = _load_pptx_modules()

    card = slide.shapes.add_shape(AUTO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    card.fill.solid()
    card.fill.fore_color.rgb = _rgb(PANEL_ALT)
    card.line.color.rgb = _rgb(PANEL_BORDER)
    card.line.width = Pt(1.25)

    accent_bar = slide.shapes.add_shape(AUTO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(0.09))
    accent_bar.fill.solid()
    accent_bar.fill.fore_color.rgb = _rgb(accent)
    accent_bar.line.fill.background()

    category_box = slide.shapes.add_textbox(Inches(x + 0.2), Inches(y + 0.18), Inches(w - 0.4), Inches(0.28))
    category_paragraph = category_box.text_frame.paragraphs[0]
    category_paragraph.alignment = PP_ALIGN.CENTER
    category_run = category_paragraph.add_run()
    category_run.text = category.upper()
    category_run.font.size = Pt(9)
    category_run.font.bold = True
    category_run.font.color.rgb = _rgb(accent)

    logo_bytes = _load_public_image_bytes(image)
    placeholder_x = x + 0.3
    placeholder_y = y + 0.55
    placeholder_w = w - 0.6
    placeholder_h = 1.0

    if logo_bytes:
        image_w, image_h = _fit_image_within_box(
            logo_bytes,
            box_w=placeholder_w,
            box_h=placeholder_h,
            padding=0.08,
        )
        slide.shapes.add_picture(
            BytesIO(logo_bytes),
            Inches(placeholder_x + ((placeholder_w - image_w) / 2)),
            Inches(placeholder_y + ((placeholder_h - image_h) / 2)),
            Inches(image_w),
            Inches(image_h),
        )

    placeholder = slide.shapes.add_shape(
        AUTO_SHAPE.ROUNDED_RECTANGLE,
        Inches(placeholder_x),
        Inches(placeholder_y),
        Inches(placeholder_w),
        Inches(placeholder_h),
    )
    placeholder.fill.background()
    placeholder.line.color.rgb = _rgb(accent)
    placeholder.line.width = Pt(1.5)

    name_box = slide.shapes.add_textbox(Inches(x + 0.18), Inches(placeholder_y + placeholder_h + 0.25), Inches(w - 0.36), Inches(0.32))
    name_paragraph = name_box.text_frame.paragraphs[0]
    name_paragraph.alignment = PP_ALIGN.CENTER
    name_run = name_paragraph.add_run()
    name_run.text = name
    name_run.font.size = Pt(16)
    name_run.font.bold = True
    name_run.font.color.rgb = _rgb(TEXT_PRIMARY)

    desc_box = slide.shapes.add_textbox(Inches(x + 0.22), Inches(placeholder_y + placeholder_h + 0.63), Inches(w - 0.44), Inches(h - 2.85))
    desc_frame = desc_box.text_frame
    desc_frame.word_wrap = True
    desc_paragraph = desc_frame.paragraphs[0]
    desc_paragraph.alignment = PP_ALIGN.CENTER
    desc_run = desc_paragraph.add_run()
    desc_run.text = description
    desc_run.font.size = Pt(9)
    desc_run.font.color.rgb = _rgb(TEXT_SECONDARY)


def _add_services_content(slide) -> None:
    _, _, AUTO_SHAPE, _, PP_ALIGN, Inches, Pt = _load_pptx_modules()
    accents = [ACCENT_BLUE, ACCENT_TEAL, ACCENT_GOLD, ACCENT_GREEN]

    root_x = 4.56
    root_y = 1.2
    root_w = 4.2
    root_h = 0.68
    _add_panel(slide, root_x, root_y, root_w, root_h, fill_color=PANEL_ALT)

    root_box = slide.shapes.add_textbox(Inches(root_x), Inches(root_y + 0.16), Inches(root_w), Inches(0.24))
    root_paragraph = root_box.text_frame.paragraphs[0]
    root_paragraph.alignment = PP_ALIGN.CENTER
    root_run = root_paragraph.add_run()
    root_run.text = "IT By Design Service Portfolio"
    root_run.font.size = Pt(15)
    root_run.font.bold = True
    root_run.font.color.rgb = _rgb(TEXT_PRIMARY)

    root_subtitle_box = slide.shapes.add_textbox(Inches(root_x), Inches(root_y + 0.4), Inches(root_w), Inches(0.18))
    root_subtitle_paragraph = root_subtitle_box.text_frame.paragraphs[0]
    root_subtitle_paragraph.alignment = PP_ALIGN.CENTER
    root_subtitle_run = root_subtitle_paragraph.add_run()
    root_subtitle_run.text = "Flexible support across staffing, operations, culture, and development"
    root_subtitle_run.font.size = Pt(8)
    root_subtitle_run.font.color.rgb = _rgb(TEXT_MUTED)

    trunk = slide.shapes.add_shape(AUTO_SHAPE.RECTANGLE, Inches(6.64), Inches(1.88), Inches(0.03), Inches(0.36))
    trunk.fill.solid()
    trunk.fill.fore_color.rgb = _rgb(ACCENT_BLUE)
    trunk.line.fill.background()

    branch_y = 2.23
    branch = slide.shapes.add_shape(AUTO_SHAPE.RECTANGLE, Inches(1.8), Inches(branch_y), Inches(9.7), Inches(0.03))
    branch.fill.solid()
    branch.fill.fore_color.rgb = _rgb(ACCENT_BLUE)
    branch.line.fill.background()

    card_y = 2.42
    card_w = 2.8
    card_h = 3.55
    card_positions = [0.72, 3.9, 7.08, 10.26]
    connector_centers = [x + (card_w / 2) for x in card_positions]
    connector_height = card_y - (branch_y + 0.03)

    for index, service in enumerate(SERVICES_CONTENT):
        connector = slide.shapes.add_shape(
            AUTO_SHAPE.RECTANGLE,
            Inches(connector_centers[index] - 0.015),
            Inches(branch_y + 0.03),
            Inches(0.03),
            Inches(connector_height),
        )
        connector.fill.solid()
        connector.fill.fore_color.rgb = _rgb(ACCENT_BLUE)
        connector.line.fill.background()

        _add_service_card(
            slide,
            x=card_positions[index],
            y=card_y,
            w=card_w,
            h=card_h,
            category=str(service["category"]),
            name=str(service["name"]),
            description=str(service["description"]),
            accent=accents[index % len(accents)],
            image=str(service.get("image") or ""),
        )


def _add_sites_content(slide) -> None:
    _, _, AUTO_SHAPE, MSO_VERTICAL_ANCHOR, PP_ALIGN, Inches, Pt = _load_pptx_modules()

    map_box_x = 0.9
    map_box_y = 1.05
    map_box_w = 11.55
    map_box_h = 3.35
    map_bytes = _load_public_image_bytes(ITBD_SITES_MAP_IMAGE)
    if map_bytes:
        image_w, image_h = _fit_image_within_box(
            map_bytes,
            box_w=map_box_w,
            box_h=map_box_h,
            padding=0.0,
        )
        slide.shapes.add_picture(
            BytesIO(map_bytes),
            Inches(map_box_x + ((map_box_w - image_w) / 2)),
            Inches(map_box_y + ((map_box_h - image_h) / 2)),
            Inches(image_w),
            Inches(image_h),
        )

    table_y = 4.72
    start_x = 0.14
    total_w = 13.05
    col_w = total_w / len(ITBD_LOCATIONS_CONTENT)
    top_h = 0.54
    middle_h = 0.45
    bottom_h = 0.96

    for index, location in enumerate(ITBD_LOCATIONS_CONTENT):
        col_x = start_x + index * col_w
        is_headquarters = index == 0

        top_fill = ACCENT_GREEN if is_headquarters else "23252A"
        top_panel = slide.shapes.add_shape(
            AUTO_SHAPE.RECTANGLE,
            Inches(col_x),
            Inches(table_y),
            Inches(col_w),
            Inches(top_h),
        )
        top_panel.fill.solid()
        top_panel.fill.fore_color.rgb = _rgb(top_fill)
        top_panel.line.color.rgb = _rgb(PANEL_BORDER)
        top_panel.line.width = Pt(0.8)

        top_text = str(location["type"]).upper() if is_headquarters else str(location["name"])
        top_box = slide.shapes.add_textbox(Inches(col_x + 0.08), Inches(table_y + 0.11), Inches(col_w - 0.16), Inches(top_h - 0.14))
        top_frame = top_box.text_frame
        top_frame.word_wrap = True
        top_frame.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE
        top_paragraph = top_frame.paragraphs[0]
        top_paragraph.alignment = PP_ALIGN.CENTER
        top_run = top_paragraph.add_run()
        top_run.text = top_text
        top_run.font.size = Pt(10 if is_headquarters else 8.6)
        top_run.font.bold = True
        top_run.font.color.rgb = _rgb("1A1A1A" if is_headquarters else TEXT_PRIMARY)

        if is_headquarters:
            middle_panel = slide.shapes.add_shape(
                AUTO_SHAPE.RECTANGLE,
                Inches(col_x),
                Inches(table_y + top_h),
                Inches(col_w),
                Inches(middle_h),
            )
            middle_panel.fill.solid()
            middle_panel.fill.fore_color.rgb = _rgb("23252A")
            middle_panel.line.color.rgb = _rgb(PANEL_BORDER)
            middle_panel.line.width = Pt(0.8)

            middle_box = slide.shapes.add_textbox(
                Inches(col_x + 0.08),
                Inches(table_y + top_h + 0.05),
                Inches(col_w - 0.16),
                Inches(middle_h - 0.08),
            )
            middle_frame = middle_box.text_frame
            middle_frame.word_wrap = True
            middle_frame.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE
            middle_paragraph = middle_frame.paragraphs[0]
            middle_paragraph.alignment = PP_ALIGN.CENTER
            middle_run = middle_paragraph.add_run()
            middle_run.text = str(location["name"])
            middle_run.font.size = Pt(10.5)
            middle_run.font.bold = True
            middle_run.font.color.rgb = _rgb(TEXT_PRIMARY)

            bottom_y = table_y + top_h + middle_h
            address_h = bottom_h
        else:
            bottom_y = table_y + top_h
            address_h = bottom_h + middle_h

        address_panel = slide.shapes.add_shape(
            AUTO_SHAPE.RECTANGLE,
            Inches(col_x),
            Inches(bottom_y),
            Inches(col_w),
            Inches(address_h),
        )
        address_panel.fill.solid()
        address_panel.fill.fore_color.rgb = _rgb("19A9D7")
        address_panel.line.color.rgb = _rgb(PANEL_BORDER)
        address_panel.line.width = Pt(0.8)

        address_box = slide.shapes.add_textbox(
            Inches(col_x + 0.1),
            Inches(bottom_y + 0.07),
            Inches(col_w - 0.2),
            Inches(address_h - 0.12),
        )
        address_frame = address_box.text_frame
        address_frame.word_wrap = True
        address_frame.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE
        address_paragraph = address_frame.paragraphs[0]
        address_paragraph.alignment = PP_ALIGN.CENTER
        address_run = address_paragraph.add_run()
        address_run.text = str(location["address"])
        address_run.font.size = Pt(8.2 if is_headquarters else 7.4)
        address_run.font.bold = True
        address_run.font.color.rgb = _rgb(TEXT_PRIMARY)


def _add_questions_content(slide, *, logo_bytes: bytes | None = None) -> None:
    _, _, AUTO_SHAPE, _, PP_ALIGN, Inches, Pt = _load_pptx_modules()

    image_bytes = _load_public_image_bytes(QUESTIONS_IMAGE)
    if image_bytes:
        slide.shapes.add_picture(
            BytesIO(image_bytes),
            0,
            0,
            Inches(SLIDE_WIDTH_INCHES),
            Inches(SLIDE_HEIGHT_INCHES),
        )

    _add_top_logo(slide, logo_bytes)

    banner_x = 2.45
    banner_y = 1.98
    banner_w = 7.45
    banner_h = 1.08
    banner = slide.shapes.add_shape(
        AUTO_SHAPE.RECTANGLE,
        Inches(banner_x),
        Inches(banner_y),
        Inches(banner_w),
        Inches(banner_h),
    )
    banner.fill.solid()
    banner.fill.fore_color.rgb = _rgb("19A9D7")
    banner.line.fill.background()

    question_box = slide.shapes.add_textbox(
        Inches(banner_x),
        Inches(banner_y + 0.12),
        Inches(banner_w),
        Inches(banner_h - 0.12),
    )
    question_frame = question_box.text_frame
    question_frame.word_wrap = True
    question_paragraph = question_frame.paragraphs[0]
    question_paragraph.alignment = PP_ALIGN.CENTER
    question_run = question_paragraph.add_run()
    question_run.text = "QUESTIONS?"
    question_run.font.size = Pt(38)
    question_run.font.bold = True
    question_run.font.color.rgb = _rgb("FFFFFF")


def _add_manual_table(slide, *, title: str, rows_data: list[dict[str, str]]) -> None:
    _, _, _, MSO_VERTICAL_ANCHOR, PP_ALIGN, Inches, Pt = _load_pptx_modules()
    _add_title(slide, title)
    table_shape = slide.shapes.add_table(len(rows_data) + 1, 3, Inches(0.88), Inches(1.45), Inches(11.55), Inches(4.2))
    table = table_shape.table
    table.columns[0].width = Inches(2.1)
    table.columns[1].width = Inches(7.0)
    table.columns[2].width = Inches(2.45)

    headers = ["Owner", "Task", "Status"]
    for index, header in enumerate(headers):
        cell = table.cell(0, index)
        cell.text = header
        cell.fill.solid()
        cell.fill.fore_color.rgb = _rgb(ACCENT_BLUE)
        paragraph = cell.text_frame.paragraphs[0]
        paragraph.font.bold = True
        paragraph.font.size = Pt(11)
        paragraph.font.color.rgb = _rgb("FFFFFF")
        paragraph.alignment = PP_ALIGN.CENTER
        cell.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE

    for row_index, row in enumerate(rows_data, start=1):
        values = [row.get("owner", ""), row.get("task", ""), row.get("status", "")]
        for column_index, value in enumerate(values):
            cell = table.cell(row_index, column_index)
            cell.text = value
            cell.fill.solid()
            cell.fill.fore_color.rgb = _rgb(PANEL_COLOR if row_index % 2 else PANEL_ALT)
            paragraph = cell.text_frame.paragraphs[0]
            paragraph.font.size = Pt(10)
            paragraph.font.color.rgb = _rgb(TEXT_SECONDARY)
            paragraph.alignment = PP_ALIGN.LEFT if column_index != 2 else PP_ALIGN.CENTER
            cell.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE


def _add_backup_company_table(
    slide,
    *,
    rows_data: list[dict[str, Any]],
    x: float = 5.45,
    y: float = 3.35,
    w: float = 6.65,
    h: float = 2.35,
) -> None:
    _, _, _, MSO_VERTICAL_ANCHOR, PP_ALIGN, Inches, Pt = _load_pptx_modules()

    normalized_rows = rows_data[:8] if rows_data else []
    if not normalized_rows:
        empty_box = slide.shapes.add_textbox(Inches(x), Inches(y + 0.1), Inches(w), Inches(0.4))
        empty_paragraph = empty_box.text_frame.paragraphs[0]
        empty_paragraph.alignment = PP_ALIGN.LEFT
        empty_run = empty_paragraph.add_run()
        empty_run.text = "No company-wise backup rows were available."
        empty_run.font.size = Pt(11)
        empty_run.font.color.rgb = _rgb(TEXT_MUTED)
        return

    table_shape = slide.shapes.add_table(
        len(normalized_rows) + 1,
        3,
        Inches(x),
        Inches(y),
        Inches(w),
        Inches(h),
    )
    table = table_shape.table
    table.columns[0].width = Inches(4.1)
    table.columns[1].width = Inches(1.2)
    table.columns[2].width = Inches(1.35)

    headers = ["Company Name", "Success", "Failed"]
    for index, header in enumerate(headers):
        cell = table.cell(0, index)
        cell.text = header
        cell.fill.solid()
        cell.fill.fore_color.rgb = _rgb(ACCENT_BLUE)
        paragraph = cell.text_frame.paragraphs[0]
        paragraph.font.bold = True
        paragraph.font.size = Pt(10)
        paragraph.font.color.rgb = _rgb("FFFFFF")
        paragraph.alignment = PP_ALIGN.CENTER
        cell.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE

    for row_index, row in enumerate(normalized_rows, start=1):
        values = [
            str(row.get("company_name") or "Unknown"),
            str(int(_to_number(row.get("success")))),
            str(int(_to_number(row.get("failed")))),
        ]
        for column_index, value in enumerate(values):
            cell = table.cell(row_index, column_index)
            cell.text = value
            cell.fill.solid()
            cell.fill.fore_color.rgb = _rgb(PANEL_COLOR if row_index % 2 else PANEL_ALT)
            paragraph = cell.text_frame.paragraphs[0]
            paragraph.font.size = Pt(9)
            paragraph.font.color.rgb = _rgb(TEXT_SECONDARY)
            paragraph.alignment = PP_ALIGN.LEFT if column_index == 0 else PP_ALIGN.CENTER
            cell.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE


def _add_two_chart_section(
    slide,
    *,
    left_title: str,
    right_title: str,
    left_image: bytes | None,
    right_image: bytes | None,
) -> None:
    _, _, _, _, _, Inches, Pt = _load_pptx_modules()
    _add_panel(slide, 0.65, 1.35, 5.9, 3.0, transparent=True)
    _add_panel(slide, 6.8, 1.35, 5.9, 3.0, transparent=True)

    left_title_box = slide.shapes.add_textbox(Inches(0.92), Inches(1.55), Inches(4.5), Inches(0.22))
    left_run = left_title_box.text_frame.paragraphs[0].add_run()
    left_run.text = left_title
    left_run.font.size = Pt(11)
    left_run.font.bold = True
    left_run.font.color.rgb = _rgb(TEXT_PRIMARY)

    right_title_box = slide.shapes.add_textbox(Inches(7.07), Inches(1.55), Inches(4.5), Inches(0.22))
    right_run = right_title_box.text_frame.paragraphs[0].add_run()
    right_run.text = right_title
    right_run.font.size = Pt(11)
    right_run.font.bold = True
    right_run.font.color.rgb = _rgb(TEXT_PRIMARY)

    if left_image:
        slide.shapes.add_picture(BytesIO(left_image), Inches(0.88), Inches(1.84), Inches(5.45), Inches(2.25))
    if right_image:
        slide.shapes.add_picture(BytesIO(right_image), Inches(7.02), Inches(1.84), Inches(5.45), Inches(2.25))


def _add_patch_slide(slide, patch_data: dict[str, Any] | None) -> None:
    _, _, _, _, PP_ALIGN, Inches, Pt = _load_pptx_modules()
    _add_title(slide, "Patch Compliance")

    status_rows = _build_patch_status_rows(patch_data)
    compliant_count = int(_to_number((patch_data or {}).get("compliant_count"))) or int(
        next((row["value"] for row in status_rows if row["key"] == "fully_patched"), 0)
    )
    missing_count = int(_to_number((patch_data or {}).get("missing_count"))) or int(
        sum(row["value"] for row in status_rows if row["key"] != "fully_patched")
    )
    total = compliant_count + missing_count
    coverage = (compliant_count / total * 100) if total else 0.0
    patch_summary = str((patch_data or {}).get("summary") or "").strip()
    summary_points = [
        str(item).strip()
        for item in ((patch_data or {}).get("summary_points") or [])
        if str(item).strip()
    ]
    if not patch_summary:
        patch_summary = (
            f"Patch compliance covers {total} devices with {compliant_count} fully patched "
            f"({coverage:.1f}%) and {missing_count} in pending or exception states."
        )
    if not summary_points:
        summary_points = [patch_summary]
    patch_chart = render_patch_compliance_chart(status_rows)

    _add_panel(slide, 0.65, 1.35, 4.25, 4.9, transparent=True)
    _add_panel(slide, 5.15, 1.35, 7.55, 3.15, transparent=True)
    _add_panel(slide, 5.15, 4.72, 7.55, 1.53, transparent=True)

    if patch_chart:
        slide.shapes.add_picture(BytesIO(patch_chart), Inches(0.76), Inches(1.82), width=Inches(4.15))
    else:
        no_chart_box = slide.shapes.add_textbox(Inches(1.12), Inches(3.1), Inches(3.2), Inches(0.4))
        no_chart_run = no_chart_box.text_frame.paragraphs[0].add_run()
        no_chart_run.text = "No patch chart available"
        no_chart_run.font.size = Pt(12)
        no_chart_run.font.color.rgb = _rgb(TEXT_MUTED)

    card_positions = [
        (5.45, 1.62),
        (8.88, 1.62),
        (5.45, 2.57),
        (8.88, 2.57),
        (5.45, 3.52),
        (8.88, 3.52),
    ]
    for row, (card_x, card_y) in zip(status_rows, card_positions, strict=False):
        _add_metric_card(
            slide,
            x=card_x,
            y=card_y,
            w=3.1,
            h=0.74,
            label=str(row["label"]),
            value=str(int(_to_number(row["value"]))),
            accent=str(row["accent"]),
        )

    summary_title_box = slide.shapes.add_textbox(Inches(5.45), Inches(4.92), Inches(2.5), Inches(0.22))
    summary_run = summary_title_box.text_frame.paragraphs[0].add_run()
    summary_run.text = "Summary"
    summary_run.font.size = Pt(12)
    summary_run.font.bold = True
    summary_run.font.color.rgb = _rgb(TEXT_PRIMARY)

    _add_bullets(slide, summary_points, x=5.45, y=5.18, w=6.85, h=0.95, font_size=11)


def _add_backup_slide(slide, backup_insights: dict[str, Any] | None) -> None:
    _, _, _, _, PP_ALIGN, Inches, Pt = _load_pptx_modules()
    _add_title(slide, "Backup Compliance")

    success_rate = str((backup_insights or {}).get("success_rate") or "0.0")
    successful = int(_to_number((backup_insights or {}).get("successful_backups")))
    failed = int(_to_number((backup_insights or {}).get("failed_backups")))
    company_rows = list((backup_insights or {}).get("company_rows") or [])
    backup_chart = render_backup_success_chart(backup_insights)

    _add_panel(slide, 0.65, 1.35, 4.25, 5.25, transparent=True)
    _add_panel(slide, 5.15, 1.75, 7.55, 4.45, transparent=True)

    if backup_chart:
        slide.shapes.add_picture(BytesIO(backup_chart), Inches(0.95), Inches(1.78), Inches(3.55), Inches(3.15))
    else:
        no_chart_box = slide.shapes.add_textbox(Inches(1.08), Inches(3.1), Inches(3.2), Inches(0.4))
        no_chart_run = no_chart_box.text_frame.paragraphs[0].add_run()
        no_chart_run.text = "No backup chart available"
        no_chart_run.font.size = Pt(12)
        no_chart_run.font.color.rgb = _rgb(TEXT_MUTED)

    _add_metric_card(slide, x=0.92, y=5.1, w=1.18, h=0.72, label="Success", value=str(successful), accent=ACCENT_TEAL)
    _add_metric_card(slide, x=2.2, y=5.1, w=1.18, h=0.72, label="Failed", value=str(failed), accent=ACCENT_CORAL)
    _add_metric_card(slide, x=3.48, y=5.1, w=1.18, h=0.72, label="Rate", value=f"{success_rate}%", accent=ACCENT_BLUE)

    table_title = slide.shapes.add_textbox(Inches(5.45), Inches(2.48), Inches(3.7), Inches(0.22))
    table_run = table_title.text_frame.paragraphs[0].add_run()
    table_run.text = "Company-wise Backup Status"
    table_run.font.size = Pt(12)
    table_run.font.bold = True
    table_run.font.color.rgb = _rgb(TEXT_PRIMARY)

    _add_backup_company_table(slide, rows_data=company_rows, x=5.35, y=2.78, w=6.75, h=2.55)



ROWS_PER_INVENTORY_SLIDE = 15       # rows on slide 1 (single table on right)
ROWS_PER_CONTINUATION_SLIDE = 30    # rows on continuation slides (2 tables × 15 each)


def _clean_asset_type(raw: Any) -> str:
    """Strip 'MSP Managed' (and variants) from asset type labels."""
    text = str(raw or "").strip()
    # remove leading/trailing 'MSP Managed' with optional separator
    text = re.sub(r"(?i)^MSP\s*Managed[\s\-–—:]*", "", text).strip()
    text = re.sub(r"(?i)[\s\-–—:]*MSP\s*Managed$", "", text).strip()
    return text or str(raw or "-").strip()


def _add_inventory_raw_table(
    slide,
    row_chunk: list[dict[str, Any]],
    *,
    x: float,
    y: float,
    w: float,
    h: float,
) -> None:
    """Draw a styled 3-column table on the slide for the given row chunk."""
    _, RGBColor, _, _, PP_ALIGN, Inches, Pt = _load_pptx_modules()

    col_headers = ["MSP-Client", "Asset Type", "Device Count"]
    # column width ratios within the available width
    col_ratios = [0.38, 0.42, 0.20]
    num_cols = len(col_headers)
    num_rows = 1 + len(row_chunk)   # header + data

    table = slide.shapes.add_table(
        num_rows, num_cols,
        Inches(x), Inches(y),
        Inches(w), Inches(h),
    ).table

    # Set column widths
    total_w_emu = int(Inches(w))
    for col_idx, ratio in enumerate(col_ratios):
        table.columns[col_idx].width = int(total_w_emu * ratio)

    # Row height: distribute evenly
    row_h_emu = int(Inches(h) / num_rows)
    for row_idx in range(num_rows):
        table.rows[row_idx].height = row_h_emu

    def _set_cell(row_idx: int, col_idx: int, text: str, *, bold: bool = False,
                  bg_hex: str | None = None, align=None, font_size: int = 9) -> None:
        cell = table.cell(row_idx, col_idx)
        cell.text = text
        tf = cell.text_frame
        tf.word_wrap = True
        para = tf.paragraphs[0]
        para.alignment = align or PP_ALIGN.LEFT
        run = para.runs[0] if para.runs else para.add_run()
        run.font.size = Pt(font_size)
        run.font.bold = bold
        run.font.color.rgb = _rgb(TEXT_PRIMARY)
        fill = cell.fill
        fill.solid()
        if bg_hex:
            fill.fore_color.rgb = _rgb(bg_hex)
        else:
            fill.fore_color.rgb = _rgb(PANEL_ALT)
        # remove thick default border — make it subtle
        for border in (cell._tc.tcPr,):
            pass  # borders handled via table style

    # Header row
    for col_idx, hdr in enumerate(col_headers):
        _set_cell(0, col_idx, hdr, bold=True, bg_hex=ACCENT_CORAL,
                  align=PP_ALIGN.CENTER, font_size=9)

    # Data rows
    for row_idx, row in enumerate(row_chunk, start=1):
        bg = PANEL_COLOR if row_idx % 2 == 0 else PANEL_ALT
        msp_client = str(_get_inventory_value(row, "MSP-Client") or "-").strip()
        asset_type = _clean_asset_type(_get_inventory_value(row, "Asset Type Name (Asset Type)"))
        device_count = str(int(_to_number(_get_inventory_value(row, "Device Count"))))
        _set_cell(row_idx, 0, msp_client, bg_hex=bg)
        _set_cell(row_idx, 1, asset_type, bg_hex=bg)
        _set_cell(row_idx, 2, device_count, bg_hex=bg, align=PP_ALIGN.CENTER)


def _add_inventory_slide(
    slide,
    inventory_data: dict[str, Any] | None,
    *,
    distribution_chart: bytes | None,
    row_chunk: list[dict[str, Any]],
    is_first: bool = True,
) -> None:
    _, _, _, MSO_VERTICAL_ANCHOR, PP_ALIGN, Inches, Pt = _load_pptx_modules()
    inventory_total = _format_inventory_value(inventory_data)
    inventory_rows = _normalize_inventory_rows(inventory_data)
    distribution = _build_inventory_distribution(inventory_rows)

    _add_title(slide, "Inventory True-up")

    if is_first:
        # ── Slide 1: left = pie chart + metric cards, right = single table ──
        _add_panel(slide, 0.62, 1.2, 5.95, 5.3, transparent=True)

        chart_title_box = slide.shapes.add_textbox(Inches(0.95), Inches(1.32), Inches(4.5), Inches(0.24))
        chart_title_run = chart_title_box.text_frame.paragraphs[0].add_run()
        chart_title_run.text = "Device Type Distribution"
        chart_title_run.font.size = Pt(11)
        chart_title_run.font.bold = True
        chart_title_run.font.color.rgb = _rgb(TEXT_PRIMARY)

        if distribution_chart:
            slide.shapes.add_picture(BytesIO(distribution_chart), Inches(1.02), Inches(1.62), Inches(4.75), Inches(3.15))
        else:
            no_chart_box = slide.shapes.add_textbox(Inches(1.0), Inches(3.0), Inches(4.5), Inches(0.45))
            no_chart_run = no_chart_box.text_frame.paragraphs[0].add_run()
            no_chart_run.text = "No distribution data available."
            no_chart_run.font.size = Pt(11)
            no_chart_run.font.color.rgb = _rgb(TEXT_MUTED)

        # Metric tags below the chart: Total Devices + ALL device types in distribution
        tag_items: list[tuple[str, str, str]] = [("Total Devices", inventory_total, ACCENT_BLUE)]
        palette = [
            ACCENT_GREEN,
            ACCENT_TEAL,
            ACCENT_CORAL,
            ACCENT_GOLD,
            ACCENT_BLUE,
            "8B5CF6",
            "EC4899",
            "14B8A6",
            "F97316",
            "6366F1",
            "B7D34B",
        ]
        for index, (type_label, type_count) in enumerate(distribution.items()):
            tag_items.append((type_label, str(type_count), palette[index % len(palette)]))

        tag_x = 0.72
        tag_y = 4.88
        tag_w = 1.24
        tag_h = 0.44
        tag_gap_x = 0.08
        tag_gap_y = 0.07
        tag_columns = 4
        for index, (label, value, accent) in enumerate(tag_items):
            row_index = index // tag_columns
            column_index = index % tag_columns
            _add_compact_metric_card(
                slide,
                x=tag_x + column_index * (tag_w + tag_gap_x),
                y=tag_y + row_index * (tag_h + tag_gap_y),
                w=tag_w,
                h=tag_h,
                label=label,
                value=value,
                accent=accent,
            )

        # Single table on the right
        _add_panel(slide, 6.78, 1.2, 6.0, 5.3, transparent=True)
        table_label_box = slide.shapes.add_textbox(Inches(6.92), Inches(1.32), Inches(5.6), Inches(0.24))
        table_label_run = table_label_box.text_frame.paragraphs[0].add_run()
        table_label_run.text = "Raw Inventory Data"
        table_label_run.font.size = Pt(11)
        table_label_run.font.bold = True
        table_label_run.font.color.rgb = _rgb(TEXT_PRIMARY)

        avail_h = 6.18 - 1.62
        row_h_each = 0.30
        table_h = min(avail_h, (len(row_chunk) + 1) * row_h_each)
        if row_chunk:
            _add_inventory_raw_table(slide, row_chunk, x=6.85, y=1.62, w=5.85, h=table_h)
        else:
            empty_box = slide.shapes.add_textbox(Inches(7.2), Inches(3.6), Inches(5.0), Inches(0.4))
            empty_run = empty_box.text_frame.paragraphs[0].add_run()
            empty_run.text = "No inventory row data available."
            empty_run.font.size = Pt(11)
            empty_run.font.color.rgb = _rgb(TEXT_MUTED)

    else:
        # ── Continuation slides: two tables side-by-side spanning full slide ──
        half = len(row_chunk) // 2
        left_chunk = row_chunk[:half] if half > 0 else row_chunk
        right_chunk = row_chunk[half:] if half > 0 else []

        # Two panels side by side
        _add_panel(slide, 0.42, 1.2, 6.35, 5.3, transparent=True)
        _add_panel(slide, 6.88, 1.2, 6.35, 5.3, transparent=True)

        # Left table label
        lbl_left = slide.shapes.add_textbox(Inches(0.55), Inches(1.32), Inches(6.0), Inches(0.24))
        lbl_left_run = lbl_left.text_frame.paragraphs[0].add_run()
        lbl_left_run.text = "Raw Inventory Data (continued)"
        lbl_left_run.font.size = Pt(11)
        lbl_left_run.font.bold = True
        lbl_left_run.font.color.rgb = _rgb(TEXT_PRIMARY)

        avail_h = 6.18 - 1.62
        row_h_each = 0.30

        if left_chunk:
            left_h = min(avail_h, (len(left_chunk) + 1) * row_h_each)
            _add_inventory_raw_table(slide, left_chunk, x=0.48, y=1.62, w=6.25, h=left_h)

        if right_chunk:
            right_h = min(avail_h, (len(right_chunk) + 1) * row_h_each)
            _add_inventory_raw_table(slide, right_chunk, x=6.92, y=1.62, w=6.25, h=right_h)





def build_qbr_ppt(data_source: dict[str, Any], *, output_dir: Path | None = None) -> dict[str, Any]:
    Presentation, _, AUTO_SHAPE, MSO_VERTICAL_ANCHOR, PP_ALIGN, Inches, Pt = _load_pptx_modules()

    client_name = str(data_source.get("client_name") or "Unknown Client")
    deck_type = str(data_source.get("deck_type") or "QBR").strip().upper()
    if deck_type not in DECK_TYPE_TITLES:
        deck_type = "QBR"
    review_title = str(data_source.get("review_title") or DECK_TYPE_TITLES[deck_type])
    year = int(data_source.get("year") or date.today().year)
    month = data_source.get("month")
    quarter = str(data_source.get("quarter") or "")
    review_period_label = str(data_source.get("review_period_label") or "").strip()
    if not review_period_label:
        if deck_type == "MBR" and month:
            review_period_label = f"{date(year, int(month), 1).strftime('%b')} {year}"
        elif quarter:
            review_period_label = f"{quarter} {year}"
        else:
            review_period_label = str(year)
    period_slug = str(data_source.get("period_slug") or "").strip().lower()
    if not period_slug:
        if deck_type == "MBR" and month:
            period_slug = date(year, int(month), 1).strftime("%b").lower()
        elif quarter:
            period_slug = quarter.lower()
        else:
            period_slug = str(year)
    current_range_label = str(data_source.get("current_range_label") or "")
    previous_range_label = str(data_source.get("previous_range_label") or "")
    priority_rows = list(data_source.get("priority_rows") or [])
    team_rows = list(data_source.get("team_rows") or [])
    inventory_data = data_source.get("inventory_data") if isinstance(data_source.get("inventory_data"), dict) else None
    inventory_rows = _normalize_inventory_rows(inventory_data)
    inventory_distribution = _build_inventory_distribution(inventory_rows)
    inventory_distribution_chart = render_inventory_distribution_chart(inventory_distribution)
    patch_data = data_source.get("patch_data") if isinstance(data_source.get("patch_data"), dict) else None
    backup_insights = data_source.get("backup_insights") if isinstance(data_source.get("backup_insights"), dict) else None

    payload = _build_sla_chart_payload(priority_rows)
    sla_summary_points = _build_sla_summary_points(priority_rows)
    team_summary_points, team_metrics = _build_team_summary_points(team_rows)
    recap_rows = _empty_manual_rows(5)
    todo_rows = _empty_manual_rows(5)

    team_labels = [str(row.get("team") or "Unknown") for row in team_rows]
    team_current_values = [_to_number(row.get("ticket_count_current")) for row in team_rows]
    team_previous_values = [_to_number(row.get("ticket_count_previous")) for row in team_rows]

    response_sla_chart = render_sla_chart(
        payload["labels"],
        payload["response_previous"],
        payload["response_current"],
    )
    resolution_sla_chart = render_sla_chart(
        payload["labels"],
        payload["resolution_previous"],
        payload["resolution_current"],
    )
    team_chart = render_team_volume_chart(team_labels, team_current_values, team_previous_values)
    logo_bytes = _load_logo_bytes()

    priority_current_total = sum(_to_number(row.get("currentQuarterTotalTickets")) for row in priority_rows)
    priority_previous_total = sum(_to_number(row.get("previousQuarterTotalTickets")) for row in priority_rows)
    best_current = max(
        (_pct(row.get("CurrentQuarterCount"), row.get("currentQuarterTotalTickets")) for row in priority_rows),
        default=0.0,
    )
    response_current_values = payload["response_current"]
    resolution_current_values = payload["resolution_current"]
    response_average = sum(response_current_values) / len(response_current_values) if response_current_values else 0.0
    resolution_average = sum(resolution_current_values) / len(resolution_current_values) if resolution_current_values else 0.0

    client_slug = _safe_file_name(client_name)
    deck_type_slug = deck_type.lower()
    resolved_output_dir = output_dir or OUTPUT_ROOT / deck_type_slug / client_slug
    resolved_output_dir.mkdir(parents=True, exist_ok=True)
    # Slide 1 shows 15 rows; continuation slides show 30 (2 tables × 15)
    first_chunk = inventory_rows[:ROWS_PER_INVENTORY_SLIDE]
    remaining = inventory_rows[ROWS_PER_INVENTORY_SLIDE:]
    continuation_chunks: list[list[dict[str, Any]]] = [
        remaining[i:i + ROWS_PER_CONTINUATION_SLIDE]
        for i in range(0, max(len(remaining), 1), ROWS_PER_CONTINUATION_SLIDE)
    ] if remaining else []
    inventory_chunks = [first_chunk] + continuation_chunks
    inventory_total_pages = len(inventory_chunks)

    presentation = Presentation()
    presentation.slide_width = Inches(SLIDE_WIDTH_INCHES)
    presentation.slide_height = Inches(SLIDE_HEIGHT_INCHES)

    slide_count = 0

    cover_slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide_count += 1
    _set_slide_background(cover_slide, logo_bytes=logo_bytes)
    title_box = cover_slide.shapes.add_textbox(Inches(0.78), Inches(2.3), Inches(7.4), Inches(0.72))
    title_paragraph = title_box.text_frame.paragraphs[0]
    title_run = title_paragraph.add_run()
    title_run.text = client_name
    title_run.font.size = Pt(34)
    title_run.font.bold = True
    title_run.font.color.rgb = _rgb(TEXT_PRIMARY)
    title_paragraph.alignment = PP_ALIGN.LEFT

    client_box = cover_slide.shapes.add_textbox(Inches(0.8), Inches(3.15), Inches(6.8), Inches(0.35))
    client_paragraph = client_box.text_frame.paragraphs[0]
    client_run = client_paragraph.add_run()
    client_run.text = f"{review_title} | {review_period_label}"
    client_run.font.size = Pt(19)
    client_run.font.color.rgb = _rgb(TEXT_SECONDARY)
    client_paragraph.alignment = PP_ALIGN.LEFT

    _add_footer(cover_slide, logo_bytes=logo_bytes, page_label=f"{slide_count:02d}")

    agenda_slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide_count += 1
    _set_slide_background(agenda_slide, logo_bytes=logo_bytes)
    agenda_title_box = agenda_slide.shapes.add_textbox(Inches(1.05), Inches(3.0), Inches(3.2), Inches(0.55))
    agenda_title_paragraph = agenda_title_box.text_frame.paragraphs[0]
    agenda_title_run = agenda_title_paragraph.add_run()
    agenda_title_run.text = "Agenda"
    agenda_title_run.font.size = Pt(32)
    agenda_title_run.font.bold = True
    agenda_title_run.font.color.rgb = _rgb(TEXT_PRIMARY)
    agenda_title_paragraph.alignment = PP_ALIGN.LEFT

    agenda_items = [
        "Recap",
        "Inventory True-up",
        "SLA Metrics",
        "Team-wise Ticket Volume",
        "Patch Compliance",
        "Backup Compliance",
        "Todos",
        "Thank You",
    ]
    agenda_colors = ["2E7DD7", "2389D1", "34A5E6", "42B7EC", "51C0D7", "42B7EC", "2E7DD7", "2389D1"]
    agenda_circle_x = 6.7
    agenda_circle_size = 0.62
    agenda_step = 0.68
    agenda_text_x = 7.58
    agenda_number_y_adjust = 0.0
    agenda_safe_top = 0.82
    agenda_safe_bottom = 6.38
    agenda_total_height = agenda_circle_size + (len(agenda_items) - 1) * agenda_step
    agenda_start_y = agenda_safe_top + max(0.0, (agenda_safe_bottom - agenda_safe_top - agenda_total_height) / 2)
    for index, item in enumerate(agenda_items, start=1):
        y = agenda_start_y + (index - 1) * agenda_step
        circle = agenda_slide.shapes.add_shape(
            AUTO_SHAPE.OVAL,
            Inches(agenda_circle_x),
            Inches(y),
            Inches(agenda_circle_size),
            Inches(agenda_circle_size),
        )
        circle.fill.solid()
        circle.fill.fore_color.rgb = _rgb(agenda_colors[(index - 1) % len(agenda_colors)])
        circle.line.fill.background()

        number_box = agenda_slide.shapes.add_textbox(
            Inches(agenda_circle_x),
            Inches(y + agenda_number_y_adjust),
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
        number_paragraph.space_before = 0
        number_paragraph.space_after = 0
        number_run = number_paragraph.add_run()
        number_run.text = f"{index:02d}"
        number_run.font.size = Pt(13)
        number_run.font.bold = True
        number_run.font.color.rgb = _rgb(TEXT_PRIMARY)
        number_paragraph.alignment = PP_ALIGN.CENTER

        item_box = agenda_slide.shapes.add_textbox(
            Inches(agenda_text_x),
            Inches(y),
            Inches(4.2),
            Inches(agenda_circle_size),
        )
        item_frame = item_box.text_frame
        item_frame.vertical_anchor = MSO_VERTICAL_ANCHOR.MIDDLE
        item_frame.margin_left = 0
        item_frame.margin_right = 0
        item_frame.margin_top = 0
        item_frame.margin_bottom = 0
        item_paragraph = item_frame.paragraphs[0]
        item_paragraph.space_before = 0
        item_paragraph.space_after = 0
        item_run = item_paragraph.add_run()
        item_run.text = item
        item_run.font.size = Pt(16)
        item_run.font.color.rgb = _rgb(TEXT_PRIMARY)
    _add_footer(agenda_slide, logo_bytes=logo_bytes, page_label=f"{slide_count:02d}")

    recap_slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide_count += 1
    _set_slide_background(recap_slide, logo_bytes=logo_bytes)
    _add_manual_table(recap_slide, title="Recap", rows_data=recap_rows)
    _add_footer(recap_slide, logo_bytes=logo_bytes, page_label=f"{slide_count:02d}")

    for chunk_idx, chunk in enumerate(inventory_chunks):
        inv_slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        slide_count += 1
        _set_slide_background(inv_slide, logo_bytes=logo_bytes)
        _add_inventory_slide(
            inv_slide,
            inventory_data,
            distribution_chart=inventory_distribution_chart,
            row_chunk=chunk,
            is_first=(chunk_idx == 0),
        )
        _add_footer(inv_slide, logo_bytes=logo_bytes, page_label=f"{slide_count:02d}")

    sla_slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide_count += 1
    _set_slide_background(sla_slide, logo_bytes=logo_bytes)
    _add_title(sla_slide, "SLA Metrics")

    _add_panel(sla_slide, 0.65, 1.1, 7.15, 2.7, transparent=True)
    _add_panel(sla_slide, 0.65, 3.95, 7.15, 2.7, transparent=True)
    _add_panel(sla_slide, 8.1, 1.1, 4.6, 2.7, transparent=True)
    _add_panel(sla_slide, 8.1, 3.95, 4.6, 2.7, transparent=True)

    response_title_box = sla_slide.shapes.add_textbox(Inches(0.92), Inches(1.15), Inches(5.0), Inches(0.22))
    response_title_run = response_title_box.text_frame.paragraphs[0].add_run()
    response_title_run.text = "Response SLA"
    response_title_run.font.size = Pt(12)
    response_title_run.font.bold = True
    response_title_run.font.color.rgb = _rgb(TEXT_PRIMARY)
    if response_sla_chart:
        sla_slide.shapes.add_picture(BytesIO(response_sla_chart), Inches(0.95), Inches(1.3), width=Inches(6.4))

    resolution_title_box = sla_slide.shapes.add_textbox(Inches(0.92), Inches(4.0), Inches(5.0), Inches(0.22))
    resolution_title_run = resolution_title_box.text_frame.paragraphs[0].add_run()
    resolution_title_run.text = "Resolution SLA"
    resolution_title_run.font.size = Pt(12)
    resolution_title_run.font.bold = True
    resolution_title_run.font.color.rgb = _rgb(TEXT_PRIMARY)
    if resolution_sla_chart:
        sla_slide.shapes.add_picture(BytesIO(resolution_sla_chart), Inches(0.95), Inches(4.15), width=Inches(6.4))

    _add_metric_card(sla_slide, x=8.38, y=1.5, w=1.85, h=0.85, label="Current Tickets", value=f"{priority_current_total:.0f}", accent=ACCENT_BLUE)
    _add_metric_card(sla_slide, x=10.42, y=1.5, w=1.85, h=0.85, label="Previous Tickets", value=f"{priority_previous_total:.0f}", accent=ACCENT_GOLD)
    _add_metric_card(sla_slide, x=8.38, y=2.6, w=1.85, h=0.85, label="Best SLA", value=f"{best_current:.1f}%", accent=ACCENT_TEAL)
    _add_metric_card(sla_slide, x=10.42, y=2.6, w=1.85, h=0.85, label="Resp Avg", value=f"{response_average:.1f}%", accent=ACCENT_BLUE)

    summary_box = sla_slide.shapes.add_textbox(Inches(8.38), Inches(4.1), Inches(2.0), Inches(0.22))
    summary_run = summary_box.text_frame.paragraphs[0].add_run()
    summary_run.text = "Summary"
    summary_run.font.size = Pt(13)
    summary_run.font.bold = True
    summary_run.font.color.rgb = _rgb(TEXT_PRIMARY)
    _add_bullets(sla_slide, sla_summary_points, x=8.38, y=4.4, w=3.8, h=2.0, font_size=11)
    _add_footer(sla_slide, logo_bytes=logo_bytes, page_label=f"{slide_count:02d}")

    team_slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide_count += 1
    _set_slide_background(team_slide, logo_bytes=logo_bytes)
    _add_title(team_slide, "Team-wise Ticket Volume")
    
    _add_panel(team_slide, 0.65, 1.1, 7.15, 5.55, transparent=True)
    _add_panel(team_slide, 8.1, 1.1, 4.6, 5.55, transparent=True)
    
    if team_chart:
        team_slide.shapes.add_picture(BytesIO(team_chart), Inches(0.95), Inches(1.8), width=Inches(6.4))
        
    team_current_total = sum(team_current_values)
    team_previous_total = sum(team_previous_values)
    
    _add_metric_card(team_slide, x=8.38, y=1.5, w=1.85, h=0.85, label="Current Tickets", value=f"{team_current_total:.0f}", accent=ACCENT_BLUE)
    _add_metric_card(team_slide, x=10.42, y=1.5, w=1.85, h=0.85, label="Previous Tickets", value=f"{team_previous_total:.0f}", accent=ACCENT_GOLD)
    if team_metrics:
        _add_metric_card(team_slide, x=8.38, y=2.6, w=1.85, h=0.85, label="Highest Vol", value=team_metrics["highest_volume_count"], accent=ACCENT_TEAL)
        
        if team_metrics["largest_decrease_count"] != "N/A":
            _add_metric_card(team_slide, x=10.42, y=2.6, w=1.85, h=0.85, label="Largest Drop", value=team_metrics["largest_decrease_count"], accent=ACCENT_GREEN)
        else:
            _add_metric_card(team_slide, x=10.42, y=2.6, w=1.85, h=0.85, label="Largest Jump", value=team_metrics["largest_increase_count"], accent=ACCENT_CORAL)
            
    insight_title = team_slide.shapes.add_textbox(Inches(8.38), Inches(4.1), Inches(2.0), Inches(0.22))
    insight_run = insight_title.text_frame.paragraphs[0].add_run()
    insight_run.text = "Insights"
    insight_run.font.size = Pt(13)
    insight_run.font.bold = True
    insight_run.font.color.rgb = _rgb(TEXT_PRIMARY)
    
    y_offset = 4.4 if team_metrics else 2.6
    h_offset = 2.0 if team_metrics else 3.8
    _add_bullets(team_slide, team_summary_points, x=8.38, y=y_offset, w=3.8, h=h_offset, font_size=11)
    _add_footer(team_slide, logo_bytes=logo_bytes, page_label=f"{slide_count:02d}")

    patch_slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide_count += 1
    _set_slide_background(patch_slide, logo_bytes=logo_bytes)
    _add_patch_slide(patch_slide, patch_data)
    _add_footer(patch_slide, logo_bytes=logo_bytes, page_label=f"{slide_count:02d}")

    backup_slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide_count += 1
    _set_slide_background(backup_slide, logo_bytes=logo_bytes)
    _add_backup_slide(backup_slide, backup_insights)
    _add_footer(backup_slide, logo_bytes=logo_bytes, page_label=f"{slide_count:02d}")

    todo_slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide_count += 1
    _set_slide_background(todo_slide, logo_bytes=logo_bytes)
    _add_manual_table(todo_slide, title="Todos", rows_data=todo_rows)
    _add_footer(todo_slide, logo_bytes=logo_bytes, page_label=f"{slide_count:02d}")

    static_titles = [
        "Feedbacks, Challenges and Update",
        "Business Needs Analysis",
        "Our Services",
        "Your Dedicated Resources",
        "ITBD Sites",
        "Questions?",
    ]
    for static_title in static_titles:
        static_slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        slide_count += 1
        _set_slide_background(static_slide, logo_bytes=logo_bytes)
        
        if static_title == "Business Needs Analysis":
            _add_title(static_slide, static_title, subtitle="How can ITBD help?")
            
            needs_questions = [
                "Where do you see your business in the next 3-6 months?",
                "Are you adding new clients or services?",
                "What type of big projects do you have coming up?",
                "What challenges is your business facing?",
            ]
            
            _add_bullets(
                static_slide,
                needs_questions,
                x=1.5,
                y=2.8,
                w=8.5,
                h=3.0,
                font_size=18,
            )
        elif static_title == "Our Services":
            _add_title(static_slide, static_title)
            _add_services_content(static_slide)
        elif static_title == "Your Dedicated Resources":
            _add_title(static_slide, static_title)
            _add_resources_content(static_slide)
        elif static_title == "ITBD Sites":
            _add_title(static_slide, static_title)
            _add_sites_content(static_slide)
        elif static_title == "Questions?":
            _add_questions_content(static_slide, logo_bytes=logo_bytes)
        else:
            _add_title(static_slide, static_title)
            
        _add_footer(static_slide, logo_bytes=logo_bytes, page_label=f"{slide_count:02d}")

    thank_you_slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    slide_count += 1
    _set_slide_background(thank_you_slide, logo_bytes=logo_bytes)
    thank_you_box = thank_you_slide.shapes.add_textbox(Inches(2.0), Inches(2.45), Inches(9.2), Inches(1.0))
    thank_you_paragraph = thank_you_box.text_frame.paragraphs[0]
    thank_you_run = thank_you_paragraph.add_run()
    thank_you_run.text = "Thank You"
    thank_you_run.font.size = Pt(42)
    thank_you_run.font.bold = True
    thank_you_run.font.color.rgb = _rgb(TEXT_PRIMARY)
    thank_you_paragraph.alignment = PP_ALIGN.CENTER
    _add_footer(thank_you_slide, logo_bytes=logo_bytes, page_label=f"{slide_count:02d}")

    file_name = f"{client_slug}-{deck_type_slug}-{year}-{period_slug}.pptx"
    output_path = resolved_output_dir / file_name
    presentation.save(output_path)

    return {
        "deck_type": deck_type,
        "client_slug": client_slug,
        "file_name": file_name,
        "saved_to": str(output_path),
        "slide_count": slide_count,
        "current_range": current_range_label,
        "previous_range": previous_range_label,
        "inventory_slide_count": inventory_total_pages,
        "review_title": review_title,
        "review_period_label": review_period_label,
        "download_path": f"/sharepoint/qbr-decks/{deck_type_slug}/{client_slug}/{file_name}",
    }
