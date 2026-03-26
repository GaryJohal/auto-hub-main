from fastapi import FastAPI

from routes import agents_route, audit_route, batch_audit_route, boards_route, dashboard_route, health_route, parameters_route

app = FastAPI(title="Agent Digital QA", version="1.0.0")

app.include_router(health_route.router)
app.include_router(dashboard_route.router)
app.include_router(audit_route.router)
app.include_router(batch_audit_route.router)
app.include_router(boards_route.router)
app.include_router(agents_route.router)
app.include_router(parameters_route.router)
