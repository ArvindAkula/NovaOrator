"""Streaming transcription service using Amazon Transcribe Streaming.

Provides real-time partial transcript results over a WebSocket connection.
"""

import asyncio
import logging
from typing import AsyncGenerator

from amazon_transcribe.client import TranscribeStreamingClient
from amazon_transcribe.handlers import TranscriptResultStreamHandler
from amazon_transcribe.model import TranscriptEvent

logger = logging.getLogger(__name__)


class StreamingTranscriptHandler(TranscriptResultStreamHandler):
    """Collects partial and final transcript results from the streaming API."""

    def __init__(self, output_stream, result_queue: asyncio.Queue):
        super().__init__(output_stream)
        self._queue = result_queue

    async def handle_transcript_event(self, transcript_event: TranscriptEvent):
        results = transcript_event.transcript.results
        for result in results:
            if result.alternatives:
                text = result.alternatives[0].transcript or ""
                await self._queue.put({
                    "type": "partial" if result.is_partial else "final",
                    "text": text,
                    "result_id": result.result_id,
                })


async def start_streaming_transcription(
    audio_generator: AsyncGenerator[bytes, None],
    result_queue: asyncio.Queue,
) -> None:
    """Stream audio chunks to Amazon Transcribe and put results on the queue.

    Args:
        audio_generator: Async generator yielding raw audio bytes (PCM 16-bit 16kHz).
        result_queue: Queue where partial/final transcript results are placed.
    """
    client = TranscribeStreamingClient(region="us-east-1")

    stream = await client.start_stream_transcription(
        language_code="en-US",
        media_sample_rate_hz=16000,
        media_encoding="pcm",
    )

    async def write_chunks():
        async for chunk in audio_generator:
            await stream.input_stream.send_audio_event(audio_chunk=chunk)
        await stream.input_stream.end_stream()

    handler = StreamingTranscriptHandler(stream.output_stream, result_queue)

    await asyncio.gather(write_chunks(), handler.handle_events())

    # Signal completion
    await result_queue.put({"type": "done"})
