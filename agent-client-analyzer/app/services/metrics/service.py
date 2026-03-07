from fastapi import HTTPException
from .db import (
    fetch_all_metrics, 
    fetch_metric_by_id, 
    insert_metric, 
    update_metric_record, 
    soft_delete_metric
)
import psycopg2

def list_metrics():
    return fetch_all_metrics()

def get_metric(metric_id: str):
    metric = fetch_metric_by_id(metric_id)
    if not metric:
        raise HTTPException(status_code=404, detail="Metric not found")
    return metric

def create_metric(payload):
    try:
        return insert_metric(payload)
    except psycopg2.errors.UniqueViolation:
        raise HTTPException(status_code=400, detail="Metric with this name or slug already exists")

def update_metric(metric_id: str, payload):
    metric = get_metric(metric_id)
    if metric["is_system"]:
        raise HTTPException(status_code=403, detail="Cannot modify a system metric")
    
    try:
        return update_metric_record(metric_id, payload)
    except psycopg2.errors.UniqueViolation:
        raise HTTPException(status_code=400, detail="Metric name conflicts with another")

def delete_metric(metric_id: str):
    metric = get_metric(metric_id)
    if metric["is_system"]:
        raise HTTPException(status_code=403, detail="Cannot delete a system metric")
        
    try:
        soft_delete_metric(metric_id)
        return {"success": True, "message": "Metric deleted"}
    except psycopg2.errors.ForeignKeyViolation:
         raise HTTPException(status_code=409, detail="Cannot delete metric because it is currently assigned to clients.")
