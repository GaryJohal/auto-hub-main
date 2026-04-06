"""
ai_report_analyzer.py
---------------------

Service responsible for sending report metrics to OpenAI
and returning actionable operational insights.

This keeps AI logic separate from FastAPI routers.

COST OPTIMIZATION:
- Uses gpt-4.1-mini by default for cost efficiency
- Set OPENAI_MODEL env var to override
"""

import os
from typing import Dict, Any, List
from openai import OpenAI

# Default model - can be overridden via env var
DEFAULT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

# Initialize client using env variable
client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY")
)


def _build_metrics_summary(metrics: List[Dict[str, Any]]) -> str:
    """
    Convert metrics array into readable text summary for the AI.
    """
    lines = []

    for metric in metrics:
        lines.append(
            f"{metric.get('metric_name')} "
            f"({metric.get('metric_slug')}): "
            f"value={metric.get('resolved_value')} "
            f"unit={metric.get('metric_unit')} "
            f"status={metric.get('status')}"
        )

        if metric.get("resolved_payload"):
            lines.append(f"payload={metric['resolved_payload']}")

        if metric.get("raw_payload"):
            context = metric["raw_payload"].get("context")
            if context:
                lines.append(f"context={context}")

        lines.append("")

    return "\n".join(lines)


def analyze_client_report(run: Dict[str, Any]) -> str:
    """
    Send report run data to OpenAI and return insights.
    """

    metrics = run.get("metrics", [])

    metrics_summary = _build_metrics_summary(metrics)

    system_prompt = """
You are an expert MSP Operations Analyst.

You will receive operational metrics for a managed services client.
Your job is to critically analyze the data and produce high value operational insights.

Identify operational signals such as:

- profitability problems
- excessive labour cost
- repeated incidents
- inefficient ticket handling
- recurring infrastructure issues
- operational bottlenecks
- automation opportunities
- engineer workload concentration
- high incident categories
- reactive vs proactive workload imbalance

When payload data contains records (tickets, alerts, logs etc):

Analyze for:
- frequent categories
- repeat incidents
- systems generating alert noise
- teams generating high cost
- engineers overloaded
- tickets that should be automated
- alerts indicating systemic issues

Insights must be:

- specific
- operational
- actionable
- not generic

Whenever possible:
- quantify cost impact
- estimate operational savings
- identify largest drivers

Each insight MUST include a recommended action.

Rank insights using:

Critical
High Impact
Medium
Low

Output in structured markdown with clear sections.
"""

    response = client.chat.completions.create(
        model=DEFAULT_MODEL,
        temperature=0.2,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": metrics_summary},
        ],
    )

    return response.choices[0].message.content