"""Transcript serialization, parsing, and human-readable formatting.

Thin wrappers around Pydantic's built-in JSON serialization for the
Transcript model, plus a readable text formatter with timestamp annotations.
"""

from app.models.schemas import Transcript


def serialize(transcript: Transcript) -> str:
    """Serialize a Transcript to a JSON string.

    Produces JSON containing word-level timestamps and metadata.

    Args:
        transcript: The Transcript object to serialize.

    Returns:
        A JSON string representation of the transcript.
    """
    return transcript.model_dump_json()


def parse(json_str: str) -> Transcript:
    """Parse a JSON string back into a Transcript object.

    Args:
        json_str: A JSON string produced by ``serialize()``.

    Returns:
        A reconstructed Transcript object.
    """
    return Transcript.model_validate_json(json_str)


def format_readable(transcript: Transcript) -> str:
    """Format a Transcript as human-readable text with timestamp annotations.

    Each word is shown on its own line with start/end times. The full text
    is appended at the end.

    Example output::

        [0.0s - 0.5s] Hello
        [0.6s - 1.0s] world

        Full text: Hello world

    Args:
        transcript: The Transcript object to format.

    Returns:
        A human-readable string with timestamp annotations.
    """
    lines: list[str] = []
    for w in transcript.words:
        lines.append(f"[{w.start_time}s - {w.end_time}s] {w.word}")

    if lines:
        lines.append("")  # blank line before full text

    lines.append(f"Full text: {transcript.full_text}")
    return "\n".join(lines)
