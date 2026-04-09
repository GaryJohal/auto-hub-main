from fastapi import FastAPI

from routes import haloPSA_route
from routes import health_route
from routes import sharepoint_route
from routes import teamGPS_route
from routes import data_extraction_route
from routes import gamma_route

app = FastAPI()

app.include_router(health_route.router)
app.include_router(teamGPS_route.router)
app.include_router(haloPSA_route.router)
app.include_router(sharepoint_route.router)
app.include_router(data_extraction_route.router)
app.include_router(gamma_route.router)

