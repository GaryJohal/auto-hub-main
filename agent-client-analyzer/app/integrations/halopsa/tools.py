import requests
from typing import Dict, Any, List, Optional
from .connector import HaloPSAConnector

def _make_api_request(endpoint: str, params: Optional[Dict[str, Any]] = None, method: str = "GET", payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Helper to initialize the connector, get session, and execute request."""
    try:
        # Initialize connector for agent-client-analyzer agent using halo-psa integration
        connector = HaloPSAConnector(
            agent_name="agent-client-analyzer", 
            integration_name="halo-psa"
        )
        
        # Get authenticated session and resource server base URL
        session = connector.get_session()
        base_url = session.base_url
        
        # Full URL
        url = f"{base_url}/{endpoint.lstrip('/')}"
        
        print(f"Executing HaloPSA Tool Action: {method} {url}")
        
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
# HALO PSA ACTION TOOLS
# These functions map directly to `integration_tools.function_name` in DB.
# ==============================================================================

def get_tickets(count: int = 50, ticket_type_id: Optional[int] = None, page_no: int = 1) -> Dict[str, Any]:
    """
    Retrieves a list of support tickets.
    """
    params = {
        "count": count,
        "page_no": page_no,
        "paginate": True
    }
    
    if ticket_type_id is not None:
        params["tickettype_id"] = ticket_type_id
        
    return _make_api_request("Tickets", params=params)

def get_clients_from_sql(sql_query: str) -> Dict[str, Any]:
    """
    Retrieves clients using a raw SQL statement via HaloPSA's report engine.
    Ensures that the output matches the expected format (id, name, etc.).
    """
    res = execute_report_sql(sql_query)
    if not res.get("success"):
        return res
        
    # The UI and import logic expect at least 'id' and 'name'
    # The execute_report_sql returns an array of dicts mimicking the database columns.
    return {
        "success": True,
        "status_code": res.get("status_code", 200),
        "data": res.get("data", []),
        "error": None
    }


def get_clients(count: int = 1000, page_no: int = 1, **kwargs) -> Dict[str, Any]:
    """
    Retrieves a list of clients in HaloPSA.
    Accepts arbitrary filter overrides via kwargs.
    If 'sql_query' is provided, delegates to raw SQL extraction instead.
    """
    sql_query = kwargs.pop("sql_query", None)
    if sql_query and str(sql_query).strip():
        return get_clients_from_sql(sql_query)
        
    params = {
        "count": count,
        "page_no": page_no,
        "paginate": False
    }
    
    # Merge any dynamically passed filters from UI
    if kwargs:
        for k, v in kwargs.items():
            if v is not None and str(v).strip() != "":
                params[k] = v
                
    return _make_api_request("Client", params=params)

def get_users(count: int = 50, page_no: int = 1) -> Dict[str, Any]:
    """
    Retrieves a list of agents/users in HaloPSA.
    """
    params = {
        "count": count,
        "page_no": page_no,
        "paginate": True
    }
    return _make_api_request("Agent", params=params)

# ==============================================================================
# ENHANCED ANALYTICS DATA EXTRACTORS 
# These tools fetch the raw ingredients the AI needs to calculate complex metrics.
# ==============================================================================

def get_client_profitability_data(client_id: int, **kwargs) -> Dict[str, Any]:
    """
    Retrieves all revenue (Invoices) and labor costs (Actions/Time Logged) 
    for a client within a specific date range. The AI uses this to calculate GP and Profitability.
    Dates are globally injected by the report engine.
    """
    start_date = kwargs.get("start_date")
    end_date = kwargs.get("end_date")
    
    invoices_res = _make_api_request("Invoice", params={
        "client_id": client_id,
        "start_date": start_date,
        "end_date": end_date,
        "count": 1000
    })
    
    actions_res = _make_api_request("Actions", params={
        "client_id": client_id,
        "start_date": start_date,
        "end_date": end_date,
        "count": 1000
    })
    
    return {
        "success": True,
        "data": {
            "invoices": invoices_res.get("data", []) if invoices_res.get("success") else [],
            "labor_actions": actions_res.get("data", []) if actions_res.get("success") else [],
            "errors": {
                "invoices_err": invoices_res.get("error"),
                "actions_err": actions_res.get("error")
            }
        }
    }


def get_ticket_drivers_data(client_id: int, **kwargs) -> Dict[str, Any]:
    """
    Retrieves Tickets with their categories, resolution codes, and time logged.
    The AI uses this to identify highest ticket drivers and scopes of improvement.
    """
    start_date = kwargs.get("start_date")
    end_date = kwargs.get("end_date")
    
    tickets_res = _make_api_request("Tickets", params={
        "client_id": client_id,
        "start_date": start_date,
        "end_date": end_date,
        "count": 1000,
        "advanced_search": True # Ensures custom fields / categories are fully populated
    })
    
    return {
        "success": tickets_res.get("success", False),
        "status_code": tickets_res.get("status_code", 500),
        "data": {
            "tickets": tickets_res.get("data", [])
        },
        "error": tickets_res.get("error")
    }


def get_opportunities_pipeline_data(client_id: int) -> Dict[str, Any]:
    """
    Retrieves Open Opportunities and Quotes for a client.
    The AI uses this to analyze the Scope of Opportunities pipeline.
    """
    opps_res = _make_api_request("Opportunity", params={
        "client_id": client_id,
        "open_only": True,
        "count": 100
    })
    
    quotes_res = _make_api_request("Quote", params={
        "client_id": client_id,
        "status": "open",
        "count": 100
    })
    
    return {
        "success": True,
        "data": {
            "opportunities": opps_res.get("data", []) if opps_res.get("success") else [],
            "quotes": quotes_res.get("data", []) if quotes_res.get("success") else [],
            "errors": {
                "opps_err": opps_res.get("error"),
                "quotes_err": quotes_res.get("error")
            }
        }
    }

def execute_report_sql(sql_query: str) -> Dict[str, Any]:
    """
    Executes a custom SQL query via the HaloPSA Report endpoint.
    Handles Halo's 200 OK wrapper around SQL syntax errors.
    """
    payload = [{
        "sql": sql_query,
        "_loadreportonly": True
    }]
    
    try:
        response = _make_api_request("Report", method="POST", payload=payload)
        
        # If the HTTP request itself failed, return it directly
        if not response.get("success"):
            return response
            
        data = response.get("data", {})
        
        # Depending on Halo version, the payload might be wrapped in a 'report' key
        report_data = data.get("report", data) if isinstance(data, dict) else data
        
        # Halo returns 200 but loaded=False if the SQL is invalid
        if not report_data.get("loaded", False):
            error_msg = report_data.get("errormessage", "Unknown SQL error or failed to load report.")
            return {
                "success": False,
                "status_code": 400,
                "data": None,
                "error": f"HaloPSA SQL Error: {error_msg}"
            }
            
        # Return cleanly extracted rows
        return {
            "success": True,
            "status_code": response.get("status_code", 200),
            "data": report_data.get("rows", []),
            "error": None
        }
        
    except Exception as e:
        return {
            "success": False,
            "status_code": 500,
            "data": None,
            "error": f"Report execution parsing failed: {str(e)}"
        }
