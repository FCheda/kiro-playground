"""
Chat router — provides endpoints for interacting with the LangGraph agent.

Endpoints
---------
POST /chat/message              — send a message and receive an agent response
GET  /chat/history/{session_id} — retrieve conversation history for a session
"""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from backend.agent.graph import get_history, invoke_agent

router = APIRouter(tags=["chat"])


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class MessageRequest(BaseModel):
    session_id: str
    message: str


class MessageResponse(BaseModel):
    session_id: str
    response: str


class ErrorResponse(BaseModel):
    detail: str
    code: str


# ---------------------------------------------------------------------------
# POST /chat/message
# ---------------------------------------------------------------------------


@router.post("/message")
async def send_message(body: MessageRequest, request: Request):
    """Invoke the LangGraph agent and return its response."""
    api_key = request.app.state.settings.gemini_api_key
    try:
        result = await invoke_agent(body.session_id, body.message, api_key)
        return MessageResponse(session_id=body.session_id, response=result)
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(
            status_code=500,
            content=ErrorResponse(detail=str(exc), code="AGENT_ERROR").model_dump(),
        )


# ---------------------------------------------------------------------------
# GET /chat/history/{session_id}
# ---------------------------------------------------------------------------


@router.get("/history/{session_id}")
async def get_chat_history(session_id: str) -> list[dict]:
    """Return conversation history for the given session."""
    return get_history(session_id)
