"use client";

import { useState, useMemo } from "react";
import type { FormatMode, FormatCategory } from "@/types";

/** Display order for format categories. */
const CATEGORY_ORDER: FormatCategory[] = [
  "Debate",
  "Speech (Commentary & Original)",
  "Speech (Interpretation)",
];

interface FormatSelectorProps {
  formats: FormatMode[];
  onSelect: (format: FormatMode, customTimeSeconds?: number) => void;
}

export default function FormatSelector({
  formats,
  onSelect,
}: FormatSelectorProps) {
  const [selectedCode, setSelectedCode] = useState<string>("");
  const [customMinutes, setCustomMinutes] = useState<string>("");

  /** Split formats into enabled (top) and disabled (bottom). */
  const { enabled, disabled } = useMemo(() => {
    const en: FormatMode[] = [];
    const dis: FormatMode[] = [];
    for (const f of formats) {
      if (f.enabled) en.push(f);
      else dis.push(f);
    }
    return { enabled: en, disabled: dis };
  }, [formats]);

  const selectedFormat = useMemo(
    () => formats.find((f) => f.code === selectedCode) ?? null,
    [formats, selectedCode],
  );

  const handleFormatChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const code = e.target.value;
    setSelectedCode(code);
    setCustomMinutes("");
    const format = formats.find((f) => f.code === code);
    if (format) {
      onSelect(format);
    }
  };

  const handleCustomTimeChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value;
    setCustomMinutes(value);
    if (selectedFormat) {
      const mins = parseFloat(value);
      const customSeconds =
        !Number.isNaN(mins) && mins > 0 ? Math.round(mins * 60) : undefined;
      onSelect(selectedFormat, customSeconds);
    }
  };

  const formatTime = (seconds: number): string => {
    const m = Math.floor(seconds / 60);
    const s = seconds % 60;
    return s === 0 ? `${m} min` : `${m}m ${s}s`;
  };

  return (
    <div className="w-full max-w-md space-y-4">
      {/* Dropdown */}
      <div>
        <label
          htmlFor="format-select"
          className="mb-1 block text-sm font-medium text-zinc-700 dark:text-zinc-300"
        >
          Format Mode
        </label>
        <select
          id="format-select"
          value={selectedCode}
          onChange={handleFormatChange}
          className="w-full rounded-lg border-2 border-purple-200 bg-white px-3 py-2.5 text-sm text-slate-800 shadow-sm transition-colors focus:border-purple-500 focus:ring-2 focus:ring-purple-200 focus:outline-none"
        >
          <option value="">Select a format…</option>
          <optgroup label="Available Formats">
            {enabled.map((f) => (
              <option key={f.code} value={f.code}>
                {f.name} ({f.code})
              </option>
            ))}
          </optgroup>
          {disabled.length > 0 && (
            <optgroup label="Coming Soon">
              {disabled.map((f) => (
                <option key={f.code} value={f.code} disabled>
                  {f.name} ({f.code})
                </option>
              ))}
            </optgroup>
          )}
        </select>
      </div>

      {/* Active format info */}
      {selectedFormat && (
        <div className="rounded-xl border-2 border-purple-100 bg-gradient-to-r from-purple-50 to-indigo-50 p-4">
          <p className="text-sm font-bold text-purple-800">
            {selectedFormat.name}{" "}
            <span className="font-normal text-purple-500">
              ({selectedFormat.code})
            </span>
          </p>
          <p className="mt-1 text-sm text-purple-600">
            Default time limit:{" "}
            <span className="font-semibold text-purple-800">
              {formatTime(selectedFormat.time_limit_seconds)}
            </span>
          </p>

          {/* Custom time override */}
          <div className="mt-3">
            <label
              htmlFor="custom-time"
              className="mb-1 block text-xs font-medium text-zinc-600 dark:text-zinc-400"
            >
              Custom time limit (minutes, optional)
            </label>
            <input
              id="custom-time"
              type="number"
              min={0.5}
              step={0.5}
              placeholder={String(selectedFormat.time_limit_seconds / 60)}
              value={customMinutes}
              onChange={handleCustomTimeChange}
              className="w-32 rounded-lg border-2 border-purple-200 bg-white px-3 py-1.5 text-sm text-slate-800 shadow-sm transition-colors focus:border-purple-500 focus:ring-2 focus:ring-purple-200 focus:outline-none"
            />
          </div>
        </div>
      )}
    </div>
  );
}
