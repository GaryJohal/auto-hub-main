import requests
from typing import Dict, Any, Optional, List
from .connector import ConnectWiseConnector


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

def get_companies(
    page: int = 1,
    page_size: int = 100,
    conditions: Optional[str] = None,
    order_by: Optional[str] = None,
    fields: Optional[str] = None,
) -> Dict[str, Any]:
    params = {
        "page": page,
        "pageSize": page_size,
        "conditions": conditions,
        "orderBy": order_by,
        "fields": fields,
    }
    return _make_api_request("company/companies", params=params)


def get_company_by_id(company_id: int) -> Dict[str, Any]:
    return _make_api_request(f"company/companies/{company_id}")


def search_companies(
    conditions: str,
    page: int = 1,
    page_size: int = 100,
    order_by: Optional[str] = None,
    fields: Optional[str] = None,
) -> Dict[str, Any]:
    return get_companies(
        page=page,
        page_size=page_size,
        conditions=conditions,
        order_by=order_by,
        fields=fields,
    )


def get_tickets(
    page: int = 1,
    page_size: int = 100,
    conditions: Optional[str] = None,
    order_by: Optional[str] = None,
    fields: Optional[str] = None,
) -> Dict[str, Any]:
    params = {
        "page": page,
        "pageSize": page_size,
        "conditions": conditions,
        "orderBy": order_by,
        "fields": fields,
    }
    return _make_api_request("service/tickets", params=params)


def get_ticket_by_id(ticket_id: int) -> Dict[str, Any]:
    return _make_api_request(f"service/tickets/{ticket_id}")


def search_tickets(
    conditions: str,
    page: int = 1,
    page_size: int = 100,
    order_by: Optional[str] = None,
    fields: Optional[str] = None,
) -> Dict[str, Any]:
    return get_tickets(
        page=page,
        page_size=page_size,
        conditions=conditions,
        order_by=order_by,
        fields=fields,
    )


def search_tickets_post(
    conditions: str,
    page: int = 1,
    page_size: int = 100,
    order_by: Optional[str] = None,
    fields: Optional[str] = None,
    child_conditions: Optional[str] = None,
    custom_field_conditions: Optional[str] = None,
) -> Dict[str, Any]:
    payload = _clean_dict({
        "conditions": conditions,
        "orderBy": order_by,
        "fields": fields,
        "childConditions": child_conditions,
        "customFieldConditions": custom_field_conditions,
    })
    params = {
        "page": page,
        "pageSize": page_size,
    }
    return _make_api_request("service/tickets/search", method="POST", params=params, payload=payload)


def get_members(
    page: int = 1,
    page_size: int = 100,
    conditions: Optional[str] = None,
    order_by: Optional[str] = None,
    fields: Optional[str] = None,
) -> Dict[str, Any]:
    params = {
        "page": page,
        "pageSize": page_size,
        "conditions": conditions,
        "orderBy": order_by,
        "fields": fields,
    }
    return _make_api_request("system/members", params=params)


def get_service_boards(
    page: int = 1,
    page_size: int = 100,
    conditions: Optional[str] = None,
    order_by: Optional[str] = None,
    fields: Optional[str] = None,
) -> Dict[str, Any]:
    params = {
        "page": page,
        "pageSize": page_size,
        "conditions": conditions,
        "orderBy": order_by,
        "fields": fields,
    }
    return _make_api_request("service/boards", params=params)


def get_ticket_notes(ticket_id: int, page: int = 1, page_size: int = 100) -> Dict[str, Any]:
    params = {
        "page": page,
        "pageSize": page_size,
    }
    return _make_api_request(f"service/tickets/{ticket_id}/notes", params=params)


def get_ticket_time_entries(ticket_id: int, page: int = 1, page_size: int = 100) -> Dict[str, Any]:
    params = {
        "page": page,
        "pageSize": page_size,
    }
    return _make_api_request(f"service/tickets/{ticket_id}/timeentries", params=params)


def get_client_profitability_data(
    company_id: int,
    page_size: int = 1000,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict[str, Any]:
    conditions_parts: List[str] = [f'company/id = {company_id}']
    if start_date:
        conditions_parts.append(f'lastUpdated >= [{start_date}]')
    if end_date:
        conditions_parts.append(f'lastUpdated <= [{end_date}]')
    conditions = " AND ".join(conditions_parts)

    tickets_res = get_tickets(
        page=1,
        page_size=page_size,
        conditions=conditions,
        fields="id,summary,company/id,company/name,budgetHours,actualHours,closedFlag,lastUpdated,status/name,board/name,type/name,subType/name,item/name"
    )

    company_res = get_company_by_id(company_id)

    return {
        "success": tickets_res.get("success", False) and company_res.get("success", False),
        "status_code": tickets_res.get("status_code", 200),
        "data": {
            "company": company_res.get("data"),
            "tickets": tickets_res.get("data", []),
        },
        "error": tickets_res.get("error") or company_res.get("error"),
    }

def get_custom_data(agent_name: str, endpoint: str, params: dict = None):
    """
    Generic GET tool for ConnectWise endpoints.

    Args:
        agent_name: Agent name used to fetch stored ConnectWise credentials
        endpoint: Relative ConnectWise endpoint, for example:
                  "/company/companies"
                  "/service/tickets"
                  "/system/members"
        params: Optional query parameters, for example:
                {
                    "conditions": 'summary like "test"',
                    "page": 1,
                    "pageSize": 25
                }

    Returns:
        dict: Standard success/error response
    """
    try:
        from integrations.connectwise.connector import ConnectWiseConnector

        connector = ConnectWiseConnector(agent_name=agent_name)

        result = connector.get(
            endpoint=endpoint,
            params=params or {}
        )

        return {
            "status": "success",
            "integration": "connectwise",
            "endpoint": endpoint,
            "params": params or {},
            "data": result
        }

    except Exception as e:
        return {
            "status": "error",
            "integration": "connectwise",
            "endpoint": endpoint,
            "message": str(e)
        }

def get_ticket_drivers_data(
    company_id: int,
    page_size: int = 1000,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> Dict[str, Any]:
    conditions_parts: List[str] = [f'company/id = {company_id}']
    if start_date:
        conditions_parts.append(f'lastUpdated >= [{start_date}]')
    if end_date:
        conditions_parts.append(f'lastUpdated <= [{end_date}]')

    conditions = " AND ".join(conditions_parts)

    return get_tickets(
        page=1,
        page_size=page_size,
        conditions=conditions,
        fields="id,summary,company/id,company/name,board/name,status/name,priority/name,severity/name,impact/name,type/name,subType/name,item/name,owner/identifier,lastUpdated,closedFlag,actualHours,budgetHours"
    )