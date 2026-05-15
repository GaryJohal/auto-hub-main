import requests
from typing import Dict, Any, Optional
from .connector import NableConnector

def _make_api_request(endpoint: str, params: Optional[Dict[str, Any]] = None, method: str = "GET", payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Helper to initialize the connector, get session, and execute request."""
    try:
        connector = NableConnector(
            agent_name="agent-client-analyzer",
            integration_name="nable_ncentral"
        )

        session = connector.get_session()
        base_url = session.base_url
        url = f"{base_url}/{endpoint.lstrip('/')}"

        print(f"Executing N-able Tool Action: {method} {url}")

        if method.upper() == "POST":
            response = session.post(url, params=params, json=payload)
        else:
            response = session.get(url, params=params)

        response.raise_for_status()

        return {
            "success": True,
            "status_code": response.status_code,
            "data": response.json(),
            "error": None
        }

    except requests.exceptions.HTTPError as http_err:
        return {
            "success": False,
            "status_code": http_err.response.status_code,
            "data": None,
            "error": f"HTTP Error: {http_err.response.text}"
        }
    except Exception as e:
        return {
            "success": False,
            "status_code": 500,
            "data": None,
            "error": f"Tool Execution Error: {str(e)}"
        }


# ==============================================================================
# N-ABLE N-CENTRAL ACTION TOOLS
# These functions map directly to `integration_tools.function_name` in DB.
# ==============================================================================

def get_tickets(count: int = 50, ticket_type_id: Optional[int] = None, page_no: int = 1) -> Dict[str, Any]:
    """Retrieves a paginated list of support tickets from N-able N-central."""
    params = {
        "count": count,
        "page_no": page_no,
        "paginate": True
    }
    if ticket_type_id is not None:
        params["tickettype_id"] = ticket_type_id
    return _make_api_request("tickets", params=params)


def get_customers(count: int = 1000, page_no: int = 1) -> Dict[str, Any]:
    """Retrieves a paginated list of customers from N-able N-central."""
    params = {
        "count": count,
        "page_no": page_no,
        "paginate": False
    }
    return _make_api_request("customers", params=params)


def get_clients(count: int = 1000, page_no: int = 1) -> Dict[str, Any]:
    """Retrieves customers from N-able N-central. Used by the client sync pipeline."""
    return get_customers(count=count, page_no=page_no)


def get_users(count: int = 50, page_no: int = 1) -> Dict[str, Any]:
    """Retrieves a paginated list of users from N-able N-central."""
    params = {
        "count": count,
        "page_no": page_no,
        "paginate": True
    }
    return _make_api_request("users", params=params)


def get_customer_by_id(customer_id: int) -> Dict[str, Any]:
    """Retrieves a single customer record by its N-able N-central ID."""
    return _make_api_request(f"customers/{customer_id}")


def get_device_by_id(device_id: int) -> Dict[str, Any]:
    """Retrieves a single device record by its N-able N-central ID."""
    return _make_api_request(f"devices/{device_id}")


def get_ticket_by_id(ticket_id: int) -> Dict[str, Any]:
    """Retrieves a single ticket by its N-able N-central ID."""
    return _make_api_request(f"tickets/{ticket_id}")


def get_ticket_types() -> Dict[str, Any]:
    """Returns the available ticket type definitions from N-able N-central."""
    return _make_api_request("tickettypes")


def get_devices(count: int = 100, page_no: int = 1, customer_id: Optional[int] = None) -> Dict[str, Any]:
    """Retrieves a paginated list of managed devices from N-able N-central. Optionally filter by customer."""
    params: Dict[str, Any] = {
        "count": count,
        "page_no": page_no
    }
    if customer_id is not None:
        params["customer_id"] = customer_id
    return _make_api_request("devices", params=params)


def get_devices_by_customer(customer_id: int, count: int = 100, page_no: int = 1) -> Dict[str, Any]:
    """Retrieves all managed devices belonging to a specific customer."""
    params = {
        "customer_id": customer_id,
        "count": count,
        "page_no": page_no
    }
    return _make_api_request("devices", params=params)


def get_devices_by_ticket(ticket_id: int, count: int = 100, page_no: int = 1) -> Dict[str, Any]:
    """Retrieves devices associated with a specific N-able ticket."""
    params = {
        "ticket_id": ticket_id,
        "count": count,
        "page_no": page_no
    }
    return _make_api_request("devices", params=params)


def search_customers(query: str, count: int = 200, page_no: int = 1) -> Dict[str, Any]:
    """Searches for customers in N-able N-central using a text query string."""
    params = {
        "search": query,
        "count": count,
        "page_no": page_no
    }
    return _make_api_request("customers", params=params)
