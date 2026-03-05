"use client";

import type { FeedbackItem, RubricDimension } from "@/types";

interface FeedbackPanelProps {
  feedbackItems: FeedbackItem[] | null;
}

const DIMENSION_COLORS: Record<RubricDimension, string> = {
  Structure: "bg-blue-100 text-blue-700 border-blue-200",
  Clarity: "bg-purple-100 text-purple-700 border-purple-200",
  Evidence: "bg-amber-100 text-amber-700 border-amber-200",
  Delivery: "bg-emerald-100 text-emerald-700 border-emerald-200",
  "Rebuttal Readiness": "bg-rose-100 text-rose-700 border-rose-200",
};

const DIMENSION_CARD_BG: Record<RubricDimension, string> = {
  Structure: "border-l-blue-400",
  Clarity: "border-l-purple-400",
  Evidence: "border-l-amber-400",
  Delivery: "border-l-emerald-400",
  "Rebuttal Readiness": "border-l-rose-400",
};

function formatTimestamp(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export default function FeedbackPanel({ feedbackItems }: FeedbackPanelProps) {
  if (!feedbackItems || feedbackItems.length === 0) {
    return (
      <div className="w-full max-w-2xl rounded-xl border-2 border-dashed border-teal-200 bg-teal-50/50 p-6 text-center text-sm text-teal-500">
        No feedback available yet. Record and score a speech to see feedback here.
      </div>
    );
  }

  return (
    <div className="w-full max-w-2xl space-y-3">
      <div className="space-y-3">
        {feedbackItems.map((item, index) => (
          <div
            key={`${item.timestamp}-${index}`}
            className={`rounded-xl border-l-4 bg-white p-4 shadow-sm ring-1 ring-slate-100 ${DIMENSION_CARD_BG[item.rubric_dimension]}`}
          >
            <div className="flex items-center gap-2">
              <span
                className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-mono font-bold text-slate-600"
                aria-label={`Timestamp ${formatTimestamp(item.timestamp)}`}
              >
                ⏱ {formatTimestamp(item.timestamp)}
              </span>
              <span
                className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-bold ${DIMENSION_COLORS[item.rubric_dimension]}`}
              >
                {item.rubric_dimension}
              </span>
            </div>

            <p className="mt-3 rounded-lg bg-slate-50 px-3 py-2 text-sm italic text-slate-600">
              &ldquo;{item.excerpt}&rdquo;
            </p>

            <p className="mt-2 text-sm font-medium text-slate-800">
              → {item.suggestion}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
}
