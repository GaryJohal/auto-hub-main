import asyncio
import json
import os
from pathlib import Path
import re
import time
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
import httpx
from pydantic import BaseModel, Field

router = APIRouter()

_HALO_TOKEN_LOCK = asyncio.Lock()
_HALO_TOKEN_CACHE: dict[str, Any] = {
    "access_token": None,
    "expires_at": 0.0,
}
_HALO_REPORT_CACHE_LOCK = asyncio.Lock()
_HALO_REPORT_CACHE: dict[str, tuple[float, Any]] = {}
_HALO_INVENTORY_CACHE_LOCK = asyncio.Lock()
_HALO_INVENTORY_CACHE: dict[str, tuple[float, Any]] = {}

CLIENTS_JSON_PATH = Path(__file__).resolve().parents[1] / "services" / "clients.json"
DEFAULT_HALO_CLIENT_CONTRACT_URL = "https://itbd.halopsa.com/api/ClientContract"
DEFAULT_HALO_RECURRING_INVOICE_URL = "https://itbd.halopsa.com/api/RecurringInvoice"
DEFAULT_HALO_CONTRACT_SUB_TYPE = 6

ALLOWED_WINDOWS = ("7", "15", "30", "60", "90", "custom")


@dataclass
class DateWindow:
    current_start: date
    current_end_inclusive: date
    current_end_exclusive: date
    previous_start: date
    previous_end_inclusive: date
    previous_end_exclusive: date
    days: int


class HaloDashboardRequest(BaseModel):
    client_name: str = Field(..., min_length=1)
    window: Literal["7", "15", "30", "60", "90", "custom"] = "30"
    custom_start_date: date | None = None
    custom_end_date: date | None = None
    force_refresh_auth: bool = False


class HaloInventoryRequest(BaseModel):
    client_name: str = Field(..., min_length=1)
    force_refresh_auth: bool = False


def _get_required_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise HTTPException(
            status_code=500,
            detail=f"Missing required environment variable: {name}",
        )
    return value


def _get_halo_report_url() -> str:
    base_url = os.getenv("HALO_RESOURCE_URL")
    if not base_url:
        raise HTTPException(
            status_code=500,
            detail="Missing required environment variable: HALO_RESOURCE_URL",
        )

    normalized = base_url.rstrip("/")
    if normalized.lower().endswith("/report"):
        return normalized
    return f"{normalized}/Report"


def _get_halo_recurring_invoice_url() -> str:
    base_url = os.getenv("HALO_RESOURCE_URL")
    if not base_url:
        return DEFAULT_HALO_RECURRING_INVOICE_URL

    normalized = base_url.rstrip("/")
    if normalized.lower().endswith("/report"):
        normalized = normalized[: -len("/Report")]
    return f"{normalized}/RecurringInvoice"


def _get_halo_client_contract_url() -> str:
    base_url = os.getenv("HALO_RESOURCE_URL")
    if not base_url:
        return DEFAULT_HALO_CLIENT_CONTRACT_URL

    normalized = base_url.rstrip("/")
    if normalized.lower().endswith("/report"):
        normalized = normalized[: -len("/Report")]
    return f"{normalized}/ClientContract"


def _escape_sql_literal(value: str) -> str:
    return value.replace("'", "''")


def _normalize_client_lookup_name(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value or "").strip().lower())


def _load_client_mappings() -> list[dict[str, Any]]:
    try:
        raw = CLIENTS_JSON_PATH.read_text(encoding="utf-8")
        payload = json.loads(raw)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Client mapping file not found: {CLIENTS_JSON_PATH}",
        ) from exc
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Client mapping file is invalid JSON: {CLIENTS_JSON_PATH}",
        ) from exc

    if not isinstance(payload, list):
        raise HTTPException(
            status_code=500,
            detail="Client mapping file must contain a JSON array",
        )
    return [row for row in payload if isinstance(row, dict)]


def _resolve_halo_client(client_name: str) -> dict[str, Any]:
    normalized_lookup = _normalize_client_lookup_name(client_name)
    if not normalized_lookup:
        raise HTTPException(status_code=400, detail="client_name is required")

    for row in _load_client_mappings():
        candidate_name = row.get("name")
        candidate_id = row.get("id")
        if _normalize_client_lookup_name(candidate_name) != normalized_lookup:
            continue
        if candidate_id in (None, ""):
            raise HTTPException(
                status_code=500,
                detail=f"Client '{candidate_name}' is missing a HaloPSA id in clients.json",
            )
        return {
            "id": int(candidate_id),
            "name": str(candidate_name),
        }

    raise HTTPException(
        status_code=404,
        detail=f"No HaloPSA client id mapping found for '{client_name}'",
    )


def _is_active_line(value: Any) -> bool:
    return _is_truthy(value)


def _is_truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    normalized = str(value or "").strip().lower()
    return normalized in {"true", "1", "yes", "y"}


def _to_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _extract_invoices(payload: Any) -> list[dict[str, Any]]:
    invoices: list[dict[str, Any]] = []
    if isinstance(payload, dict):
        raw_invoices = payload.get("invoices")
        if isinstance(raw_invoices, list):
            invoices = [row for row in raw_invoices if isinstance(row, dict)]
    elif isinstance(payload, list):
        invoices = [row for row in payload if isinstance(row, dict)]
    return invoices


def _extract_contracts(payload: Any) -> list[dict[str, Any]]:
    contracts: list[dict[str, Any]] = []
    if isinstance(payload, dict):
        raw_contracts = payload.get("contracts")
        if isinstance(raw_contracts, list):
            contracts = [row for row in raw_contracts if isinstance(row, dict)]
    elif isinstance(payload, list):
        contracts = [row for row in payload if isinstance(row, dict)]
    return contracts


def _build_halo_sql_payload(sql: str) -> list[dict[str, Any]]:
    return [
        {
            "_loadreportonly": True,
            "sql": sql,
        }
    ]


def _get_report_cache_ttl_seconds() -> int:
    raw = os.getenv("HALOPSA_CACHE_TTL_SECONDS", "900")
    try:
        ttl = int(raw)
    except ValueError as exc:
        raise HTTPException(
            status_code=500,
            detail="Invalid HALOPSA_CACHE_TTL_SECONDS; expected integer",
        ) from exc
    return max(ttl, 0)


def _cache_allowed(force_refresh_auth: bool) -> bool:
    return _get_report_cache_ttl_seconds() > 0 and not force_refresh_auth


async def _read_cache(
    cache: dict[str, tuple[float, Any]],
    lock: asyncio.Lock,
    cache_key: str,
) -> Any | None:
    now = time.monotonic()
    async with lock:
        cached = cache.get(cache_key)
        if cached and cached[0] > now:
            return cached[1]
        if cached:
            cache.pop(cache_key, None)
    return None


async def _write_cache(
    cache: dict[str, tuple[float, Any]],
    lock: asyncio.Lock,
    cache_key: str,
    value: Any,
) -> None:
    cache_ttl_seconds = _get_report_cache_ttl_seconds()
    if cache_ttl_seconds <= 0:
        return
    expires_at = time.monotonic() + cache_ttl_seconds
    async with lock:
        cache[cache_key] = (expires_at, value)


def _resolve_windows(
    window: str,
    *,
    custom_start_date: date | None = None,
    custom_end_date: date | None = None,
) -> DateWindow:
    if window not in ALLOWED_WINDOWS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid window '{window}'. Allowed: {', '.join(ALLOWED_WINDOWS)}",
        )

    if window == "custom":
        if custom_start_date is None or custom_end_date is None:
            raise HTTPException(
                status_code=400,
                detail="custom_start_date and custom_end_date are required when window='custom'",
            )
        if custom_start_date > custom_end_date:
            raise HTTPException(
                status_code=400,
                detail="custom_start_date must be earlier than or equal to custom_end_date",
            )
        current_start = custom_start_date
        current_end_inclusive = custom_end_date
        days = (custom_end_date - custom_start_date).days + 1
    else:
        days = int(window)
        current_end_inclusive = date.today()
        current_start = current_end_inclusive - timedelta(days=days - 1)

    previous_end_inclusive = current_start - timedelta(days=1)
    previous_start = previous_end_inclusive - timedelta(days=days - 1)

    return DateWindow(
        current_start=current_start,
        current_end_inclusive=current_end_inclusive,
        current_end_exclusive=current_end_inclusive + timedelta(days=1),
        previous_start=previous_start,
        previous_end_inclusive=previous_end_inclusive,
        previous_end_exclusive=previous_end_inclusive + timedelta(days=1),
        days=days,
    )


def _build_priority_sla_sql(client_name: str, window: DateWindow) -> str:
    client = _escape_sql_literal(client_name)
    prev_start = window.previous_start.isoformat()
    prev_end_exclusive = window.previous_end_exclusive.isoformat()
    current_start = window.current_start.isoformat()
    current_end_exclusive = window.current_end_exclusive.isoformat()

    return (
        "SELECT p.Priority, p.SLAType, p.client_name, p.PreviousQtrCount, "
        "c.CurrentQuarterCount, p.TotalTickets as [previousQuarterTotalTickets], "
        "c.TotalTickets as [currentQuarterTotalTickets] "
        "FROM ( "
        "SELECT f.seriousness AS Priority, 'Response SLA' AS SLAType, a.aareadesc as client_name, "
        "SUM(CASE WHEN f.SLAresponseState = 'I' AND f.slastate is not null THEN 1 ELSE 0 END) AS PreviousQtrCount, "
        "SUM(CASE WHEN f.slastate is not null THEN 1 ELSE 0 END ) as TotalTickets "
        "FROM Faults f "
        "LEFT JOIN Area a ON a.aarea = f.areaint "
        f"WHERE f.dateoccured >= '{prev_start}' AND f.dateoccured < '{prev_end_exclusive}' "
        "AND f.seriousness IN (1,2,3,4) AND f.SLAresponseState IN ('I','O') "
        f"AND f.slastate IN ('I','O') AND a.aareadesc = '{client}' "
        "GROUP BY f.seriousness, a.aareadesc "
        "UNION ALL "
        "SELECT f.seriousness AS Priority, 'Resolution SLA' AS SLAType, a.aareadesc as client_name, "
        "SUM(CASE WHEN f.slastate = 'I' THEN 1 ELSE 0 END) AS PreviousQtrCount, "
        "SUM(CASE WHEN f.slastate is not null THEN 1 ELSE 0 END ) as TotalTickets "
        "FROM Faults f "
        "LEFT JOIN Area a ON a.aarea = f.areaint "
        f"WHERE f.dateoccured >= '{prev_start}' AND f.dateoccured < '{prev_end_exclusive}' "
        "AND f.seriousness IN (1,2,3,4) AND f.SLAresponseState IN ('I','O') "
        f"AND f.slastate IN ('I','O') AND a.aareadesc = '{client}' "
        "GROUP BY f.seriousness, a.aareadesc "
        ") p "
        "INNER JOIN ( "
        "SELECT f.seriousness AS Priority, 'Response SLA' AS SLAType, a.aareadesc as client_name, "
        "SUM(CASE WHEN f.SLAresponseState = 'I' AND f.slastate is not null THEN 1 ELSE 0 END) AS CurrentQuarterCount, "
        "SUM(CASE WHEN f.slastate is not null THEN 1 ELSE 0 END ) as TotalTickets "
        "FROM Faults f "
        "LEFT JOIN Area a ON a.aarea = f.areaint "
        f"WHERE f.dateoccured >= '{current_start}' AND f.dateoccured < '{current_end_exclusive}' "
        "AND f.seriousness IN (1,2,3,4) AND f.SLAresponseState IN ('I','O') "
        f"AND f.slastate IN ('I','O') AND a.aareadesc = '{client}' "
        "GROUP BY f.seriousness, a.aareadesc "
        "UNION ALL "
        "SELECT f.seriousness AS Priority, 'Resolution SLA' AS SLAType, a.aareadesc as client_name, "
        "SUM(CASE WHEN f.slastate = 'I' THEN 1 ELSE 0 END) AS CurrentQuarterCount, "
        "SUM(CASE WHEN f.slastate is not null THEN 1 ELSE 0 END ) as TotalTickets "
        "FROM Faults f "
        "LEFT JOIN Area a ON a.aarea = f.areaint "
        f"WHERE f.dateoccured >= '{current_start}' AND f.dateoccured < '{current_end_exclusive}' "
        "AND f.seriousness IN (1,2,3,4) AND f.SLAresponseState IN ('I','O') "
        f"AND f.slastate IN ('I','O') AND a.aareadesc = '{client}' "
        "GROUP BY f.seriousness, a.aareadesc "
        ") c ON c.Priority = p.Priority AND c.SLAType = p.SLAType"
    )


def _build_team_wise_sql(client_name: str, window: DateWindow) -> str:
    client = _escape_sql_literal(client_name)
    current_start_marker = (window.current_start - timedelta(days=1)).isoformat()
    current_end = window.current_end_inclusive.isoformat()
    previous_start_marker = (window.previous_start - timedelta(days=1)).isoformat()
    previous_end = window.previous_end_inclusive.isoformat()

    return (
        "SELECT "
        f"(SELECT COUNT(Faultid) FROM Faults sub WHERE sub.dateoccured > '{current_start_marker}' "
        f"AND sub.dateoccured <= '{current_end}' AND sub.sectio_ = f.sectio_ "
        f"AND sub.areaint = f.areaint) AS [ticket_count_current], "
        f"(SELECT COUNT(Faultid) FROM Faults sub WHERE sub.dateoccured > '{previous_start_marker}' "
        f"AND sub.dateoccured <= '{previous_end}' AND sub.sectio_ = f.sectio_ "
        f"AND sub.areaint = f.areaint) AS [ticket_count_previous], "
        "f.sectio_ AS team, a.aareadesc "
        "FROM Faults f "
        "LEFT JOIN Area a ON a.aarea = f.areaint "
        f"WHERE a.aareadesc = '{client}' "
        "AND f.sectio_ IN ('NOC RMM Urgent','NOC RMM Critical','MSP Business Helpdesk','Backups','ITBD Proactive Maintainence') "
        "GROUP BY f.sectio_, a.aareadesc, f.areaint"
    )


def _build_backup_sql(client_name: str, window: DateWindow) -> str:
    client = _escape_sql_literal(client_name)
    current_start_marker = (window.current_start - timedelta(days=1)).isoformat()
    current_end = window.current_end_inclusive.isoformat()

    return (
        "SELECT faultid, symptom FROM Faults f "
        "LEFT JOIN AREA a ON a.aarea = f.areaint "
        f"WHERE dateoccured > '{current_start_marker}' AND dateoccured <= '{current_end}' "
        "AND (symptom LIKE '%test restore%' OR symptom2 LIKE '%test restore%') "
        "AND sectio_ = 'Backups' AND status IN (8,9,32,31,20) "
        f"AND aareadesc = '{client}'"
    )


async def halo_auth(force_refresh: bool = False) -> str:
    auth_url = _get_required_env("HALOPSA_AUTH_URL")
    client_id = _get_required_env("HALOPSA_CLIENT_ID")
    client_secret = _get_required_env("HALOPSA_CLIENT_SECRET")
    scope = os.getenv("HALOPSA_SCOPE", "all")
    tenant = os.getenv("HALOPSA_TENANT")

    if not force_refresh:
        now = time.monotonic()
        async with _HALO_TOKEN_LOCK:
            cached_token = _HALO_TOKEN_CACHE.get("access_token")
            expires_at = float(_HALO_TOKEN_CACHE.get("expires_at") or 0.0)
            if cached_token and expires_at > now:
                return str(cached_token)

    auth_payload: dict[str, Any] = {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
        "scope": scope,
    }
    if tenant:
        auth_payload["tenant"] = tenant

    headers = {
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(auth_url, data=auth_payload, headers=headers)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        upstream_detail: Any = exc.response.text
        try:
            upstream_detail = exc.response.json()
        except ValueError:
            pass
        raise HTTPException(
            status_code=exc.response.status_code,
            detail={
                "message": "HaloPSA auth failed",
                "upstream": upstream_detail,
            },
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Unable to reach HaloPSA auth endpoint: {str(exc)}",
        ) from exc

    try:
        auth_response = response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="HaloPSA auth returned a non-JSON response",
        ) from exc

    access_token = auth_response.get("access_token")
    if not access_token:
        raise HTTPException(
            status_code=502,
            detail="HaloPSA auth response is missing access_token",
        )

    expires_in = int(auth_response.get("expires_in") or 3600)
    safe_ttl = max(expires_in - 30, 30)
    async with _HALO_TOKEN_LOCK:
        _HALO_TOKEN_CACHE["access_token"] = access_token
        _HALO_TOKEN_CACHE["expires_at"] = time.monotonic() + safe_ttl

    return str(access_token)


async def _execute_halo_sql_report(
    report_url: str,
    sql: str,
    *,
    force_refresh_auth: bool = False,
    use_cache: bool = False,
) -> Any:
    cache_key = f"{report_url}|{sql}"
    if use_cache and _cache_allowed(force_refresh_auth):
        cached = await _read_cache(_HALO_REPORT_CACHE, _HALO_REPORT_CACHE_LOCK, cache_key)
        if cached is not None:
            return cached

    access_token = await halo_auth(force_refresh=force_refresh_auth)
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    payload = _build_halo_sql_payload(sql)

    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            response = await client.post(report_url, headers=headers, json=payload)
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        upstream_detail: Any = exc.response.text
        try:
            upstream_detail = exc.response.json()
        except ValueError:
            pass
        raise HTTPException(
            status_code=exc.response.status_code,
            detail={
                "message": "HaloPSA report request returned an error",
                "upstream": upstream_detail,
            },
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Unable to reach HaloPSA report endpoint: {str(exc)}",
        ) from exc

    try:
        parsed_response: Any = response.json()
    except ValueError:
        parsed_response = {"raw": response.text}

    if use_cache:
        await _write_cache(_HALO_REPORT_CACHE, _HALO_REPORT_CACHE_LOCK, cache_key, parsed_response)

    return parsed_response


async def inventory_count(
    client_name: str,
    *,
    force_refresh_auth: bool = False,
    use_cache: bool = False,
) -> dict[str, Any]:
    resolved_client = _resolve_halo_client(client_name)
    client_contract_url = _get_halo_client_contract_url()
    recurring_invoice_url = _get_halo_recurring_invoice_url()
    cache_key = f"{client_contract_url}|{recurring_invoice_url}|{resolved_client['id']}"
    if use_cache and _cache_allowed(force_refresh_auth):
        cached = await _read_cache(_HALO_INVENTORY_CACHE, _HALO_INVENTORY_CACHE_LOCK, cache_key)
        if cached is not None:
            return cached

    access_token = await halo_auth(force_refresh=force_refresh_auth)
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
    }

    contract_params = {
        "client_id": resolved_client["id"],
        "contract_sub_type": DEFAULT_HALO_CONTRACT_SUB_TYPE,
    }

    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            contract_response = await client.get(client_contract_url, headers=headers, params=contract_params)
            contract_response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        upstream_detail: Any = exc.response.text
        try:
            upstream_detail = exc.response.json()
        except ValueError:
            pass
        raise HTTPException(
            status_code=exc.response.status_code,
            detail={
                "message": "HaloPSA client contract request returned an error",
                "upstream": upstream_detail,
            },
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Unable to reach HaloPSA client contract endpoint: {str(exc)}",
        ) from exc

    try:
        parsed_contract_response: Any = contract_response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="HaloPSA client contract endpoint returned a non-JSON response",
        ) from exc

    contracts = _extract_contracts(parsed_contract_response)
    active_contract_ids = [
        contract.get("id")
        for contract in contracts
        if contract.get("id") is not None
        and _is_truthy(contract.get("started"))
        and not _is_truthy(contract.get("expired"))
    ]
    filtered_contract_ids = {contract_id for contract_id in active_contract_ids}

    invoice_params = {
        "client_ids": str(resolved_client["id"]),
        "end_date": date.today().isoformat(),
        "datesearch": "schedulestartdate",
        "includelines": "true",
    }

    try:
        async with httpx.AsyncClient(timeout=45.0) as client:
            invoice_response = await client.get(recurring_invoice_url, headers=headers, params=invoice_params)
            invoice_response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        upstream_detail: Any = exc.response.text
        try:
            upstream_detail = exc.response.json()
        except ValueError:
            pass
        raise HTTPException(
            status_code=exc.response.status_code,
            detail={
                "message": "HaloPSA recurring invoice request returned an error",
                "upstream": upstream_detail,
            },
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Unable to reach HaloPSA recurring invoice endpoint: {str(exc)}",
        ) from exc

    try:
        parsed_invoice_response: Any = invoice_response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=502,
            detail="HaloPSA recurring invoice endpoint returned a non-JSON response",
        ) from exc

    invoices = [
        invoice
        for invoice in _extract_invoices(parsed_invoice_response)
        if not _is_truthy(invoice.get("disabled"))
    ]
    matching_lines: list[dict[str, Any]] = []
    processed_invoice_ids: list[Any] = []
    total_line_count = 0
    inventory_total = 0.0
    for invoice in invoices:
        if invoice.get("contract_id") not in filtered_contract_ids:
            continue
        processed_invoice_ids.append(invoice.get("id"))
        raw_lines = invoice.get("lines")
        if not isinstance(raw_lines, list):
            continue
        for line in raw_lines:
            if not isinstance(line, dict):
                continue
            total_line_count += 1
            nominal_code = str(line.get("nominal_code") or "").strip()
            if not _is_active_line(line.get("isActive")):
                continue
            if not nominal_code.startswith("AGR-MSPNOC"):
                continue
            inventory_total += _to_float(line.get("qty_order"))
            matching_lines.append(line)

    result = {
        "client_name": str(client_name),
        "halo_client_name": resolved_client["name"],
        "client_id": resolved_client["id"],
        "contract_sub_type": DEFAULT_HALO_CONTRACT_SUB_TYPE,
        "contract_count": len(contracts),
        "active_contract_count": len(active_contract_ids),
        "active_contract_ids": active_contract_ids,
        "invoice_count": len(invoices),
        "matched_invoice_count": len(processed_invoice_ids),
        "processed_invoice_ids": processed_invoice_ids,
        "inventory_count": int(inventory_total) if inventory_total.is_integer() else inventory_total,
        "matched_line_count": len(matching_lines),
        "total_line_count": total_line_count,
        "filters": {
            "invoice_disabled": False,
            "contract_started": True,
            "contract_expired": False,
            "isActive": True,
            "nominal_code_prefix": "AGR-MSPNOC",
            "sum_field": "qty_order",
        },
    }

    if use_cache:
        await _write_cache(_HALO_INVENTORY_CACHE, _HALO_INVENTORY_CACHE_LOCK, cache_key, result)

    return result


async def priority_sla_tickets(
    client_name: str,
    window: DateWindow,
    *,
    force_refresh_auth: bool = False,
    use_cache: bool = False,
) -> Any:
    report_url = _get_halo_report_url()
    sql = _build_priority_sla_sql(client_name, window)
    return await _execute_halo_sql_report(
        report_url,
        sql,
        force_refresh_auth=force_refresh_auth,
        use_cache=use_cache,
    )


async def team_wise_tickets(
    client_name: str,
    window: DateWindow,
    *,
    force_refresh_auth: bool = False,
    use_cache: bool = False,
) -> Any:
    report_url = _get_halo_report_url()
    sql = _build_team_wise_sql(client_name, window)
    return await _execute_halo_sql_report(
        report_url,
        sql,
        force_refresh_auth=force_refresh_auth,
        use_cache=use_cache,
    )


async def backup_ticket(
    client_name: str,
    window: DateWindow,
    *,
    force_refresh_auth: bool = False,
    use_cache: bool = False,
) -> Any:
    report_url = _get_halo_report_url()
    sql = _build_backup_sql(client_name, window)
    return await _execute_halo_sql_report(
        report_url,
        sql,
        force_refresh_auth=force_refresh_auth,
        use_cache=use_cache,
    )


@router.post("/halopsa/inventory-count")
async def fetch_inventory_count(body: HaloInventoryRequest):
    data = await inventory_count(
        body.client_name,
        force_refresh_auth=body.force_refresh_auth,
        use_cache=True,
    )
    return {
        "message": "inventory_count fetched successfully",
        "data": data,
    }


@router.post("/halopsa/priority-sla-tickets")
async def fetch_priority_sla_tickets(body: HaloDashboardRequest):
    resolved = _resolve_windows(
        body.window,
        custom_start_date=body.custom_start_date,
        custom_end_date=body.custom_end_date,
    )
    use_cache = body.window == "30"
    data = await priority_sla_tickets(
        body.client_name,
        resolved,
        force_refresh_auth=body.force_refresh_auth,
        use_cache=use_cache,
    )
    return {
        "message": "priority_sla_tickets fetched successfully",
        "window": {
            "days": resolved.days,
            "current_start": resolved.current_start.isoformat(),
            "current_end": resolved.current_end_inclusive.isoformat(),
            "previous_start": resolved.previous_start.isoformat(),
            "previous_end": resolved.previous_end_inclusive.isoformat(),
        },
        "data": data,
    }


@router.post("/halopsa/team-wise-tickets")
async def fetch_team_wise_tickets(body: HaloDashboardRequest):
    resolved = _resolve_windows(
        body.window,
        custom_start_date=body.custom_start_date,
        custom_end_date=body.custom_end_date,
    )
    use_cache = body.window == "30"
    data = await team_wise_tickets(
        body.client_name,
        resolved,
        force_refresh_auth=body.force_refresh_auth,
        use_cache=use_cache,
    )
    return {
        "message": "team_wise_tickets fetched successfully",
        "window": {
            "days": resolved.days,
            "current_start": resolved.current_start.isoformat(),
            "current_end": resolved.current_end_inclusive.isoformat(),
            "previous_start": resolved.previous_start.isoformat(),
            "previous_end": resolved.previous_end_inclusive.isoformat(),
        },
        "data": data,
    }


@router.post("/halopsa/backup-ticket")
async def fetch_backup_ticket(body: HaloDashboardRequest):
    resolved = _resolve_windows(
        body.window,
        custom_start_date=body.custom_start_date,
        custom_end_date=body.custom_end_date,
    )
    use_cache = body.window == "30"
    data = await backup_ticket(
        body.client_name,
        resolved,
        force_refresh_auth=body.force_refresh_auth,
        use_cache=use_cache,
    )
    return {
        "message": "backup_ticket fetched successfully",
        "window": {
            "days": resolved.days,
            "current_start": resolved.current_start.isoformat(),
            "current_end": resolved.current_end_inclusive.isoformat(),
            "previous_start": resolved.previous_start.isoformat(),
            "previous_end": resolved.previous_end_inclusive.isoformat(),
        },
        "data": data,
    }
