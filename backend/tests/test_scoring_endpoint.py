"""Tests for POST /api/sessions/{session_id}/score endpoint."""

from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app, sessions_store
from app.models.schemas import RubricDimension, Score, Session, Transcript, TranscriptWord
from app.services.scoring import ScoringError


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
    """Create a complete set of rubric scores for mocking."""
    return [
        Score(dimension=RubricDimension.STRUCTURE, value=8, justification="Well organized."),
        Score(dimension=RubricDimension.CLARITY, value=7, justification="Clear language."),
        Score(dimension=RubricDimension.EVIDENCE, value=6, justification="Some evidence."),
        Score(dimension=RubricDimension.DELIVERY, value=7, justification="Steady pace."),
        Score(dimension=RubricDimension.REBUTTAL_READINESS, value=5, justification="Limited prep."),
    ]


def _make_session_with_transcript(session_id: str = "test-session") -> Session:
    """Create a session that has a transcript attached."""
    return Session(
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
    )


@pytest.mark.asyncio
@patch("app.main.score_transcript", new_callable=AsyncMock)
async def test_score_session_success(mock_score, client):
    """Valid session with transcript returns scores and stores them."""
    expected_scores = _make_scores()
    mock_score.return_value = expected_scores

    session = _make_session_with_transcript()
    sessions_store[session.session_id] = session

    async with client as c:
        resp = await c.post(f"/api/sessions/{session.session_id}/score")

    assert resp.status_code == 200
    body = resp.json()
    assert len(body) == 5
    assert body[0]["dimension"] == "Structure"
    assert body[0]["value"] == 8
    assert body[0]["justification"] == "Well organized."

    # Verify scores are stored on the session object
    assert len(sessions_store[session.session_id].scores) == 5


@pytest.mark.asyncio
@patch("app.main.score_transcript", new_callable=AsyncMock)
async def test_score_session_calls_with_correct_args(mock_score, client):
    """Scoring service is called with transcript text and format mode."""
    mock_score.return_value = _make_scores()

    session = _make_session_with_transcript()
    sessions_store[session.session_id] = session

    async with client as c:
        await c.post(f"/api/sessions/{session.session_id}/score")

    mock_score.assert_called_once_with("hello world", "OO")


@pytest.mark.asyncio
async def test_score_session_not_found(client):
    """Non-existent session_id returns 404."""
    async with client as c:
        resp = await c.post("/api/sessions/nonexistent-id/score")

    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()


@pytest.mark.asyncio
async def test_score_session_no_transcript(client):
    """Session without a transcript returns 400."""
    session = Session(session_id="no-transcript", format_mode="OO")
    sessions_store[session.session_id] = session

    async with client as c:
        resp = await c.post(f"/api/sessions/{session.session_id}/score")

    assert resp.status_code == 400
    assert "no transcript" in resp.json()["detail"].lower()


@pytest.mark.asyncio
@patch("app.main.score_transcript", new_callable=AsyncMock)
async def test_score_session_scoring_error_returns_502(mock_score, client):
    """ScoringError from the service returns 502."""
    mock_score.side_effect = ScoringError("Model unavailable")

    session = _make_session_with_transcript()
    sessions_store[session.session_id] = session

    async with client as c:
        resp = await c.post(f"/api/sessions/{session.session_id}/score")

    assert resp.status_code == 502
    assert "Model unavailable" in resp.json()["detail"]


@pytest.mark.asyncio
@patch("app.main.score_transcript", new_callable=AsyncMock)
async def test_score_session_returns_all_dimensions(mock_score, client):
    """Response includes all five rubric dimensions."""
    mock_score.return_value = _make_scores()

    session = _make_session_with_transcript()
    sessions_store[session.session_id] = session

    async with client as c:
        resp = await c.post(f"/api/sessions/{session.session_id}/score")

    dimensions = {s["dimension"] for s in resp.json()}
    expected = {d.value for d in RubricDimension}
    assert dimensions == expected
