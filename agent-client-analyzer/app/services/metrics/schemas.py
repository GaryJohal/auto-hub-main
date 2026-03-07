from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class MetricDefinitionBase(BaseModel):
    name: str = Field(..., max_length=255)
    description: Optional[str] = None
    unit: Optional[str] = Field(None, max_length=50)
    output_type: str = "scalar"
    default_metric_mode: str = "tool"
    default_processing_config: dict = {}
    default_derivation_config: dict = {}
    default_visualisation_config: dict = {}

class MetricDefinitionCreate(MetricDefinitionBase):
    slug: str = Field(..., max_length=100)
    is_active: bool = True

class MetricDefinitionUpdate(BaseModel):
    name: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = None
    unit: Optional[str] = Field(None, max_length=50)
    output_type: Optional[str] = None
    default_metric_mode: Optional[str] = None
    default_processing_config: Optional[dict] = None
    default_derivation_config: Optional[dict] = None
    default_visualisation_config: Optional[dict] = None
    is_active: Optional[bool] = None
