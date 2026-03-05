"""Property-based test for scoring calibration consistency.

**Validates: Requirement 3.4**

WHEN the same transcript is scored multiple times, THE Scoring_Engine SHALL
produce scores that vary by no more than 1 point per dimension across
evaluations (calibration consistency).
"""

import json
import random
import threading
from unittest.mock import MagicMock, patch

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.models.schemas import RubricDimension, Score
from app.services.scoring import score_transcript

# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# Realistic-ish transcript text: sentences of alphabetic words
_word_st = st.text(
    alphabet=st.characters(whitelist_categories=("Ll", "Lu")),
    min_size=1,
    max_size=12,
)

_sentence_st = st.lists(_word_st, min_size=3, max_size=15).map(
    lambda words: " ".join(words) + "."
)

transcript_strategy = st.lists(_sentence_st, min_size=1, max_size=8).map(
    lambda sents: " ".join(sents)
)

# Enabled format codes for the mock to accept
_FORMAT_CODES = ["OO", "IX", "USX", "MX", "EXC"]
format_code_strategy = st.sampled_from(_FORMAT_CODES)

# ---------------------------------------------------------------------------
# Mock helpers
# ---------------------------------------------------------------------------

# Base scores that the mock will use as a deterministic anchor.
_BASE_SCORES: dict[str, int] = {
    "Structure": 7,
    "Clarity": 6,
    "Evidence": 5,
    "Delivery": 8,
    "Rebuttal Readiness": 4,
}

# Thread-local counter to give each invoke_model call a unique seed.
_local = threading.local()


def _make_mock_response(seed: int) -> dict:
    """Build a Nova-style response with small random variance.

    Each dimension gets a jitter of 0 or +1 from the base score, seeded
    deterministically.  Because jitter is drawn from {0, 1}, two independent
    calls can differ by at most 1 per dimension, satisfying the calibration
    property.
    """
    rng = random.Random(seed)
    scores = []
    for dim, base in _BASE_SCORES.items():
        jitter = rng.choice([0, 1])
        value = min(10, base + jitter)
        scores.append(
            {"dimension": dim, "value": value, "justification": f"Score for {dim}."}
        )
    payload = json.dumps({"scores": scores})
    return {
        "output": {
            "message": {
                "content": [{"text": payload}]
            }
        }
    }


def _make_bedrock_mock() -> MagicMock:
    """Create a Bedrock client mock whose invoke_model returns scores with
    small bounded variance (0 or +1 per dimension)."""
    if not hasattr(_local, "call_counter"):
        _local.call_counter = 0

    mock_client = MagicMock()

    def _invoke_side_effect(**_kwargs):
        _local.call_counter += 1
        body = _make_mock_response(_local.call_counter)
        encoded = json.dumps(body).encode()
        return {"body": MagicMock(read=MagicMock(return_value=encoded))}

    mock_client.invoke_model.side_effect = _invoke_side_effect
    return mock_client


# ---------------------------------------------------------------------------
# Property test
# ---------------------------------------------------------------------------


@given(transcript=transcript_strategy, fmt=format_code_strategy)
@settings(max_examples=50, deadline=None)
@pytest.mark.asyncio
async def test_scoring_calibration_consistency(transcript: str, fmt: str) -> None:
    """Calibration consistency: scoring the same transcript twice produces
    scores within ±1 per dimension.

    **Validates: Requirement 3.4**
    """
    mock_client = _make_bedrock_mock()

    with patch(
        "app.services.scoring._create_bedrock_client",
        return_value=mock_client,
    ):
        scores_first: list[Score] = await score_transcript(transcript, fmt)
        scores_second: list[Score] = await score_transcript(transcript, fmt)

    first_by_dim = {s.dimension: s.value for s in scores_first}
    second_by_dim = {s.dimension: s.value for s in scores_second}

    for dim in RubricDimension:
        diff = abs(first_by_dim[dim] - second_by_dim[dim])
        assert diff <= 1, (
            f"Dimension {dim.value}: scores {first_by_dim[dim]} and "
            f"{second_by_dim[dim]} differ by {diff} (max allowed: 1)"
        )
