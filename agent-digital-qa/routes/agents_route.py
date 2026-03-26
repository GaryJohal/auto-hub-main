from fastapi import APIRouter, HTTPException

from services.agents_service import get_agent, get_all_agents

router = APIRouter(prefix="/agents")


@router.get("")
def list_agents():
    """Return all active agents (id, name, jobtitle, initials, colour)."""
    return get_all_agents()


@router.get("/{agent_id}")
def get_agent_by_id(agent_id: int):
    """Return a single agent record by numeric id."""
    agent = get_agent(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail=f"Agent {agent_id} not found")
    return agent
