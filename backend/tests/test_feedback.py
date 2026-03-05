"""Tests for the feedback generator service."""

import json
from unittest.mock import MagicMock, patch

import pytest

from app.models.schemas import (
    FeedbackItem,
    RubricDimension,
    Score,
    Transcript,
    TranscriptWord,
)
from app.services.feedback import (
    FeedbackError,
    _build_feedback_prompt,
    _format_transcript_with_timestamps,
    _parse_feedback_response,
    generate_feedback,
)


# --- Helpers ---


SAMPLE_WORDS = [
    TranscriptWord(word="Climate", start_time=0.0, end_time=0.5),
    TranscriptWord(word="change", start_time=0.5, end_time=1.0),
    TranscriptWord(word="is", start_time=1.0, end_time=1.2),
    TranscriptWord(word="the", start_time=1.2, end_time=1.4),
    TranscriptWord(word="defining", start_time=1.4, end_time=1.8),
    TranscriptWord(word="challenge", start_time=1.8, end_time=2.3),
]

SAMPLE_TRANSCRIPT = Transcript(
    session_id="test-session-1",
    words=SAMPLE_WORDS,
    full_text="Climate change is the defining challenge",
    metadata={},
)

SAMPLE_SCORES = [
    Score(dimension=RubricDimension.STRUCTURE, value=8, justification="Good organization."),
    Score(dimension=RubricDimension.CLARITY, value=7, justification="Clear language."),
    Score(dimension=RubricDimension.EVIDENCE, value=5, justification="Weak evidence."),
    Score(dimension=RubricDimension.DELIVERY, value=6, justification="Uneven pacing."),
    Score(dimension=RubricDimension.REBUTTAL_READINESS, value=4, justification="No rebuttals."),
]


def _make_feedback_json(
    items: list[dict] | None = None,
) -> dict:
    """Build a well-formed feedback JSON payload."""
    if items is None:
        items = [
            {
                "timestamp": 0.5,
                "excerpt": "Climate change",
                "suggestion": "Start with a stronger hook to grab attention.",
                "rubric_dimension": "Structure",
            },
            {
                "timestamp": 1.4,
                "excerpt": "defining challenge",
                "suggestion": "Provide specific data to support this claim.",
                "rubric_dimension": "Evidence",
            },
            {
                "timestamp": 1.8,
                "excerpt": "challenge",
                "suggestion": "Slow down at key transitions for emphasis.",
                "rubric_dimension": "Delivery",
            },
        ]
    return {"feedback": items}


def _make_nova_response(feedback_json: dict) -> dict:
    """Wrap feedback JSON in the Nova response envelope."""
    return {
        "output": {
            "message": {
                "content": [{"text": json.dumps(feedback_json)}]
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


# --- _format_transcript_with_timestamps tests ---


class TestFormatTranscriptWithTimestamps:
    def test_formats_words_with_timestamps(self):
        result = _format_transcript_with_timestamps(SAMPLE_TRANSCRIPT)
        assert "[0.0s] Climate" in result
        assert "[0.5s] change" in result

    def test_falls_back_to_full_text_when_no_words(self):
        transcript = Transcript(
            session_id="s1", words=[], full_text="Hello world", metadata={}
        )
        result = _format_transcript_with_timestamps(transcript)
        assert result == "Hello world"


# --- _build_feedback_prompt tests ---


class TestBuildFeedbackPrompt:
    def test_includes_timestamped_transcript(self):
        prompt = _build_feedback_prompt(SAMPLE_TRANSCRIPT, SAMPLE_SCORES)
        assert "[0.0s] Climate" in prompt

    def test_includes_scores(self):
        prompt = _build_feedback_prompt(SAMPLE_TRANSCRIPT, SAMPLE_SCORES)
        assert "Structure: 8/10" in prompt
        assert "Evidence: 5/10" in prompt

    def test_includes_justifications(self):
        prompt = _build_feedback_prompt(SAMPLE_TRANSCRIPT, SAMPLE_SCORES)
        assert "Good organization." in prompt
        assert "Weak evidence." in prompt

    def test_requests_at_least_three_items(self):
        prompt = _build_feedback_prompt(SAMPLE_TRANSCRIPT, SAMPLE_SCORES)
        assert "at least 3" in prompt

    def test_includes_all_rubric_dimensions(self):
        prompt = _build_feedback_prompt(SAMPLE_TRANSCRIPT, SAMPLE_SCORES)
        for dim in RubricDimension:
            assert dim.value in prompt


# --- _parse_feedback_response tests ---


class TestParseFeedbackResponse:
    def test_parses_valid_response(self):
        body = _make_nova_response(_make_feedback_json())
        items = _parse_feedback_response(body)
        assert len(items) == 3
        assert all(isinstance(i, FeedbackItem) for i in items)

    def test_sorts_by_timestamp(self):
        unsorted_items = [
            {"timestamp": 5.0, "excerpt": "e3", "suggestion": "s3", "rubric_dimension": "Delivery"},
            {"timestamp": 1.0, "excerpt": "e1", "suggestion": "s1", "rubric_dimension": "Structure"},
            {"timestamp": 3.0, "excerpt": "e2", "suggestion": "s2", "rubric_dimension": "Clarity"},
        ]
        body = _make_nova_response({"feedback": unsorted_items})
        items = _parse_feedback_response(body)
        timestamps = [i.timestamp for i in items]
        assert timestamps == [1.0, 3.0, 5.0]

    def test_maps_dimensions_correctly(self):
        body = _make_nova_response(_make_feedback_json())
        items = _parse_feedback_response(body)
        dims = [i.rubric_dimension for i in items]
        assert RubricDimension.STRUCTURE in dims
        assert RubricDimension.EVIDENCE in dims
        assert RubricDimension.DELIVERY in dims

    def test_handles_markdown_fenced_json(self):
        raw_json = json.dumps(_make_feedback_json())
        fenced = f"```json\n{raw_json}\n```"
        body = {"output": {"message": {"content": [{"text": fenced}]}}}
        items = _parse_feedback_response(body)
        assert len(items) == 3

    def test_raises_on_missing_output_key(self):
        with pytest.raises(FeedbackError, match="Unexpected response structure"):
            _parse_feedback_response({})

    def test_raises_on_invalid_json(self):
        body = {"output": {"message": {"content": [{"text": "not json"}]}}}
        with pytest.raises(FeedbackError, match="valid JSON"):
            _parse_feedback_response(body)

    def test_raises_on_missing_feedback_array(self):
        body = _make_nova_response({"other": "data"})
        with pytest.raises(FeedbackError, match="missing 'feedback' array"):
            _parse_feedback_response(body)

    def test_raises_on_fewer_than_three_items(self):
        data = {"feedback": [
            {"timestamp": 1.0, "excerpt": "e", "suggestion": "s", "rubric_dimension": "Structure"},
            {"timestamp": 2.0, "excerpt": "e", "suggestion": "s", "rubric_dimension": "Clarity"},
        ]}
        body = _make_nova_response(data)
        with pytest.raises(FeedbackError, match="at least 3"):
            _parse_feedback_response(body)

    def test_raises_on_unknown_dimension(self):
        bad_items = [
            {"timestamp": 1.0, "excerpt": "e", "suggestion": "s", "rubric_dimension": "Nonexistent"},
            {"timestamp": 2.0, "excerpt": "e", "suggestion": "s", "rubric_dimension": "Structure"},
            {"timestamp": 3.0, "excerpt": "e", "suggestion": "s", "rubric_dimension": "Clarity"},
        ]
        body = _make_nova_response({"feedback": bad_items})
        with pytest.raises(FeedbackError, match="Unknown rubric dimension"):
            _parse_feedback_response(body)

    def test_raises_on_negative_timestamp(self):
        bad_items = [
            {"timestamp": -1.0, "excerpt": "e", "suggestion": "s", "rubric_dimension": "Structure"},
            {"timestamp": 2.0, "excerpt": "e", "suggestion": "s", "rubric_dimension": "Clarity"},
            {"timestamp": 3.0, "excerpt": "e", "suggestion": "s", "rubric_dimension": "Delivery"},
        ]
        body = _make_nova_response({"feedback": bad_items})
        with pytest.raises(FeedbackError, match="Invalid timestamp"):
            _parse_feedback_response(body)


# --- generate_feedback tests ---


class TestGenerateFeedback:
    @pytest.mark.asyncio
    async def test_returns_feedback_items(self):
        response_body = _make_nova_response(_make_feedback_json())
        mock_client = _make_bedrock_mock(response_body)

        with patch(
            "app.services.feedback._create_bedrock_client",
            return_value=mock_client,
        ):
            items = await generate_feedback(SAMPLE_TRANSCRIPT, SAMPLE_SCORES)

        assert len(items) == 3
        assert all(isinstance(i, FeedbackItem) for i in items)

    @pytest.mark.asyncio
    async def test_items_sorted_by_timestamp(self):
        unsorted = [
            {"timestamp": 10.0, "excerpt": "e", "suggestion": "s", "rubric_dimension": "Delivery"},
            {"timestamp": 1.0, "excerpt": "e", "suggestion": "s", "rubric_dimension": "Structure"},
            {"timestamp": 5.0, "excerpt": "e", "suggestion": "s", "rubric_dimension": "Clarity"},
        ]
        response_body = _make_nova_response({"feedback": unsorted})
        mock_client = _make_bedrock_mock(response_body)

        with patch(
            "app.services.feedback._create_bedrock_client",
            return_value=mock_client,
        ):
            items = await generate_feedback(SAMPLE_TRANSCRIPT, SAMPLE_SCORES)

        timestamps = [i.timestamp for i in items]
        assert timestamps == [1.0, 5.0, 10.0]

    @pytest.mark.asyncio
    async def test_invokes_bedrock_with_correct_model(self):
        response_body = _make_nova_response(_make_feedback_json())
        mock_client = _make_bedrock_mock(response_body)

        with patch(
            "app.services.feedback._create_bedrock_client",
            return_value=mock_client,
        ):
            await generate_feedback(SAMPLE_TRANSCRIPT, SAMPLE_SCORES)

        call_kwargs = mock_client.invoke_model.call_args[1]
        assert call_kwargs["modelId"] == "us.amazon.nova-2-lite-v1:0"

    @pytest.mark.asyncio
    async def test_prompt_contains_transcript_timestamps(self):
        response_body = _make_nova_response(_make_feedback_json())
        mock_client = _make_bedrock_mock(response_body)

        with patch(
            "app.services.feedback._create_bedrock_client",
            return_value=mock_client,
        ):
            await generate_feedback(SAMPLE_TRANSCRIPT, SAMPLE_SCORES)

        call_kwargs = mock_client.invoke_model.call_args[1]
        sent_body = json.loads(call_kwargs["body"])
        prompt_text = sent_body["messages"][0]["content"][0]["text"]
        assert "[0.0s] Climate" in prompt_text

    @pytest.mark.asyncio
    async def test_prompt_contains_scores(self):
        response_body = _make_nova_response(_make_feedback_json())
        mock_client = _make_bedrock_mock(response_body)

        with patch(
            "app.services.feedback._create_bedrock_client",
            return_value=mock_client,
        ):
            await generate_feedback(SAMPLE_TRANSCRIPT, SAMPLE_SCORES)

        call_kwargs = mock_client.invoke_model.call_args[1]
        sent_body = json.loads(call_kwargs["body"])
        prompt_text = sent_body["messages"][0]["content"][0]["text"]
        assert "Evidence: 5/10" in prompt_text
