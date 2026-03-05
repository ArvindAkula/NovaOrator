"""Scoring service using Amazon Nova reasoning model via Bedrock Runtime.

Evaluates a speech transcript against format-specific rubric weights and
produces a Score (1–10 with justification) for each rubric dimension.
"""

import json
import logging
from typing import Any

import boto3

from app.config.formats import get_format_by_code
from app.models.schemas import FormatMode, RubricDimension, Score

logger = logging.getLogger(__name__)

MODEL_ID = "us.amazon.nova-2-lite-v1:0"


class ScoringError(Exception):
    """Raised when the scoring service encounters an unrecoverable error."""


class FormatNotFoundError(ScoringError):
    """Raised when the requested format mode code is not found."""

    def __init__(self, code: str):
        super().__init__(f"Format mode '{code}' not found.")


def _create_bedrock_client() -> Any:
    """Create a boto3 bedrock-runtime client."""
    return boto3.client("bedrock-runtime", region_name="us-east-1")


def _build_rubric_prompt(transcript_text: str, format_mode: FormatMode) -> str:
    """Build the rubric scoring prompt for the Nova reasoning model.

    The prompt instructs the model to score each rubric dimension 1–10 with a
    brief justification, taking format-specific weights into account.
    """
    weights_description = "\n".join(
        f"  - {dim}: weight {w:.0%}" for dim, w in format_mode.rubric_weights.items()
    )

    return f"""You are an expert Speech and Debate judge. Score the following speech transcript against the rubric dimensions listed below.

**Format:** {format_mode.name} ({format_mode.code})

**Rubric Dimensions and Weights:**
{weights_description}

**Instructions:**
1. For EACH rubric dimension, assign a score from 1 to 10 (1 = poor, 10 = excellent).
2. Provide a brief justification (1–2 sentences) for each score explaining what the speaker did well or poorly.
3. Provide a concrete improvement tip (1–2 sentences) for each dimension — a specific, actionable suggestion the speaker can apply in their next practice.
4. Consider the weight of each dimension — higher-weighted dimensions should receive more careful evaluation.
5. Return your response as valid JSON in EXACTLY this format (no extra text):

{{"scores": [
  {{"dimension": "Structure", "value": 8, "justification": "...", "improvement": "..."}},
  {{"dimension": "Clarity", "value": 7, "justification": "...", "improvement": "..."}},
  {{"dimension": "Evidence", "value": 6, "justification": "...", "improvement": "..."}},
  {{"dimension": "Delivery", "value": 7, "justification": "...", "improvement": "..."}},
  {{"dimension": "Rebuttal Readiness", "value": 5, "justification": "...", "improvement": "..."}}
]}}

**Transcript:**
{transcript_text}"""


def _build_invoke_payload(prompt: str) -> dict[str, Any]:
    """Build the Bedrock invoke_model request body for Nova reasoning."""
    return {
        "messages": [{"role": "user", "content": [{"text": prompt}]}],
        "inferenceConfig": {
            "maxTokens": 1024,
            "temperature": 0.1,
        },
    }


# Map display names to RubricDimension enum values
_DIMENSION_LOOKUP: dict[str, RubricDimension] = {
    d.value.lower(): d for d in RubricDimension
}


def _parse_scores_response(response_body: dict[str, Any]) -> list[Score]:
    """Parse the Nova model response into a list of Score objects.

    Expects the model output to contain a JSON block with a ``scores`` array.

    Raises:
        ScoringError: If the response cannot be parsed into valid scores.
    """
    try:
        # Nova response structure: output.message.content[0].text
        content = response_body["output"]["message"]["content"]
        raw_text = content[0]["text"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ScoringError(f"Unexpected response structure: {exc}") from exc

    # The model may wrap JSON in markdown fences — strip them
    text = raw_text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]  # drop opening fence line
    if text.endswith("```"):
        text = text.rsplit("```", 1)[0]
    text = text.strip()

    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ScoringError(f"Model did not return valid JSON: {exc}") from exc

    raw_scores = data.get("scores")
    if not isinstance(raw_scores, list):
        raise ScoringError("Response JSON missing 'scores' array.")

    scores: list[Score] = []
    for item in raw_scores:
        dim_name = str(item.get("dimension", "")).lower()
        dimension = _DIMENSION_LOOKUP.get(dim_name)
        if dimension is None:
            raise ScoringError(f"Unknown rubric dimension: {item.get('dimension')}")

        value = int(item.get("value", 0))
        if not 1 <= value <= 10:
            raise ScoringError(
                f"Score value {value} out of range for {item.get('dimension')}"
            )

        scores.append(
            Score(
                dimension=dimension,
                value=value,
                justification=str(item.get("justification", "")),
                improvement=str(item.get("improvement", "")),
            )
        )

    if len(scores) != len(RubricDimension):
        raise ScoringError(
            f"Expected {len(RubricDimension)} scores, got {len(scores)}."
        )

    return scores


async def score_transcript(
    transcript_text: str, format_mode_code: str
) -> list[Score]:
    """Score a transcript against the rubric for the given format mode.

    Args:
        transcript_text: The full text of the speech transcript.
        format_mode_code: The code of the active FormatMode (e.g. "OO").

    Returns:
        A list of Score objects, one per rubric dimension.

    Raises:
        FormatNotFoundError: If the format_mode_code is not recognised.
        ScoringError: If the model response cannot be parsed.
    """
    format_mode = get_format_by_code(format_mode_code)
    if format_mode is None:
        raise FormatNotFoundError(format_mode_code)

    prompt = _build_rubric_prompt(transcript_text, format_mode)
    payload = _build_invoke_payload(prompt)

    client = _create_bedrock_client()
    response = client.invoke_model(
        modelId=MODEL_ID,
        contentType="application/json",
        accept="application/json",
        body=json.dumps(payload),
    )

    response_body = json.loads(response["body"].read())

    scores = _parse_scores_response(response_body)

    logger.info(
        "Scoring complete for format %s: %s",
        format_mode_code,
        {s.dimension.value: s.value for s in scores},
    )

    return scores
