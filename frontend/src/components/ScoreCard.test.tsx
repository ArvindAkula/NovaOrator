import { render, screen, cleanup } from "@testing-library/react";
import { describe, it, expect, afterEach } from "vitest";
import ScoreCard from "./ScoreCard";
import type { Score } from "@/types";

afterEach(cleanup);

const SAMPLE_SCORES: Score[] = [
  { dimension: "Structure", value: 8, justification: "Well-organized with clear intro, body, and conclusion." },
  { dimension: "Clarity", value: 5, justification: "Some points were unclear and could use simpler language." },
  { dimension: "Evidence", value: 2, justification: "Very few supporting facts or citations provided." },
  { dimension: "Delivery", value: 7, justification: "Good pacing and vocal variety throughout." },
  { dimension: "Rebuttal Readiness", value: 4, justification: "Limited anticipation of counterarguments." },
];

describe("ScoreCard", () => {
  it("renders a placeholder when scores is null", () => {
    render(<ScoreCard scores={null} />);
    expect(screen.getByText(/no scores available/i)).toBeInTheDocument();
  });

  it("renders a placeholder when scores is an empty array", () => {
    render(<ScoreCard scores={[]} />);
    expect(screen.getByText(/no scores available/i)).toBeInTheDocument();
  });

  it("renders the Scores heading when scores are provided", () => {
    render(<ScoreCard scores={SAMPLE_SCORES} />);
    // ScoreCard no longer renders its own heading (parent page does)
    expect(screen.getByText("Structure")).toBeInTheDocument();
  });

  it("displays all rubric dimensions", () => {
    render(<ScoreCard scores={SAMPLE_SCORES} />);
    expect(screen.getByText("Structure")).toBeInTheDocument();
    expect(screen.getByText("Clarity")).toBeInTheDocument();
    expect(screen.getByText("Evidence")).toBeInTheDocument();
    expect(screen.getByText("Delivery")).toBeInTheDocument();
    expect(screen.getByText("Rebuttal Readiness")).toBeInTheDocument();
  });

  it("displays numeric scores in X/10 format", () => {
    render(<ScoreCard scores={SAMPLE_SCORES} />);
    expect(screen.getByText("8/10")).toBeInTheDocument();
    expect(screen.getByText("5/10")).toBeInTheDocument();
    expect(screen.getByText("2/10")).toBeInTheDocument();
    expect(screen.getByText("7/10")).toBeInTheDocument();
    expect(screen.getByText("4/10")).toBeInTheDocument();
  });

  it("displays justification text for each score", () => {
    render(<ScoreCard scores={SAMPLE_SCORES} />);
    expect(screen.getByText(/well-organized with clear intro/i)).toBeInTheDocument();
    expect(screen.getByText(/some points were unclear/i)).toBeInTheDocument();
    expect(screen.getByText(/very few supporting facts/i)).toBeInTheDocument();
  });

  it("applies green color for high scores (7-10)", () => {
    render(<ScoreCard scores={[SAMPLE_SCORES[0]]} />); // value: 8
    const scoreEl = screen.getByLabelText(/structure score: 8 out of 10/i);
    expect(scoreEl.className).toContain("text-emerald-600");
  });

  it("applies amber color for mid scores (4-6)", () => {
    render(<ScoreCard scores={[SAMPLE_SCORES[1]]} />); // value: 5
    const scoreEl = screen.getByLabelText(/clarity score: 5 out of 10/i);
    expect(scoreEl.className).toContain("text-orange-600");
  });

  it("applies red color for low scores (1-3)", () => {
    render(<ScoreCard scores={[SAMPLE_SCORES[2]]} />); // value: 2
    const scoreEl = screen.getByLabelText(/evidence score: 2 out of 10/i);
    expect(scoreEl.className).toContain("text-red-600");
  });

  it("provides accessible aria-labels for each score", () => {
    render(<ScoreCard scores={SAMPLE_SCORES} />);
    expect(screen.getByLabelText(/structure score: 8 out of 10/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/delivery score: 7 out of 10/i)).toBeInTheDocument();
  });
});
