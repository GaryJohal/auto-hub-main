from fastapi import HTTPException
from .db import (
    fetch_client_metrics,
    fetch_client_metric_by_id,
    insert_client_metric_with_tool,
    update_client_metric_with_tool,
    delete_client_metric_record
)
from app.services.metrics.service import get_metric

def list_client_metrics(client_id: str):
    return fetch_client_metrics(client_id)

def add_client_metric(client_id: str, payload):
    # Verify the global metric definition exists
    get_metric(payload.metric_definition_id)
    
    # Optional: If payload.tool_config is present, we could dynamically validate 
    # the tool_params against the tool schema here before inserting. 
    # We will enforce DB insertion here.
    try:
        return insert_client_metric_with_tool(client_id, payload)
    except Exception as e:
        if "uq_client_metric" in str(e):
            raise HTTPException(status_code=400, detail="This metric is already assigned to this client.")
        raise HTTPException(status_code=500, detail=str(e))

def get_client_metric(client_id: str, metric_id: str):
    metric = fetch_client_metric_by_id(client_id, metric_id)
    if not metric:
        raise HTTPException(status_code=404, detail="Client metric not found")
    return metric

def update_client_metric(client_id: str, metric_id: str, payload):
    get_client_metric(client_id, metric_id)
    return update_client_metric_with_tool(client_id, metric_id, payload)

def remove_client_metric(client_id: str, metric_id: str):
    get_client_metric(client_id, metric_id)
    delete_client_metric_record(client_id, metric_id)
    return {"success": True, "message": "Client metric and associated tool configs removed."}
