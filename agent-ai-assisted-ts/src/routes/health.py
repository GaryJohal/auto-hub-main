from fastapi import APIRouter

router = APIRouter(prefix="/agent-ai-assisted-ts")

@router.get("/aats_health")
def health_check():
    return {"status": "backend running"}