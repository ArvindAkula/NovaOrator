/** Categories for NSDA event formats. */
export type FormatCategory =
  | "Debate"
  | "Speech (Commentary & Original)"
  | "Speech (Interpretation)";

/** Configuration for a debate/speech format mode. */
export interface FormatMode {
  name: string;
  code: string;
  category: FormatCategory;
  time_limit_seconds: number;
  /** Mapping of rubric dimension name to weight. */
  rubric_weights: Record<string, number>;
  enabled: boolean;
}

/** Rubric scoring dimensions. */
export type RubricDimension =
  | "Structure"
  | "Clarity"
  | "Evidence"
  | "Delivery"
  | "Rebuttal Readiness";

/** A single rubric dimension score (value 1–10). */
export interface Score {
  dimension: RubricDimension;
  /** Score from 1 to 10. */
  value: number;
  justification: string;
  improvement?: string;
}

/** A single word with timing information. */
export interface TranscriptWord {
  word: string;
  /** Start time in seconds. */
  start_time: number;
  /** End time in seconds. */
  end_time: number;
}

/** A speech transcript with word-level timestamps. */
export interface Transcript {
  session_id: string;
  words: TranscriptWord[];
  full_text: string;
  metadata: Record<string, string>;
}

/** A single timestamped feedback item. */
export interface FeedbackItem {
  /** Timestamp in seconds. */
  timestamp: number;
  excerpt: string;
  suggestion: string;
  rubric_dimension: RubricDimension;
}

/** A coaching session. */
export interface Session {
  session_id: string;
  /** FormatMode code string. */
  format_mode: string;
  transcript?: Transcript;
  scores: Score[];
  feedback_items: FeedbackItem[];
  /** ISO 8601 datetime string. */
  created_at: string;
}
