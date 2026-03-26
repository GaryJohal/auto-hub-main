import json
import os
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter(prefix="/parameters")

PARAMETERS_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "quality_parameters.json")


def _load():
    with open(PARAMETERS_FILE, "r") as f:
        return json.load(f)


def _save(data: dict):
    with open(PARAMETERS_FILE, "w") as f:
        json.dump(data, f, indent=2)


@router.get("")
def get_parameters():
    """Return the quality audit parameters."""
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
    """Update quality audit parameter names, weights, and rationales."""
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

    # Rebuild scoring_summary
    data["scoring_summary"] = {
        f"{p['id']}_{p['name'].replace(' ', '_')[:25]}": p["max_score"]
        for p in data["parameters"]
    }
    data["scoring_summary"]["TOTAL"] = 100

    _save(data)
    return data
