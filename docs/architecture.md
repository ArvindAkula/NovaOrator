# NovaOrator — Application Architecture

## Overview

NovaOrator is an AI-powered Speech & Debate coaching platform that helps students practice and improve their public speaking skills. It records speeches, transcribes them in real-time, scores them against NSDA rubric dimensions, generates actionable feedback, and provides interactive AI coaching through Judge and Coach agents.

## System Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Frontend                             │
│              Next.js 14 (React, TypeScript)                 │
│                   http://localhost:3000                      │
│                                                             │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐   │
│  │  Format   │ │  Speech  │ │Transcript│ │  ScoreCard   │   │
│  │ Selector  │ │ Recorder │ │  View    │ │              │   │
│  └──────────┘ └──────────┘ └──────────┘ └──────────────┘   │
│  ┌──────────────┐ ┌──────────────────────────────────────┐  │
│  │FeedbackPanel │ │          AgentChat                   │  │
│  └──────────────┘ └──────────────────────────────────────┘  │
└──────────┬──────────────────────────────┬───────────────────┘
           │ REST API (HTTP)              │ WebSocket
           ▼                              ▼
┌─────────────────────────────────────────────────────────────┐
│                        Backend                              │
│              FastAPI (Python 3.13, async)                    │
│                   http://localhost:8000                      │
│                                                             │
│  ┌──────────────────────────────────────────────────────┐   │
│  │                   API Layer                           │   │
│  │  POST /api/sessions          — Create session         │   │
│  │  POST /api/sessions/:id/score — Score transcript      │   │
│  │  POST /api/sessions/:id/feedback — Generate feedback  │   │
│  │  POST /api/sessions/:id/agent — Agent chat            │   │
│  │  GET  /api/formats           — List format modes      │   │
│  │  WS   /ws/transcribe         — Live transcription     │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                             │
│  ┌──────────────────────────────────────────────────────┐   │
│  │                 Service Layer                         │   │
│  │  ┌──────────────┐  ┌─────────┐  ┌──────────┐        │   │
│  │  │ Transcription│  │ Scoring │  │ Feedback │        │   │
│  │  └──────┬───────┘  └────┬────┘  └────┬─────┘        │   │
│  │  ┌──────┴───────┐  ┌────┴────┐  ┌────┴─────┐        │   │
│  │  │  Streaming   │  │ Agents  │  │  Serde   │        │   │
│  │  │ Transcription│  │(Judge/  │  │(Transcript│        │   │
│  │  │              │  │ Coach)  │  │ parsing) │        │   │
│  │  └──────────────┘  └─────────┘  └──────────┘        │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                             │
│  ┌──────────────────────────────────────────────────────┐   │
│  │              Data / Config Layer                      │   │
│  │  ┌──────────────┐  ┌──────────────────────────────┐  │   │
│  │  │ In-Memory    │  │ Format Mode Registry         │  │   │
│  │  │ Session Store│  │ (NSDA events + rubric weights│  │   │
│  │  └──────────────┘  └──────────────────────────────┘  │   │
│  └──────────────────────────────────────────────────────┘   │
└──────────┬──────────────────────────────┬───────────────────┘
           │                              │
           ▼                              ▼
┌─────────────────────────┐  ┌────────────────────────────────┐
│      Amazon S3          │  │     Amazon Bedrock             │
│  (Temp audio storage)   │  │  (Nova 2 Lite model)           │
│  nova-orator-transcribe │  │  - Scoring                     │
│  -temp bucket           │  │  - Feedback generation         │
└────────┬────────────────┘  │  - Judge agent                 │
         │                   │  - Coach agent                 │
         ▼                   └────────────────────────────────┘
┌─────────────────────────┐
│   Amazon Transcribe     │
│  - Batch transcription  │
│  - Streaming (real-time)│
└─────────────────────────┘
```

## Technology Stack

| Layer       | Technology                          | Purpose                              |
|-------------|-------------------------------------|--------------------------------------|
| Frontend    | Next.js 14, React 18, TypeScript    | Single-page app, UI components       |
| Styling     | Tailwind CSS                        | Utility-first responsive styling     |
| Backend     | FastAPI, Python 3.13, Pydantic v2   | REST API, WebSocket, validation      |
| AI Model    | Amazon Nova 2 Lite (Bedrock)        | Scoring, feedback, agent chat        |
| Transcribe  | Amazon Transcribe + Streaming SDK   | Batch & real-time speech-to-text     |
| Storage     | Amazon S3 (temporary)               | Audio upload for transcription       |
| Testing     | pytest, Hypothesis (PBT), Vitest    | Backend + frontend test suites       |

## Key Design Decisions

1. **In-memory session store** — MVP uses Python dicts for sessions/audio. No database dependency. Sessions are lost on restart.
2. **Consent-based audio retention** — Audio is deleted after transcription by default. Only stored if user explicitly consents.
3. **Format-driven rubric weights** — Each NSDA format has custom rubric dimension weights that influence scoring prompts.
4. **Dual-agent architecture** — Judge (strict, formal) and Coach (supportive, actionable) share the same Nova model but use different system prompts.
5. **Live transcription via WebSocket** — PCM audio streamed from browser AudioContext → WebSocket → Amazon Transcribe Streaming SDK.
