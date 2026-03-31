import json
import os
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/parameters")

PARAMETERS_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "quality_parameters.json")
SC_PARAMETERS_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "servicecall_qa_parameters.json")


def _load():
    with open(PARAMETERS_FILE, "r") as f:
        return json.load(f)


def _save(data: dict):
    with open(PARAMETERS_FILE, "w") as f:
        json.dump(data, f, indent=2)


def _load_sc():
    with open(SC_PARAMETERS_FILE, "r") as f:
        return json.load(f)


def _save_sc(data: dict):
    with open(SC_PARAMETERS_FILE, "w") as f:
        json.dump(data, f, indent=2)


# ── Ticket QA parameters ────────────────────────────────────────────────────

@router.get("")
def get_parameters():
    """Return the ticket QA audit parameters."""
    return _load()


class ParameterUpdate(BaseModel):
    id: str
    name: str
    max_score: int
    weight_rationale: Optional[str] = None


class ParametersUpdateRequest(BaseModel):
    parameters: List[ParameterUpdate]


@router.put("")
def update_parameters(body: ParametersUpdateRequest):
    """Update ticket QA parameter names, weights, and rationales."""
    total = sum(p.max_score for p in body.parameters)
    if total != 100:
        raise HTTPException(
            status_code=400,
            detail=f"Parameter max scores must sum to 100 (currently {total})"
        )

    data = _load()
    param_map = {p["id"]: p for p in data["parameters"]}

    for update in body.parameters:
        if update.id not in param_map:
            raise HTTPException(status_code=400, detail=f"Unknown parameter id: {update.id}")
        param_map[update.id]["name"] = update.name
        param_map[update.id]["max_score"] = update.max_score
        if update.weight_rationale is not None:
            param_map[update.id]["weight_rationale"] = update.weight_rationale

    data["scoring_summary"] = {
        f"{p['id']}_{p['name'].replace(' ', '_')[:25]}": p["max_score"]
        for p in data["parameters"]
    }
    data["scoring_summary"]["TOTAL"] = 100

    _save(data)
    return data


# ── Service Call QA parameters ───────────────────────────────────────────────

@router.get("/service-call")
def get_sc_parameters():
    """Return the service call QA audit parameters."""
    return _load_sc()


class SCParameterUpdate(BaseModel):
    s_no: int
    parameter_name: str
    score: int
    description: Optional[str] = None


class SCParametersUpdateRequest(BaseModel):
    parameters: List[SCParameterUpdate]


@router.put("/service-call")
def update_sc_parameters(body: SCParametersUpdateRequest):
    """Update service call QA parameter names, scores, and descriptions."""
    total = sum(p.score for p in body.parameters)
    if total != 100:
        raise HTTPException(
            status_code=400,
            detail=f"Parameter scores must sum to 100 (currently {total})"
        )

    data = _load_sc()
    param_map = {p["s_no"]: p for p in data["parameters"]}

    for update in body.parameters:
        if update.s_no not in param_map:
            raise HTTPException(status_code=400, detail=f"Unknown parameter s_no: {update.s_no}")
        param_map[update.s_no]["parameter_name"] = update.parameter_name
        param_map[update.s_no]["score"] = update.score
        if update.description is not None:
            param_map[update.s_no]["description"] = update.description

    data["total_score"] = 100
    _save_sc(data)
    return data
