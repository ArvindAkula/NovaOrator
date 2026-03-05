"""Tests for transcript serialization, parsing, and readable formatting."""

import json

import pytest

from app.models.schemas import Transcript, TranscriptWord
from app.services.transcript_serde import format_readable, parse, serialize


# --- Fixtures ---


def _make_transcript(
    session_id: str = "sess-1",
    words: list[TranscriptWord] | None = None,
    full_text: str = "Hello world",
    metadata: dict[str, str] | None = None,
) -> Transcript:
    if words is None:
        words = [
            TranscriptWord(word="Hello", start_time=0.0, end_time=0.5),
            TranscriptWord(word="world", start_time=0.6, end_time=1.0),
        ]
    return Transcript(
        session_id=session_id,
        words=words,
        full_text=full_text,
        metadata=metadata or {},
    )


# --- serialize tests ---


class TestSerialize:
    def test_produces_valid_json(self):
        t = _make_transcript()
        result = serialize(t)
        parsed = json.loads(result)
        assert isinstance(parsed, dict)

    def test_includes_session_id(self):
        t = _make_transcript(session_id="abc-123")
        parsed = json.loads(serialize(t))
        assert parsed["session_id"] == "abc-123"

    def test_includes_word_level_timestamps(self):
        t = _make_transcript()
        parsed = json.loads(serialize(t))
        assert len(parsed["words"]) == 2
        assert parsed["words"][0]["word"] == "Hello"
        assert parsed["words"][0]["start_time"] == 0.0
        assert parsed["words"][0]["end_time"] == 0.5

    def test_includes_metadata(self):
        t = _make_transcript(metadata={"key": "value"})
        parsed = json.loads(serialize(t))
        assert parsed["metadata"] == {"key": "value"}

    def test_empty_transcript(self):
        t = _make_transcript(words=[], full_text="")
        result = serialize(t)
        parsed = json.loads(result)
        assert parsed["words"] == []
        assert parsed["full_text"] == ""


# --- parse tests ---


class TestParse:
    def test_reconstructs_transcript(self):
        t = _make_transcript()
        json_str = serialize(t)
        restored = parse(json_str)
        assert restored == t

    def test_preserves_word_timestamps(self):
        t = _make_transcript()
        restored = parse(serialize(t))
        assert restored.words[0].start_time == 0.0
        assert restored.words[0].end_time == 0.5
        assert restored.words[1].word == "world"

    def test_preserves_metadata(self):
        t = _make_transcript(metadata={"confidence": "0.95"})
        restored = parse(serialize(t))
        assert restored.metadata == {"confidence": "0.95"}

    def test_invalid_json_raises(self):
        with pytest.raises(Exception):
            parse("not valid json")

    def test_empty_words_round_trip(self):
        t = _make_transcript(words=[], full_text="")
        assert parse(serialize(t)) == t


# --- format_readable tests ---


class TestFormatReadable:
    def test_includes_timestamp_annotations(self):
        t = _make_transcript()
        result = format_readable(t)
        assert "[0.0s - 0.5s] Hello" in result
        assert "[0.6s - 1.0s] world" in result

    def test_includes_full_text(self):
        t = _make_transcript()
        result = format_readable(t)
        assert "Full text: Hello world" in result

    def test_blank_line_before_full_text(self):
        t = _make_transcript()
        result = format_readable(t)
        lines = result.split("\n")
        # Find the "Full text:" line and check the line before it is blank
        ft_idx = next(i for i, l in enumerate(lines) if l.startswith("Full text:"))
        assert lines[ft_idx - 1] == ""

    def test_empty_transcript(self):
        t = _make_transcript(words=[], full_text="")
        result = format_readable(t)
        assert result == "Full text: "

    def test_single_word(self):
        t = _make_transcript(
            words=[TranscriptWord(word="Hi", start_time=0.0, end_time=0.3)],
            full_text="Hi",
        )
        result = format_readable(t)
        assert "[0.0s - 0.3s] Hi" in result
        assert "Full text: Hi" in result
