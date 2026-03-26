from fastapi import FastAPI

from routes import health_route
from routes import projects_route

app = FastAPI()

app.include_router(health_route.router)
app.include_router(projects_route.router)
