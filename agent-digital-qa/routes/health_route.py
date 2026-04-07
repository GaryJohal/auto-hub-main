import os
from fastapi import APIRouter
from services import cache_service
from services.db import get_db

router = APIRouter()


@router.get("/health")
def health_check():
    """Basic health check."""
    return {"status": "ok", "agent": "agent-digital-qa"}


@router.get("/health/detailed")
def detailed_health_check():
    """Detailed health check with cache and DB status."""
    status = {
        "status": "ok",
        "agent": "agent-digital-qa",
        "cache": cache_service.get_stats(),
        "db": {"status": "unknown"},
        "workers": 4,  # Configured in Dockerfile
        "pid": os.getpid(),
    }
    
    # Check database
    try:
        with get_db() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                status["db"]["status"] = "connected"
    except Exception as e:
        status["db"]["status"] = f"error: {e}"
        status["status"] = "degraded"
    
    return status


@router.post("/cache/clear")
def clear_cache():
    """Clear all caches (admin endpoint)."""
    count = cache_service.clear_all()
    return {"cleared": count, "message": "Cache cleared"}

