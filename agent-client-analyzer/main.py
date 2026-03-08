from fastapi import FastAPI, Header, HTTPException
from app.services.data_sources.router import router as datasource_router
from app.services.configs.router import router as configs_router
from app.services.clients.router import router as clients_router
from app.services.integration_sources.router import router as integration_sources_router
from app.services.integration_tools.router import router as integration_tools_router
from app.services.metrics.router import router as metrics_router
from app.services.client_metrics.router import router as client_metrics_router
from app.services.reports.router import router as report_runner_router
import psycopg2
import os

app = FastAPI()

# Include modular service routers
app.include_router(datasource_router)
app.include_router(configs_router)
app.include_router(clients_router)
app.include_router(integration_sources_router)
app.include_router(integration_tools_router)
app.include_router(metrics_router)
app.include_router(client_metrics_router)
app.include_router(report_runner_router)



def check_permission(username: str, required_permission: str) -> bool:
    if not username:
        return False
    
    query = """
    SELECT p.name 
    FROM users u
    JOIN user_roles ur ON u.id = ur.user_id
    JOIN roles r ON ur.role_id = r.id
    JOIN role_permissions rp ON r.id = rp.role_id
    JOIN permissions p ON rp.permission_id = p.id
    WHERE u.username = %s AND p.name = %s
    """
    
    try:
        conn = psycopg2.connect(
            host=os.getenv("DB_HOST", "localhost"),
            port=os.getenv("DB_PORT", "5432"),
            dbname=os.getenv("DB_NAME", "agent_rbac"),
            user=os.getenv("DB_USER", "admin"),
            password=os.getenv("DB_PASSWORD", "password")
        )
        with conn.cursor() as cur:
            cur.execute(query, (username, required_permission))
            result = cur.fetchone()
        conn.close()
        return result is not None
    except Exception as e:
        print(f"DB Error: {e}")
        return False

# Global dependency simulation for testing global middlewares
@app.middleware("http")
async def verify_rbac_middleware(request, call_next):
    # Depending on architecture, you can do route-level or global dependencies.
    # Included directly in routes for simplicity and clear 401/403 errors (like ticket router uses Dependency injection)
    response = await call_next(request)
    return response

@app.get("/")
def read_root():
    return {"message": "Client Analyzer Agent API"}

@app.get("/secure-data")
def read_secure_data(x_user_name: str = Header(None)):
    if not x_user_name:
        raise HTTPException(status_code=401, detail="Authentication required (X-User-Name header missing)")
        
    if not check_permission(x_user_name, "view_agents"):
        raise HTTPException(status_code=403, detail=f"User '{x_user_name}' lacks 'view_agents' permission")
        
    return {
        "message": "Access granted to secure agent data", 
        "agent_status": "Operational",
        "user": x_user_name
    }
