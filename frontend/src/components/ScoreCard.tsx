"use client";

import type { Score } from "@/types";

interface ScoreCardProps {
  scores: Score[] | null;
}

function scoreColor(value: number): string {
  if (value >= 8) return "text-emerald-600";
  if (value >= 6) return "text-amber-600";
  if (value >= 4) return "text-orange-600";
  return "text-red-600";
}

function scoreBg(value: number): string {
  if (value >= 8) return "bg-gradient-to-r from-emerald-50 to-green-50 border-emerald-200";
  if (value >= 6) return "bg-gradient-to-r from-amber-50 to-yellow-50 border-amber-200";
  if (value >= 4) return "bg-gradient-to-r from-orange-50 to-amber-50 border-orange-200";
  return "bg-gradient-to-r from-red-50 to-rose-50 border-red-200";
}

function scoreBarColor(value: number): string {
  if (value >= 8) return "bg-gradient-to-r from-emerald-400 to-green-500";
  if (value >= 6) return "bg-gradient-to-r from-amber-400 to-yellow-500";
  if (value >= 4) return "bg-gradient-to-r from-orange-400 to-amber-500";
  return "bg-gradient-to-r from-red-400 to-rose-500";
}

export default function ScoreCard({ scores }: ScoreCardProps) {
  if (!scores || scores.length === 0) {
    return (
      <div className="w-full max-w-2xl rounded-xl border-2 border-dashed border-amber-200 bg-amber-50/50 p-6 text-center text-sm text-amber-500">
        No scores available yet. Record and score a speech to see results here.
      </div>
    );
  }

  return (
    <div className="w-full max-w-2xl space-y-3">
      <div className="space-y-3">
        {scores.map((score) => (
          <div
            key={score.dimension}
            className={`rounded-xl border-2 p-4 shadow-sm ${scoreBg(score.value)}`}
          >
            <div className="flex items-center justify-between">
              <span className="text-sm font-bold text-slate-800">
                {score.dimension}
              </span>
              <span
                className={`text-xl font-extrabold ${scoreColor(score.value)}`}
                aria-label={`${score.dimension} score: ${score.value} out of 10`}
              >
                {score.value}/10
              </span>
            </div>
            {/* Score bar */}
            <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-200">
              <div
                className={`h-full rounded-full transition-all ${scoreBarColor(score.value)}`}
                style={{ width: `${score.value * 10}%` }}
              />
            </div>
            <p className="mt-2 text-xs leading-relaxed text-slate-600">
              {score.justification}
            </p>
            {score.improvement && (
              <p className="mt-2 rounded-lg bg-white/70 px-3 py-2 text-xs text-indigo-700">
                <span className="font-bold">💡 Tip:</span> {score.improvement}
              </p>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
