"""Tests for POST /api/sessions/{session_id}/feedback endpoint."""

from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app, sessions_store
from app.models.schemas import (
    FeedbackItem,
    RubricDimension,
    Score,
    Session,
    Transcript,
    TranscriptWord,
)
from app.services.feedback import FeedbackError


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


def _make_scores() -> list[Score]:
    return [
        Score(dimension=RubricDimension.STRUCTURE, value=8, justification="Well organized."),
        Score(dimension=RubricDimension.CLARITY, value=7, justification="Clear language."),
        Score(dimension=RubricDimension.EVIDENCE, value=6, justification="Some evidence."),
        Score(dimension=RubricDimension.DELIVERY, value=7, justification="Steady pace."),
        Score(dimension=RubricDimension.REBUTTAL_READINESS, value=5, justification="Limited prep."),
    ]


def _make_feedback_items() -> list[FeedbackItem]:
    return [
        FeedbackItem(
            timestamp=1.5,
            excerpt="hello world",
            suggestion="Add a stronger opening hook.",
            rubric_dimension=RubricDimension.STRUCTURE,
        ),
        FeedbackItem(
            timestamp=10.0,
            excerpt="some evidence here",
            suggestion="Cite a specific source.",
            rubric_dimension=RubricDimension.EVIDENCE,
        ),
        FeedbackItem(
            timestamp=25.0,
            excerpt="in conclusion",
            suggestion="Slow down during your closing.",
            rubric_dimension=RubricDimension.DELIVERY,
        ),
    ]


def _make_session_with_scores(session_id: str = "test-session") -> Session:
    """Create a session that has both a transcript and scores."""
    session = Session(
        session_id=session_id,
        format_mode="OO",
        transcript=Transcript(
            session_id=session_id,
            words=[
                TranscriptWord(word="hello", start_time=0.0, end_time=0.5),
                TranscriptWord(word="world", start_time=0.6, end_time=1.0),
            ],
            full_text="hello world",
        ),
        scores=_make_scores(),
    )
    return session


@pytest.mark.asyncio
@patch("app.main.generate_feedback", new_callable=AsyncMock)
async def test_feedback_success(mock_feedback, client):
    """Valid session with transcript and scores returns feedback items."""
    expected = _make_feedback_items()
    mock_feedback.return_value = expected

    session = _make_session_with_scores()
    sessions_store[session.session_id] = session

    async with client as c:
        resp = await c.post(f"/api/sessions/{session.session_id}/feedback")

    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 3
    assert body[0]["timestamp"] == 1.5
    assert body[0]["suggestion"] == "Add a stronger opening hook."


@pytest.mark.asyncio
@patch("app.main.generate_feedback", new_callable=AsyncMock)
async def test_feedback_stored_on_session(mock_feedback, client):
    """Feedback items are stored on the session object."""
    mock_feedback.return_value = _make_feedback_items()

    session = _make_session_with_scores()
    sessions_store[session.session_id] = session

    async with client as c:
        await c.post(f"/api/sessions/{session.session_id}/feedback")

    assert len(sessions_store[session.session_id].feedback_items) == 3


@pytest.mark.asyncio
@patch("app.main.generate_feedback", new_callable=AsyncMock)
async def test_feedback_sorted_chronologically(mock_feedback, client):
    """Feedback items are returned sorted by timestamp."""
    # Return items out of order
    items = [
        FeedbackItem(timestamp=30.0, excerpt="end", suggestion="s3", rubric_dimension=RubricDimension.DELIVERY),
        FeedbackItem(timestamp=2.0, excerpt="start", suggestion="s1", rubric_dimension=RubricDimension.STRUCTURE),
        FeedbackItem(timestamp=15.0, excerpt="mid", suggestion="s2", rubric_dimension=RubricDimension.CLARITY),
    ]
    mock_feedback.return_value = items

    session = _make_session_with_scores()
    sessions_store[session.session_id] = session

    async with client as c:
        resp = await c.post(f"/api/sessions/{session.session_id}/feedback")

    body = resp.json()
    timestamps = [item["timestamp"] for item in body]
    assert timestamps == sorted(timestamps)


@pytest.mark.asyncio
async def test_feedback_session_not_found(client):
    """Non-existent session_id returns 404."""
    async with client as c:
        resp = await c.post("/api/sessions/nonexistent-id/feedback")

    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_feedback_no_transcript(client):
    """Session without a transcript returns 400."""
    session = Session(session_id="no-transcript", format_mode="OO", scores=_make_scores())
    sessions_store[session.session_id] = session

    async with client as c:
        resp = await c.post(f"/api/sessions/{session.session_id}/feedback")

    assert resp.status_code == 400
    assert "no transcript" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_feedback_no_scores(client):
    """Session without scores returns 400."""
    session = Session(
        session_id="no-scores",
        format_mode="OO",
        transcript=Transcript(session_id="no-scores", full_text="hello"),
    )
    sessions_store[session.session_id] = session

    async with client as c:
        resp = await c.post(f"/api/sessions/{session.session_id}/feedback")

    assert resp.status_code == 400
    assert "no scores" in resp.json()["detail"].lower()


@pytest.mark.asyncio
@patch("app.main.generate_feedback", new_callable=AsyncMock)
async def test_feedback_error_returns_502(mock_feedback, client):
    """FeedbackError from the service returns 502."""
    mock_feedback.side_effect = FeedbackError("Model unavailable")

    session = _make_session_with_scores()
    sessions_store[session.session_id] = session

    async with client as c:
        resp = await c.post(f"/api/sessions/{session.session_id}/feedback")

    assert resp.status_code == 502
    assert "Model unavailable" in resp.json()["detail"]


@pytest.mark.asyncio
@patch("app.main.generate_feedback", new_callable=AsyncMock)
async def test_feedback_calls_with_correct_args(mock_feedback, client):
    """generate_feedback is called with the session's transcript and scores."""
    mock_feedback.return_value = _make_feedback_items()

    session = _make_session_with_scores()
    sessions_store[session.session_id] = session

    async with client as c:
        await c.post(f"/api/sessions/{session.session_id}/feedback")

    mock_feedback.assert_called_once_with(session.transcript, session.scores)
