import uuid
import asyncio
import json
import logging
from datetime import UTC, datetime

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

logging.basicConfig(level=logging.INFO)

from app.config.formats import FORMAT_MODES, get_format_by_code
from app.models.schemas import (
    AgentRequest,
    AgentResponse,
    FeedbackItem,
    FormatMode,
    Score,
    Session,
    SessionCreateResponse,
)
from app.services.agents import AgentError, InvalidAgentTypeError, chat_with_agent
from app.services.feedback import FeedbackError, generate_feedback
from app.services.scoring import ScoringError, score_transcript
from app.services.transcription import LowAudioQualityError, transcribe_audio

app = FastAPI(title="NovaOrator", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory stores — sessions and raw audio bytes (not persisted by default)
sessions_store: dict[str, Session] = {}
audio_store: dict[str, bytes] = {}


@app.get("/health")
async def health_check():
    return {"status": "ok"}


@app.get("/api/formats", response_model=list[FormatMode])
async def get_formats():
    """Return the full list of format modes with enabled/disabled status."""
    return FORMAT_MODES


@app.post("/api/sessions", response_model=SessionCreateResponse, status_code=201)
async def create_session(
    audio: UploadFile = File(...),
    format_mode: str = Form(...),
    custom_time_limit: int | None = Form(None),
    consent_audio_storage: bool = Form(False),
):
    """Accept an audio recording and create a new coaching session.

    - Validates the format_mode code exists and is enabled.
    - Stores audio bytes in memory temporarily for transcription.
    - If consent_audio_storage is False (default), deletes audio after transcription (Req 16.1).
    - If consent_audio_storage is True, keeps audio in audio_store (simulating S3 for MVP).
    - Records consent decision with timestamp in session metadata (Req 16.2, 16.3).
    - Returns the new session_id, format_mode, created_at, transcript, and consent flag.
    """
    # Validate format mode
    fmt = get_format_by_code(format_mode)
    if fmt is None:
        raise HTTPException(status_code=400, detail=f"Unknown format_mode: {format_mode}")
    if not fmt.enabled:
        raise HTTPException(status_code=400, detail=f"Format mode '{format_mode}' is not enabled")

    # Validate custom_time_limit if provided
    if custom_time_limit is not None and custom_time_limit <= 0:
        raise HTTPException(status_code=400, detail="custom_time_limit must be a positive integer")

    # Read audio bytes into memory
    audio_bytes = await audio.read()
    if len(audio_bytes) == 0:
        raise HTTPException(status_code=400, detail="Audio file is empty")

    logging.info(
        "Received audio: %d bytes, format=%s, content_type=%s",
        len(audio_bytes), format_mode, audio.content_type,
    )

    # Create session with consent metadata
    session_id = str(uuid.uuid4())
    consent_ts = datetime.now(UTC)
    session = Session(
        session_id=session_id,
        format_mode=format_mode,
        consent_audio_storage=consent_audio_storage,
        consent_timestamp=consent_ts,
    )

    # Store in memory
    sessions_store[session_id] = session
    audio_store[session_id] = audio_bytes

    # Run transcription
    try:
        transcript = await transcribe_audio(session_id, audio_bytes)
        session.transcript = transcript
    except LowAudioQualityError as exc:
        # Clean up session on transcription failure
        sessions_store.pop(session_id, None)
        audio_store.pop(session_id, None)
        raise HTTPException(status_code=422, detail=str(exc))

    # Delete audio after transcription unless user consented to storage
    if not consent_audio_storage:
        audio_store.pop(session_id, None)

    return SessionCreateResponse(
        session_id=session.session_id,
        format_mode=session.format_mode,
        created_at=session.created_at.isoformat(),
        transcript=session.transcript,
        consent_audio_storage=session.consent_audio_storage,
    )

@app.post("/api/sessions/{session_id}/score", response_model=list[Score])
async def score_session(session_id: str):
    """Trigger rubric-based scoring on a session's stored transcript.

    Looks up the session, validates a transcript exists, calls the scoring
    service, stores the resulting scores on the session, and returns them.
    """
    session = sessions_store.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    if session.transcript is None:
        raise HTTPException(status_code=400, detail="Session has no transcript")

    try:
        scores = await score_transcript(
            session.transcript.full_text, session.format_mode
        )
    except ScoringError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    session.scores = scores
    return scores



@app.post("/api/sessions/{session_id}/feedback", response_model=list[FeedbackItem])
async def feedback_session(session_id: str):
    """Trigger feedback generation on a session's scored transcript.

    Looks up the session, validates a transcript and scores exist, calls the
    feedback service, stores the resulting feedback items on the session, and
    returns them sorted chronologically by timestamp.
    """
    session = sessions_store.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    if session.transcript is None:
        raise HTTPException(status_code=400, detail="Session has no transcript")

    if not session.scores:
        raise HTTPException(
            status_code=400,
            detail="Session has no scores; scoring must happen before feedback",
        )

    try:
        feedback_items = await generate_feedback(session.transcript, session.scores)
    except FeedbackError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    # Sort chronologically and store on session
    feedback_items.sort(key=lambda item: item.timestamp)
    session.feedback_items = feedback_items
    return feedback_items



@app.post("/api/sessions/{session_id}/agent", response_model=AgentResponse)
async def agent_interaction(session_id: str, body: AgentRequest):
    """Send a message to a specialised AI agent within a session.

    Looks up the session (preserving full context so switching agents
    doesn't lose history), invokes the requested agent, and returns
    the agent's response.
    """
    session = sessions_store.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")

    try:
        response_text = await chat_with_agent(
            body.agent_type, session, body.message
        )
    except InvalidAgentTypeError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except AgentError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    return AgentResponse(agent_type=body.agent_type, response=response_text)


@app.websocket("/ws/transcribe")
async def websocket_transcribe(ws: WebSocket):
    """Stream audio from the client and return live partial transcripts.

    The client sends binary audio frames (PCM 16-bit 16kHz mono).
    The server sends back JSON messages with partial/final transcript text.
    """
    await ws.accept()

    from app.services.streaming_transcription import start_streaming_transcription

    result_queue: asyncio.Queue = asyncio.Queue()
    audio_queue: asyncio.Queue = asyncio.Queue()

    async def audio_generator():
        while True:
            chunk = await audio_queue.get()
            if chunk is None:
                break
            yield chunk

    async def receive_audio():
        try:
            while True:
                data = await ws.receive_bytes()
                await audio_queue.put(data)
        except WebSocketDisconnect:
            await audio_queue.put(None)
        except Exception:
            await audio_queue.put(None)

    async def send_results():
        while True:
            result = await result_queue.get()
            if result["type"] == "done":
                break
            await ws.send_json(result)

    try:
        logging.info("WebSocket transcription: starting streaming session")
        await asyncio.gather(
            receive_audio(),
            start_streaming_transcription(audio_generator(), result_queue),
            send_results(),
        )
    except Exception as exc:
        logging.error("WebSocket transcription error: %s %s", type(exc).__name__, exc, exc_info=True)
    finally:
        try:
            await ws.close()
        except Exception:
            pass
