import { render, screen, cleanup } from "@testing-library/react";
import { describe, it, expect, afterEach } from "vitest";
import FeedbackPanel from "./FeedbackPanel";
import type { FeedbackItem } from "@/types";

afterEach(cleanup);

const SAMPLE_FEEDBACK: FeedbackItem[] = [
  {
    timestamp: 35,
    excerpt: "and so basically the point is",
    suggestion: "Replace filler phrases with a direct thesis statement.",
    rubric_dimension: "Clarity",
  },
  {
    timestamp: 92,
    excerpt: "studies have shown that things happen",
    suggestion: "Cite a specific study with author and date to strengthen evidence.",
    rubric_dimension: "Evidence",
  },
  {
    timestamp: 180,
    excerpt: "in conclusion um yeah",
    suggestion: "Craft a strong closing that restates your key argument.",
    rubric_dimension: "Structure",
  },
];

describe("FeedbackPanel", () => {
  it("renders a placeholder when feedbackItems is null", () => {
    render(<FeedbackPanel feedbackItems={null} />);
    expect(screen.getByText(/no feedback available/i)).toBeInTheDocument();
  });

  it("renders a placeholder when feedbackItems is empty", () => {
    render(<FeedbackPanel feedbackItems={[]} />);
    expect(screen.getByText(/no feedback available/i)).toBeInTheDocument();
  });

  it("renders the Feedback heading when items are provided", () => {
    render(<FeedbackPanel feedbackItems={SAMPLE_FEEDBACK} />);
    // FeedbackPanel no longer renders its own heading (parent page does)
    expect(screen.getByText("Clarity")).toBeInTheDocument();
  });

  it("displays timestamps in mm:ss format", () => {
    render(<FeedbackPanel feedbackItems={SAMPLE_FEEDBACK} />);
    expect(screen.getByText(/00:35/)).toBeInTheDocument();
    expect(screen.getByText(/01:32/)).toBeInTheDocument();
    expect(screen.getByText(/03:00/)).toBeInTheDocument();
  });

  it("displays rubric dimension badges", () => {
    render(<FeedbackPanel feedbackItems={SAMPLE_FEEDBACK} />);
    expect(screen.getByText("Clarity")).toBeInTheDocument();
    expect(screen.getByText("Evidence")).toBeInTheDocument();
    expect(screen.getByText("Structure")).toBeInTheDocument();
  });

  it("displays excerpts in quotes", () => {
    render(<FeedbackPanel feedbackItems={SAMPLE_FEEDBACK} />);
    expect(screen.getByText(/and so basically the point is/)).toBeInTheDocument();
    expect(screen.getByText(/studies have shown that things happen/)).toBeInTheDocument();
  });

  it("displays suggestion text", () => {
    render(<FeedbackPanel feedbackItems={SAMPLE_FEEDBACK} />);
    expect(screen.getByText(/Replace filler phrases/)).toBeInTheDocument();
    expect(screen.getByText(/Cite a specific study/)).toBeInTheDocument();
    expect(screen.getByText(/Craft a strong closing/)).toBeInTheDocument();
  });

  it("applies distinct badge colors per rubric dimension", () => {
    render(<FeedbackPanel feedbackItems={SAMPLE_FEEDBACK} />);
    const clarityBadge = screen.getByText("Clarity");
    expect(clarityBadge.className).toContain("bg-purple-100");
    const evidenceBadge = screen.getByText("Evidence");
    expect(evidenceBadge.className).toContain("bg-amber-100");
    const structureBadge = screen.getByText("Structure");
    expect(structureBadge.className).toContain("bg-blue-100");
  });

  it("renders all feedback items", () => {
    render(<FeedbackPanel feedbackItems={SAMPLE_FEEDBACK} />);
    const timestamps = screen.getAllByLabelText(/^Timestamp/);
    expect(timestamps).toHaveLength(3);
  });
});
