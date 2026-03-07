from fastapi import APIRouter
from .schemas import ClientMetricCreate, ClientMetricUpdate
from .service import (
    list_client_metrics, add_client_metric,
    get_client_metric, update_client_metric, remove_client_metric
)

router = APIRouter(prefix="/clients/{client_id}/metrics", tags=["Client Metrics"])

@router.get("/")
def get_metrics(client_id: str):
    return list_client_metrics(client_id)

@router.post("/", status_code=201)
def post_metric(client_id: str, payload: ClientMetricCreate):
    return add_client_metric(client_id, payload)

@router.get("/{metric_id}/")
def get_one(client_id: str, metric_id: str):
    return get_client_metric(client_id, metric_id)

@router.patch("/{metric_id}/")
def patch_metric(client_id: str, metric_id: str, payload: ClientMetricUpdate):
    return update_client_metric(client_id, metric_id, payload)

@router.delete("/{metric_id}/", status_code=204)
def delete_metric(client_id: str, metric_id: str):
    remove_client_metric(client_id, metric_id)
    return None
