"""Transcription service using Amazon Transcribe.

Converts audio bytes to a Transcript with word-level timestamps.
Raises LowAudioQualityError when average confidence falls below threshold.
"""

import json
import logging
import time
import uuid
from typing import Any

import boto3

from app.models.schemas import Transcript, TranscriptWord

logger = logging.getLogger(__name__)

CONFIDENCE_THRESHOLD = 0.3


class LowAudioQualityError(Exception):
    """Raised when audio quality is too low for reliable transcription."""

    def __init__(self, message: str | None = None):
        super().__init__(
            message
            or (
                "Audio quality is too low to produce a reliable transcript. "
                "Please try improving your microphone placement or reducing "
                "background noise."
            )
        )


def _create_transcribe_client() -> Any:
    """Create a boto3 Transcribe client."""
    return boto3.client("transcribe", region_name="us-east-1")


def _create_s3_client() -> Any:
    """Create a boto3 S3 client."""
    return boto3.client("s3", region_name="us-east-1")


TRANSCRIBE_BUCKET = "nova-orator-transcribe-temp"


def _ensure_bucket_exists(s3_client: Any) -> None:
    """Create the temp S3 bucket if it doesn't exist."""
    try:
        s3_client.head_bucket(Bucket=TRANSCRIBE_BUCKET)
    except s3_client.exceptions.ClientError:
        # us-east-1 doesn't use LocationConstraint
        s3_client.create_bucket(Bucket=TRANSCRIBE_BUCKET)


def _parse_transcribe_result(
    session_id: str, result: dict[str, Any]
) -> tuple[Transcript, float]:
    """Parse Amazon Transcribe JSON result into a Transcript and avg confidence."""
    words: list[TranscriptWord] = []
    confidence_scores: list[float] = []

    transcripts = result.get("results", {}).get("items", [])
    for item in transcripts:
        if item.get("type") == "pronunciation":
            word_text = item.get("alternatives", [{}])[0].get("content", "")
            confidence = float(
                item.get("alternatives", [{}])[0].get("confidence", "0.0")
            )
            start = float(item.get("start_time", 0.0))
            end = float(item.get("end_time", 0.0))

            words.append(TranscriptWord(word=word_text, start_time=start, end_time=end))
            confidence_scores.append(confidence)

    full_text_segments = result.get("results", {}).get("transcripts", [])
    full_text = full_text_segments[0].get("transcript", "") if full_text_segments else " ".join(w.word for w in words)

    avg_confidence = (
        sum(confidence_scores) / len(confidence_scores) if confidence_scores else 0.0
    )

    transcript = Transcript(
        session_id=session_id,
        words=words,
        full_text=full_text,
        metadata={"average_confidence": f"{avg_confidence:.3f}"},
    )
    return transcript, avg_confidence


async def transcribe_audio(session_id: str, audio_bytes: bytes) -> Transcript:
    """Transcribe audio bytes using Amazon Transcribe.

    Uploads audio to S3, starts a transcription job, polls for completion,
    and parses the result.

    Args:
        session_id: The session identifier to associate with the transcript.
        audio_bytes: Raw audio data to transcribe.

    Returns:
        A Transcript with word-level timestamps and full text.

    Raises:
        LowAudioQualityError: If average word confidence is below the threshold.
    """
    s3_client = _create_s3_client()
    transcribe_client = _create_transcribe_client()

    _ensure_bucket_exists(s3_client)

    # Upload audio to S3
    s3_key = f"audio/{session_id}/{uuid.uuid4()}.webm"
    s3_client.put_object(Bucket=TRANSCRIBE_BUCKET, Key=s3_key, Body=audio_bytes)
    media_uri = f"s3://{TRANSCRIBE_BUCKET}/{s3_key}"

    logger.info(
        "Uploaded %d bytes to %s for session %s", len(audio_bytes), media_uri, session_id
    )

    job_name = f"nova-orator-{session_id}-{uuid.uuid4().hex[:8]}"

    try:
        transcribe_client.start_transcription_job(
            TranscriptionJobName=job_name,
            Media={"MediaFileUri": media_uri},
            LanguageCode="en-US",
        )

        # Poll for completion
        while True:
            status = transcribe_client.get_transcription_job(
                TranscriptionJobName=job_name
            )
            job_status = status["TranscriptionJob"]["TranscriptionJobStatus"]

            if job_status == "COMPLETED":
                break
            elif job_status == "FAILED":
                reason = status["TranscriptionJob"].get("FailureReason", "Unknown")
                raise LowAudioQualityError(
                    f"Transcription failed: {reason}. Try improving microphone placement."
                )

            time.sleep(1)

        # Get the transcript result
        transcript_uri = status["TranscriptionJob"]["Transcript"]["TranscriptFileUri"]

        # Fetch the JSON result from the URI
        import urllib.request
        with urllib.request.urlopen(transcript_uri) as resp:
            result = json.loads(resp.read().decode("utf-8"))

        transcript, avg_confidence = _parse_transcribe_result(session_id, result)

        logger.info(
            "Transcription complete for session %s: %d words, confidence=%.3f",
            session_id,
            len(transcript.words),
            avg_confidence,
        )

        if avg_confidence < CONFIDENCE_THRESHOLD:
            transcript.metadata["quality_warning"] = (
                "Audio quality is low — the transcript may contain errors. "
                "Try improving your microphone placement or reducing background noise."
            )
            logger.warning(
                "Low confidence (%.3f) for session %s — returning with warning",
                avg_confidence,
                session_id,
            )

        return transcript

    finally:
        # Clean up S3 audio file
        try:
            s3_client.delete_object(Bucket=TRANSCRIBE_BUCKET, Key=s3_key)
        except Exception:
            logger.warning("Failed to clean up S3 audio file: %s", s3_key)

        # Clean up transcription job
        try:
            transcribe_client.delete_transcription_job(TranscriptionJobName=job_name)
        except Exception:
            pass
