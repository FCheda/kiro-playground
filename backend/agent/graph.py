from __future__ import annotations

import logging
from typing import TypedDict

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, AIMessage
from langgraph.graph import StateGraph, END

logger = logging.getLogger(__name__)

# In-memory session history keyed by session_id
_session_history: dict[str, list[dict]] = {}

GEMINI_MODEL = "gemini-1.5-flash"


class AgentState(TypedDict):
    session_id: str
    message: str  # current user message
    response: str  # agent response
    history: list[dict]  # list of {"role": "user"|"assistant", "content": str}
    error: str | None
    api_key: str


# ---------------------------------------------------------------------------
# Graph nodes
# ---------------------------------------------------------------------------


def input_node(state: AgentState) -> AgentState:
    """Receive the user message and append it to the conversation history."""
    history = list(state.get("history", []))
    history.append({"role": "user", "content": state["message"]})
    return {**state, "history": history}


def llm_node(state: AgentState) -> AgentState:
    """Call Google Gemini with the full conversation history."""
    if not state.get("api_key"):
        msg = "GEMINI_API_KEY is not configured. Please set it in your .env file."
        return {**state, "response": msg, "error": msg}
    try:
        llm = ChatGoogleGenerativeAI(
            model=GEMINI_MODEL,
            google_api_key=state["api_key"],
        )

        # Convert history to LangChain message objects
        lc_messages = []
        for entry in state["history"]:
            if entry["role"] == "user":
                lc_messages.append(HumanMessage(content=entry["content"]))
            else:
                lc_messages.append(AIMessage(content=entry["content"]))

        result = llm.invoke(lc_messages)
        response_text = result.content if hasattr(result, "content") else str(result)
        return {**state, "response": response_text, "error": None}

    except Exception as exc:
        logger.error("Gemini API error: %s", exc)
        error_msg = f"Sorry, I encountered an error: {str(exc)}"
        return {**state, "response": error_msg, "error": str(exc)}


def output_node(state: AgentState) -> AgentState:
    """Format and return the response (append assistant turn to history)."""
    history = list(state.get("history", []))
    history.append({"role": "assistant", "content": state["response"]})
    return {**state, "history": history}


# ---------------------------------------------------------------------------
# Build the graph
# ---------------------------------------------------------------------------


def _build_graph() -> StateGraph:
    graph = StateGraph(AgentState)
    graph.add_node("input_node", input_node)
    graph.add_node("llm_node", llm_node)
    graph.add_node("output_node", output_node)

    graph.set_entry_point("input_node")
    graph.add_edge("input_node", "llm_node")
    graph.add_edge("llm_node", "output_node")
    graph.add_edge("output_node", END)

    return graph.compile()


_graph = _build_graph()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


async def invoke_agent(session_id: str, message: str, api_key: str) -> str:
    """Invoke the agent for a session, returns the response string."""
    history = list(_session_history.get(session_id, []))

    initial_state: AgentState = {
        "session_id": session_id,
        "message": message,
        "response": "",
        "history": history,
        "error": None,
        "api_key": api_key,
    }

    result = await _graph.ainvoke(initial_state)

    # Persist updated history (includes both the new user message and assistant response)
    _session_history[session_id] = result["history"]

    return result["response"]


def get_history(session_id: str) -> list[dict]:
    """Return conversation history for a session."""
    return list(_session_history.get(session_id, []))
