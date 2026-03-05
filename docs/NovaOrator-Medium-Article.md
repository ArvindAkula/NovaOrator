# Building NovaOrator: An AI-Powered Speech & Debate Coach with Amazon Nova

*How I built a full-stack application that listens to your speech, scores it against competitive debate rubrics, and coaches you to improve — all powered by Amazon Nova on Bedrock.*

---

## The Problem: Practice Without a Coach

If you've ever competed in speech and debate, you know the drill. You write your speech, rehearse it alone in your room, and hope for the best at the next tournament. The lucky ones have a dedicated coach. Most don't.

Over 150,000 students compete in NSDA (National Speech & Debate Association) events across the United States each year. They practice Original Oratory in front of bathroom mirrors. They time their Extemporaneous Speaking with phone stopwatches. They get feedback once a week — if they're fortunate — from an overworked volunteer coach juggling 30 students.

What if every student had an AI coach available 24/7? One that could listen to their speech, score it against real competitive rubrics, point out exactly where they stumbled, and then have a conversation about how to improve?

That's NovaOrator.

---

## What NovaOrator Does

NovaOrator is a web application where a student can:

1. **Pick their event format** — Original Oratory, Extemporaneous Speaking, and more
2. **Record their speech** with a live transcript appearing as they speak
3. **Get scored** across five rubric dimensions: Structure, Clarity, Evidence, Delivery, and Rebuttal Readiness
4. **Receive timestamped feedback** tied to specific moments in their speech
5. **Chat with AI agents** — a strict Judge for formal evaluation, or a supportive Coach for practice tips

The entire flow takes about 60 seconds after recording. No sign-up. No payment. Just speak and learn.

---

## The Architecture at a Glance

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
                    │ audio)   │    │(STT)     │    │(Nova 2  )│
                    └──────────┘    └──────────┘    └──────────┘
```

The frontend is a Next.js 14 app with six React components that form a step-by-step wizard. The backend is a FastAPI server with five service modules, each responsible for one AI capability. Three AWS services do the heavy lifting.

Let me walk through how each piece works.

---

## Recording: Capturing Audio in the Browser

When a student clicks "Record," two things happen simultaneously.

First, the browser's `MediaRecorder` API captures audio in WebM/Opus format. This is the high-quality recording that will be sent for batch transcription after the student stops speaking.

Second, an `AudioContext` resamples the microphone input to 16kHz PCM and streams it over a WebSocket to the backend. This powers the live transcript — the student sees their words appear on screen in real-time as they speak.

```javascript
// Capture PCM for live transcription
const audioCtx = new AudioContext({ sampleRate: 16000 });
const source = audioCtx.createMediaStreamSource(stream);
const processor = audioCtx.createScriptProcessor(4096, 1, 1);

processor.onaudioprocess = (e) => {
  const float32 = e.inputBuffer.getChannelData(0);
  const int16 = new Int16Array(float32.length);
  for (let i = 0; i < float32.length; i++) {
    const s = Math.max(-1, Math.min(1, float32[i]));
    int16[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
  }
  websocket.send(int16.buffer);
};
```

The recorder also handles practical details: a countdown timer based on the event's official time limit, a warning beep at 30 seconds remaining, and auto-stop when time runs out. Small touches, but they make practice feel like the real thing.

---

## Live Transcription: Amazon Transcribe Streaming

The WebSocket endpoint on the backend pipes those PCM chunks directly into Amazon Transcribe's Streaming SDK. The SDK returns two types of results: *partial* (updated as the student speaks) and *final* (when a phrase is complete).

```python
class StreamingTranscriptHandler(TranscriptResultStreamHandler):
    async def handle_transcript_event(self, transcript_event):
        for result in transcript_event.transcript.results:
            if result.alternatives:
                text = result.alternatives[0].transcript
                await self._queue.put({
                    "type": "partial" if result.is_partial else "final",
                    "text": text,
                })
```

The frontend displays partial results with a blinking cursor, giving that satisfying "the AI is listening" feel. When the student stops recording, the live transcript disappears and the batch transcription takes over for the final, higher-accuracy version.

---

## Batch Transcription: The Accuracy Pipeline

Live transcription is great for feedback during recording, but for scoring and analysis, we need the best possible transcript. That's where Amazon Transcribe's batch mode comes in.

The flow:

1. Upload the WebM audio to an S3 bucket (`nova-orator-transcribe-temp`)
2. Start a Transcribe job pointing to that S3 URI
3. Poll every second until the job completes
4. Parse the result — which includes word-level timestamps and per-word confidence scores
5. Clean up: delete the S3 file and the Transcribe job

```python
transcribe_client.start_transcription_job(
    TranscriptionJobName=job_name,
    Media={"MediaFileUri": f"s3://{BUCKET}/{s3_key}"},
    LanguageCode="en-US",
)
```

One design decision worth noting: if the average word confidence drops below 30%, we don't reject the transcript. We return it with a quality warning in the metadata. The student still gets their feedback — it's just flagged that the audio quality was poor. This felt more respectful of the student's time than making them re-record.

---

## Scoring: Where Amazon Nova Shines

This is the heart of NovaOrator. After transcription, the student clicks "Score My Speech" and Amazon Nova 2 Lite evaluates their transcript against five rubric dimensions.

Each NSDA event format has different rubric weights. Original Oratory weights Delivery at 30% because performance matters. Extemporaneous Speaking weights Evidence at 25% because citing sources is critical. These weights are baked into the scoring prompt so Nova understands what matters most for each format.

```python
prompt = f"""You are an expert Speech and Debate judge. Score the following 
speech transcript against the rubric dimensions listed below.

**Format:** {format_mode.name} ({format_mode.code})

**Rubric Dimensions and Weights:**
  - Structure: weight 25%
  - Clarity: weight 25%
  - Evidence: weight 15%
  - Delivery: weight 30%
  - Rebuttal Readiness: weight 5%

**Instructions:**
1. For EACH dimension, assign a score from 1 to 10.
2. Provide a brief justification for each score.
3. Provide a concrete improvement tip for each dimension.
4. Return your response as valid JSON...

**Transcript:**
{transcript_text}"""
```

I use a low temperature (0.1) for scoring to keep results consistent. If a student records the same speech twice, they should get similar scores — not wildly different ones because the model felt creative.

Nova 2 Lite returns structured JSON with five scores, each containing a dimension name, numeric value, justification, and an improvement tip. The backend validates all five dimensions are present and values are within 1–10 before returning them to the frontend.

---

## Feedback: Timestamped and Actionable

Scores tell you *what* to improve. Feedback tells you *where* and *how*.

The feedback service takes the transcript (with word-level timestamps) and the scores, then asks Nova 2 Lite to identify specific moments in the speech that need work. Each feedback item includes:

- A **timestamp** pointing to the exact moment
- An **excerpt** of what the student said
- A **suggestion** for improvement
- The **rubric dimension** it relates to

```json
{
  "timestamp": 15.2,
  "excerpt": "and so basically the thing is that",
  "suggestion": "Replace filler phrases with a deliberate pause. 
    Silence is more powerful than 'basically the thing is.'",
  "rubric_dimension": "Clarity"
}
```

The temperature is slightly higher here (0.3) because I want the suggestions to feel natural and varied, not robotic. The model focuses on the weakest-scoring dimensions first but covers multiple areas.

On the frontend, each feedback item renders as a card with a colored left border matching its rubric dimension — blue for Structure, purple for Clarity, amber for Evidence, emerald for Delivery, rose for Rebuttal Readiness. The timestamp badge lets students scrub to that exact moment mentally.

---

## The Dual-Agent System: Judge and Coach

After scoring and feedback, the student can chat with two AI agents. This is where the experience goes from "tool" to "tutor."

**The Judge** is strict and formal. It references rubric dimensions, cites specific moments from the transcript, and maintains the authoritative tone of an experienced debate judge. Think of the toughest judge you've ever had — but one who's always available and never in a bad mood.

**The Coach** is warm and supportive. It provides practice drills, encouragement, and actionable tips for the next practice session. It's honest about weaknesses but frames everything constructively.

Both agents use the same Nova 2 Lite model. The difference is entirely in the system prompt:

```python
JUDGE_SYSTEM_PROMPT = (
    "You are a Flow Judge evaluating speeches. Score using the rubric, "
    "be strict but fair, provide specific feedback..."
)

COACH_SYSTEM_PROMPT = (
    "You are a supportive debate coach. Provide practice tips, drill "
    "suggestions, and encouragement relevant to the format..."
)
```

Both agents receive the full session context — format, transcript, and scores — so they can reference specific details. A student might ask the Judge "Why did I score low on Evidence?" and then switch to the Coach to ask "How can I practice finding better sources?" The context carries across.

---

## Privacy by Design

Speech recordings are sensitive data. A student practicing a personal oratory about their family's immigration story shouldn't have to worry about where that audio ends up.

NovaOrator's default behavior: **delete audio immediately after transcription.** The S3 upload is temporary — it exists only long enough for Amazon Transcribe to process it, then it's gone.

If a student *wants* to keep their audio (for playback or future reference), they explicitly opt in via a checkbox before recording. The consent decision and timestamp are recorded on the session object. No dark patterns, no pre-checked boxes.

```python
# Delete audio after transcription unless user consented to storage
if not consent_audio_storage:
    audio_store.pop(session_id, None)
```

The `.gitignore` is configured to block `.env` files, AWS credentials, private keys, and other secrets from ever reaching version control. A pre-commit hook script scans staged files for patterns like AWS access keys and blocks the commit if anything suspicious is found.

---

## The Tech Stack

| Layer | Technology | Why |
|-------|-----------|-----|
| Frontend | Next.js 14, React 18, TypeScript | Server components, fast dev experience |
| Styling | Tailwind CSS | Rapid UI iteration with utility classes |
| Backend | FastAPI, Python 3.13, Pydantic v2 | Async-first, great typing, auto-validation |
| AI Model | Amazon Nova 2 Lite (Bedrock) | Strong reasoning, structured JSON output, 1M context |
| Speech-to-Text | Amazon Transcribe (batch + streaming) | Word-level timestamps, confidence scores |
| Temp Storage | Amazon S3 | Required by Transcribe for batch jobs |
| Testing | pytest + Hypothesis, Vitest | Property-based testing for correctness |

---

## What I Learned

**Prompt engineering is product design.** The difference between a useful score and a useless one came down to how I structured the prompt — specifying the JSON format exactly, including rubric weights, and setting the right temperature. Small changes in the prompt produced dramatically different output quality.

**Live transcription changes the UX completely.** Before adding the WebSocket streaming, recording felt like shouting into a void. After adding it, students could see their words appear in real-time. It made the app feel alive and responsive, even though the "real" transcription happens after recording stops.

**Temperature matters more than you think.** Scoring at 0.1 (consistent), feedback at 0.3 (slightly creative), agents at 0.4 (conversational). These aren't arbitrary — each value was tuned to match the expected behavior of that feature.

**Consent should be a first-class feature, not an afterthought.** Building audio deletion as the default from day one was easier than retrofitting it later. The consent checkbox, timestamp recording, and conditional storage logic added maybe 20 lines of code but fundamentally changed the trust equation.

---

## What's Next

NovaOrator currently supports 5 NSDA event formats with 19 more in the catalog ready to be enabled. The format registry is designed so enabling a new format is a single `enabled=True` flag change — the rubric weights and time limits are already configured.

Future directions I'm exploring:

- **Session history and progress tracking** — Show improvement over time across practice sessions
- **Audio playback synced with transcript** — Click a word, hear that moment
- **Peer comparison** — Anonymous benchmarking against other students in the same format
- **Tournament prep mode** — Simulate tournament conditions with random topics and strict timing

---

## Try It Yourself

NovaOrator is open source. To run it locally:

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000

# Frontend
cd frontend
npm install
npm run dev
```

You'll need AWS credentials with access to Bedrock (Nova 2 Lite), Transcribe, and S3 in `us-east-1`.

---

*NovaOrator is built with Amazon Nova on Bedrock, Amazon Transcribe, Next.js, and FastAPI. It demonstrates how generative AI can make expert-level coaching accessible to every student, not just those with access to dedicated coaches.*

*If you're building with Amazon Nova or working on AI-powered education tools, I'd love to hear from you.*
