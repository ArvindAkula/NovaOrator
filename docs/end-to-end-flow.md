# NovaOrator — End-to-End Flow

## Session Lifecycle

A NovaOrator session follows a linear pipeline with 7 stages. Each stage builds on the output of the previous one.

```
Format Selection → Recording → Transcription → Scoring → Feedback → Agent Chat → New Session
```

---

## Stage 1: Format Selection

**Frontend:** `FormatSelector` component loads available formats from `GET /api/formats`.

**What happens:**
- Backend returns the full NSDA format catalog (24 formats across 3 categories)
- 5 formats are enabled for MVP: OO, IX, USX, MX, EXC
- Disabled formats show "Coming Soon"
- User selects a format and optionally overrides the time limit
- Each format carries rubric weights that influence scoring later

**Data flow:**
```
Browser → GET /api/formats → Backend reads FORMAT_MODES registry → FormatMode[]
```

---

## Stage 2: Recording

**Frontend:** `SpeechRecorder` component captures audio via `MediaRecorder` API.

**What happens:**
- Browser requests microphone access (`getUserMedia`)
- `MediaRecorder` captures audio in WebM/Opus format with 1-second data intervals
- `AudioContext` (16kHz) captures PCM for live transcription
- Elapsed timer and countdown timer (if time limit set) display in real-time
- Warning beep plays at 30 seconds remaining
- Auto-stop when time limit is reached
- User can optionally consent to audio storage

**Parallel: Live Transcription (WebSocket)**
```
Browser AudioContext → PCM Int16 chunks → WS /ws/transcribe → Amazon Transcribe Streaming
                                                              → Partial/Final results → Browser display
```

---

## Stage 3: Batch Transcription

**Trigger:** User clicks Stop (or time limit auto-stops). Frontend sends `POST /api/sessions`.

**What happens:**
1. Backend validates format mode is known and enabled
2. Audio bytes stored in memory
3. Session created with UUID, consent metadata, and timestamp
4. Audio uploaded to S3: `s3://nova-orator-transcribe-temp/audio/{session_id}/{uuid}.webm`
5. Amazon Transcribe job started (auto-detects media format)
6. Backend polls `GetTranscriptionJob` every 1 second until COMPLETED or FAILED
7. Transcript JSON fetched from Transcribe output URI
8. Words parsed with start/end timestamps and confidence scores
9. If average confidence < 0.3: quality warning added to metadata (transcript still returned)
10. S3 audio file deleted (unless user consented to storage)
11. Transcription job cleaned up

**Data flow:**
```
Audio Blob → POST /api/sessions → S3 upload → Transcribe job → Poll → Parse → Transcript
```

**Response:** `SessionCreateResponse` with session_id, transcript (words + full_text + metadata)

---

## Stage 4: Rubric Scoring

**Trigger:** User clicks "Score My Speech". Frontend sends `POST /api/sessions/:id/score`.

**What happens:**
1. Backend looks up session and validates transcript exists
2. Format-specific rubric weights loaded (e.g., OO: Structure 25%, Delivery 30%)
3. Scoring prompt built with transcript text + rubric weights
4. Amazon Bedrock `invoke_model` called with Nova 2 Lite (temperature=0.1 for consistency)
5. Response parsed: 5 scores with dimension, value (1-10), justification, improvement tip
6. Scores validated (all 5 dimensions present, values in range)
7. Scores stored on session object

**Prompt structure:**
```
"You are an expert Speech and Debate judge. Score the following speech transcript..."
+ Format name and code
+ Rubric dimensions with weights
+ Instructions for JSON output format
+ Full transcript text
```

**Response:** `Score[]` — one per rubric dimension

---

## Stage 5: Feedback Generation

**Trigger:** User clicks "Get Feedback". Frontend sends `POST /api/sessions/:id/feedback`.

**What happens:**
1. Backend validates session has both transcript and scores
2. Transcript formatted with timestamps: `[1.5s] Hello [2.0s] world`
3. Feedback prompt built with timestamped transcript + score summaries
4. Amazon Bedrock `invoke_model` called with Nova 2 Lite (temperature=0.3)
5. Response parsed: 3+ feedback items with timestamp, excerpt, suggestion, rubric dimension
6. Items sorted chronologically by timestamp
7. Feedback stored on session object

**Prompt structure:**
```
"You are an expert Speech and Debate coach. Given the following scored transcript..."
+ Score summaries per dimension
+ Instructions for timestamped JSON output
+ Timestamped transcript text
```

**Response:** `FeedbackItem[]` — sorted by timestamp

---

## Stage 6: Agent Chat

**Trigger:** Session reaches "complete" state. User types messages in `AgentChat` component.

**What happens:**
1. User selects agent type (Judge or Coach) via tab toggle
2. User types a message
3. Frontend sends `POST /api/sessions/:id/agent` with `{agent_type, message}`
4. Backend resolves agent type → system prompt:
   - **Judge:** Strict, formal, references rubric dimensions and transcript moments
   - **Coach:** Supportive, motivating, focuses on actionable practice tips
5. Session context built: format mode + transcript text + score summaries
6. Amazon Bedrock `invoke_model` called with system prompt + context + user message (temperature=0.4)
7. Free-text response returned

**Key behavior:**
- Switching between Judge and Coach preserves full chat history in the frontend
- Both agents see the same session context (transcript, scores, format)
- Each agent maintains its distinct persona through the system prompt

---

## Stage 7: New Session

**Trigger:** User clicks "Start New Session".

**What happens:**
- All frontend state reset (format, session, transcript, scores, feedback, chat)
- State machine returns to `select-format`
- Previous session remains in backend memory until server restart

---

## Error Handling Summary

| Stage          | Error Condition                    | User Experience                          |
|----------------|------------------------------------|------------------------------------------|
| Recording      | Mic denied / not found             | Error message, stays on record step      |
| Transcription  | Audio too short (< 1s)             | "Recording too short" error              |
| Transcription  | Transcribe job failed              | 422 error with failure reason            |
| Transcription  | Low confidence (< 0.3)            | Transcript shown with quality warning    |
| Scoring        | Bedrock error / invalid JSON       | 502 error, returns to transcript-ready   |
| Feedback       | No scores yet                      | 400 error (must score first)             |
| Agent Chat     | Invalid agent type                 | 400 error                                |
| Agent Chat     | Bedrock error                      | "Something went wrong" in chat           |

---

## PlantUML Diagrams

The `docs/diagrams/` folder contains detailed PlantUML diagrams:

| File                          | Description                                      |
|-------------------------------|--------------------------------------------------|
| `component-frontend.puml`     | Frontend React component hierarchy               |
| `component-backend.puml`      | Backend API endpoints, services, and data stores  |
| `component-aws-services.puml` | AWS service integration map                       |
| `data-model.puml`             | Pydantic data model relationships                 |
| `sequence-e2e-flow.puml`      | Full end-to-end sequence diagram                  |
| `session-state-machine.puml`  | Frontend session state machine                    |

To render these diagrams, use any PlantUML renderer:
- VS Code: "PlantUML" extension
- Online: [plantuml.com](https://www.plantuml.com/plantuml/uml)
- CLI: `java -jar plantuml.jar docs/diagrams/*.puml`
