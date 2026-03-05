"""Tests for POST /api/sessions/{session_id}/agent endpoint."""

from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app, sessions_store
from app.models.schemas import (
    RubricDimension,
    Score,
    Session,
    Transcript,
    TranscriptWord,
)
from app.services.agents import AgentError, InvalidAgentTypeError


@pytest.fixture
def client():
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


@pytest.fixture(autouse=True)
def clear_stores():
    """Clear in-memory stores before each test."""
    sessions_store.clear()
    yield
    sessions_store.clear()


def _make_session(session_id: str = "test-session") -> Session:
    """Create a session with transcript and scores for agent interaction."""
    return Session(
        session_id=session_id,
        format_mode="OO",
        transcript=Transcript(
            session_id=session_id,
            words=[
                TranscriptWord(word="Climate", start_time=0.0, end_time=0.5),
                TranscriptWord(word="change", start_time=0.5, end_time=1.0),
            ],
            full_text="Climate change",
        ),
        scores=[
            Score(dimension=RubricDimension.STRUCTURE, value=7, justification="Solid."),
            Score(dimension=RubricDimension.CLARITY, value=8, justification="Clear."),
            Score(dimension=RubricDimension.EVIDENCE, value=5, justification="Weak."),
            Score(dimension=RubricDimension.DELIVERY, value=6, justification="Uneven."),
            Score(dimension=RubricDimension.REBUTTAL_READINESS, value=4, justification="Needs work."),
        ],
    )


@pytest.mark.asyncio
@patch("app.main.chat_with_agent", new_callable=AsyncMock)
async def test_agent_judge_success(mock_chat, client):
    """Valid judge request returns agent response."""
    mock_chat.return_value = "Your structure was solid but evidence was lacking."

    session = _make_session()
    sessions_store[session.session_id] = session

    async with client as c:
        resp = await c.post(
            f"/api/sessions/{session.session_id}/agent",
            json={"agent_type": "judge", "message": "How was my speech?"},
        )

    assert resp.status_code == 200
    body = resp.json()
    assert body["agent_type"] == "judge"
    assert body["response"] == "Your structure was solid but evidence was lacking."


@pytest.mark.asyncio
@patch("app.main.chat_with_agent", new_callable=AsyncMock)
async def test_agent_coach_success(mock_chat, client):
    """Valid coach request returns agent response."""
    mock_chat.return_value = "Try the 2-minute drill to improve pacing."

    session = _make_session()
    sessions_store[session.session_id] = session

    async with client as c:
        resp = await c.post(
            f"/api/sessions/{session.session_id}/agent",
            json={"agent_type": "coach", "message": "What should I practice?"},
        )

    assert resp.status_code == 200
    body = resp.json()
    assert body["agent_type"] == "coach"
    assert "2-minute drill" in body["response"]


@pytest.mark.asyncio
async def test_agent_session_not_found(client):
    """Non-existent session_id returns 404."""
    async with client as c:
        resp = await c.post(
            "/api/sessions/nonexistent-id/agent",
            json={"agent_type": "judge", "message": "hello"},
        )

    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()


@pytest.mark.asyncio
@patch("app.main.chat_with_agent", new_callable=AsyncMock)
async def test_agent_invalid_type_returns_400(mock_chat, client):
    """Invalid agent_type returns 400."""
    mock_chat.side_effect = InvalidAgentTypeError("opponent")

    session = _make_session()
    sessions_store[session.session_id] = session

    async with client as c:
        resp = await c.post(
            f"/api/sessions/{session.session_id}/agent",
            json={"agent_type": "opponent", "message": "hello"},
        )

    assert resp.status_code == 400
    assert "Unknown agent type" in resp.json()["detail"]


@pytest.mark.asyncio
@patch("app.main.chat_with_agent", new_callable=AsyncMock)
async def test_agent_error_returns_502(mock_chat, client):
    """AgentError from the service returns 502."""
    mock_chat.side_effect = AgentError("Model unavailable")

    session = _make_session()
    sessions_store[session.session_id] = session

    async with client as c:
        resp = await c.post(
            f"/api/sessions/{session.session_id}/agent",
            json={"agent_type": "judge", "message": "hello"},
        )

    assert resp.status_code == 502
    assert "Model unavailable" in resp.json()["detail"]


@pytest.mark.asyncio
@patch("app.main.chat_with_agent", new_callable=AsyncMock)
async def test_agent_calls_with_correct_args(mock_chat, client):
    """chat_with_agent is called with the correct agent_type, session, and message."""
    mock_chat.return_value = "feedback"

    session = _make_session()
    sessions_store[session.session_id] = session

    async with client as c:
        await c.post(
            f"/api/sessions/{session.session_id}/agent",
            json={"agent_type": "judge", "message": "Rate my speech"},
        )

    mock_chat.assert_called_once_with("judge", session, "Rate my speech")


@pytest.mark.asyncio
@patch("app.main.chat_with_agent", new_callable=AsyncMock)
async def test_agent_preserves_session_context_across_agents(mock_chat, client):
    """Switching agents within the same session preserves context."""
    mock_chat.return_value = "response"

    session = _make_session()
    sessions_store[session.session_id] = session

    async with client as c:
        # First call with judge
        resp1 = await c.post(
            f"/api/sessions/{session.session_id}/agent",
            json={"agent_type": "judge", "message": "Score me"},
        )
        # Second call with coach — same session
        resp2 = await c.post(
            f"/api/sessions/{session.session_id}/agent",
            json={"agent_type": "coach", "message": "What drills?"},
        )

    assert resp1.status_code == 200
    assert resp2.status_code == 200
    # Both calls received the same session object (context preserved)
    assert mock_chat.call_count == 2
    assert mock_chat.call_args_list[0].args[1] is session
    assert mock_chat.call_args_list[1].args[1] is session
