from pydantic import BaseModel, Field, model_validator
from typing import Optional

class ToolConfigPayload(BaseModel):
    agent_integration_id: Optional[str] = None
    integration_tool_id: str
    tool_params: dict = {}
    priority: int = 1

class ClientMetricCreate(BaseModel):
    metric_definition_id: str
    is_enabled: bool = True
    target_value: Optional[float] = None
    warning_threshold: Optional[float] = None
    critical_threshold: Optional[float] = None
    sort_order: Optional[int] = None
    metric_mode: Optional[str] = None
    processing_config: Optional[dict] = None
    derivation_config: Optional[dict] = None
    visualisation_config: Optional[dict] = None
    
    # Optional nested tool configuration
    tool_config: Optional[ToolConfigPayload] = None

class ClientMetricUpdate(BaseModel):
    is_enabled: Optional[bool] = None
    target_value: Optional[float] = None
    warning_threshold: Optional[float] = None
    critical_threshold: Optional[float] = None

    metric_mode: Optional[str] = None
    processing_config: Optional[dict] = None
    derivation_config: Optional[dict] = None
    visualisation_config: Optional[dict] = None
    sort_order: Optional[int] = None
    # Optional nested tool configuration (upsert logic if provided)
    tool_config: Optional[ToolConfigPayload] = None
