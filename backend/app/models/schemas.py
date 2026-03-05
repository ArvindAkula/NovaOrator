"""Shared Pydantic data models for NovaOrator."""

from datetime import UTC, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class FormatCategory(str, Enum):
    """Categories for NSDA event formats."""

    DEBATE = "Debate"
    SPEECH_COMMENTARY_ORIGINAL = "Speech (Commentary & Original)"
    SPEECH_INTERPRETATION = "Speech (Interpretation)"


class FormatMode(BaseModel):
    """Configuration for a debate/speech format mode."""

    name: str
    code: str
    category: FormatCategory
    time_limit_seconds: int
    rubric_weights: dict[str, float] = Field(
        default_factory=dict,
        description="Mapping of rubric dimension name to weight (float).",
    )
    enabled: bool = False


class RubricDimension(str, Enum):
    """Rubric scoring dimensions."""

    STRUCTURE = "Structure"
    CLARITY = "Clarity"
    EVIDENCE = "Evidence"
    DELIVERY = "Delivery"
    REBUTTAL_READINESS = "Rebuttal Readiness"


class Score(BaseModel):
    """A single rubric dimension score."""

    dimension: RubricDimension
    value: int = Field(ge=1, le=10, description="Score from 1 to 10.")
    justification: str
    improvement: str = Field(default="", description="Actionable tip to improve in this dimension.")


class TranscriptWord(BaseModel):
    """A single word with timing information."""

    word: str
    start_time: float = Field(ge=0, description="Start time in seconds.")
    end_time: float = Field(ge=0, description="End time in seconds.")


class Transcript(BaseModel):
    """A speech transcript with word-level timestamps."""

    session_id: str
    words: list[TranscriptWord] = Field(default_factory=list)
    full_text: str = ""
    metadata: dict[str, str] = Field(default_factory=dict)


class FeedbackItem(BaseModel):
    """A single timestamped feedback item."""

    timestamp: float = Field(ge=0, description="Timestamp in seconds.")
    excerpt: str
    suggestion: str
    rubric_dimension: RubricDimension


class Session(BaseModel):
    """A coaching session."""

    session_id: str
    format_mode: str = Field(description="FormatMode code string.")
    transcript: Optional[Transcript] = None
    scores: list[Score] = Field(default_factory=list)
    feedback_items: list[FeedbackItem] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    consent_audio_storage: bool = Field(
        default=False,
        description="Whether the user consented to storing raw audio.",
    )
    consent_timestamp: Optional[datetime] = Field(
        default=None,
        description="Timestamp when the consent decision was recorded.",
    )


class SessionCreateResponse(BaseModel):
    """Response returned when a new session is created."""

    session_id: str
    format_mode: str
    created_at: str
    transcript: Optional[Transcript] = None
    consent_audio_storage: bool = False


class AgentRequest(BaseModel):
    """Request body for agent interaction."""

    agent_type: str = Field(description="Agent type: 'judge' or 'coach'.")
    message: str = Field(description="User message to the agent.")


class AgentResponse(BaseModel):
    """Response from an agent interaction."""

    agent_type: str = Field(description="The agent type that responded.")
    response: str = Field(description="The agent's response text.")




