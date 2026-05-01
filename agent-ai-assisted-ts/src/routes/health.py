from fastapi import APIRouter

router = APIRouter()

@router.get("/aats_health")
def health_check():
    return {"status": "backend running"}