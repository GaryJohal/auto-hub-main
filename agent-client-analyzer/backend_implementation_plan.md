# Client Analyzer Agent — Backend Implementation Plan

## Context

The database schema has the following tables. All UUIDs are `gen_random_uuid()`. All foreign keys to existing tables (`agent_integrations`, `integration_definitions`, `integration_credentials`) use `INTEGER` PKs.

| Table | PK type | Notes |
|---|---|---|
| `integration_sources` | UUID | References `integration_definitions.id` (INTEGER) |
| `integration_tools` | UUID | References `integration_sources.id` (UUID) |
| `clients` | UUID | References `agent_integrations.id` (INTEGER), `integration_sources.id` (UUID) |
| `metric_definitions` | UUID | System-seeded + user-created |
| `client_metrics` | UUID | References `clients.id`, `metric_definitions.id` |
| `client_metric_tool_configs` | UUID | References `client_metrics.id`, `agent_integrations.id` (INTEGER), `integration_tools.id` |
| `report_runs` | UUID | References `clients.id` |
| `report_run_results` | UUID | References `report_runs.id`, `client_metrics.id`, `client_metric_tool_configs.id` |

---

## 1. Integration Sources

These rows are seeded via migration. The API is read-only.

### Endpoints

```
GET  /integration-sources/
GET  /integration-sources/{id}/
GET  /integration-sources/{id}/tools/
```

### Router

```python
# services/integration_sources/router.py

from fastapi import APIRouter
from .service import list_sources, get_source, list_tools_for_source

router = APIRouter(prefix="/integration-sources", tags=["Integration Sources"])

@router.get("/")
async def get_all_sources():
    return await list_sources()

@router.get("/{source_id}/")
async def get_one_source(source_id: str):
    return await get_source(source_id)

@router.get("/{source_id}/tools/")
async def get_source_tools(source_id: str):
    return await list_tools_for_source(source_id)
```

### Service

```python
# services/integration_sources/service.py

from .db import (
    fetch_all_sources,
    fetch_source_by_id,
    fetch_tools_by_source_id,
)
from fastapi import HTTPException

async def list_sources():
    return await fetch_all_sources()

async def get_source(source_id: str):
    source = await fetch_source_by_id(source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Integration source not found")
    return source

async def list_tools_for_source(source_id: str):
    await get_source(source_id)  # validates existence
    return await fetch_tools_by_source_id(source_id)
```

### DB Queries

```python
# services/integration_sources/db.py

from utils.db import get_db

async def fetch_all_sources():
    async with get_db() as conn:
        return await conn.fetch("""
            SELECT s.id, s.integration_path, s.can_sync_clients, s.is_active,
                   d.name, d.display_name, d.logo_url
            FROM integration_sources s
            JOIN integration_definitions d ON d.id = s.integration_definition_id
            WHERE s.is_active = true
            ORDER BY d.display_name
        """)

async def fetch_source_by_id(source_id: str):
    async with get_db() as conn:
        return await conn.fetchrow("""
            SELECT s.id, s.integration_path, s.can_sync_clients, s.is_active,
                   d.name, d.display_name, d.logo_url
            FROM integration_sources s
            JOIN integration_definitions d ON d.id = s.integration_definition_id
            WHERE s.id = $1
        """, source_id)

async def fetch_tools_by_source_id(source_id: str):
    async with get_db() as conn:
        return await conn.fetch("""
            SELECT id, function_name, display_name, description, params_schema, is_active
            FROM integration_tools
            WHERE integration_source_id = $1 AND is_active = true
            ORDER BY display_name
        """, source_id)
```

---

## 2. Integration Tools

Tools map directly to functions inside `integrations/<slug>/tools.py`. They are seeded per integration but can be managed via API.

### Endpoints

```
GET    /integration-tools/
POST   /integration-tools/
GET    /integration-tools/{id}/
PATCH  /integration-tools/{id}/
DELETE /integration-tools/{id}/
```

### Schemas

```python
# services/integration_tools/schemas.py

from pydantic import BaseModel, field_validator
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
```

### Router

```python
# services/integration_tools/router.py

from fastapi import APIRouter, Query
from .schemas import IntegrationToolCreate, IntegrationToolUpdate
from .service import (
    list_tools, create_tool, get_tool,
    update_tool, delete_tool
)

router = APIRouter(prefix="/integration-tools", tags=["Integration Tools"])

@router.get("/")
async def get_tools(source_id: Optional[str] = Query(None)):
    return await list_tools(source_id=source_id)

@router.post("/", status_code=201)
async def post_tool(payload: IntegrationToolCreate):
    return await create_tool(payload)

@router.get("/{tool_id}/")
async def get_one_tool(tool_id: str):
    return await get_tool(tool_id)

@router.patch("/{tool_id}/")
async def patch_tool(tool_id: str, payload: IntegrationToolUpdate):
    return await update_tool(tool_id, payload)

@router.delete("/{tool_id}/", status_code=204)
async def remove_tool(tool_id: str):
    await delete_tool(tool_id)
```

### Service

```python
# services/integration_tools/service.py

from .db import (
    fetch_all_tools, insert_tool, fetch_tool_by_id,
    update_tool_record, soft_delete_tool
)
from fastapi import HTTPException

async def list_tools(source_id=None):
    return await fetch_all_tools(source_id=source_id)

async def get_tool(tool_id: str):
    tool = await fetch_tool_by_id(tool_id)
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")
    return tool

async def create_tool(payload):
    return await insert_tool(payload)

async def update_tool(tool_id: str, payload):
    await get_tool(tool_id)
    return await update_tool_record(tool_id, payload)

async def delete_tool(tool_id: str):
    await get_tool(tool_id)
    await soft_delete_tool(tool_id)
```

---

## 3. Clients

Clients are not created manually — they are synced from a source integration (HaloPSA, ConnectWise, etc.) via the connector.

### Endpoints

```
GET   /clients/
POST  /clients/sync/
GET   /clients/{id}/
PATCH /clients/{id}/
```

### Schemas

```python
# services/clients/schemas.py

from pydantic import BaseModel
from typing import Optional

class ClientSyncRequest(BaseModel):
    agent_integration_id: int       # INTEGER — references agent_integrations.id
    integration_source_id: str      # UUID  — references integration_sources.id

class ClientUpdate(BaseModel):
    name: Optional[str] = None
    is_active: Optional[bool] = None
```

### Router

```python
# services/clients/router.py

from fastapi import APIRouter
from .schemas import ClientSyncRequest, ClientUpdate
from .service import list_clients, sync_clients, get_client, update_client

router = APIRouter(prefix="/clients", tags=["Clients"])

@router.get("/")
async def get_clients(is_active: Optional[bool] = None, source_id: Optional[str] = None):
    return await list_clients(is_active=is_active, source_id=source_id)

@router.post("/sync/")
async def trigger_sync(payload: ClientSyncRequest):
    return await sync_clients(payload)

@router.get("/{client_id}/")
async def get_one_client(client_id: str):
    return await get_client(client_id)

@router.patch("/{client_id}/")
async def patch_client(client_id: str, payload: ClientUpdate):
    return await update_client(client_id, payload)
```

### Sync Service

The sync service calls the integration's `connector.py`, then upserts into `clients`.

```python
# services/clients/service.py

import importlib
from fastapi import HTTPException
from .db import fetch_all_clients, fetch_client_by_id, upsert_clients, update_client_record
from services.integration_sources.db import fetch_source_by_id

async def sync_clients(payload):
    source = await fetch_source_by_id(payload.integration_source_id)
    if not source:
        raise HTTPException(status_code=404, detail="Integration source not found")
    if not source["can_sync_clients"]:
        raise HTTPException(status_code=422, detail="This integration source cannot sync clients")

    # Dynamically load the connector for this integration
    # e.g. integration_path = "integrations/halopsa" → "integrations.halopsa.connector"
    module_path = source["integration_path"].replace("/", ".") + ".connector"
    connector = importlib.import_module(module_path)

    # connector.list_clients() must return List[dict] with keys:
    #   source_client_id, name, metadata
    raw_clients = await connector.list_clients(
        agent_integration_id=payload.agent_integration_id
    )

    result = await upsert_clients(
        clients=raw_clients,
        integration_source_id=payload.integration_source_id,
        agent_integration_id=payload.agent_integration_id,
    )
    return result  # { created: N, updated: N, deactivated: N }

async def list_clients(is_active=None, source_id=None):
    return await fetch_all_clients(is_active=is_active, source_id=source_id)

async def get_client(client_id: str):
    client = await fetch_client_by_id(client_id)
    if not client:
        raise HTTPException(status_code=404, detail="Client not found")
    return client

async def update_client(client_id: str, payload):
    await get_client(client_id)
    return await update_client_record(client_id, payload)
```

### DB — Upsert Logic

```python
# services/clients/db.py  (upsert only — add fetch helpers in full impl)

from utils.db import get_db
from slugify import slugify

async def upsert_clients(clients: list, integration_source_id: str, agent_integration_id: int):
    created = updated = deactivated = 0
    async with get_db() as conn:
        for c in clients:
            result = await conn.fetchrow("""
                INSERT INTO clients
                    (name, slug, integration_source_id,
                     source_agent_integration_id, source_client_id,
                     last_synced_at, source_metadata)
                VALUES ($1, $2, $3, $4, $5, now(), $6)
                ON CONFLICT (source_agent_integration_id, source_client_id)
                DO UPDATE SET
                    name           = EXCLUDED.name,
                    last_synced_at = now(),
                    source_metadata = EXCLUDED.source_metadata
                RETURNING (xmax = 0) AS inserted
            """,
                c["name"],
                slugify(c["name"]),
                integration_source_id,
                agent_integration_id,
                str(c["source_client_id"]),
                c.get("metadata", {}),
            )
            if result["inserted"]:
                created += 1
            else:
                updated += 1

    return {"created": created, "updated": updated, "deactivated": deactivated}
```

---

## 4. Metric Definitions

### Endpoints

```
GET    /metric-definitions/
POST   /metric-definitions/
GET    /metric-definitions/{id}/
PATCH  /metric-definitions/{id}/
DELETE /metric-definitions/{id}/
```

### Router

```python
# services/metrics/router.py

from fastapi import APIRouter
from .schemas import MetricDefinitionCreate, MetricDefinitionUpdate
from .service import list_metrics, create_metric, get_metric, update_metric, delete_metric

router = APIRouter(prefix="/metric-definitions", tags=["Metric Definitions"])

@router.get("/")
async def get_metrics():
    return await list_metrics()

@router.post("/", status_code=201)
async def post_metric(payload: MetricDefinitionCreate):
    return await create_metric(payload)

@router.get("/{metric_id}/")
async def get_one_metric(metric_id: str):
    return await get_metric(metric_id)

@router.patch("/{metric_id}/")
async def patch_metric(metric_id: str, payload: MetricDefinitionUpdate):
    return await update_metric(metric_id, payload)

@router.delete("/{metric_id}/", status_code=204)
async def remove_metric(metric_id: str):
    await delete_metric(metric_id)
```

### Service — System Guard

```python
# services/metrics/service.py

from fastapi import HTTPException
from .db import fetch_all_metrics, fetch_metric_by_id, insert_metric, update_metric_record, soft_delete_metric

async def list_metrics():
    return await fetch_all_metrics()

async def get_metric(metric_id: str):
    metric = await fetch_metric_by_id(metric_id)
    if not metric:
        raise HTTPException(status_code=404, detail="Metric not found")
    return metric

async def create_metric(payload):
    return await insert_metric(payload)

async def update_metric(metric_id: str, payload):
    metric = await get_metric(metric_id)
    if metric["is_system"]:
        raise HTTPException(status_code=403, detail="Cannot modify a system metric")
    return await update_metric_record(metric_id, payload)

async def delete_metric(metric_id: str):
    metric = await get_metric(metric_id)
    if metric["is_system"]:
        raise HTTPException(status_code=403, detail="Cannot delete a system metric")
    await soft_delete_metric(metric_id)
```

---

## 5. Client Metrics

### Endpoints

```
GET    /clients/{client_id}/metrics/
POST   /clients/{client_id}/metrics/
GET    /clients/{client_id}/metrics/{id}/
PATCH  /clients/{client_id}/metrics/{id}/
DELETE /clients/{client_id}/metrics/{id}/
```

### Schemas

```python
# services/client_metrics/schemas.py

from pydantic import BaseModel
from typing import Optional

class ClientMetricCreate(BaseModel):
    metric_definition_id: str
    is_enabled: bool = True
    target_value: Optional[float] = None
    warning_threshold: Optional[float] = None
    critical_threshold: Optional[float] = None

class ClientMetricUpdate(BaseModel):
    is_enabled: Optional[bool] = None
    target_value: Optional[float] = None
    warning_threshold: Optional[float] = None
    critical_threshold: Optional[float] = None
```

### Router

```python
# services/client_metrics/router.py

from fastapi import APIRouter
from .schemas import ClientMetricCreate, ClientMetricUpdate
from .service import (
    list_client_metrics, add_client_metric,
    get_client_metric, update_client_metric, remove_client_metric
)

router = APIRouter(prefix="/clients/{client_id}/metrics", tags=["Client Metrics"])

@router.get("/")
async def get_metrics(client_id: str):
    return await list_client_metrics(client_id)

@router.post("/", status_code=201)
async def post_metric(client_id: str, payload: ClientMetricCreate):
    return await add_client_metric(client_id, payload)

@router.get("/{metric_id}/")
async def get_one(client_id: str, metric_id: str):
    return await get_client_metric(client_id, metric_id)

@router.patch("/{metric_id}/")
async def patch_metric(client_id: str, metric_id: str, payload: ClientMetricUpdate):
    return await update_client_metric(client_id, metric_id, payload)

@router.delete("/{metric_id}/", status_code=204)
async def delete_metric(client_id: str, metric_id: str):
    await remove_client_metric(client_id, metric_id)
```

---

## 6. Client Metric Tool Configs

This is the core wiring step. A user picks an integration instance, picks a tool from that integration, and provides runtime params. Those params are validated against `integration_tools.params_schema` before saving.

### Endpoints

```
GET    /clients/{client_id}/metrics/{metric_id}/tools/
POST   /clients/{client_id}/metrics/{metric_id}/tools/
GET    /clients/{client_id}/metrics/{metric_id}/tools/{id}/
PATCH  /clients/{client_id}/metrics/{metric_id}/tools/{id}/
DELETE /clients/{client_id}/metrics/{metric_id}/tools/{id}/
POST   /clients/{client_id}/metrics/{metric_id}/tools/{id}/test/
```

### Schemas

```python
# services/tool_configs/schemas.py

from pydantic import BaseModel, field_validator, model_validator
from typing import Optional
import jsonschema

class ToolConfigCreate(BaseModel):
    agent_integration_id: int       # INTEGER
    integration_tool_id: str        # UUID
    tool_params: dict = {}
    priority: int = 1

class ToolConfigUpdate(BaseModel):
    tool_params: Optional[dict] = None
    priority: Optional[int] = None
    is_enabled: Optional[bool] = None
```

### Router

```python
# services/tool_configs/router.py

from fastapi import APIRouter
from .schemas import ToolConfigCreate, ToolConfigUpdate
from .service import (
    list_tool_configs, add_tool_config, get_tool_config,
    update_tool_config, remove_tool_config, test_tool_config
)

router = APIRouter(
    prefix="/clients/{client_id}/metrics/{metric_id}/tools",
    tags=["Tool Configs"]
)

@router.get("/")
async def get_configs(client_id: str, metric_id: str):
    return await list_tool_configs(metric_id)

@router.post("/", status_code=201)
async def post_config(client_id: str, metric_id: str, payload: ToolConfigCreate):
    return await add_tool_config(metric_id, payload)

@router.get("/{config_id}/")
async def get_one_config(client_id: str, metric_id: str, config_id: str):
    return await get_tool_config(config_id)

@router.patch("/{config_id}/")
async def patch_config(client_id: str, metric_id: str, config_id: str, payload: ToolConfigUpdate):
    return await update_tool_config(config_id, payload)

@router.delete("/{config_id}/", status_code=204)
async def delete_config(client_id: str, metric_id: str, config_id: str):
    await remove_tool_config(config_id)

@router.post("/{config_id}/test/")
async def test_config(client_id: str, metric_id: str, config_id: str):
    return await test_tool_config(config_id)
```

### Service — Validation & Wiring

```python
# services/tool_configs/service.py

from fastapi import HTTPException
import jsonschema
from .db import (
    fetch_tool_configs_by_metric, insert_tool_config, fetch_tool_config_by_id,
    update_tool_config_record, delete_tool_config_record, shift_priorities
)
from services.integration_tools.db import fetch_tool_by_id
from services.integration_sources.db import fetch_source_by_agent_integration_id
from utils.tool_dispatch import invoke_tool

async def add_tool_config(metric_id: str, payload):
    # Step 1: Resolve the integration source from the agent_integration instance
    source = await fetch_source_by_agent_integration_id(payload.agent_integration_id)
    if not source:
        raise HTTPException(status_code=404, detail="No integration source found for this agent integration")

    # Step 2: Validate the tool belongs to that source
    tool = await fetch_tool_by_id(payload.integration_tool_id)
    if not tool:
        raise HTTPException(status_code=404, detail="Tool not found")
    if str(tool["integration_source_id"]) != str(source["id"]):
        raise HTTPException(status_code=422, detail="Tool does not belong to the selected integration")

    # Step 3: Validate tool_params against the tool's params_schema
    if tool["params_schema"]:
        try:
            jsonschema.validate(payload.tool_params, tool["params_schema"])
        except jsonschema.ValidationError as e:
            raise HTTPException(status_code=422, detail=f"Invalid tool_params: {e.message}")

    # Step 4: Handle priority conflicts — shift existing configs down if slot taken
    await shift_priorities(metric_id=metric_id, from_priority=payload.priority)

    return await insert_tool_config(metric_id, payload)

async def list_tool_configs(metric_id: str):
    return await fetch_tool_configs_by_metric(metric_id)

async def get_tool_config(config_id: str):
    config = await fetch_tool_config_by_id(config_id)
    if not config:
        raise HTTPException(status_code=404, detail="Tool config not found")
    return config

async def update_tool_config(config_id: str, payload):
    config = await get_tool_config(config_id)

    # Re-validate params if being updated
    if payload.tool_params is not None:
        tool = await fetch_tool_by_id(config["integration_tool_id"])
        if tool["params_schema"]:
            try:
                jsonschema.validate(payload.tool_params, tool["params_schema"])
            except jsonschema.ValidationError as e:
                raise HTTPException(status_code=422, detail=f"Invalid tool_params: {e.message}")

    return await update_tool_config_record(config_id, payload)

async def remove_tool_config(config_id: str):
    await get_tool_config(config_id)
    await delete_tool_config_record(config_id)

async def test_tool_config(config_id: str):
    config = await get_tool_config(config_id)
    try:
        result = await invoke_tool(
            integration_tool_id=config["integration_tool_id"],
            tool_params=config["tool_params"],
            validate=True,
        )
        return {"success": True, "raw_payload": result, "error": None}
    except Exception as e:
        return {"success": False, "raw_payload": None, "error": str(e)}
```

---

## 7. Tool Dispatch Utility

This utility is used by both the test endpoint and the report runner. It dynamically resolves the integration path and calls the function from `tools.py`.

```python
# utils/tool_dispatch.py

import importlib
import jsonschema
from services.integration_tools.db import fetch_tool_by_id
from services.integration_sources.db import fetch_source_by_id

async def invoke_tool(
    integration_tool_id: str,
    tool_params: dict,
    validate: bool = True,
) -> dict:
    tool = await fetch_tool_by_id(integration_tool_id)
    if not tool:
        raise ValueError(f"Tool {integration_tool_id} not found")

    source = await fetch_source_by_id(tool["integration_source_id"])
    if not source:
        raise ValueError(f"Integration source not found for tool {integration_tool_id}")

    # Validate params against schema before calling
    if validate and tool["params_schema"]:
        jsonschema.validate(tool_params, tool["params_schema"])

    # Resolve module path
    # e.g. "integrations/halopsa" → "integrations.halopsa.tools"
    module_path = source["integration_path"].replace("/", ".") + ".tools"

    module = importlib.import_module(module_path)

    fn = getattr(module, tool["function_name"])
    if not callable(fn):
        raise ValueError(f"{tool['function_name']} is not callable in {module_path}")

    # tools.py functions must be async
    result = await fn(**tool_params)
    return result
```

> **Contract for tools.py functions:** Every function registered as a tool must be `async def`, accept only keyword arguments matching its `params_schema`, and return a JSON-serialisable `dict`.

---

## 8. Report Runs

### Endpoints

```
GET  /clients/{client_id}/reports/
POST /clients/{client_id}/reports/
GET  /clients/{client_id}/reports/{id}/
GET  /clients/{client_id}/reports/{id}/results/
POST /clients/{client_id}/reports/{id}/cancel/
```

### Router

```python
# services/reports/router.py

from fastapi import APIRouter, Query
from .service import (
    list_runs, trigger_run, get_run,
    list_run_results, cancel_run
)

router = APIRouter(prefix="/clients/{client_id}/reports", tags=["Reports"])

@router.get("/")
async def get_runs(client_id: str):
    return await list_runs(client_id)

@router.post("/", status_code=201)
async def post_run(client_id: str):
    return await trigger_run(client_id)

@router.get("/{run_id}/")
async def get_one_run(client_id: str, run_id: str):
    return await get_run(run_id)

@router.get("/{run_id}/results/")
async def get_results(
    client_id: str,
    run_id: str,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
):
    return await list_run_results(run_id, page=page, size=size)

@router.post("/{run_id}/cancel/")
async def post_cancel(client_id: str, run_id: str):
    return await cancel_run(run_id)
```

### Service — Trigger & Execute

```python
# services/reports/service.py

import asyncio
from fastapi import HTTPException
from .db import (
    insert_run, fetch_run_by_id, fetch_all_runs,
    update_run_status, insert_result, fetch_results_by_run,
    fetch_config_snapshot
)
from utils.tool_dispatch import invoke_tool

async def trigger_run(client_id: str):
    # Snapshot the full config at trigger time for reproducibility
    snapshot = await fetch_config_snapshot(client_id)
    run = await insert_run(client_id=client_id, config_snapshot=snapshot)

    # Fire and forget — the runner updates the DB itself
    asyncio.create_task(_execute_run(run["id"], snapshot))
    return run

async def get_run(run_id: str):
    run = await fetch_run_by_id(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Report run not found")
    return run

async def list_runs(client_id: str):
    return await fetch_all_runs(client_id)

async def list_run_results(run_id: str, page: int, size: int):
    await get_run(run_id)
    return await fetch_results_by_run(run_id, page=page, size=size)

async def cancel_run(run_id: str):
    run = await get_run(run_id)
    if run["status"] not in ("pending", "running"):
        raise HTTPException(status_code=422, detail="Run cannot be cancelled in its current state")
    return await update_run_status(run_id, status="cancelled")

async def _execute_run(run_id: str, snapshot: dict):
    await update_run_status(run_id, status="running")
    try:
        for metric in snapshot.get("metrics", []):
            for tool_config in sorted(metric["tool_configs"], key=lambda x: x["priority"]):
                # Check for cancellation before each tool call
                run = await fetch_run_by_id(run_id)
                if run["status"] == "cancelled":
                    return

                try:
                    raw_payload = await invoke_tool(
                        integration_tool_id=tool_config["integration_tool_id"],
                        tool_params=tool_config["tool_params"],
                        validate=False,  # already validated at config time
                    )
                    raw_value = _extract_scalar(raw_payload)
                    result_status = _evaluate_status(
                        value=raw_value,
                        warning=metric.get("warning_threshold"),
                        critical=metric.get("critical_threshold"),
                    )
                    await insert_result(
                        report_run_id=run_id,
                        client_metric_id=metric["client_metric_id"],
                        client_metric_tool_config_id=tool_config["id"],
                        raw_value=raw_value,
                        raw_payload=raw_payload,
                        result_status=result_status,
                    )
                    break  # success — don't try lower-priority tools for this metric

                except Exception as e:
                    # Log and fall through to next priority tool
                    await insert_result(
                        report_run_id=run_id,
                        client_metric_id=metric["client_metric_id"],
                        client_metric_tool_config_id=tool_config["id"],
                        raw_value=None,
                        raw_payload={"error": str(e)},
                        result_status="error",
                    )

        await update_run_status(run_id, status="completed")

    except Exception as e:
        await update_run_status(run_id, status="failed", error_message=str(e))


def _extract_scalar(payload: dict) -> float | None:
    # Tools should return { "value": <number> } for scalar metrics.
    # Extend this as needed for complex payloads.
    return payload.get("value")


def _evaluate_status(value, warning, critical) -> str:
    if value is None:
        return "no_data"
    if critical is not None and value <= critical:
        return "critical"
    if warning is not None and value <= warning:
        return "warning"
    return "ok"
```

---

## 9. Router Registration

Register all routers in the main app entry point.

```python
# main.py or app.py

from fastapi import FastAPI
from services.integration_sources.router import router as sources_router
from services.integration_tools.router import router as tools_router
from services.clients.router import router as clients_router
from services.metrics.router import router as metrics_router
from services.client_metrics.router import router as client_metrics_router
from services.tool_configs.router import router as tool_configs_router
from services.reports.router import router as reports_router

app = FastAPI(title="Client Analyzer Agent")

app.include_router(sources_router)
app.include_router(tools_router)
app.include_router(clients_router)
app.include_router(metrics_router)
app.include_router(client_metrics_router)
app.include_router(tool_configs_router)
app.include_router(reports_router)
```

---

## 10. Key Validation Rules Summary

| Rule | Where enforced |
|---|---|
| `tool_params` validated against `params_schema` | `tool_configs/service.py` → `add_tool_config()` and `update_tool_config()` |
| Tool must belong to the agent_integration's source | `tool_configs/service.py` → Step 2 of `add_tool_config()` |
| System metrics cannot be modified or deleted | `metrics/service.py` → `update_metric()` and `delete_metric()` |
| Integration source must have `can_sync_clients=true` for sync | `clients/service.py` → `sync_clients()` |
| `params_schema` itself must be valid JSON Schema | `integration_tools/schemas.py` → `@field_validator` |
| Cancelled runs skip further tool calls | `reports/service.py` → `_execute_run()` cancellation check |
| Priority conflicts resolved before insert | `tool_configs/service.py` → `shift_priorities()` before insert |
