from dotenv import load_dotenv
load_dotenv()

from contextlib import asynccontextmanager
from fastapi import FastAPI

from services.db import init_db
from routes import agents_route, audit_route, batch_audit_route, boards_route, calendar_route, dashboard_route, flagged_projects_route, health_route, live_qa_route, parameters_route, qa_chat_route, thresholds_route, ticket_qa_settings_route, video_indexer_route, webhook_route
from routes.live_qa_route import reset_analysis_state_on_startup


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    reset_analysis_state_on_startup()
    yield


app = FastAPI(title="Agent Digital QA", version="1.0.0", lifespan=lifespan)

app.include_router(health_route.router)
app.include_router(dashboard_route.router)
app.include_router(flagged_projects_route.router)
app.include_router(audit_route.router)
app.include_router(batch_audit_route.router)
app.include_router(boards_route.router)
app.include_router(agents_route.router)
app.include_router(parameters_route.router)
app.include_router(thresholds_route.router)
app.include_router(ticket_qa_settings_route.router)
app.include_router(live_qa_route.router)
app.include_router(qa_chat_route.router)
app.include_router(video_indexer_route.router)
app.include_router(calendar_route.router)
app.include_router(webhook_route.router)
