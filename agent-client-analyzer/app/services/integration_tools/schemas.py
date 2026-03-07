from pydantic import BaseModel, Field, field_validator
from typing import Optional
import jsonschema

class IntegrationToolCreate(BaseModel):
    integration_source_id: str
    function_name: str
    display_name: str
    description: Optional[str] = None
    params_schema: dict = {}

    @field_validator("params_schema")
    @classmethod
    def validate_json_schema(cls, v):
        try:
            jsonschema.Draft7Validator.check_schema(v)
        except jsonschema.SchemaError as e:
            raise ValueError(f"Invalid JSON Schema: {e.message}")
        return v

class IntegrationToolUpdate(BaseModel):
    display_name: Optional[str] = None
    description: Optional[str] = None
    params_schema: Optional[dict] = None
    is_active: Optional[bool] = None

    @field_validator("params_schema")
    @classmethod
    def validate_json_schema(cls, v):
        if v is not None:
            try:
                jsonschema.Draft7Validator.check_schema(v)
            except jsonschema.SchemaError as e:
                raise ValueError(f"Invalid JSON Schema: {e.message}")
        return v
