import { render, screen, fireEvent, cleanup } from "@testing-library/react";
import { describe, it, expect, afterEach } from "vitest";
import TranscriptView from "./TranscriptView";
import type { Transcript } from "@/types";

afterEach(cleanup);

const SAMPLE_TRANSCRIPT: Transcript = {
  session_id: "sess-001",
  full_text: "Hello world this is a test speech.",
  words: [
    { word: "Hello", start_time: 0.0, end_time: 0.4 },
    { word: "world", start_time: 0.5, end_time: 0.9 },
    { word: "this", start_time: 1.0, end_time: 1.2 },
    { word: "is", start_time: 1.3, end_time: 1.4 },
    { word: "a", start_time: 1.5, end_time: 1.55 },
    { word: "test", start_time: 1.6, end_time: 1.9 },
    { word: "speech.", start_time: 2.0, end_time: 2.5 },
  ],
  metadata: { format: "OO" },
};

describe("TranscriptView", () => {
  it("renders a placeholder when transcript is null", () => {
    render(<TranscriptView transcript={null} />);
    expect(screen.getByText(/no transcript available/i)).toBeInTheDocument();
  });

  it("displays the full transcript text", () => {
    render(<TranscriptView transcript={SAMPLE_TRANSCRIPT} />);
    expect(
      screen.getByText("Hello world this is a test speech."),
    ).toBeInTheDocument();
  });

  it("renders the Transcript heading", () => {
    render(<TranscriptView transcript={SAMPLE_TRANSCRIPT} />);
    expect(
      screen.getByRole("heading", { name: "Transcript" }),
    ).toBeInTheDocument();
  });

  it("shows a toggle button for word timestamps", () => {
    render(<TranscriptView transcript={SAMPLE_TRANSCRIPT} />);
    const btn = screen.getByRole("button", { name: /show word timestamps/i });
    expect(btn).toBeInTheDocument();
    expect(btn).toHaveAttribute("aria-expanded", "false");
  });

  it("expands word timestamps on toggle click", () => {
    render(<TranscriptView transcript={SAMPLE_TRANSCRIPT} />);
    const btn = screen.getByRole("button", { name: /show word timestamps/i });
    fireEvent.click(btn);

    // Button text should change
    expect(btn).toHaveTextContent(/hide word timestamps/i);
    expect(btn).toHaveAttribute("aria-expanded", "true");

    // Words should be visible
    expect(screen.getByText("Hello")).toBeInTheDocument();
    expect(screen.getByText("world")).toBeInTheDocument();
    expect(screen.getByText("speech.")).toBeInTheDocument();
  });

  it("collapses word timestamps on second toggle click", () => {
    render(<TranscriptView transcript={SAMPLE_TRANSCRIPT} />);
    const btn = screen.getByRole("button", { name: /show word timestamps/i });
    fireEvent.click(btn); // expand
    fireEvent.click(btn); // collapse

    expect(btn).toHaveTextContent(/show word timestamps/i);
    expect(btn).toHaveAttribute("aria-expanded", "false");
  });

  it("does not show timestamp toggle when words array is empty", () => {
    const noWords: Transcript = {
      ...SAMPLE_TRANSCRIPT,
      words: [],
    };
    render(<TranscriptView transcript={noWords} />);
    expect(
      screen.queryByRole("button", { name: /word timestamps/i }),
    ).not.toBeInTheDocument();
  });
});
