"""Multi-agent AI coaching service using Amazon Nova reasoning model via Bedrock Runtime.

Provides specialised Coach and Judge agents that share the same Nova model
endpoint but use distinct system prompts and session context windows.
"""

import json
import logging
from enum import Enum
from typing import Any

import boto3

from app.models.schemas import Score, Session, Transcript

logger = logging.getLogger(__name__)

MODEL_ID = "us.amazon.nova-2-lite-v1:0"


class AgentType(str, Enum):
    """Supported agent types."""

    JUDGE = "judge"
    COACH = "coach"


class AgentError(Exception):
    """Raised when the agent service encounters an unrecoverable error."""


class InvalidAgentTypeError(AgentError):
    """Raised when an unsupported agent_type is requested."""

    def __init__(self, agent_type: str):
        super().__init__(f"Unknown agent type: '{agent_type}'. Use 'judge' or 'coach'.")


JUDGE_SYSTEM_PROMPT = (
    "You are a Flow Judge evaluating speeches. Score using the rubric, be strict "
    "but fair, provide specific feedback. Reference the rubric dimensions "
    "(Structure, Clarity, Evidence, Delivery, Rebuttal Readiness) and cite "
    "concrete moments from the transcript when giving feedback. Maintain a "
    "formal, authoritative tone consistent with an experienced debate judge."
)

COACH_SYSTEM_PROMPT = (
    "You are a supportive debate coach. Provide practice tips, drill suggestions, "
    "and encouragement relevant to the format. Focus on actionable advice the "
    "student can apply in their next practice session. Be warm and motivating "
    "while still being honest about areas that need work."
)


_SYSTEM_PROMPTS: dict[AgentType, str] = {
    AgentType.JUDGE: JUDGE_SYSTEM_PROMPT,
    AgentType.COACH: COACH_SYSTEM_PROMPT,
}


def _create_bedrock_client() -> Any:
    """Create a boto3 bedrock-runtime client."""
    return boto3.client("bedrock-runtime", region_name="us-east-1")


def _format_scores_summary(scores: list[Score]) -> str:
    """Format scores into a concise summary string."""
    if not scores:
        return "No scores available yet."
    return "\n".join(
        f"  - {s.dimension.value}: {s.value}/10 — {s.justification}"
        for s in scores
    )


def _format_transcript_text(transcript: Transcript | None) -> str:
    """Extract readable text from a transcript."""
    if transcript is None:
        return "No transcript available yet."
    if transcript.full_text:
        return transcript.full_text
    if transcript.words:
        return " ".join(w.word for w in transcript.words)
    return "No transcript available yet."


def _build_session_context(session: Session) -> str:
    """Build a context block summarising the current session state."""
    transcript_text = _format_transcript_text(session.transcript)
    scores_summary = _format_scores_summary(session.scores)

    return (
        f"**Active Format:** {session.format_mode}\n\n"
        f"**Transcript:**\n{transcript_text}\n\n"
        f"**Scores:**\n{scores_summary}"
    )


def _build_invoke_payload(
    system_prompt: str, session_context: str, user_message: str
) -> dict[str, Any]:
    """Build the Bedrock invoke_model request body with system prompt and messages."""
    return {
        "system": [{"text": system_prompt}],
        "messages": [
            {
                "role": "user",
                "content": [
                    {"text": f"{session_context}\n\n---\n\n{user_message}"}
                ],
            }
        ],
        "inferenceConfig": {
            "maxTokens": 2048,
            "temperature": 0.4,
        },
    }


def _parse_agent_response(response_body: dict[str, Any]) -> str:
    """Extract the text response from the Nova model output.

    Raises:
        AgentError: If the response structure is unexpected.
    """
    try:
        content = response_body["output"]["message"]["content"]
        return content[0]["text"]
    except (KeyError, IndexError, TypeError) as exc:
        raise AgentError(f"Unexpected response structure: {exc}") from exc


def _resolve_agent_type(agent_type: str) -> AgentType:
    """Resolve a string agent_type to the AgentType enum.

    Raises:
        InvalidAgentTypeError: If the agent_type is not recognised.
    """
    try:
        return AgentType(agent_type.lower())
    except ValueError:
        raise InvalidAgentTypeError(agent_type)


async def chat_with_agent(
    agent_type: str, session: Session, user_message: str
) -> str:
    """Send a message to a specialised agent and return its response.

    Args:
        agent_type: Either ``"judge"`` or ``"coach"``.
        session: The current coaching session with transcript, scores, and format.
        user_message: The student's message to the agent.

    Returns:
        The agent's response text.

    Raises:
        InvalidAgentTypeError: If *agent_type* is not recognised.
        AgentError: If the model response cannot be parsed.
    """
    resolved = _resolve_agent_type(agent_type)
    system_prompt = _SYSTEM_PROMPTS[resolved]
    session_context = _build_session_context(session)

    payload = _build_invoke_payload(system_prompt, session_context, user_message)

    client = _create_bedrock_client()
    response = client.invoke_model(
        modelId=MODEL_ID,
        contentType="application/json",
        accept="application/json",
        body=json.dumps(payload),
    )

    response_body = json.loads(response["body"].read())
    text = _parse_agent_response(response_body)

    logger.info("Agent '%s' responded (%d chars)", resolved.value, len(text))
    return text
