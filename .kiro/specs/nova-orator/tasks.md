# Implementation Plan: NovaOrator — Demo MVP

## Overview

This plan covers a 2–3 day demo build scoped to: "Pick a format → speak → get transcript + scores + feedback" with Judge and Coach agent interactions. The frontend is Next.js (TypeScript), the backend is Python 3.12+ (FastAPI for local dev, Lambda for deploy), and infrastructure is managed via `infra.py`. Optional tasks (marked with `*`) cover stretch features beyond the core demo loop.

## Tasks

- [x] 1. Project scaffolding and shared types
  - [x] 1.1 Initialize Next.js frontend project with TypeScript
    - Create `frontend/` directory with `npx create-next-app@latest --typescript`
    - Add Tailwind CSS for styling
    - _Requirements: N/A (scaffolding)_
  - [x] 1.2 Initialize Python backend project
    - Create `backend/` directory with `pyproject.toml` (Python 3.12+)
    - Add dependencies: `fastapi`, `uvicorn`, `boto3`, `pydantic`
    - Create `backend/app/main.py` with a health-check endpoint
    - _Requirements: N/A (scaffolding)_
  - [x] 1.3 Define shared data models — FormatMode, Transcript, Score, Feedback
    - Create `backend/app/models/` with Pydantic models for:
      - `FormatMode`: name, code, category, time_limit_seconds, rubric_weights, enabled flag
      - `Transcript`: session_id, words list (word, start_time, end_time), full_text, metadata
      - `Score`: dimension (Structure, Clarity, Evidence, Delivery, Rebuttal Readiness), value (1–10), justification
      - `FeedbackItem`: timestamp, excerpt, suggestion, rubric_dimension
      - `Session`: session_id, format_mode, transcript, scores, feedback_items, created_at
    - Create corresponding TypeScript types in `frontend/src/types/`
    - _Requirements: 3.1, 3.2, 3.3, 4.1, 4.2, 4.3, 5.1, 19.1_

- [x] 2. Format Mode configuration and selector
  - [x] 2.1 Create format mode registry with all NSDA events
    - Create `backend/app/config/formats.py` containing the full list of Format_Modes organized into Debate, Speech (Commentary & Original), and Speech (Interpretation) categories
    - Mark OO, IX, USX, MX, EXC as `enabled=True`; all others as `enabled=False`
    - Define default time limits and rubric weights for each enabled format
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.6_
  - [x] 2.2 Build format selector UI component
    - Create `frontend/src/components/FormatSelector.tsx`
    - Render a dropdown grouped by category (Debate, Speech Commentary & Original, Speech Interpretation)
    - Enabled formats are selectable; disabled formats show "Coming Soon" label and are grayed out
    - On selection, display active format name and time constraints
    - Allow custom time limit override input (minutes)
    - _Requirements: 5.1, 5.2, 5.3, 5.5, 5.7_
  - [x] 2.3 Create REST endpoint to serve format modes
    - `GET /api/formats` returns the full format list with enabled/disabled status
    - _Requirements: 5.1, 5.2, 5.3_

- [x] 3. Speech capture and recording UI
  - [x] 3.1 Implement microphone capture component
    - Create `frontend/src/components/SpeechRecorder.tsx`
    - Use MediaRecorder API to capture audio from device microphone
    - Start recording within 500ms of button press
    - Display live elapsed timer (mm:ss)
    - Display countdown timer when format has a time limit; show visual + audible warning at 30s remaining
    - Auto-stop recording when time limit expires with notification
    - Allow manual stop before time limit
    - Handle microphone unavailable / permission denied with descriptive error message
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5, 1.6_
  - [x] 3.2 Implement audio upload endpoint
    - Create `POST /api/sessions` endpoint that accepts audio blob (webm/wav), format_mode code, and optional custom_time_limit
    - Store audio temporarily in memory for transcription (do not persist raw audio by default)
    - Return session_id
    - _Requirements: 1.5, 16.1_

- [x] 4. Checkpoint — Recording and format selection working
  - Ensure format selector and speech recorder render correctly, audio is captured and sent to backend. Ask the user if questions arise.

- [x] 5. Transcription pipeline
  - [x] 5.1 Implement transcription service using Amazon Nova Sonic
    - Create `backend/app/services/transcription.py`
    - Accept audio bytes, invoke Nova Sonic API via boto3 for speech-to-text
    - Parse response into `Transcript` model with word-level timestamps
    - Handle low-quality audio: if confidence is below threshold, return error suggesting microphone improvements
    - _Requirements: 2.1, 2.3, 2.4, 2.5_
  - [x] 5.2 Implement transcript serialization and parsing
    - Create `backend/app/services/transcript_serde.py`
    - `serialize(transcript) -> str` produces JSON with word-level timestamps and metadata
    - `parse(json_str) -> Transcript` reconstructs the Transcript object
    - `format_readable(transcript) -> str` produces human-readable text with timestamp annotations
    - _Requirements: 19.1, 19.2, 19.3_
  - [x] 5.3 Write property test for transcript round-trip serialization
    - **Property: Round-trip consistency** — for any valid Transcript, `parse(serialize(t))` equals `t`
    - **Validates: Requirement 19.4**
  - [x] 5.4 Wire transcription into session endpoint
    - After audio upload in `POST /api/sessions`, run transcription, store transcript in session, return transcript in response
    - _Requirements: 2.1, 2.4_
  - [x] 5.5 Display transcript in frontend
    - Create `frontend/src/components/TranscriptView.tsx`
    - Show full transcript text after recording completes
    - _Requirements: 2.1_

- [x] 6. Rubric-based scoring engine
  - [x] 6.1 Implement scoring service using Amazon Nova reasoning model
    - Create `backend/app/services/scoring.py`
    - Build rubric prompt template that includes: transcript text, active format mode rubric weights, and instructions to score each dimension 1–10 with justification
    - Invoke Nova reasoning model via Bedrock Runtime API
    - Parse model response into list of `Score` objects
    - _Requirements: 3.1, 3.2, 3.3, 3.5_
  - [x] 6.2 Write property test for scoring calibration consistency
    - **Property: Calibration consistency** — scoring the same transcript twice produces scores within ±1 per dimension
    - **Validates: Requirement 3.4**
  - [x] 6.3 Create scoring REST endpoint
    - `POST /api/sessions/{session_id}/score` triggers scoring on the stored transcript
    - Returns scores array
    - _Requirements: 3.1, 3.2, 3.3_
  - [x] 6.4 Build score display UI component
    - Create `frontend/src/components/ScoreCard.tsx`
    - Display each rubric dimension with numeric score (1–10) and justification text
    - _Requirements: 3.2, 3.3_

- [x] 7. Timestamped feedback generation
  - [x] 7.1 Implement feedback generator service
    - Create `backend/app/services/feedback.py`
    - Build prompt that takes transcript (with timestamps) + scores and produces ≥3 actionable feedback items
    - Each item includes: timestamp, transcript excerpt, suggestion, rubric dimension
    - Invoke Nova reasoning model, parse response into list of `FeedbackItem` objects
    - _Requirements: 4.1, 4.2, 4.3_
  - [x] 7.2 Create feedback REST endpoint
    - `POST /api/sessions/{session_id}/feedback` triggers feedback generation
    - Returns feedback items sorted chronologically by timestamp
    - _Requirements: 4.1, 4.4_
  - [x] 7.3 Build feedback display UI component
    - Create `frontend/src/components/FeedbackPanel.tsx`
    - Display feedback items in chronological order, each showing timestamp, excerpt, suggestion, and rubric dimension badge
    - _Requirements: 4.1, 4.2, 4.3, 4.4_

- [x] 8. Checkpoint — Core loop working end-to-end
  - Ensure the full flow works: pick format → record → get transcript → get scores → get feedback. All tests pass. Ask the user if questions arise.

- [x] 9. Multi-Agent AI coaching (Judge + Coach)
  - [x] 9.1 Implement agent service with prompt specialization
    - Create `backend/app/services/agents.py`
    - Define system prompts for Judge_Agent and Coach_Agent
    - Judge_Agent: scores using active rubric, provides feedback in judge persona style (default: Flow Judge)
    - Coach_Agent: provides practice tips and drill suggestions relevant to the active format
    - Accept agent_type, session context (transcript, scores, format_mode), and user message
    - Invoke Nova reasoning model with the selected agent system prompt
    - _Requirements: 9.1, 9.2_
  - [x] 9.2 Create agent interaction REST endpoint
    - `POST /api/sessions/{session_id}/agent` with body `{ agent_type, message }`
    - Returns agent response text
    - Maintain session context so switching agents doesn't lose context
    - _Requirements: 9.1, 9.2, 9.5_
  - [x] 9.3 Build agent chat UI component
    - Create `frontend/src/components/AgentChat.tsx`
    - Tab or toggle to switch between Judge and Coach agents
    - Chat-style interface: user sends message, agent responds
    - Display which agent is active
    - _Requirements: 9.1, 9.2, 9.5_

- [x] 10. Privacy and consent basics
  - [x] 10.1 Implement consent handling in backend
    - Ensure `POST /api/sessions` does NOT persist raw audio by default
    - Add optional `consent_audio_storage` boolean to session creation; if true, store audio in S3
    - Record consent decision with timestamp in session metadata
    - _Requirements: 16.1, 16.2, 16.3, 16.4_
  - [x] 10.2 Add consent checkbox to recording UI
    - In `SpeechRecorder.tsx`, add an opt-in checkbox: "Store my audio recording for playback (optional)"
    - Default unchecked
    - Pass consent flag to backend on session creation
    - _Requirements: 16.1, 16.2_

- [x] 11. Infrastructure script (infra.py)
  - [x] 11.1 Create `infra.py` with CloudFormation/SAM deployment
    - Implement `up`, `down`, `status`, and `stop-compute` commands
    - `up --env dev`: deploy API Gateway (REST + WebSocket), Lambda functions, DynamoDB tables, S3 buckets, CloudFront distribution, Cognito user pool, ECS Fargate task definition
    - `down --env dev`: tear down the full CloudFormation stack
    - `status --env dev`: print status of all deployed resources
    - `stop-compute --env dev`: set ECS Fargate desired count to 0
    - Tag all resources with `project=nova-orator` and `env={env}`
    - _Requirements: Design — Infrastructure Cost Management_
  - [x] 11.2 Create SAM/CloudFormation template
    - Create `template.yaml` defining all AWS resources: API Gateway, Lambda functions, DynamoDB tables (Sessions, Consent), S3 bucket, CloudFront, Cognito, ECS task definition
    - Parameterize environment name
    - _Requirements: Design — Architecture_

- [x] 12. Main app page — wire everything together
  - [x] 12.1 Build the main session page
    - Create `frontend/src/app/page.tsx` (or `session/page.tsx`)
    - Layout: FormatSelector → SpeechRecorder → TranscriptView → ScoreCard → FeedbackPanel → AgentChat
    - Wire state flow: selected format → recording → transcript → scores → feedback → agent chat
    - _Requirements: 1.1, 2.1, 3.1, 4.1, 5.7, 9.1, 9.2_

- [x] 13. Final checkpoint — Full demo loop verified
  - Ensure the complete demo flow works end-to-end: pick format → speak → get transcript + scores + feedback → interact with Judge/Coach agents. All tests pass. Ask the user if questions arise.

- [ ] 14. Instant Rebuttal Drill (optional stretch)
  - [ ] 14.1 Implement Opponent_Agent prompt and rebuttal scoring
    - Add Opponent_Agent system prompt to `agents.py`
    - Generate a claim for the student to rebut
    - Score rebuttal on Clash, Weighing, Line-by-Line dimensions
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_
  - [ ] 14.2 Build rebuttal drill UI
    - Create `frontend/src/components/RebuttalDrill.tsx`
    - Show opponent claim, enforce 60–90s time limit, display rebuttal scores and feedback
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5_

- [ ] 15. Flow Sheet Generator (optional stretch)
  - [ ] 15.1 Implement flow sheet extraction service
    - Create `backend/app/services/flow_sheet.py`
    - Extract Claims, Warrants, Impacts, Drops, Responses, Extensions from transcript
    - _Requirements: 7.1, 7.2_
  - [ ] 15.2 Build flow sheet UI component
    - Create `frontend/src/components/FlowSheet.tsx` with columnar layout, highlight drops
    - _Requirements: 7.3, 7.4_

- [ ] 16. Speech Heatmap (optional stretch)
  - [ ] 16.1 Implement heatmap data extraction
    - Create `backend/app/services/heatmap.py`
    - Detect filler words, compute WPM segments, identify pauses >2s, derive confidence markers
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5_
  - [ ] 16.2 Build heatmap timeline UI
    - Create `frontend/src/components/SpeechHeatmap.tsx` with visual timeline, color gradients, markers
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5_

- [ ] 17. Judge Persona Training (optional stretch)
  - [ ] 17.1 Add judge persona selection to Judge_Agent
    - Support Lay Judge, Flow Judge, Parent Judge personas with distinct prompt styles
    - Label active persona in responses
    - _Requirements: 10.1, 10.2, 10.3_

- [ ] 18. Evidence Coach (optional stretch)
  - [ ] 18.1 Implement evidence parsing and tagging service
    - Parse pasted text or PDF, extract claims, generate evidence tags, warn on weak sources
    - _Requirements: 11.1, 11.2, 11.3, 11.4_

- [ ] 19. Hook and Closing Generator (optional stretch)
  - [ ] 19.1 Implement Speechwriter_Agent for hooks and closings
    - Generate 3 hook options and 2 closing options with rhetorical style labels
    - _Requirements: 12.1, 12.2, 12.3_

- [ ] 20. Practice Ladder / Gamification (optional stretch)
  - [ ] 20.1 Implement streak tracking and badge system
    - Track daily practice streaks, award badges at milestones
    - _Requirements: 13.1, 13.2, 13.3, 13.4_

- [ ] 21. Accessibility Mode (optional stretch)
  - [ ] 21.1 Implement progressive practice stages
    - Text-only → audio-only (no timer) → full live delivery
    - _Requirements: 14.1, 14.2, 14.3, 14.4_

- [ ] 22. Non-Native Speaker Support (optional stretch)
  - [ ] 22.1 Add pronunciation and clarity feedback
    - Include pronunciation observations, suggest alternative phrasing, separate category
    - _Requirements: 15.1, 15.2, 15.3_

- [ ] 23. Feedback Report Export (optional stretch)
  - [ ] 23.1 Implement PDF export and shareable link generation
    - Generate PDF with scores, feedback, heatmap summary; create expiring shareable URLs
    - _Requirements: 17.1, 17.2, 17.3, 17.4_

- [ ] 24. Session History UI (optional stretch)
  - [ ] 24.1 Build session history page
    - List past sessions in reverse chronological order, allow deletion
    - _Requirements: 18.1, 18.2, 18.3, 18.4_

## Notes

- Tasks marked with `*` are optional stretch goals beyond the 2–3 day demo scope
- Core demo loop (tasks 1–13) covers: pick format → speak → transcript + scores + feedback → Judge/Coach agents
- Each task references specific requirement acceptance criteria for traceability
- Checkpoints at tasks 4, 8, and 13 ensure incremental validation
- Property tests validate transcript round-trip consistency and scoring calibration
