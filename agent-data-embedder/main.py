from fastapi import FastAPI
from routes.webhook_route import router as webhook_router
from routes.rag_routes import router as rag_router

app = FastAPI(title="Agent Data Embedder")

app.include_router(webhook_router)
app.include_router(rag_router)

@app.get("/")
def read_root():
    return {"message": "Agent Data Embedder Service"}
