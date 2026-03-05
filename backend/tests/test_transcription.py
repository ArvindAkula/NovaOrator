"""Tests for the transcription service (Amazon Transcribe)."""

import json
from unittest.mock import MagicMock, patch

import pytest

from app.models.schemas import Transcript, TranscriptWord
from app.services.transcription import (
    CONFIDENCE_THRESHOLD,
    LowAudioQualityError,
    _parse_transcribe_result,
    transcribe_audio,
)

# --- Fixtures and helpers ---

DUMMY_AUDIO = b"\x00\x01\x02\x03" * 100


def _make_transcribe_result(items: list[dict], full_text: str = "") -> dict:
    """Build a mock Amazon Transcribe JSON result."""
    return {
        "results": {
            "transcripts": [{"transcript": full_text}] if full_text else [],
            "items": items,
        }
    }


def _make_word_item(
    word: str, start: float, end: float, confidence: float
) -> dict:
    return {
        "type": "pronunciation",
        "alternatives": [{"content": word, "confidence": str(confidence)}],
        "start_time": str(start),
        "end_time": str(end),
    }


HIGH_CONFIDENCE_ITEMS = [
    _make_word_item("Hello", 0.0, 0.5, 0.95),
    _make_word_item("world", 0.6, 1.0, 0.92),
]

LOW_CONFIDENCE_ITEMS = [
    _make_word_item("um", 0.0, 0.3, 0.1),
    _make_word_item("what", 0.4, 0.7, 0.2),
]


# --- _parse_transcribe_result tests ---


class TestParseTranscribeResult:
    def test_parses_words_with_timestamps(self):
        result = _make_transcribe_result(HIGH_CONFIDENCE_ITEMS, "Hello world")
        transcript, avg_conf = _parse_transcribe_result("sess-1", result)

        assert isinstance(transcript, Transcript)
        assert transcript.session_id == "sess-1"
        assert len(transcript.words) == 2
        assert transcript.words[0].word == "Hello"
        assert transcript.words[0].start_time == 0.0
        assert transcript.words[0].end_time == 0.5
        assert transcript.words[1].word == "world"

    def test_builds_full_text_from_transcripts(self):
        result = _make_transcribe_result(HIGH_CONFIDENCE_ITEMS, "Hello world")
        transcript, _ = _parse_transcribe_result("sess-1", result)
        assert transcript.full_text == "Hello world"

    def test_falls_back_to_joined_words_when_no_transcripts(self):
        result = {"results": {"transcripts": [], "items": HIGH_CONFIDENCE_ITEMS}}
        transcript, _ = _parse_transcribe_result("sess-1", result)
        assert transcript.full_text == "Hello world"

    def test_computes_average_confidence(self):
        result = _make_transcribe_result(HIGH_CONFIDENCE_ITEMS, "Hello world")
        _, avg_conf = _parse_transcribe_result("sess-1", result)
        assert abs(avg_conf - 0.935) < 0.01

    def test_empty_results(self):
        result = {"results": {"transcripts": [], "items": []}}
        transcript, avg_conf = _parse_transcribe_result("sess-1", result)
        assert transcript.words == []
        assert transcript.full_text == ""
        assert avg_conf == 0.0

    def test_stores_confidence_in_metadata(self):
        result = _make_transcribe_result(HIGH_CONFIDENCE_ITEMS, "Hello world")
        transcript, _ = _parse_transcribe_result("sess-1", result)
        assert "average_confidence" in transcript.metadata


# --- LowAudioQualityError tests ---


class TestLowAudioQualityError:
    def test_default_message(self):
        err = LowAudioQualityError()
        assert "microphone" in str(err).lower()
        assert "background noise" in str(err).lower()

    def test_custom_message(self):
        err = LowAudioQualityError("Custom error")
        assert str(err) == "Custom error"


# --- transcribe_audio tests ---


class TestTranscribeAudio:
    @pytest.mark.asyncio
    async def test_returns_transcript_on_high_confidence(self):
        result = _make_transcribe_result(HIGH_CONFIDENCE_ITEMS, "Hello world")
        result_json = json.dumps(result).encode("utf-8")

        mock_s3 = MagicMock()
        mock_transcribe = MagicMock()
        mock_transcribe.get_transcription_job.return_value = {
            "TranscriptionJob": {
                "TranscriptionJobStatus": "COMPLETED",
                "Transcript": {"TranscriptFileUri": "https://example.com/result.json"},
            }
        }

        with (
            patch("app.services.transcription._create_s3_client", return_value=mock_s3),
            patch("app.services.transcription._create_transcribe_client", return_value=mock_transcribe),
            patch("app.services.transcription._ensure_bucket_exists"),
            patch("urllib.request.urlopen") as mock_urlopen,
        ):
            mock_resp = MagicMock()
            mock_resp.read.return_value = result_json
            mock_resp.__enter__ = MagicMock(return_value=mock_resp)
            mock_resp.__exit__ = MagicMock(return_value=False)
            mock_urlopen.return_value = mock_resp

            transcript = await transcribe_audio("sess-1", DUMMY_AUDIO)

        assert isinstance(transcript, Transcript)
        assert transcript.session_id == "sess-1"
        assert len(transcript.words) == 2
        assert transcript.full_text == "Hello world"

    @pytest.mark.asyncio
    async def test_returns_warning_on_low_confidence(self):
        result = _make_transcribe_result(LOW_CONFIDENCE_ITEMS, "um what")
        result_json = json.dumps(result).encode("utf-8")

        mock_s3 = MagicMock()
        mock_transcribe = MagicMock()
        mock_transcribe.get_transcription_job.return_value = {
            "TranscriptionJob": {
                "TranscriptionJobStatus": "COMPLETED",
                "Transcript": {"TranscriptFileUri": "https://example.com/result.json"},
            }
        }

        with (
            patch("app.services.transcription._create_s3_client", return_value=mock_s3),
            patch("app.services.transcription._create_transcribe_client", return_value=mock_transcribe),
            patch("app.services.transcription._ensure_bucket_exists"),
            patch("urllib.request.urlopen") as mock_urlopen,
        ):
            mock_resp = MagicMock()
            mock_resp.read.return_value = result_json
            mock_resp.__enter__ = MagicMock(return_value=mock_resp)
            mock_resp.__exit__ = MagicMock(return_value=False)
            mock_urlopen.return_value = mock_resp

            transcript = await transcribe_audio("sess-1", DUMMY_AUDIO)
            assert "quality_warning" in transcript.metadata

    @pytest.mark.asyncio
    async def test_raises_on_failed_job(self):
        mock_s3 = MagicMock()
        mock_transcribe = MagicMock()
        mock_transcribe.get_transcription_job.return_value = {
            "TranscriptionJob": {
                "TranscriptionJobStatus": "FAILED",
                "FailureReason": "Bad audio format",
            }
        }

        with (
            patch("app.services.transcription._create_s3_client", return_value=mock_s3),
            patch("app.services.transcription._create_transcribe_client", return_value=mock_transcribe),
            patch("app.services.transcription._ensure_bucket_exists"),
        ):
            with pytest.raises(LowAudioQualityError, match="Bad audio format"):
                await transcribe_audio("sess-1", DUMMY_AUDIO)
