"""Tests for the multi-agent AI coaching service."""

import json
from unittest.mock import MagicMock, patch

import pytest

from app.models.schemas import (
    RubricDimension,
    Score,
    Session,
    Transcript,
    TranscriptWord,
)
from app.services.agents import (
    AgentError,
    AgentType,
    InvalidAgentTypeError,
    _build_invoke_payload,
    _build_session_context,
    _format_scores_summary,
    _format_transcript_text,
    _parse_agent_response,
    _resolve_agent_type,
    chat_with_agent,
    COACH_SYSTEM_PROMPT,
    JUDGE_SYSTEM_PROMPT,
)


# --- Helpers ---

SAMPLE_WORDS = [
    TranscriptWord(word="Climate", start_time=0.0, end_time=0.5),
    TranscriptWord(word="change", start_time=0.5, end_time=1.0),
    TranscriptWord(word="is", start_time=1.0, end_time=1.2),
    TranscriptWord(word="urgent", start_time=1.2, end_time=1.6),
]

SAMPLE_TRANSCRIPT = Transcript(
    session_id="test-session-1",
    words=SAMPLE_WORDS,
    full_text="Climate change is urgent",
    metadata={},
)

SAMPLE_SCORES = [
    Score(dimension=RubricDimension.STRUCTURE, value=7, justification="Solid structure."),
    Score(dimension=RubricDimension.CLARITY, value=8, justification="Very clear."),
    Score(dimension=RubricDimension.EVIDENCE, value=5, justification="Needs more data."),
    Score(dimension=RubricDimension.DELIVERY, value=6, justification="Pacing uneven."),
    Score(dimension=RubricDimension.REBUTTAL_READINESS, value=4, justification="Weak rebuttals."),
]

SAMPLE_SESSION = Session(
    session_id="test-session-1",
    format_mode="OO",
    transcript=SAMPLE_TRANSCRIPT,
    scores=SAMPLE_SCORES,
    feedback_items=[],
)


def _make_nova_response(text: str) -> dict:
    """Wrap text in the Nova response envelope."""
    return {
        "output": {
            "message": {
                "content": [{"text": text}]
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


# --- AgentType enum tests ---


class TestAgentType:
    def test_judge_value(self):
        assert AgentType.JUDGE.value == "judge"

    def test_coach_value(self):
        assert AgentType.COACH.value == "coach"


# --- _resolve_agent_type tests ---


class TestResolveAgentType:
    def test_resolves_judge(self):
        assert _resolve_agent_type("judge") == AgentType.JUDGE

    def test_resolves_coach(self):
        assert _resolve_agent_type("coach") == AgentType.COACH

    def test_case_insensitive(self):
        assert _resolve_agent_type("JUDGE") == AgentType.JUDGE
        assert _resolve_agent_type("Coach") == AgentType.COACH

    def test_raises_on_unknown_type(self):
        with pytest.raises(InvalidAgentTypeError, match="Unknown agent type"):
            _resolve_agent_type("opponent")


# --- _format_transcript_text tests ---


class TestFormatTranscriptText:
    def test_returns_full_text(self):
        result = _format_transcript_text(SAMPLE_TRANSCRIPT)
        assert result == "Climate change is urgent"

    def test_falls_back_to_words(self):
        transcript = Transcript(
            session_id="s1",
            words=SAMPLE_WORDS,
            full_text="",
            metadata={},
        )
        result = _format_transcript_text(transcript)
        assert "Climate" in result
        assert "urgent" in result

    def test_returns_placeholder_for_none(self):
        result = _format_transcript_text(None)
        assert "No transcript" in result

    def test_returns_placeholder_for_empty_transcript(self):
        transcript = Transcript(session_id="s1", words=[], full_text="", metadata={})
        result = _format_transcript_text(transcript)
        assert "No transcript" in result


# --- _format_scores_summary tests ---


class TestFormatScoresSummary:
    def test_formats_scores(self):
        result = _format_scores_summary(SAMPLE_SCORES)
        assert "Structure: 7/10" in result
        assert "Needs more data." in result

    def test_empty_scores(self):
        result = _format_scores_summary([])
        assert "No scores" in result


# --- _build_session_context tests ---


class TestBuildSessionContext:
    def test_includes_format_mode(self):
        ctx = _build_session_context(SAMPLE_SESSION)
        assert "OO" in ctx

    def test_includes_transcript(self):
        ctx = _build_session_context(SAMPLE_SESSION)
        assert "Climate change is urgent" in ctx

    def test_includes_scores(self):
        ctx = _build_session_context(SAMPLE_SESSION)
        assert "Structure: 7/10" in ctx

    def test_handles_session_without_transcript(self):
        session = Session(
            session_id="s2", format_mode="IX", transcript=None, scores=[]
        )
        ctx = _build_session_context(session)
        assert "No transcript" in ctx
        assert "No scores" in ctx


# --- _build_invoke_payload tests ---


class TestBuildInvokePayload:
    def test_includes_system_prompt(self):
        payload = _build_invoke_payload("sys prompt", "context", "hello")
        assert payload["system"] == [{"text": "sys prompt"}]

    def test_includes_user_message_with_context(self):
        payload = _build_invoke_payload("sys", "ctx", "msg")
        user_text = payload["messages"][0]["content"][0]["text"]
        assert "ctx" in user_text
        assert "msg" in user_text

    def test_inference_config(self):
        payload = _build_invoke_payload("sys", "ctx", "msg")
        assert payload["inferenceConfig"]["maxTokens"] == 2048
        assert payload["inferenceConfig"]["temperature"] == 0.4


# --- _parse_agent_response tests ---


class TestParseAgentResponse:
    def test_extracts_text(self):
        body = _make_nova_response("Here is my feedback.")
        assert _parse_agent_response(body) == "Here is my feedback."

    def test_raises_on_missing_output(self):
        with pytest.raises(AgentError, match="Unexpected response structure"):
            _parse_agent_response({})

    def test_raises_on_empty_content(self):
        body = {"output": {"message": {"content": []}}}
        with pytest.raises(AgentError, match="Unexpected response structure"):
            _parse_agent_response(body)


# --- chat_with_agent integration tests ---


class TestChatWithAgent:
    @pytest.mark.asyncio
    async def test_judge_returns_response(self):
        response_body = _make_nova_response("Your structure was solid but evidence was lacking.")
        mock_client = _make_bedrock_mock(response_body)

        with patch("app.services.agents._create_bedrock_client", return_value=mock_client):
            result = await chat_with_agent("judge", SAMPLE_SESSION, "How was my speech?")

        assert "structure was solid" in result

    @pytest.mark.asyncio
    async def test_coach_returns_response(self):
        response_body = _make_nova_response("Try the 2-minute drill to improve pacing.")
        mock_client = _make_bedrock_mock(response_body)

        with patch("app.services.agents._create_bedrock_client", return_value=mock_client):
            result = await chat_with_agent("coach", SAMPLE_SESSION, "What should I practice?")

        assert "2-minute drill" in result

    @pytest.mark.asyncio
    async def test_uses_correct_model_id(self):
        response_body = _make_nova_response("feedback")
        mock_client = _make_bedrock_mock(response_body)

        with patch("app.services.agents._create_bedrock_client", return_value=mock_client):
            await chat_with_agent("judge", SAMPLE_SESSION, "Rate me")

        call_kwargs = mock_client.invoke_model.call_args[1]
        assert call_kwargs["modelId"] == "us.amazon.nova-2-lite-v1:0"

    @pytest.mark.asyncio
    async def test_judge_prompt_uses_judge_system_prompt(self):
        response_body = _make_nova_response("feedback")
        mock_client = _make_bedrock_mock(response_body)

        with patch("app.services.agents._create_bedrock_client", return_value=mock_client):
            await chat_with_agent("judge", SAMPLE_SESSION, "Score me")

        call_kwargs = mock_client.invoke_model.call_args[1]
        sent_body = json.loads(call_kwargs["body"])
        system_text = sent_body["system"][0]["text"]
        assert system_text == JUDGE_SYSTEM_PROMPT

    @pytest.mark.asyncio
    async def test_coach_prompt_uses_coach_system_prompt(self):
        response_body = _make_nova_response("tips")
        mock_client = _make_bedrock_mock(response_body)

        with patch("app.services.agents._create_bedrock_client", return_value=mock_client):
            await chat_with_agent("coach", SAMPLE_SESSION, "Help me")

        call_kwargs = mock_client.invoke_model.call_args[1]
        sent_body = json.loads(call_kwargs["body"])
        system_text = sent_body["system"][0]["text"]
        assert system_text == COACH_SYSTEM_PROMPT

    @pytest.mark.asyncio
    async def test_prompt_includes_session_context(self):
        response_body = _make_nova_response("feedback")
        mock_client = _make_bedrock_mock(response_body)

        with patch("app.services.agents._create_bedrock_client", return_value=mock_client):
            await chat_with_agent("judge", SAMPLE_SESSION, "Evaluate")

        call_kwargs = mock_client.invoke_model.call_args[1]
        sent_body = json.loads(call_kwargs["body"])
        user_text = sent_body["messages"][0]["content"][0]["text"]
        assert "Climate change is urgent" in user_text
        assert "OO" in user_text
        assert "Structure: 7/10" in user_text

    @pytest.mark.asyncio
    async def test_prompt_includes_user_message(self):
        response_body = _make_nova_response("feedback")
        mock_client = _make_bedrock_mock(response_body)

        with patch("app.services.agents._create_bedrock_client", return_value=mock_client):
            await chat_with_agent("judge", SAMPLE_SESSION, "What about my evidence?")

        call_kwargs = mock_client.invoke_model.call_args[1]
        sent_body = json.loads(call_kwargs["body"])
        user_text = sent_body["messages"][0]["content"][0]["text"]
        assert "What about my evidence?" in user_text

    @pytest.mark.asyncio
    async def test_raises_on_invalid_agent_type(self):
        with pytest.raises(InvalidAgentTypeError, match="Unknown agent type"):
            await chat_with_agent("opponent", SAMPLE_SESSION, "hello")
