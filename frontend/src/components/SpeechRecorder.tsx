"use client";

import { useState, useRef, useCallback, useEffect } from "react";

interface SpeechRecorderProps {
  /** Optional time limit in seconds (from format mode or custom override). */
  timeLimitSeconds?: number;
  /** Called with the recorded audio blob and consent flag when recording completes. */
  onRecordingComplete: (audioBlob: Blob, consentAudioStorage: boolean) => void;
  /** Called with live partial transcript text during recording. */
  onLiveTranscript?: (text: string, isFinal: boolean) => void;
}

type RecorderState = "idle" | "recording" | "stopped";

/** Pick a supported MIME type for MediaRecorder. */
function getPreferredMimeType(): string {
  if (typeof MediaRecorder !== "undefined") {
    if (MediaRecorder.isTypeSupported("audio/webm;codecs=opus")) {
      return "audio/webm;codecs=opus";
    }
    if (MediaRecorder.isTypeSupported("audio/webm")) {
      return "audio/webm";
    }
  }
  return "audio/wav";
}

/** Format seconds as mm:ss. */
function formatTime(totalSeconds: number): string {
  const m = Math.floor(Math.max(0, totalSeconds) / 60);
  const s = Math.max(0, totalSeconds) % 60;
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
}

/** Play a short beep using AudioContext. */
function playBeep(durationMs = 200, frequency = 880) {
  try {
    const ctx = new AudioContext();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.value = frequency;
    gain.gain.value = 0.3;
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + durationMs / 1000);
    osc.onended = () => ctx.close();
  } catch {
    // AudioContext may not be available in all environments
  }
}

export default function SpeechRecorder({
  timeLimitSeconds,
  onRecordingComplete,
  onLiveTranscript,
}: SpeechRecorderProps) {
  const [state, setState] = useState<RecorderState>("idle");
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [timesUp, setTimesUp] = useState(false);
  const [consentAudioStorage, setConsentAudioStorage] = useState(false);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const warningPlayedRef = useRef(false);
  const consentRef = useRef(false);
  const startTimeRef = useRef(0);
  const wsRef = useRef<WebSocket | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);

  // Keep ref in sync with state so the onstop callback reads the latest value
  useEffect(() => {
    consentRef.current = consentAudioStorage;
  }, [consentAudioStorage]);

  const remaining =
    timeLimitSeconds != null ? timeLimitSeconds - elapsedSeconds : null;
  const showWarning = remaining != null && remaining <= 30 && remaining > 0;

  /** Clean up timer interval. */
  const clearTimer = useCallback(() => {
    if (timerRef.current != null) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
  }, []);

  /** Stop recording and build the blob. */
  const stopRecording = useCallback(() => {
    clearTimer();

    // Close live transcription WebSocket
    if (processorRef.current) {
      processorRef.current.disconnect();
      processorRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {});
      audioCtxRef.current = null;
    }
    if (wsRef.current) {
      wsRef.current.close();
      wsRef.current = null;
    }

    const recorder = mediaRecorderRef.current;
    if (recorder && recorder.state !== "inactive") {
      // Request any buffered data before stopping
      if (typeof recorder.requestData === "function") {
        recorder.requestData();
      }
      recorder.stop();
    }
  }, [clearTimer]);

  /** Start recording from the microphone. */
  const startRecording = useCallback(async () => {
    setError(null);
    setTimesUp(false);
    setElapsedSeconds(0);
    chunksRef.current = [];
    warningPlayedRef.current = false;

    let stream: MediaStream;
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (err) {
      const msg =
        err instanceof DOMException && err.name === "NotAllowedError"
          ? "Microphone permission was denied. Please allow microphone access in your browser settings and try again."
          : err instanceof DOMException && err.name === "NotFoundError"
            ? "No microphone found. Please connect a microphone and try again."
            : "Could not access the microphone. Please check your browser permissions and ensure a microphone is connected.";
      setError(msg);
      return;
    }

    streamRef.current = stream;
    const mimeType = getPreferredMimeType();
    const recorder = new MediaRecorder(stream, { mimeType });
    mediaRecorderRef.current = recorder;

    recorder.ondataavailable = (e) => {
      if (e.data.size > 0) {
        chunksRef.current.push(e.data);
      }
    };

    recorder.onstop = () => {
      // Stop all tracks to release the microphone
      stream.getTracks().forEach((t) => t.stop());
      streamRef.current = null;

      const blob = new Blob(chunksRef.current, { type: mimeType });
      chunksRef.current = [];
      setState("stopped");

      // Require at least 1 second of audio
      const elapsed = Math.floor((Date.now() - startTimeRef.current) / 1000);
      if (elapsed < 1) {
        setError("Recording too short. Please speak for at least a few seconds.");
        return;
      }

      onRecordingComplete(blob, consentRef.current);
    };

    recorder.start(1000); // Capture data every second
    setState("recording");

    // Start live transcription WebSocket
    if (onLiveTranscript) {
      try {
        const wsBase = (process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000").replace(/^http/, "ws");
        const ws = new WebSocket(`${wsBase}/ws/transcribe`);
        wsRef.current = ws;

        ws.onmessage = (event) => {
          try {
            const msg = JSON.parse(event.data);
            console.log("[LiveTranscript] Received:", msg.type, msg.text?.substring(0, 50));
            if (msg.type === "partial" || msg.type === "final") {
              onLiveTranscript(msg.text, msg.type === "final");
            }
          } catch {
            // ignore parse errors
          }
        };

        ws.onopen = () => {
          console.log("[LiveTranscript] WebSocket connected, setting up AudioContext");
          // Set up AudioContext to capture PCM and send over WebSocket
          const audioCtx = new AudioContext({ sampleRate: 16000 });
          audioCtxRef.current = audioCtx;
          const source = audioCtx.createMediaStreamSource(stream);
          const processor = audioCtx.createScriptProcessor(4096, 1, 1);
          processorRef.current = processor;

          processor.onaudioprocess = (e) => {
            if (ws.readyState === WebSocket.OPEN) {
              const float32 = e.inputBuffer.getChannelData(0);
              // Convert float32 to int16 PCM
              const int16 = new Int16Array(float32.length);
              for (let i = 0; i < float32.length; i++) {
                const s = Math.max(-1, Math.min(1, float32[i]));
                int16[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
              }
              ws.send(int16.buffer);
            }
          };

          source.connect(processor);
          processor.connect(audioCtx.destination);
        };

        ws.onerror = () => {
          console.error("[LiveTranscript] WebSocket error");
          // Live transcript is best-effort; don't block recording
          wsRef.current = null;
        };
      } catch {
        // Live transcript is optional; ignore errors
      }
    }

    // Start the elapsed timer
    const startTime = Date.now();
    startTimeRef.current = startTime;
    timerRef.current = setInterval(() => {
      const elapsed = Math.floor((Date.now() - startTime) / 1000);
      setElapsedSeconds(elapsed);
    }, 250); // Update frequently for smooth display
  }, [onRecordingComplete]);

  /** Auto-stop when time limit is reached. */
  useEffect(() => {
    if (
      state === "recording" &&
      timeLimitSeconds != null &&
      elapsedSeconds >= timeLimitSeconds
    ) {
      setTimesUp(true);
      stopRecording();
    }
  }, [state, timeLimitSeconds, elapsedSeconds, stopRecording]);

  /** Play warning beep at 30s remaining. */
  useEffect(() => {
    if (
      state === "recording" &&
      remaining != null &&
      remaining <= 30 &&
      remaining > 0 &&
      !warningPlayedRef.current
    ) {
      warningPlayedRef.current = true;
      playBeep();
    }
  }, [state, remaining]);

  /** Cleanup on unmount. */
  useEffect(() => {
    return () => {
      clearTimer();
      if (mediaRecorderRef.current?.state !== "inactive") {
        mediaRecorderRef.current?.stop();
      }
      streamRef.current?.getTracks().forEach((t) => t.stop());
    };
  }, [clearTimer]);

  const handleToggle = () => {
    if (state === "idle" || state === "stopped") {
      startRecording();
    } else {
      stopRecording();
    }
  };

  return (
    <div className="w-full max-w-md space-y-4">
      {/* Error message */}
      {error && (
        <div
          role="alert"
          className="rounded-md border border-red-300 bg-red-50 p-3 text-sm text-red-700 dark:border-red-700 dark:bg-red-950 dark:text-red-300"
        >
          {error}
        </div>
      )}

      {/* Consent checkbox */}
      <label className="flex items-center gap-2 text-sm text-zinc-700 dark:text-zinc-300">
        <input
          type="checkbox"
          checked={consentAudioStorage}
          disabled={state === "recording"}
          onChange={(e) => setConsentAudioStorage(e.target.checked)}
          className="h-4 w-4 rounded border-zinc-300 text-blue-600 focus:ring-blue-500 disabled:opacity-50"
        />
        Store my audio recording for playback (optional)
      </label>

      {/* Record / Stop button */}
      <button
        type="button"
        onClick={handleToggle}
        className={`flex items-center gap-2 rounded-full px-8 py-3 text-sm font-bold shadow-lg transition-all hover:scale-105 ${
          state === "recording"
            ? "bg-gradient-to-r from-red-500 to-rose-500 text-white hover:shadow-red-200"
            : "bg-gradient-to-r from-blue-500 to-indigo-500 text-white hover:shadow-blue-200"
        }`}
      >
        {state === "recording" ? (
          <>
            <span className="inline-block h-3 w-3 rounded-sm bg-white" />
            Stop
          </>
        ) : (
          <>
            <span className="inline-block h-3 w-3 rounded-full bg-white" />
            Record
          </>
        )}
      </button>

      {/* Timers */}
      {state === "recording" && (
        <div className="space-y-1">
          {/* Elapsed timer */}
          <p className="text-sm text-zinc-600 dark:text-zinc-400">
            Elapsed:{" "}
            <span className="font-mono font-medium text-zinc-900 dark:text-zinc-100">
              {formatTime(elapsedSeconds)}
            </span>
          </p>

          {/* Countdown timer (only when time limit is set) */}
          {remaining != null && (
            <p
              className={`text-sm ${
                showWarning
                  ? "font-semibold text-red-600 dark:text-red-400"
                  : "text-zinc-600 dark:text-zinc-400"
              }`}
            >
              Remaining:{" "}
              <span
                className={`font-mono font-medium ${
                  showWarning
                    ? "text-red-700 dark:text-red-300"
                    : "text-zinc-900 dark:text-zinc-100"
                }`}
              >
                {formatTime(Math.max(0, remaining))}
              </span>
            </p>
          )}
        </div>
      )}

      {/* Time's up notification */}
      {timesUp && (
        <div
          role="status"
          className="rounded-md border border-amber-300 bg-amber-50 p-3 text-sm font-medium text-amber-800 dark:border-amber-700 dark:bg-amber-950 dark:text-amber-300"
        >
          Time&apos;s up! Your recording has been saved.
        </div>
      )}
    </div>
  );
}
