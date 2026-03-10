import requests
from typing import Dict, Any, Optional, List
from .connector import ConnectWiseConnector
from .util import flatten

from datetime import datetime

DEFAULT_AGENT_NAME = "agent-client-analyzer"
DEFAULT_INTEGRATION_NAME = "connectwise"


def _clean_dict(values: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    cleaned: Dict[str, Any] = {}
    for key, value in (values or {}).items():
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        cleaned[key] = value
    return cleaned


def _build_invoice_conditions(
    company_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    agreement_only: bool = False,
) -> str:
    """
    Builds the conditions string for /finance/invoices queries.

    Date strings should be provided in YYYY-MM-DD format; this helper
    will append the required ConnectWise timestamp suffixes automatically.

    Examples produced:
        company/id=4
        date>=[2025-01-01T00:00:00Z] and date<=[2025-03-31T23:59:59Z]
        company/id=4 and applyToType="Agreement" and date>=[...] and date<=[...]
    """
    parts: List[str] = []

    if company_id is not None:
        parts.append(f"company/id={company_id}")

    if agreement_only:
        parts.append('applyToType="Agreement"')

    if start_date:
        # Accept bare dates (YYYY-MM-DD) and full timestamps alike
        ts_start = start_date if "T" in start_date else f"{start_date}T00:00:00Z"
        parts.append(f"date>=[{ts_start}]")

    if end_date:
        ts_end = end_date if "T" in end_date else f"{end_date}T23:59:59Z"
        parts.append(f"date<=[{ts_end}]")

    return " and ".join(parts)


def _make_api_request(
    endpoint: str,
    params: Optional[Dict[str, Any]] = None,
    method: str = "GET",
    payload: Optional[Dict[str, Any]] = None,
    agent_name: str = DEFAULT_AGENT_NAME,
    integration_name: str = DEFAULT_INTEGRATION_NAME,
) -> Dict[str, Any]:
    try:
        connector = ConnectWiseConnector(
            agent_name=agent_name,
            integration_name=integration_name,
        )
        session = connector.get_session()
        url = f"{session.base_url}/{endpoint.lstrip('/')}"

        print(f"Executing ConnectWise tool action: {method.upper()} {url}")

        method_upper = method.upper()
        request_kwargs: Dict[str, Any] = {}

        cleaned_params = _clean_dict(params)
        if cleaned_params:
            request_kwargs["params"] = cleaned_params

        if payload is not None:
            request_kwargs["json"] = payload

        if method_upper == "POST":
            response = session.post(url, **request_kwargs)
        elif method_upper == "PATCH":
            response = session.patch(url, **request_kwargs)
        elif method_upper == "PUT":
            response = session.put(url, **request_kwargs)
        elif method_upper == "DELETE":
            response = session.delete(url, **request_kwargs)
        else:
            response = session.get(url, **request_kwargs)

        response.raise_for_status()

        if response.text and response.text.strip():
            try:
                data = response.json()
            except ValueError:
                data = response.text
        else:
            data = None

        return {
            "success": True,
            "status_code": response.status_code,
            "data": data,
            "error": None,
        }

    except requests.exceptions.HTTPError as http_err:
        status_code = http_err.response.status_code if http_err.response is not None else 500
        body = http_err.response.text if http_err.response is not None else str(http_err)
        return {
            "success": False,
            "status_code": status_code,
            "data": None,
            "error": f"HTTP Error: {body}",
        }
    except Exception as exc:
        return {
            "success": False,
            "status_code": 500,
            "data": None,
            "error": f"Tool Execution Error: {exc}",
        }


# ==============================================================================
# CONNECTWISE TOOLS
# These should map to integration_tools.function_name in your DB.
# ==============================================================================

# ------------------------------------------------------------------------------
# Company / Client tools
# ------------------------------------------------------------------------------

def get_companies(
    page: int = 1,
    page_size: int = 100,
    conditions: Optional[str] = None,
    order_by: Optional[str] = None,
    fields: Optional[str] = None,
) -> Dict[str, Any]:
    """Return a paginated list of companies."""
    params = {
        "page": page,
        "pageSize": page_size,
        "conditions": conditions,
        "orderBy": order_by,
        "fields": fields,
    }
    return _make_api_request("company/companies", params=params)


def get_company_by_id(company_id: int) -> Dict[str, Any]:
    """Return a single company record by its numeric ID."""
    return _make_api_request(f"company/companies/{company_id}")


def search_companies(
    conditions: str,
    page: int = 1,
    page_size: int = 100,
    order_by: Optional[str] = None,
    fields: Optional[str] = None,
) -> Dict[str, Any]:
    """Search companies using a ConnectWise conditions string."""
    return get_companies(
        page=page,
        page_size=page_size,
        conditions=conditions,
        order_by=order_by,
        fields=fields,
    )


# ------------------------------------------------------------------------------
# Invoice tools
# ------------------------------------------------------------------------------

def get_invoices(
    page: int = 1,
    page_size: int = 100,
    conditions: Optional[str] = None,
    order_by: Optional[str] = None,
    fields: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Return a paginated list of invoices.

    Pass a raw ``conditions`` string if you need full control, or use one of
    the higher-level helpers below that build the conditions for you.
    """
    params = {
        "page": page,
        "pageSize": page_size,
        "conditions": conditions,
        "orderBy": order_by,
        "fields": fields,
    }
    return _make_api_request("finance/invoices", params=params)


def get_invoice_by_id(invoice_id: int) -> Dict[str, Any]:
    """Return a single invoice by its numeric ID."""
    return _make_api_request(f"finance/invoices/{invoice_id}")


def get_invoices_by_company(
    company_id: int,
    page: int = 1,
    page_size: int = 100,
    order_by: Optional[str] = None,
    fields: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Return all invoices for a specific client/company.

    Equivalent to: /finance/invoices?conditions=company/id=<companyId>
    """
    conditions = _build_invoice_conditions(company_id=company_id)
    return get_invoices(
        page=page,
        page_size=page_size,
        conditions=conditions,
        order_by=order_by,
        fields=fields,
    )


def get_invoices_by_date_range(
    start_date: str,
    end_date: str,
    page: int = 1,
    page_size: int = 100,
    order_by: Optional[str] = None,
    fields: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Return all invoices within a date range.

    ``start_date`` / ``end_date`` accept YYYY-MM-DD or full ISO timestamps.

    Equivalent to:
        /finance/invoices?conditions=date>=[<start>] and date<=[<end>]
    """
    conditions = _build_invoice_conditions(start_date=start_date, end_date=end_date)
    return get_invoices(
        page=page,
        page_size=page_size,
        conditions=conditions,
        order_by=order_by,
        fields=fields,
    )


def get_invoices_by_company_and_date_range(
    company_id: int,
    start_date: str,
    end_date: str,
    page: int = 1,
    page_size: int = 100,
    order_by: Optional[str] = None,
    fields: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Return invoices for a specific client within a date range.

    Equivalent to:
        /finance/invoices?conditions=company/id=<id> and date>=[...] and date<=[...]
    """
    conditions = _build_invoice_conditions(
        company_id=company_id,
        start_date=start_date,
        end_date=end_date,
    )
    return get_invoices(
        page=page,
        page_size=page_size,
        conditions=conditions,
        order_by=order_by,
        fields=fields,
    )


def get_agreement_invoices(
    company_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    page: int = 1,
    page_size: int = 100,
    order_by: Optional[str] = None,
    fields: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Return agreement-linked invoices, optionally filtered by client and/or date range.

    All parameters are optional — omit any you don't need:
      - company_id only  → all agreement invoices for that client
      - date range only  → all agreement invoices in that period
      - both             → agreement invoices for client within period

    Equivalent to:
        /finance/invoices?conditions=applyToType="Agreement" [and company/id=... and date>=[...] ...]
    """
    conditions = _build_invoice_conditions(
        company_id=company_id,
        start_date=start_date,
        end_date=end_date,
        agreement_only=True,
    )
    return get_invoices(
        page=page,
        page_size=page_size,
        conditions=conditions,
        order_by=order_by,
        fields=fields,
    )


def get_client_invoice_data(
    company_id: int,
    start_date: str,
    end_date: str,
    agreement_only: bool = False,
    page_size: int = 1000,
) -> Dict[str, Any]:
    """
    Composite helper — fetches both the company record and its invoices in
    one call, mirroring the old ``get_client_profitability_data`` pattern.

    Args:
        company_id:      ConnectWise company/id.
        start_date:      Period start (YYYY-MM-DD or full ISO timestamp).
        end_date:        Period end   (YYYY-MM-DD or full ISO timestamp).
        agreement_only:  When True, restrict to applyToType="Agreement" invoices.
        page_size:       Max invoices to return in a single page (default 1000).

    Returns a unified dict with ``company`` and ``invoices`` keys.
    """
    conditions = _build_invoice_conditions(
        company_id=company_id,
        start_date=start_date,
        end_date=end_date,
        agreement_only=agreement_only,
    )

    invoices_res = get_invoices(
        page=1,
        page_size=page_size,
        conditions=conditions,
        fields=(
            "id,invoiceNumber,company/id,company/name,date,dueDate,"
            "invoiceTotal,balance,status,applyToType,agreement/name"
        ),
    )

    company_res = get_company_by_id(company_id)

    return {
        "success": invoices_res.get("success", False) and company_res.get("success", False),
        "status_code": invoices_res.get("status_code", 200),
        "data": {
            "company": company_res.get("data"),
            "invoices": invoices_res.get("data", []),
        },
        "error": invoices_res.get("error") or company_res.get("error"),
    }


# ------------------------------------------------------------------------------
# Generic / escape-hatch tool
# ------------------------------------------------------------------------------

def get_custom_data(agent_name: str, endpoint: str, params: dict = None) -> Dict[str, Any]:
    """
    Generic GET tool for any ConnectWise endpoint.

    Args:
        agent_name: Agent name used to resolve stored ConnectWise credentials.
        endpoint:   Relative endpoint path, e.g. ``/finance/invoices``.
        params:     Optional query parameters, e.g.::

                        {
                            "conditions": 'company/id=4 and applyToType="Agreement"',
                            "page": 1,
                            "pageSize": 25,
                        }

    Returns:
        Standard success/error response with a flattened ``data`` payload.
    """
    try:
        from integrations.connectwise.connector import ConnectWiseConnector

        connector = ConnectWiseConnector(agent_name=agent_name)
        result = connector.get(endpoint=endpoint, params=params or {})
        flattened = flatten(result)

        return {
            "status": "success",
            "integration": "connectwise",
            "endpoint": endpoint,
            "params": params or {},
            "data": flattened,
        }

    except Exception as e:
        return {
            "status": "error",
            "integration": "connectwise",
            "endpoint": endpoint,
            "message": str(e),
        }

def get_agreement_revenue_for_period(
    company_id: int,
    start_date: str,
    end_date: str,
) -> Dict[str, Any]:
    """
    Calculate prorated revenue for a company across all ACTIVE agreements
    using the latest invoice for each agreement.

    Revenue logic:
        latest_invoice_total / 30 = per-day revenue
        per-day revenue * requested_days = revenue for period

    Args:
        company_id: ConnectWise company ID
        start_date: YYYY-MM-DD
        end_date:   YYYY-MM-DD

    Returns:
        Total revenue plus per-agreement breakdown.
    """

    try:
        # -----------------------------------------------------
        # Step 1: Calculate requested day range
        # -----------------------------------------------------
        start = datetime.fromisoformat(start_date)
        end = datetime.fromisoformat(end_date)
        requested_days = (end - start).days + 1

        # -----------------------------------------------------
        # Step 2: Fetch agreements for company
        # -----------------------------------------------------
        agreements_res = _make_api_request(
            f"finance/agreements",
            params={
                "conditions": f"company/id={company_id}"
            }
        )

        if not agreements_res["success"]:
            return agreements_res

        agreements = agreements_res.get("data") or []

        # -----------------------------------------------------
        # Step 3: Filter active agreements
        # -----------------------------------------------------
        active_agreements = []

        for a in agreements:
            cancelled = a.get("cancelledFlag", False)
            end_date_val = a.get("endDate")

            if cancelled:
                continue

            if end_date_val:
                try:
                    agreement_end = datetime.fromisoformat(end_date_val.replace("Z", ""))
                    if agreement_end < datetime.utcnow():
                        continue
                except Exception:
                    pass

            active_agreements.append(a)

        # -----------------------------------------------------
        # Step 4: Fetch latest invoice per agreement
        # -----------------------------------------------------
        agreement_breakdown = []
        total_revenue = 0.0

        for agreement in active_agreements:
            ag_id = agreement.get("id")
            if not ag_id == 2808:
                continue
            
            agreement_id = agreement.get("id")

            conditions = (
                f'applyToType="Agreement" and applyToId={agreement_id}'
            )

            invoice_res = get_invoices(
                page=1,
                page_size=1,
                conditions=conditions,
                order_by="date desc",
                fields="id,total,date,agreement/name",
            )

            if not invoice_res.get("success"):
                continue

            invoices = invoice_res.get("data") or []

            if not invoices:
                continue

            invoice = invoices[0]

            invoice_total = invoice.get("total", 0)

            # assume 30-day billing cycle
            per_day_revenue = invoice_total / 30

            revenue_for_period = per_day_revenue * requested_days

            total_revenue += revenue_for_period

            agreement_breakdown.append(
                {
                    "agreement_id": agreement_id,
                    "agreement_name": agreement.get("name"),
                    "invoice_id": invoice.get("id"),
                    "invoice_total": invoice_total,
                    "per_day_revenue": per_day_revenue,
                    "revenue_for_period": revenue_for_period,
                }
            )

        return {
                "company_id": company_id,
                "start_date": start_date,
                "end_date": end_date,
                "requested_days": requested_days,
                "total_revenue": total_revenue,
                "agreements": agreement_breakdown,
        }

    except Exception as exc:
        return {
            "success": False,
            "status_code": 500,
            "data": None,
            "error": f"Revenue calculation error: {exc}",
        }