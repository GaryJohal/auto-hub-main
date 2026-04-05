"""
qa_chat_route.py
----------------
API endpoint for the QA Chat assistant.
"""

from fastapi import APIRouter
from pydantic import BaseModel

from services.qa_chat_service import chat

router = APIRouter(prefix="/qa-chat")


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = []
    message: str


@router.post("")
def qa_chat(body: ChatRequest):
    """Process a QA chat message and return the assistant's response."""
    history = [{"role": m.role, "content": m.content} for m in body.messages]
    reply = chat(messages=history, user_message=body.message)
    return {"role": "assistant", "content": reply}
