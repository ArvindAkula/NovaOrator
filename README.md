# 🎤 NovaOrator

**AI-powered Speech & Debate Coach** — real-time transcription, rubric-based scoring, and dual-agent coaching for NSDA event formats.

Built with **Amazon Nova 2 Lite** on Bedrock, **Amazon Transcribe**, **FastAPI**, and **Next.js**.

---

## What It Does

NovaOrator guides students through a complete coaching session in under 60 seconds:

1. **Choose a format** — Pick from NSDA events (Original Oratory, Extemporaneous, etc.) with official time limits and rubric weights
2. **Record your speech** — Live transcript appears in real-time as you speak
3. **Get scored** — AI evaluates across 5 rubric dimensions (Structure, Clarity, Evidence, Delivery, Rebuttal Readiness) with format-specific weights
4. **Receive feedback** — Timestamped, actionable suggestions tied to specific moments in your speech
5. **Chat with AI agents** — A strict **Judge** for formal evaluation, or a supportive **Coach** for practice tips

![NovaOrator Flow](docs/diagrams/sequence-e2e-flow.puml)

## Architecture

```
┌─────────────────────┐         ┌─────────────────────┐
│   Next.js Frontend  │◄──REST──►   FastAPI Backend    │
│   (React + TS)      │◄──WS────►   (Python 3.13)     │
│   localhost:3000     │         │   localhost:8000     │
└─────────────────────┘         └──────────┬──────────┘
                                           │
                          ┌────────────────┼────────────────┐
                          ▼                ▼                ▼
                    ┌──────────┐    ┌──────────┐    ┌──────────┐
                    │Amazon S3 │    │ Amazon   │    │ Amazon   │
                    │(temp     │    │Transcribe│    │ Bedrock  │
                    │ audio)   │    │(STT)     │    │(Nova 2   │
                    └──────────┘    └──────────┘    │  Lite)   │
                                                    └──────────┘
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 14, React 18, TypeScript, Tailwind CSS |
| Backend | FastAPI, Python 3.13, Pydantic v2 |
| AI Model | Amazon Nova 2 Lite via Bedrock (`us.amazon.nova-2-lite-v1:0`) |
| Speech-to-Text | Amazon Transcribe (batch + streaming) |
| Temp Storage | Amazon S3 |
| Testing | pytest + Hypothesis (PBT), Vitest |


## Quick Start

### Prerequisites

- Python 3.13+
- Node.js 18+
- AWS credentials with access to Bedrock (Nova 2 Lite), Transcribe, and S3 in `us-east-1`
  - Credentials are loaded from `~/.aws/credentials` via the standard boto3 credential chain

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) in your browser.

## How Amazon Nova Is Used

NovaOrator uses **Amazon Nova 2 Lite** (`us.amazon.nova-2-lite-v1:0`) via Bedrock `invoke_model` for three distinct capabilities, each tuned with a different temperature:

| Feature | Temperature | Why |
|---------|------------|-----|
| **Scoring** | 0.1 | Consistency — same speech should get similar scores |
| **Feedback** | 0.3 | Slightly creative suggestions while staying grounded |
| **Agent Chat** | 0.4 | Natural, conversational responses |

### Scoring
Each NSDA format has custom rubric weights (e.g., Original Oratory weights Delivery at 30%). Nova evaluates the transcript against all 5 dimensions and returns structured JSON with scores (1–10), justifications, and improvement tips.

### Feedback
Nova identifies specific moments in the speech that need work, producing timestamped feedback items with excerpts, suggestions, and rubric dimension tags.

### Dual-Agent Chat
Two AI personas with distinct system prompts:
- **Judge** — strict, formal, references rubric dimensions and transcript moments
- **Coach** — warm, supportive, provides practice drills and encouragement

## Project Structure

```
NovaOrator/
├── backend/
│   ├── app/
│   │   ├── config/formats.py      # 24 NSDA format definitions with rubric weights
│   │   ├── models/schemas.py      # Pydantic v2 data models
│   │   ├── services/
│   │   │   ├── transcription.py   # S3 upload → Transcribe batch → parse
│   │   │   ├── streaming_transcription.py  # Real-time Transcribe Streaming
│   │   │   ├── scoring.py         # Nova 2 Lite rubric scoring
│   │   │   ├── feedback.py        # Nova 2 Lite timestamped feedback
│   │   │   └── agents.py          # Judge & Coach agents
│   │   └── main.py                # FastAPI app with REST + WebSocket endpoints
│   └── tests/                     # 136+ tests (pytest + Hypothesis PBT)
├── frontend/
│   └── src/
│       ├── app/page.tsx            # Main wizard (state machine)
│       └── components/
│           ├── FormatSelector.tsx   # NSDA format dropdown
│           ├── SpeechRecorder.tsx   # Audio capture + live PCM streaming
│           ├── TranscriptView.tsx   # Word-level transcript display
│           ├── ScoreCard.tsx        # Color-coded score cards
│           ├── FeedbackPanel.tsx    # Timestamped feedback cards
│           └── AgentChat.tsx        # Judge/Coach chat interface
├── docs/                           # Architecture docs + PlantUML diagrams
├── template.yaml                   # AWS SAM template (production deployment)
└── scripts/check-secrets.sh        # Pre-commit secret scanning hook
```

## Testing

### Backend (136+ tests)

```bash
cd backend
source .venv/bin/activate
python -m pytest -v
```

Includes property-based tests with Hypothesis:
- Score values always between 1–10
- Transcript serialization round-trips perfectly
- Rubric weight normalization invariants

### Frontend (56+ tests)

```bash
cd frontend
npx vitest --run
```

## Privacy

- Audio is **deleted immediately** after transcription by default
- Students explicitly opt in to audio storage via checkbox
- Consent decisions are recorded with timestamps
- No `.env` files with secrets — AWS credentials come from `~/.aws/credentials`
- Pre-commit hook scans for accidental secret commits

## Documentation

See the [`docs/`](docs/) folder for:
- [Architecture Overview](docs/architecture.md)
- [Amazon Nova Usage Guide](docs/amazon-nova-usage.md)
- [End-to-End Flow](docs/end-to-end-flow.md)
- [PlantUML Diagrams](docs/diagrams/)

## License

MIT
