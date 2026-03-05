"use client";

import { useState, useCallback, useRef } from "react";
import type { FormatMode, Transcript, Score, FeedbackItem } from "@/types";
import FormatSelector from "@/components/FormatSelector";
import SpeechRecorder from "@/components/SpeechRecorder";
import TranscriptView from "@/components/TranscriptView";
import ScoreCard from "@/components/ScoreCard";
import FeedbackPanel from "@/components/FeedbackPanel";
import AgentChat from "@/components/AgentChat";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

type SessionStep =
  | "select-format"
  | "record"
  | "transcribing"
  | "transcript-ready"
  | "scoring"
  | "scored"
  | "generating-feedback"
  | "complete";

export default function Home() {
  const [formats, setFormats] = useState<FormatMode[]>([]);
  const [formatsLoaded, setFormatsLoaded] = useState(false);
  const [selectedFormat, setSelectedFormat] = useState<FormatMode | null>(null);
  const [customTimeSeconds, setCustomTimeSeconds] = useState<number | undefined>();
  const [liveText, setLiveText] = useState<string>("");
  const [liveFinals, setLiveFinals] = useState<string>("");
  const [liveExpanded, setLiveExpanded] = useState(true);
  const [step, setStep] = useState<SessionStep>("select-format");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [transcript, setTranscript] = useState<Transcript | null>(null);
  const [scores, setScores] = useState<Score[] | null>(null);
  const [feedbackItems, setFeedbackItems] = useState<FeedbackItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const formatsFetchedRef = useRef(false);

  const loadFormats = useCallback(async () => {
    if (formatsFetchedRef.current) return;
    formatsFetchedRef.current = true;
    try {
      const res = await fetch(`${API_BASE}/api/formats`);
      if (!res.ok) throw new Error(`Failed to load formats: ${res.status}`);
      const data: FormatMode[] = await res.json();
      setFormats(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load formats");
    } finally {
      setFormatsLoaded(true);
    }
  }, []);

  if (!formatsLoaded && !formatsFetchedRef.current) {
    loadFormats();
  }

  const handleFormatSelect = useCallback(
    (format: FormatMode, customSeconds?: number) => {
      setSelectedFormat(format);
      setCustomTimeSeconds(customSeconds);
      setStep("record");
      setSessionId(null);
      setTranscript(null);
      setScores(null);
      setFeedbackItems(null);
      setError(null);
    },
    [],
  );

  const handleLiveTranscript = useCallback((text: string, isFinal: boolean) => {
    if (isFinal) {
      setLiveFinals((prev) => (prev ? prev + " " + text : text));
      setLiveText("");
    } else {
      setLiveText(text);
    }
  }, []);

  const handleRecordingComplete = useCallback(
    async (audioBlob: Blob, consentAudioStorage: boolean) => {
      if (!selectedFormat) return;
      setStep("transcribing");
      setError(null);
      setLoading(true);
      setLiveText("");
      setLiveFinals("");
      try {
        const formData = new FormData();
        formData.append("audio", audioBlob);
        formData.append("format_mode", selectedFormat.code);
        formData.append("consent_audio_storage", String(consentAudioStorage));
        if (customTimeSeconds != null) {
          formData.append("custom_time_limit", String(customTimeSeconds));
        }
        const res = await fetch(`${API_BASE}/api/sessions`, { method: "POST", body: formData });
        if (!res.ok) throw new Error(`Session creation failed: ${res.status}`);
        const session = await res.json();
        setSessionId(session.session_id);
        setTranscript(session.transcript ?? null);
        setStep("transcript-ready");
      } catch (err) {
        setError(err instanceof Error ? err.message : "Transcription failed");
        setStep("record");
      } finally {
        setLoading(false);
      }
    },
    [selectedFormat, customTimeSeconds],
  );

  const handleScore = useCallback(async () => {
    if (!sessionId) return;
    setStep("scoring");
    setError(null);
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/sessions/${sessionId}/score`, { method: "POST" });
      if (!res.ok) throw new Error(`Scoring failed: ${res.status}`);
      const data = await res.json();
      setScores(data.scores ?? data);
      setStep("scored");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Scoring failed");
      setStep("transcript-ready");
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  const handleFeedback = useCallback(async () => {
    if (!sessionId) return;
    setStep("generating-feedback");
    setError(null);
    setLoading(true);
    try {
      const res = await fetch(`${API_BASE}/api/sessions/${sessionId}/feedback`, { method: "POST" });
      if (!res.ok) throw new Error(`Feedback generation failed: ${res.status}`);
      const data = await res.json();
      setFeedbackItems(data.feedback_items ?? data);
      setStep("complete");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Feedback generation failed");
      setStep("scored");
    } finally {
      setLoading(false);
    }
  }, [sessionId]);

  const handleAgentMessage = useCallback(
    async (agentType: string, message: string): Promise<string> => {
      if (!sessionId) throw new Error("No active session");
      const res = await fetch(`${API_BASE}/api/sessions/${sessionId}/agent`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ agent_type: agentType, message }),
      });
      if (!res.ok) throw new Error(`Agent request failed: ${res.status}`);
      const data = await res.json();
      return data.response ?? data.message ?? JSON.stringify(data);
    },
    [sessionId],
  );

  const handleNewSession = useCallback(() => {
    setStep("select-format");
    setSelectedFormat(null);
    setCustomTimeSeconds(undefined);
    setSessionId(null);
    setTranscript(null);
    setScores(null);
    setFeedbackItems(null);
    setError(null);
    setLiveText("");
    setLiveFinals("");
    setLiveExpanded(true);
  }, []);

  const timeLimitSeconds = customTimeSeconds ?? selectedFormat?.time_limit_seconds;

  return (
    <div className="min-h-screen bg-gradient-to-br from-indigo-50 via-purple-50 to-pink-50 font-sans">
      {/* Header */}
      <header className="bg-gradient-to-r from-violet-600 via-purple-600 to-indigo-600 px-4 py-6 text-center shadow-lg">
        <h1 className="text-4xl font-extrabold tracking-tight text-white drop-shadow-md">
          🎤 NovaOrator
        </h1>
        <p className="mt-1 text-sm font-medium text-purple-200">
          AI-powered Speech &amp; Debate Coach
        </p>
      </header>

      <main className="mx-auto flex w-full max-w-2xl flex-col items-center gap-6 px-4 py-8">
        {/* Error banner */}
        {error && (
          <div
            role="alert"
            className="w-full rounded-xl border-l-4 border-red-500 bg-red-50 p-4 text-sm text-red-700 shadow-sm"
          >
            ⚠️ {error}
          </div>
        )}

        {/* Step 1: Format Selection */}
        <section className="w-full rounded-2xl bg-white p-6 shadow-md ring-1 ring-purple-100" aria-label="Format selection">
          <h2 className="mb-4 flex items-center gap-2 text-lg font-bold text-purple-800">
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-purple-100 text-sm">🎯</span>
            Choose Your Format
          </h2>
          <FormatSelector formats={formats} onSelect={handleFormatSelect} />
        </section>

        {/* Step 2: Recording */}
        {selectedFormat && step !== "select-format" && (
          <section className="w-full rounded-2xl bg-white p-6 shadow-md ring-1 ring-rose-100" aria-label="Speech recording">
            <h2 className="mb-3 flex items-center gap-2 text-lg font-bold text-rose-700">
              <span className="flex h-8 w-8 items-center justify-center rounded-full bg-rose-100 text-sm">🎙️</span>
              Record Your Speech
            </h2>
            <p className="mb-4 rounded-lg bg-gradient-to-r from-rose-50 to-orange-50 px-4 py-2 text-sm text-rose-700">
              Recording for{" "}
              <span className="font-semibold">{selectedFormat.name}</span>
              {timeLimitSeconds != null && (
                <>
                  {" "}— {Math.floor(timeLimitSeconds / 60)}m
                  {timeLimitSeconds % 60 > 0 ? ` ${timeLimitSeconds % 60}s` : ""} limit
                </>
              )}
            </p>
            <SpeechRecorder
              timeLimitSeconds={timeLimitSeconds}
              onRecordingComplete={handleRecordingComplete}
              onLiveTranscript={handleLiveTranscript}
            />
          </section>
        )}

        {/* Live transcript — expandable text box during recording */}
        {step === "record" && (
          <section className="w-full" aria-label="Live transcript">
            <div className="rounded-2xl border-2 border-sky-200 bg-gradient-to-r from-sky-50 to-cyan-50 shadow-sm">
              <button
                type="button"
                onClick={() => setLiveExpanded((prev) => !prev)}
                className="flex w-full items-center justify-between px-5 py-3"
                aria-expanded={liveExpanded}
              >
                <span className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-sky-600">
                  <span className="h-2 w-2 animate-pulse rounded-full bg-sky-500" />
                  Live Transcript
                </span>
                <span className="text-sky-400">{liveExpanded ? "▲" : "▼"}</span>
              </button>
              {liveExpanded && (
                <div className="max-h-48 overflow-y-auto border-t border-sky-200 px-5 py-4">
                  {!liveFinals && !liveText ? (
                    <p className="text-sm italic text-slate-400">
                      Start speaking — your words will appear here in real-time…
                    </p>
                  ) : (
                    <p className="text-sm leading-relaxed text-slate-700">
                      {liveFinals}
                      {liveFinals && liveText ? " " : ""}
                      {liveText && (
                        <span className="text-slate-500">{liveText}</span>
                      )}
                      <span className="ml-1 inline-block h-4 w-0.5 animate-pulse bg-sky-500" />
                    </p>
                  )}
                </div>
              )}
            </div>
          </section>
        )}

        {/* Loading indicator */}
        {loading && (
          <div className="flex items-center gap-3 rounded-xl bg-white px-6 py-4 shadow-sm ring-1 ring-purple-100">
            <div className="h-5 w-5 animate-spin rounded-full border-2 border-purple-300 border-t-purple-600" />
            <span className="text-sm font-medium text-purple-700">
              {step === "transcribing" && "✨ Transcribing your speech…"}
              {step === "scoring" && "📊 Scoring your speech…"}
              {step === "generating-feedback" && "💡 Generating feedback…"}
            </span>
          </div>
        )}

        {/* Step 3: Transcript */}
        {transcript && (
          <section className="w-full rounded-2xl bg-white p-6 shadow-md ring-1 ring-emerald-100" aria-label="Transcript">
            <h2 className="mb-4 flex items-center gap-2 text-lg font-bold text-emerald-700">
              <span className="flex h-8 w-8 items-center justify-center rounded-full bg-emerald-100 text-sm">📝</span>
              Your Transcript
            </h2>
            {transcript.metadata?.quality_warning && (
              <div
                role="alert"
                className="mb-4 rounded-xl border-l-4 border-amber-400 bg-amber-50 p-4 text-sm text-amber-800"
              >
                🔊 Audio quality is low — the transcript may contain errors. Try improving your microphone placement or reducing background noise.
              </div>
            )}
            <TranscriptView transcript={transcript} />
          </section>
        )}

        {/* Score button */}
        {step === "transcript-ready" && !loading && (
          <button
            type="button"
            onClick={handleScore}
            className="rounded-full bg-gradient-to-r from-amber-500 to-orange-500 px-8 py-3 text-sm font-bold text-white shadow-lg transition-all hover:scale-105 hover:shadow-xl"
          >
            📊 Score My Speech
          </button>
        )}

        {/* Step 4: Scores */}
        {scores && (
          <section className="w-full rounded-2xl bg-white p-6 shadow-md ring-1 ring-amber-100" aria-label="Scores">
            <h2 className="mb-4 flex items-center gap-2 text-lg font-bold text-amber-700">
              <span className="flex h-8 w-8 items-center justify-center rounded-full bg-amber-100 text-sm">🏆</span>
              Your Scores
            </h2>
            <ScoreCard scores={scores} />
          </section>
        )}

        {/* Feedback button */}
        {step === "scored" && !loading && (
          <button
            type="button"
            onClick={handleFeedback}
            className="rounded-full bg-gradient-to-r from-teal-500 to-emerald-500 px-8 py-3 text-sm font-bold text-white shadow-lg transition-all hover:scale-105 hover:shadow-xl"
          >
            💡 Get Feedback
          </button>
        )}

        {/* Step 5: Feedback */}
        {feedbackItems && (
          <section className="w-full rounded-2xl bg-white p-6 shadow-md ring-1 ring-teal-100" aria-label="Feedback">
            <h2 className="mb-4 flex items-center gap-2 text-lg font-bold text-teal-700">
              <span className="flex h-8 w-8 items-center justify-center rounded-full bg-teal-100 text-sm">💬</span>
              Actionable Feedback
            </h2>
            <FeedbackPanel feedbackItems={feedbackItems} />
          </section>
        )}

        {/* Step 6: Agent Chat */}
        {step === "complete" && sessionId && (
          <section className="w-full rounded-2xl bg-white p-6 shadow-md ring-1 ring-violet-100" aria-label="Agent chat">
            <h2 className="mb-4 flex items-center gap-2 text-lg font-bold text-violet-700">
              <span className="flex h-8 w-8 items-center justify-center rounded-full bg-violet-100 text-sm">🤖</span>
              AI Coach &amp; Judge
            </h2>
            <AgentChat sessionId={sessionId} onSendMessage={handleAgentMessage} />
          </section>
        )}

        {/* New session button */}
        {step === "complete" && (
          <button
            type="button"
            onClick={handleNewSession}
            className="rounded-full bg-gradient-to-r from-violet-500 to-purple-500 px-8 py-3 text-sm font-bold text-white shadow-lg transition-all hover:scale-105 hover:shadow-xl"
          >
            🔄 Start New Session
          </button>
        )}
      </main>

      {/* Footer */}
      <footer className="mt-8 border-t border-purple-100 bg-white/50 py-4 text-center text-xs text-purple-400">
        NovaOrator — Built with Amazon Nova &amp; Next.js
      </footer>
    </div>
  );
}
