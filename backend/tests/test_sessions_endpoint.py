"""Tests for POST /api/sessions endpoint."""

from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app, audio_store, sessions_store
from app.models.schemas import Transcript, TranscriptWord
from app.services.transcription import LowAudioQualityError


@pytest.fixture
def client():
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


@pytest.fixture(autouse=True)
def clear_stores():
    """Clear in-memory stores before each test."""
    sessions_store.clear()
    audio_store.clear()
    yield
    sessions_store.clear()
    audio_store.clear()


DUMMY_AUDIO = b"\x00\x01\x02\x03" * 100  # 400 bytes of fake audio


def _make_transcript(session_id: str) -> Transcript:
    """Create a simple transcript for mocking."""
    return Transcript(
        session_id=session_id,
        words=[
            TranscriptWord(word="hello", start_time=0.0, end_time=0.5),
            TranscriptWord(word="world", start_time=0.6, end_time=1.0),
        ],
        full_text="hello world",
        metadata={"average_confidence": "0.950"},
    )


@pytest.mark.asyncio
@patch("app.main.transcribe_audio", new_callable=AsyncMock)
async def test_create_session_success(mock_transcribe, client):
    """Valid request creates a session with transcript and returns 201."""
    mock_transcribe.side_effect = lambda sid, _audio: _make_transcript(sid)
    async with client as c:
        resp = await c.post(
            "/api/sessions",
            data={"format_mode": "OO"},
            files={"audio": ("speech.webm", DUMMY_AUDIO, "audio/webm")},
        )
    assert resp.status_code == 201
    body = resp.json()
    assert "session_id" in body
    assert body["format_mode"] == "OO"
    assert "created_at" in body
    assert body["transcript"] is not None
    assert body["transcript"]["full_text"] == "hello world"
    # Default: consent_audio_storage is False
    assert body["consent_audio_storage"] is False


@pytest.mark.asyncio
@patch("app.main.transcribe_audio", new_callable=AsyncMock)
async def test_create_session_stores_in_memory(mock_transcribe, client):
    """Session is stored; audio is deleted after transcription when consent is False (default)."""
    mock_transcribe.side_effect = lambda sid, _audio: _make_transcript(sid)
    async with client as c:
        resp = await c.post(
            "/api/sessions",
            data={"format_mode": "OO"},
            files={"audio": ("speech.webm", DUMMY_AUDIO, "audio/webm")},
        )
    sid = resp.json()["session_id"]
    assert sid in sessions_store
    # Audio should be deleted after transcription (no consent)
    assert sid not in audio_store
    assert sessions_store[sid].transcript is not None
    assert sessions_store[sid].consent_audio_storage is False
    assert sessions_store[sid].consent_timestamp is not None


@pytest.mark.asyncio
async def test_create_session_unknown_format(client):
    """Unknown format_mode returns 400 (no transcription called)."""
    async with client as c:
        resp = await c.post(
            "/api/sessions",
            data={"format_mode": "INVALID"},
            files={"audio": ("speech.webm", DUMMY_AUDIO, "audio/webm")},
        )
    assert resp.status_code == 400
    assert "Unknown format_mode" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_create_session_disabled_format(client):
    """Disabled format_mode returns 400."""
    async with client as c:
        resp = await c.post(
            "/api/sessions",
            data={"format_mode": "PF"},
            files={"audio": ("speech.webm", DUMMY_AUDIO, "audio/webm")},
        )
    assert resp.status_code == 400
    assert "not enabled" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_create_session_empty_audio(client):
    """Empty audio file returns 400."""
    async with client as c:
        resp = await c.post(
            "/api/sessions",
            data={"format_mode": "OO"},
            files={"audio": ("speech.webm", b"", "audio/webm")},
        )
    assert resp.status_code == 400
    assert "empty" in resp.json()["detail"].lower()


@pytest.mark.asyncio
@patch("app.main.transcribe_audio", new_callable=AsyncMock)
async def test_create_session_with_custom_time_limit(mock_transcribe, client):
    """Custom time limit is accepted without error."""
    mock_transcribe.side_effect = lambda sid, _audio: _make_transcript(sid)
    async with client as c:
        resp = await c.post(
            "/api/sessions",
            data={"format_mode": "IX", "custom_time_limit": "300"},
            files={"audio": ("speech.wav", DUMMY_AUDIO, "audio/wav")},
        )
    assert resp.status_code == 201
    assert resp.json()["format_mode"] == "IX"


@pytest.mark.asyncio
async def test_create_session_invalid_custom_time_limit(client):
    """Non-positive custom_time_limit returns 400."""
    async with client as c:
        resp = await c.post(
            "/api/sessions",
            data={"format_mode": "OO", "custom_time_limit": "0"},
            files={"audio": ("speech.webm", DUMMY_AUDIO, "audio/webm")},
        )
    assert resp.status_code == 400
    assert "positive" in resp.json()["detail"].lower()


@pytest.mark.asyncio
@patch("app.main.transcribe_audio", new_callable=AsyncMock)
async def test_create_session_unique_ids(mock_transcribe, client):
    """Each session gets a unique session_id."""
    mock_transcribe.side_effect = lambda sid, _audio: _make_transcript(sid)
    ids = []
    async with client as c:
        for _ in range(3):
            resp = await c.post(
                "/api/sessions",
                data={"format_mode": "OO"},
                files={"audio": ("speech.webm", DUMMY_AUDIO, "audio/webm")},
            )
            ids.append(resp.json()["session_id"])
    assert len(set(ids)) == 3


@pytest.mark.asyncio
@patch("app.main.transcribe_audio", new_callable=AsyncMock)
async def test_create_session_low_audio_quality_returns_422(mock_transcribe, client):
    """LowAudioQualityError from transcription returns 422."""
    mock_transcribe.side_effect = LowAudioQualityError()
    async with client as c:
        resp = await c.post(
            "/api/sessions",
            data={"format_mode": "OO"},
            files={"audio": ("speech.webm", DUMMY_AUDIO, "audio/webm")},
        )
    assert resp.status_code == 422
    assert "audio quality" in resp.json()["detail"].lower()
    # Session and audio should be cleaned up
    assert len(sessions_store) == 0
    assert len(audio_store) == 0


@pytest.mark.asyncio
@patch("app.main.transcribe_audio", new_callable=AsyncMock)
async def test_create_session_with_consent_keeps_audio(mock_transcribe, client):
    """When consent_audio_storage is True, audio is kept in audio_store after transcription."""
    mock_transcribe.side_effect = lambda sid, _audio: _make_transcript(sid)
    async with client as c:
        resp = await c.post(
            "/api/sessions",
            data={"format_mode": "OO", "consent_audio_storage": "true"},
            files={"audio": ("speech.webm", DUMMY_AUDIO, "audio/webm")},
        )
    assert resp.status_code == 201
    body = resp.json()
    assert body["consent_audio_storage"] is True
    sid = body["session_id"]
    # Audio should be retained when consent is given
    assert sid in audio_store
    assert audio_store[sid] == DUMMY_AUDIO
    # Session records consent with timestamp
    session = sessions_store[sid]
    assert session.consent_audio_storage is True
    assert session.consent_timestamp is not None


@pytest.mark.asyncio
@patch("app.main.transcribe_audio", new_callable=AsyncMock)
async def test_create_session_without_consent_deletes_audio(mock_transcribe, client):
    """When consent_audio_storage is False (default), audio is deleted after transcription."""
    mock_transcribe.side_effect = lambda sid, _audio: _make_transcript(sid)
    async with client as c:
        resp = await c.post(
            "/api/sessions",
            data={"format_mode": "OO"},
            files={"audio": ("speech.webm", DUMMY_AUDIO, "audio/webm")},
        )
    assert resp.status_code == 201
    sid = resp.json()["session_id"]
    # Audio should be deleted after transcription
    assert sid not in audio_store
    # Session still exists with transcript
    assert sid in sessions_store
    assert sessions_store[sid].transcript is not None
