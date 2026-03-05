"use client";

import { useState } from "react";
import type { Transcript } from "@/types";

interface TranscriptViewProps {
  transcript: Transcript | null;
}

export default function TranscriptView({ transcript }: TranscriptViewProps) {
  const [showTimestamps, setShowTimestamps] = useState(false);

  if (!transcript) {
    return (
      <div className="w-full max-w-2xl rounded-md border border-zinc-200 bg-zinc-50 p-4 text-center text-sm text-zinc-400 dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-500">
        No transcript available yet. Record a speech to see the transcript here.
      </div>
    );
  }

  const formatTime = (seconds: number): string => {
    const m = Math.floor(seconds / 60);
    const s = (seconds % 60).toFixed(1);
    return `${m}:${s.padStart(4, "0")}`;
  };

  return (
    <div className="w-full max-w-2xl space-y-3">
      <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-100">
        Transcript
      </h2>

      {/* Quality warning */}
      {transcript.metadata?.quality_warning && (
        <div
          role="alert"
          className="rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-800 dark:border-amber-700 dark:bg-amber-950 dark:text-amber-300"
        >
          {transcript.metadata.quality_warning}
        </div>
      )}

      {/* Full text */}
      <div className="rounded-md border border-zinc-200 bg-white p-4 dark:border-zinc-700 dark:bg-zinc-800">
        <p className="whitespace-pre-wrap text-sm leading-relaxed text-zinc-800 dark:text-zinc-200">
          {transcript.full_text}
        </p>
      </div>

      {/* Word-level timestamps (collapsible) */}
      {transcript.words.length > 0 && (
        <div>
          <button
            type="button"
            onClick={() => setShowTimestamps((prev) => !prev)}
            className="text-sm font-medium text-blue-600 hover:text-blue-700 dark:text-blue-400 dark:hover:text-blue-300"
            aria-expanded={showTimestamps}
          >
            {showTimestamps ? "Hide" : "Show"} word timestamps
          </button>

          {showTimestamps && (
            <div className="mt-2 max-h-64 overflow-y-auto rounded-md border border-zinc-200 bg-zinc-50 p-3 dark:border-zinc-700 dark:bg-zinc-900">
              <div className="flex flex-wrap gap-1">
                {transcript.words.map((w, i) => (
                  <span
                    key={i}
                    className="inline-flex items-baseline gap-0.5 rounded bg-zinc-100 px-1.5 py-0.5 text-xs dark:bg-zinc-800"
                    title={`${formatTime(w.start_time)} – ${formatTime(w.end_time)}`}
                  >
                    <span className="text-zinc-800 dark:text-zinc-200">
                      {w.word}
                    </span>
                    <span className="text-[10px] text-zinc-400 dark:text-zinc-500">
                      {formatTime(w.start_time)}
                    </span>
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
