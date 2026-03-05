"""Feedback generator service using Amazon Nova reasoning model via Bedrock Runtime.

Takes a scored transcript and produces timestamped, actionable feedback items
that reference specific moments in the speech.
"""

import json
import logging
from typing import Any

import boto3

from app.models.schemas import FeedbackItem, RubricDimension, Score, Transcript

logger = logging.getLogger(__name__)

MODEL_ID = "us.amazon.nova-2-lite-v1:0"


class FeedbackError(Exception):
    """Raised when the feedback service encounters an unrecoverable error."""


def _create_bedrock_client() -> Any:
    """Create a boto3 bedrock-runtime client."""
    return boto3.client("bedrock-runtime", region_name="us-east-1")


def _format_transcript_with_timestamps(transcript: Transcript) -> str:
    """Format transcript words with timestamps for the prompt."""
    if not transcript.words:
        return transcript.full_text

    lines: list[str] = []
    for w in transcript.words:
        lines.append(f"[{w.start_time:.1f}s] {w.word}")
    return " ".join(lines)


def _build_feedback_prompt(transcript: Transcript, scores: list[Score]) -> str:
    """Build the feedback generation prompt for the Nova reasoning model."""
    timestamped_text = _format_transcript_with_timestamps(transcript)

    scores_description = "\n".join(
        f"  - {s.dimension.value}: {s.value}/10 — {s.justification}"
        for s in scores
    )

    return f"""You are an expert Speech and Debate coach. Given the following scored transcript, produce actionable feedback items tied to specific moments in the speech.

**Scores:**
{scores_description}

**Instructions:**
1. Produce at least 3 actionable feedback items.
2. Each item MUST reference a specific timestamp from the transcript.
3. Each item MUST include a short excerpt from the transcript near that timestamp.
4. Each item MUST include a concrete, actionable suggestion for improvement.
5. Each item MUST be categorized by one of these rubric dimensions: Structure, Clarity, Evidence, Delivery, Rebuttal Readiness.
6. Focus on the weakest-scoring dimensions first, but cover multiple dimensions.
7. Return your response as valid JSON in EXACTLY this format (no extra text):

{{"feedback": [
  {{"timestamp": 1.5, "excerpt": "exact words from transcript", "suggestion": "concrete improvement suggestion", "rubric_dimension": "Structure"}},
  {{"timestamp": 15.2, "excerpt": "exact words from transcript", "suggestion": "concrete improvement suggestion", "rubric_dimension": "Clarity"}},
  {{"timestamp": 30.0, "excerpt": "exact words from transcript", "suggestion": "concrete improvement suggestion", "rubric_dimension": "Delivery"}}
]}}

**Transcript (with timestamps):**
{timestamped_text}"""


def _build_invoke_payload(prompt: str) -> dict[str, Any]:
    """Build the Bedrock invoke_model request body for Nova reasoning."""
    return {
        "messages": [{"role": "user", "content": [{"text": prompt}]}],
        "inferenceConfig": {
            "maxTokens": 2048,
            "temperature": 0.3,
        },
    }


# Map display names to RubricDimension enum values
_DIMENSION_LOOKUP: dict[str, RubricDimension] = {
    d.value.lower(): d for d in RubricDimension
}


def _parse_feedback_response(response_body: dict[str, Any]) -> list[FeedbackItem]:
    """Parse the Nova model response into a list of FeedbackItem objects.

    Raises:
        FeedbackError: If the response cannot be parsed into valid feedback items.
    """
    try:
        content = response_body["output"]["message"]["content"]
        raw_text = content[0]["text"]
    except (KeyError, IndexError, TypeError) as exc:
        raise FeedbackError(f"Unexpected response structure: {exc}") from exc

    # Strip markdown fences if present
    text = raw_text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
    if text.endswith("```"):
        text = text.rsplit("```", 1)[0]
    text = text.strip()

    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise FeedbackError(f"Model did not return valid JSON: {exc}") from exc

    raw_items = data.get("feedback")
    if not isinstance(raw_items, list):
        raise FeedbackError("Response JSON missing 'feedback' array.")

    if len(raw_items) < 3:
        raise FeedbackError(
            f"Expected at least 3 feedback items, got {len(raw_items)}."
        )

    items: list[FeedbackItem] = []
    for entry in raw_items:
        dim_name = str(entry.get("rubric_dimension", "")).lower()
        dimension = _DIMENSION_LOOKUP.get(dim_name)
        if dimension is None:
            raise FeedbackError(
                f"Unknown rubric dimension: {entry.get('rubric_dimension')}"
            )

        timestamp = float(entry.get("timestamp", -1))
        if timestamp < 0:
            raise FeedbackError(
                f"Invalid timestamp: {entry.get('timestamp')}"
            )

        items.append(
            FeedbackItem(
                timestamp=timestamp,
                excerpt=str(entry.get("excerpt", "")),
                suggestion=str(entry.get("suggestion", "")),
                rubric_dimension=dimension,
            )
        )

    # Sort by timestamp (chronological order)
    items.sort(key=lambda item: item.timestamp)
    return items


async def generate_feedback(
    transcript: Transcript, scores: list[Score]
) -> list[FeedbackItem]:
    """Generate timestamped actionable feedback for a scored transcript.

    Args:
        transcript: The speech transcript with word-level timestamps.
        scores: The rubric scores for the transcript.

    Returns:
        A list of FeedbackItem objects sorted by timestamp.

    Raises:
        FeedbackError: If the model response cannot be parsed.
    """
    prompt = _build_feedback_prompt(transcript, scores)
    payload = _build_invoke_payload(prompt)

    client = _create_bedrock_client()
    response = client.invoke_model(
        modelId=MODEL_ID,
        contentType="application/json",
        accept="application/json",
        body=json.dumps(payload),
    )

    response_body = json.loads(response["body"].read())
    items = _parse_feedback_response(response_body)

    logger.info(
        "Feedback generation complete: %d items produced",
        len(items),
    )

    return items
