"""Tests for the scoring service."""

import json
from unittest.mock import MagicMock, patch

import pytest

from app.models.schemas import RubricDimension, Score
from app.services.scoring import (
    FormatNotFoundError,
    ScoringError,
    _build_rubric_prompt,
    _parse_scores_response,
    score_transcript,
)


# --- Helpers ---

SAMPLE_TRANSCRIPT = (
    "Climate change is the defining challenge of our generation. "
    "The evidence is clear: global temperatures have risen by 1.1 degrees "
    "Celsius since pre-industrial times. We must act now."
)


def _make_scores_json(
    structure: int = 8,
    clarity: int = 7,
    evidence: int = 6,
    delivery: int = 7,
    rebuttal: int = 5,
) -> dict:
    """Build a well-formed scores JSON payload."""
    return {
        "scores": [
            {"dimension": "Structure", "value": structure, "justification": "Good organization."},
            {"dimension": "Clarity", "value": clarity, "justification": "Clear language."},
            {"dimension": "Evidence", "value": evidence, "justification": "Some evidence cited."},
            {"dimension": "Delivery", "value": delivery, "justification": "Steady pace."},
            {"dimension": "Rebuttal Readiness", "value": rebuttal, "justification": "Limited rebuttal prep."},
        ]
    }


def _make_nova_response(scores_json: dict) -> dict:
    """Wrap scores JSON in the Nova response envelope."""
    return {
        "output": {
            "message": {
                "content": [{"text": json.dumps(scores_json)}]
            }
        }
    }


def _make_bedrock_mock(response_body: dict) -> MagicMock:
    """Create a mock Bedrock client that returns the given response body."""
    encoded = json.dumps(response_body).encode()
    mock_client = MagicMock()
    mock_client.invoke_model.return_value = {
        "body": MagicMock(read=MagicMock(return_value=encoded))
    }
    return mock_client


# --- _build_rubric_prompt tests ---


class TestBuildRubricPrompt:
    def test_includes_transcript_text(self):
        from app.config.formats import get_format_by_code

        fmt = get_format_by_code("OO")
        prompt = _build_rubric_prompt(SAMPLE_TRANSCRIPT, fmt)
        assert SAMPLE_TRANSCRIPT in prompt

    def test_includes_format_name(self):
        from app.config.formats import get_format_by_code

        fmt = get_format_by_code("OO")
        prompt = _build_rubric_prompt(SAMPLE_TRANSCRIPT, fmt)
        assert "Original Oratory" in prompt
        assert "OO" in prompt

    def test_includes_all_dimensions(self):
        from app.config.formats import get_format_by_code

        fmt = get_format_by_code("OO")
        prompt = _build_rubric_prompt(SAMPLE_TRANSCRIPT, fmt)
        for dim in RubricDimension:
            assert dim.value in prompt

    def test_includes_weight_percentages(self):
        from app.config.formats import get_format_by_code

        fmt = get_format_by_code("OO")
        prompt = _build_rubric_prompt(SAMPLE_TRANSCRIPT, fmt)
        # OO has Delivery at 30%
        assert "30%" in prompt


# --- _parse_scores_response tests ---


class TestParseScoresResponse:
    def test_parses_valid_response(self):
        body = _make_nova_response(_make_scores_json())
        scores = _parse_scores_response(body)
        assert len(scores) == 5
        assert all(isinstance(s, Score) for s in scores)

    def test_maps_dimensions_correctly(self):
        body = _make_nova_response(_make_scores_json())
        scores = _parse_scores_response(body)
        dims = {s.dimension for s in scores}
        assert dims == set(RubricDimension)

    def test_preserves_values(self):
        body = _make_nova_response(_make_scores_json(structure=9, clarity=4))
        scores = _parse_scores_response(body)
        by_dim = {s.dimension: s for s in scores}
        assert by_dim[RubricDimension.STRUCTURE].value == 9
        assert by_dim[RubricDimension.CLARITY].value == 4

    def test_preserves_justifications(self):
        body = _make_nova_response(_make_scores_json())
        scores = _parse_scores_response(body)
        assert all(s.justification for s in scores)

    def test_handles_markdown_fenced_json(self):
        raw_json = json.dumps(_make_scores_json())
        fenced = f"```json\n{raw_json}\n```"
        body = {"output": {"message": {"content": [{"text": fenced}]}}}
        scores = _parse_scores_response(body)
        assert len(scores) == 5

    def test_raises_on_missing_output_key(self):
        with pytest.raises(ScoringError, match="Unexpected response structure"):
            _parse_scores_response({})

    def test_raises_on_invalid_json(self):
        body = {"output": {"message": {"content": [{"text": "not json"}]}}}
        with pytest.raises(ScoringError, match="valid JSON"):
            _parse_scores_response(body)

    def test_raises_on_missing_scores_array(self):
        body = _make_nova_response({"other": "data"})
        with pytest.raises(ScoringError, match="missing 'scores' array"):
            _parse_scores_response(body)

    def test_raises_on_unknown_dimension(self):
        bad = _make_scores_json()
        bad["scores"][0]["dimension"] = "Nonexistent"
        body = _make_nova_response(bad)
        with pytest.raises(ScoringError, match="Unknown rubric dimension"):
            _parse_scores_response(body)

    def test_raises_on_score_out_of_range(self):
        bad = _make_scores_json(structure=11)
        body = _make_nova_response(bad)
        with pytest.raises(ScoringError, match="out of range"):
            _parse_scores_response(body)

    def test_raises_on_wrong_number_of_scores(self):
        data = _make_scores_json()
        data["scores"] = data["scores"][:3]  # only 3 of 5
        body = _make_nova_response(data)
        with pytest.raises(ScoringError, match="Expected 5 scores"):
            _parse_scores_response(body)


# --- score_transcript tests ---


class TestScoreTranscript:
    @pytest.mark.asyncio
    async def test_returns_scores_for_valid_input(self):
        response_body = _make_nova_response(_make_scores_json())
        mock_client = _make_bedrock_mock(response_body)

        with patch(
            "app.services.scoring._create_bedrock_client",
            return_value=mock_client,
        ):
            scores = await score_transcript(SAMPLE_TRANSCRIPT, "OO")

        assert len(scores) == 5
        assert all(isinstance(s, Score) for s in scores)

    @pytest.mark.asyncio
    async def test_raises_for_unknown_format(self):
        with pytest.raises(FormatNotFoundError):
            await score_transcript(SAMPLE_TRANSCRIPT, "NONEXISTENT")

    @pytest.mark.asyncio
    async def test_invokes_bedrock_with_correct_model(self):
        response_body = _make_nova_response(_make_scores_json())
        mock_client = _make_bedrock_mock(response_body)

        with patch(
            "app.services.scoring._create_bedrock_client",
            return_value=mock_client,
        ):
            await score_transcript(SAMPLE_TRANSCRIPT, "OO")

        call_kwargs = mock_client.invoke_model.call_args[1]
        assert call_kwargs["modelId"] == "us.amazon.nova-2-lite-v1:0"

    @pytest.mark.asyncio
    async def test_sends_json_content_type(self):
        response_body = _make_nova_response(_make_scores_json())
        mock_client = _make_bedrock_mock(response_body)

        with patch(
            "app.services.scoring._create_bedrock_client",
            return_value=mock_client,
        ):
            await score_transcript(SAMPLE_TRANSCRIPT, "OO")

        call_kwargs = mock_client.invoke_model.call_args[1]
        assert call_kwargs["contentType"] == "application/json"

    @pytest.mark.asyncio
    async def test_prompt_contains_transcript(self):
        response_body = _make_nova_response(_make_scores_json())
        mock_client = _make_bedrock_mock(response_body)

        with patch(
            "app.services.scoring._create_bedrock_client",
            return_value=mock_client,
        ):
            await score_transcript(SAMPLE_TRANSCRIPT, "OO")

        call_kwargs = mock_client.invoke_model.call_args[1]
        sent_body = json.loads(call_kwargs["body"])
        prompt_text = sent_body["messages"][0]["content"][0]["text"]
        assert SAMPLE_TRANSCRIPT in prompt_text

    @pytest.mark.asyncio
    async def test_works_with_different_format(self):
        response_body = _make_nova_response(_make_scores_json())
        mock_client = _make_bedrock_mock(response_body)

        with patch(
            "app.services.scoring._create_bedrock_client",
            return_value=mock_client,
        ):
            scores = await score_transcript(SAMPLE_TRANSCRIPT, "IX")

        assert len(scores) == 5
