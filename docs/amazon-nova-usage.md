# How Amazon Nova Is Used in NovaOrator

## Overview

NovaOrator uses **Amazon Nova 2 Lite** via **Amazon Bedrock Runtime** as its core AI engine. The model powers three distinct capabilities: rubric-based scoring, timestamped feedback generation, and interactive multi-agent coaching. All three use the same model ID (`amazon.nova-2-lite-v1:0`) but with different prompts, system instructions, and inference parameters.

Additionally, **Amazon Transcribe** (both batch and streaming) handles speech-to-text conversion, and **Amazon S3** provides temporary audio storage during the transcription pipeline.

## AWS Services Used

### 1. Amazon Bedrock — Nova 2 Lite

**Model ID:** `amazon.nova-2-lite-v1:0`
**API:** `bedrock-runtime` → `invoke_model`
**Region:** `us-east-1`

#### 1a. Rubric-Based Scoring (`services/scoring.py`)

- **Purpose:** Evaluate a speech transcript against 5 rubric dimensions (Structure, Clarity, Evidence, Delivery, Rebuttal Readiness)
- **Input:** Full transcript text + format-specific rubric weights
- **Output:** JSON with 5 scores (1–10), justifications, and improvement tips
- **Inference config:** `maxTokens=1024`, `temperature=0.1` (low temperature for consistent scoring)
- **Prompt strategy:** Single user message with structured instructions requesting JSON output

```
User → Transcript + Rubric Weights → Nova 2 Lite → JSON scores array
```

#### 1b. Feedback Generation (`services/feedback.py`)

- **Purpose:** Produce timestamped, actionable feedback tied to specific moments in the speech
- **Input:** Transcript with word-level timestamps + rubric scores
- **Output:** JSON array of feedback items (timestamp, excerpt, suggestion, rubric dimension)
- **Inference config:** `maxTokens=2048`, `temperature=0.3` (slightly more creative for suggestions)
- **Prompt strategy:** Includes timestamped transcript (`[1.5s] word`) so the model can reference specific moments

```
User → Timestamped Transcript + Scores → Nova 2 Lite → JSON feedback array
```

#### 1c. Multi-Agent Chat (`services/agents.py`)

- **Purpose:** Interactive coaching through two specialized personas
- **Agents:**
  - **Judge** — Strict, formal evaluation referencing rubric dimensions and specific transcript moments
  - **Coach** — Supportive, motivating practice tips and drill suggestions
- **Input:** System prompt (agent persona) + session context (format, transcript, scores) + user message
- **Output:** Free-text response from the agent
- **Inference config:** `maxTokens=2048`, `temperature=0.4` (balanced for conversational responses)
- **Prompt strategy:** Uses Bedrock's `system` field for agent persona, user message includes full session context

```
System Prompt (Judge/Coach) + Session Context + User Message → Nova 2 Lite → Agent Response
```

### 2. Amazon Transcribe

#### 2a. Batch Transcription (`services/transcription.py`)

- **Purpose:** Convert recorded audio to text with word-level timestamps
- **Flow:** Upload audio to S3 → Start transcription job → Poll for completion → Parse results
- **Features:**
  - Word-level timestamps (start/end time per word)
  - Confidence scores per word
  - Quality warning when average confidence < 0.3
  - Auto-cleanup of S3 audio and transcription job after completion
- **Language:** `en-US`

#### 2b. Streaming Transcription (`services/streaming_transcription.py`)

- **Purpose:** Real-time partial transcript display while the user is still speaking
- **Flow:** Browser captures PCM audio (16-bit, 16kHz) → WebSocket → Amazon Transcribe Streaming SDK
- **Features:**
  - Partial results (updated as user speaks)
  - Final results (when a phrase is complete)
  - Uses `amazon-transcribe` Python SDK with async handlers

### 3. Amazon S3

- **Bucket:** `nova-orator-transcribe-temp`
- **Purpose:** Temporary storage for audio files during batch transcription
- **Lifecycle:** Audio uploaded → Transcription runs → Audio deleted (unless user consented to storage)
- **Path pattern:** `audio/{session_id}/{uuid}.webm`

## Request Flow Through AWS Services

```
┌──────────┐     ┌──────────┐     ┌──────────┐     ┌──────────┐
│  Record   │────▶│    S3    │────▶│Transcribe│────▶│ Transcript│
│  Audio    │     │ (upload) │     │  (batch) │     │  Result   │
└──────────┘     └──────────┘     └──────────┘     └──────────┘
                                                         │
                                                         ▼
                                  ┌──────────┐     ┌──────────┐
                                  │  Bedrock  │◀────│  Score   │
                                  │ Nova 2   │     │ Request  │
                                  │ Lite     │     └──────────┘
                                       │
                                       ▼
                                  ┌──────────┐     ┌──────────┐
                                  │  Bedrock  │◀────│ Feedback │
                                  │ Nova 2   │     │ Request  │
                                  │ Lite     │     └──────────┘
                                       │
                                       ▼
                                  ┌──────────┐     ┌──────────┐
                                  │  Bedrock  │◀────│  Agent   │
                                  │ Nova 2   │     │  Chat    │
                                  │ Lite     │     └──────────┘
```

## Bedrock Invoke Payload Structure

All three services use the same Bedrock `invoke_model` API with this payload shape:

```json
{
  "messages": [
    {
      "role": "user",
      "content": [{ "text": "..." }]
    }
  ],
  "inferenceConfig": {
    "maxTokens": 1024,
    "temperature": 0.1
  }
}
```

The Agent service additionally uses the `system` field:

```json
{
  "system": [{ "text": "You are a Flow Judge..." }],
  "messages": [...],
  "inferenceConfig": { ... }
}
```

## IAM Permissions Required

The backend needs an IAM user/role with these permissions:

| Service              | Actions Required                                                        |
|----------------------|-------------------------------------------------------------------------|
| Bedrock Runtime      | `bedrock:InvokeModel` on `amazon.nova-2-lite-v1:0`                     |
| Transcribe           | `transcribe:StartTranscriptionJob`, `transcribe:GetTranscriptionJob`, `transcribe:DeleteTranscriptionJob` |
| Transcribe Streaming | `transcribe:StartStreamTranscription`                                   |
| S3                   | `s3:PutObject`, `s3:GetObject`, `s3:DeleteObject`, `s3:HeadBucket`, `s3:CreateBucket` on `nova-orator-transcribe-temp` |
