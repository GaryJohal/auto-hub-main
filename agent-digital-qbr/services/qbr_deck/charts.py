from io import BytesIO
import textwrap
from typing import Any


FIGURE_FACE_COLOR = "none"
AXIS_FACE_COLOR = "none"
GRID_COLOR = "#334155"
TEXT_COLOR = "#e5e7eb"
ACCENT_BLUE = "#2cb3e6"
ACCENT_GREEN = "#b7d34b"
ACCENT_AMBER = "#f59e0b"
ACCENT_RED = "#ef4444"


def _load_matplotlib():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


def render_sla_chart(
    labels: list[str],
    previous_values: list[float],
    current_values: list[float],
) -> bytes | None:
    if not labels:
        return None

    plt = _load_matplotlib()
    fig, ax = plt.subplots(figsize=(8.0, 3.1), dpi=160)
    fig.patch.set_alpha(0.0)
    ax.set_facecolor("none")

    positions = list(range(len(labels)))
    width = 0.35
    left_positions = [position - width / 2 for position in positions]
    right_positions = [position + width / 2 for position in positions]

    previous_bars = ax.bar(
        left_positions,
        previous_values,
        width=width,
        label="Previous Quarter",
        color=ACCENT_GREEN,
    )
    current_bars = ax.bar(
        right_positions,
        current_values,
        width=width,
        label="Current Quarter",
        color=ACCENT_BLUE,
    )

    ax.set_ylim(0, 100)
    ax.set_xticks(positions)
    ax.set_xticklabels(labels, color=TEXT_COLOR, fontsize=9)
    ax.tick_params(axis="y", colors=TEXT_COLOR, labelsize=9)
    ax.grid(axis="y", color=GRID_COLOR, alpha=0.45, linestyle="--", linewidth=0.8)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_color("#1f2937")

    legend = ax.legend(loc="upper right", bbox_to_anchor=(1.0, 1.2), frameon=False, fontsize=8, ncol=2)
    for text in legend.get_texts():
        text.set_color(TEXT_COLOR)

    for bar_set in (previous_bars, current_bars):
        for bar in bar_set:
            value = float(bar.get_height())
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                value + 1.2,
                f"{value:.0f}%",
                ha="center",
                va="bottom",
                fontsize=8,
                color=TEXT_COLOR,
            )

    buffer = BytesIO()
    fig.tight_layout()
    fig.savefig(buffer, format="png", transparent=True)
    plt.close(fig)
    return buffer.getvalue()


def render_team_volume_chart(
    labels: list[str],
    current_values: list[float],
    previous_values: list[float],
) -> bytes | None:
    if not labels:
        return None

    plt = _load_matplotlib()
    fig, ax = plt.subplots(figsize=(8.6, 4.3), dpi=160)
    fig.patch.set_alpha(0.0)
    ax.set_facecolor("none")

    positions = list(range(len(labels)))
    width = 0.35
    left_positions = [position - width / 2 for position in positions]
    right_positions = [position + width / 2 for position in positions]

    previous_bars = ax.bar(
        left_positions,
        previous_values,
        width=width,
        label="Previous Qtr",
        color=ACCENT_GREEN,
    )
    current_bars = ax.bar(
        right_positions,
        current_values,
        width=width,
        label="Current Qtr",
        color=ACCENT_BLUE,
    )

    ax.set_xticks(positions)
    ax.set_xticklabels(labels, rotation=0, ha="center", color=TEXT_COLOR, fontsize=9)
    ax.tick_params(axis="x", colors=TEXT_COLOR, labelsize=9, pad=4)
    ax.tick_params(axis="y", colors=TEXT_COLOR, labelsize=9)
    ax.grid(axis="y", color=GRID_COLOR, alpha=0.45, linestyle="--", linewidth=0.8)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_color("#1f2937")

    legend = ax.legend(loc="upper right", bbox_to_anchor=(1.0, 1.16), frameon=False, fontsize=8, ncol=2)
    for text in legend.get_texts():
        text.set_color(TEXT_COLOR)

    for bar_set in (previous_bars, current_bars):
        for bar in bar_set:
            value = float(bar.get_height())
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                value + max(max(current_values + previous_values) * 0.015, 0.5),
                f"{value:.0f}",
                ha="center",
                va="bottom",
                fontsize=8,
                color=TEXT_COLOR,
            )

    buffer = BytesIO()
    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.95))
    fig.savefig(buffer, format="png", transparent=True)
    plt.close(fig)
    return buffer.getvalue()


def render_csat_itbd_chart(rows: list[dict[str, Any]]) -> bytes | None:
    if not rows:
        return None

    plt = _load_matplotlib()
    engineer_count = len(rows)
    figure_width = max(6.2, min(14.5, 1.55 + (engineer_count * 1.55)))
    fig, ax = plt.subplots(figsize=(figure_width, 3.6), dpi=180)
    fig.patch.set_alpha(0.0)
    ax.set_facecolor("none")

    labels = [textwrap.shorten(str(row.get("engineer_name") or "Unknown"), width=18, placeholder="...") for row in rows]
    positive_values = [float(row.get("positive_count") or 0) for row in rows]
    neutral_values = [float(row.get("neutral_count") or 0) for row in rows]
    negative_values = [float(row.get("negative_count") or 0) for row in rows]
    totals = [float(row.get("total_surveys") or 0) for row in rows]
    positions = list(range(len(rows)))

    positive_bars = ax.bar(
        positions,
        positive_values,
        label="Positive",
        color=ACCENT_GREEN,
        width=0.4,
    )
    neutral_bars = ax.bar(
        positions,
        neutral_values,
        bottom=positive_values,
        label="Neutral",
        color=ACCENT_AMBER,
        width=0.4,
    )
    negative_bottoms = [positive + neutral for positive, neutral in zip(positive_values, neutral_values)]
    negative_bars = ax.bar(
        positions,
        negative_values,
        bottom=negative_bottoms,
        label="Negative",
        color=ACCENT_RED,
        width=0.4,
    )

    ax.set_xticks(positions)
    ax.set_xticklabels(labels, rotation=0, ha="center", color=TEXT_COLOR, fontsize=8)
    ax.tick_params(axis="y", colors=TEXT_COLOR, labelsize=8)
    ax.tick_params(axis="x", colors=TEXT_COLOR, labelsize=8, pad=3)
    ax.margins(x=0.05)
    ax.grid(axis="y", color=GRID_COLOR, alpha=0.45, linestyle="--", linewidth=0.8)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_color("#1f2937")

    max_total = max(totals) if totals else 0
    ax.set_ylim(0, max(max_total * 1.22, 3))

    legend = ax.legend(loc="upper right", bbox_to_anchor=(1.0, 1.18), frameon=False, fontsize=8, ncol=3)
    for text in legend.get_texts():
        text.set_color(TEXT_COLOR)

    for positive_bar, neutral_bar, negative_bar, total in zip(
        positive_bars,
        neutral_bars,
        negative_bars,
        totals,
        strict=False,
    ):
        ax.text(
            positive_bar.get_x() + positive_bar.get_width() / 2,
            total + max(max_total * 0.03, 0.12),
            f"{int(total)}",
            ha="center",
            va="bottom",
            fontsize=7.5,
            color=TEXT_COLOR,
        )

    buffer = BytesIO()
    fig.tight_layout(rect=(0.0, 0.02, 1.0, 0.95))
    fig.savefig(buffer, format="png", transparent=True)
    plt.close(fig)
    return buffer.getvalue()


def render_engineer_dual_metric_chart(
    rows: list[dict[str, Any]],
    *,
    primary_key: str,
    secondary_key: str,
    primary_label: str,
    secondary_label: str,
    primary_color: str = ACCENT_BLUE,
    secondary_color: str = ACCENT_GREEN,
) -> bytes | None:
    if not rows:
        return None

    plt = _load_matplotlib()
    engineer_count = len(rows)
    figure_width = max(6.4, min(13.5, 1.8 + (engineer_count * 1.35)))
    fig, ax = plt.subplots(figsize=(figure_width, 4.1), dpi=180)
    fig.patch.set_alpha(0.0)
    ax.set_facecolor("none")

    labels = [textwrap.shorten(str(row.get("agent_name") or "Unknown"), width=18, placeholder="...") for row in rows]
    primary_values = [float(row.get(primary_key) or 0) for row in rows]
    secondary_values = [float(row.get(secondary_key) or 0) for row in rows]
    positions = list(range(engineer_count))
    width = 0.28
    left_positions = [position - (width / 2) for position in positions]
    right_positions = [position + (width / 2) for position in positions]

    primary_bars = ax.bar(
        left_positions,
        primary_values,
        width=width,
        label=primary_label,
        color=primary_color,
    )
    secondary_bars = ax.bar(
        right_positions,
        secondary_values,
        width=width,
        label=secondary_label,
        color=secondary_color,
    )

    ax.set_xticks(positions)
    ax.set_xticklabels(labels, rotation=0, ha="center", color=TEXT_COLOR, fontsize=8)
    ax.tick_params(axis="x", colors=TEXT_COLOR, labelsize=8, pad=5)
    ax.tick_params(axis="y", colors=TEXT_COLOR, labelsize=8)
    ax.margins(x=0.07)
    ax.grid(axis="y", color=GRID_COLOR, alpha=0.45, linestyle="--", linewidth=0.8)
    ax.set_axisbelow(True)
    for spine in ax.spines.values():
        spine.set_color("#1f2937")

    combined_values = primary_values + secondary_values
    max_value = max(combined_values) if combined_values else 0
    ax.set_ylim(0, max(max_value * 1.22, 3))

    legend = ax.legend(loc="upper right", bbox_to_anchor=(1.0, 1.16), frameon=False, fontsize=8, ncol=2)
    for text in legend.get_texts():
        text.set_color(TEXT_COLOR)

    label_offset = max(max_value * 0.03, 0.08)
    for bar_set in (primary_bars, secondary_bars):
        for bar in bar_set:
            value = float(bar.get_height())
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                value + label_offset,
                f"{value:.1f}" if not value.is_integer() else f"{int(value)}",
                ha="center",
                va="bottom",
                fontsize=7.2,
                color=TEXT_COLOR,
            )

    buffer = BytesIO()
    fig.tight_layout(rect=(0.0, 0.02, 1.0, 0.95))
    fig.savefig(buffer, format="png", transparent=True)
    plt.close(fig)
    return buffer.getvalue()


def render_backup_success_chart(backup_insights: dict[str, Any] | None) -> bytes | None:
    if not backup_insights:
        return None

    successful = float(backup_insights.get("successful_backups") or 0)
    failed = float(backup_insights.get("failed_backups") or 0)
    if successful <= 0 and failed <= 0:
        return None

    plt = _load_matplotlib()
    fig, ax = plt.subplots(figsize=(3.7, 3.1), dpi=160)
    fig.patch.set_alpha(0.0)
    ax.set_facecolor("none")

    labels = ["Success", "Failed"]
    values = [successful, failed]
    colors = ["#10b981", "#ef4444"]

    wedges, _ = ax.pie(
        values,
        colors=colors,
        startangle=90,
        wedgeprops={"width": 0.42, "edgecolor": "none"},
    )
    total = successful + failed
    ax.text(
        0,
        0,
        f"{(successful / total * 100):.0f}%",
        ha="center",
        va="center",
        color=TEXT_COLOR,
        fontsize=15,
        fontweight="bold",
    )
    legend = ax.legend(wedges, labels, loc="lower center", bbox_to_anchor=(0.5, -0.08), ncol=2, frameon=False, fontsize=8)
    for text in legend.get_texts():
        text.set_color(TEXT_COLOR)

    buffer = BytesIO()
    fig.tight_layout()
    fig.savefig(buffer, format="png", transparent=True)
    plt.close(fig)
    return buffer.getvalue()


def render_patch_compliance_chart(status_rows: list[dict[str, Any]]) -> bytes | None:
    filtered_rows = [
        row for row in status_rows
        if float(row.get("value") or 0) > 0
    ]
    if not filtered_rows:
        return None

    plt = _load_matplotlib()
    fig, ax = plt.subplots(figsize=(4.8, 3.35), dpi=220)
    fig.patch.set_alpha(0.0)
    ax.set_facecolor("none")

    labels = [str(row.get("label") or "") for row in filtered_rows]
    values = [float(row.get("value") or 0) for row in filtered_rows]
    colors = [str(row.get("color") or ACCENT_BLUE) for row in filtered_rows]

    wedges, _ = ax.pie(
        values,
        colors=colors,
        startangle=90,
        wedgeprops={"width": 0.42, "edgecolor": "none"},
    )
    total = sum(values)
    fully_patched = float(
        next(((row.get("value") or 0) for row in filtered_rows if row.get("key") == "fully_patched"), 0)
    )
    ax.text(
        0,
        0,
        f"{(fully_patched / total * 100):.0f}%" if total else "0%",
        ha="center",
        va="center",
        color=TEXT_COLOR,
        fontsize=15,
        fontweight="bold",
    )
    legend = ax.legend(
        wedges,
        labels,
        loc="lower center",
        bbox_to_anchor=(0.5, -0.16),
        ncol=2,
        frameon=False,
        fontsize=8,
        columnspacing=1.2,
        handletextpad=0.5,
    )
    for text in legend.get_texts():
        text.set_color(TEXT_COLOR)

    buffer = BytesIO()
    fig.tight_layout(rect=(0.0, 0.06, 1.0, 1.0))
    fig.savefig(buffer, format="png", transparent=True)
    plt.close(fig)
    return buffer.getvalue()


def render_inventory_distribution_chart(type_counts: dict[str, int]) -> bytes | None:
    """Render a donut pie chart for ALL inventory device types."""
    filtered = {k: v for k, v in (type_counts or {}).items() if v > 0}
    if not filtered:
        return None

    plt = _load_matplotlib()
    fig, ax = plt.subplots(figsize=(4.8, 3.6), dpi=220)
    fig.patch.set_alpha(0.0)
    ax.set_facecolor("none")

    # Curated palette — cycles if more types than colours
    PALETTE = [
        "#b7d34b", "#2cb3e6", "#ef8a7a", "#f6c343", "#6366f1",
        "#10b981", "#f97316", "#8b5cf6", "#ec4899", "#14b8a6",
    ]

    labels = list(filtered.keys())
    values = [float(filtered[k]) for k in labels]
    colors = [PALETTE[i % len(PALETTE)] for i in range(len(labels))]
    total = sum(values)

    wedges, _ = ax.pie(
        values,
        colors=colors,
        startangle=90,
        wedgeprops={"width": 0.42, "edgecolor": "none"},
    )
    ax.text(
        0, 0,
        f"{int(total)}",
        ha="center", va="center",
        color=TEXT_COLOR, fontsize=15, fontweight="bold",
    )

    short_labels = [f"{lbl} ({int(v)})" for lbl, v in zip(labels, values)]
    ncols = 2 if len(short_labels) > 3 else min(len(short_labels), 3)
    legend = ax.legend(
        wedges,
        short_labels,
        loc="lower center",
        bbox_to_anchor=(0.5, -0.18),
        ncol=ncols,
        frameon=False,
        fontsize=7.5,
        columnspacing=1.0,
        handletextpad=0.5,
    )
    for text in legend.get_texts():
        text.set_color(TEXT_COLOR)

    buffer = BytesIO()
    fig.tight_layout(rect=(0.0, 0.06, 1.0, 1.0))
    fig.savefig(buffer, format="png", transparent=True)
    plt.close(fig)
    return buffer.getvalue()



def render_workbook_icon(label: str = "XLSX") -> bytes:
    plt = _load_matplotlib()
    fig, ax = plt.subplots(figsize=(1.1, 1.1), dpi=180)
    fig.patch.set_alpha(0.0)
    ax.set_facecolor("none")
    ax.axis("off")

    from matplotlib.patches import FancyBboxPatch

    card = FancyBboxPatch(
        (0.06, 0.06),
        0.88,
        0.88,
        boxstyle="round,pad=0.02,rounding_size=0.08",
        linewidth=1.2,
        edgecolor="#1e293b",
        facecolor="#eff6ff",
    )
    ax.add_patch(card)
    accent = FancyBboxPatch(
        (0.06, 0.68),
        0.88,
        0.26,
        boxstyle="round,pad=0.02,rounding_size=0.08",
        linewidth=0,
        facecolor=ACCENT_GREEN,
    )
    ax.add_patch(accent)
    ax.text(0.5, 0.81, label, ha="center", va="center", fontsize=10, fontweight="bold", color="#0f172a")
    ax.text(0.5, 0.38, "RAW", ha="center", va="center", fontsize=9, fontweight="bold", color="#2563eb")

    buffer = BytesIO()
    fig.tight_layout(pad=0)
    fig.savefig(buffer, format="png", transparent=True)
    plt.close(fig)
    return buffer.getvalue()
