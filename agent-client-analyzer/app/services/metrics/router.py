from fastapi import APIRouter
from .schemas import MetricDefinitionCreate, MetricDefinitionUpdate
from .service import list_metrics, create_metric, get_metric, update_metric, delete_metric

router = APIRouter(prefix="/metric-definitions", tags=["Metric Definitions"])

@router.get("/")
def get_all_metrics():
    return list_metrics()

@router.post("/", status_code=201)
def post_metric(payload: MetricDefinitionCreate):
    return create_metric(payload)

@router.get("/{metric_id}/")
def get_one_metric(metric_id: str):
    return get_metric(metric_id)

@router.patch("/{metric_id}/")
def patch_metric(metric_id: str, payload: MetricDefinitionUpdate):
    return update_metric(metric_id, payload)

@router.delete("/{metric_id}/", status_code=204)
def remove_metric(metric_id: str):
    delete_metric(metric_id)
    return None
