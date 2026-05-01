from fastapi import FastAPI

from routes.webhook import router as webhook_router
from routes.health import router as health_router

app = FastAPI()

app.include_router(webhook_router)
app.include_router(health_router)