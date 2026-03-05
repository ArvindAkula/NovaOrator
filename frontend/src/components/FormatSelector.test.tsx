import { render, screen, fireEvent, cleanup } from "@testing-library/react";
import { describe, it, expect, vi, afterEach } from "vitest";
import FormatSelector from "./FormatSelector";
import type { FormatMode } from "@/types";

afterEach(cleanup);

const FORMATS: FormatMode[] = [
  {
    name: "Public Forum",
    code: "PF",
    category: "Debate",
    time_limit_seconds: 480,
    rubric_weights: {},
    enabled: false,
  },
  {
    name: "Original Oratory",
    code: "OO",
    category: "Speech (Commentary & Original)",
    time_limit_seconds: 600,
    rubric_weights: {},
    enabled: true,
  },
  {
    name: "International Extemporaneous Speaking",
    code: "IX",
    category: "Speech (Commentary & Original)",
    time_limit_seconds: 420,
    rubric_weights: {},
    enabled: true,
  },
  {
    name: "Dramatic Interpretation",
    code: "DI",
    category: "Speech (Interpretation)",
    time_limit_seconds: 600,
    rubric_weights: {},
    enabled: false,
  },
];

describe("FormatSelector", () => {
  it("renders a dropdown with optgroups for each category", () => {
    render(<FormatSelector formats={FORMATS} onSelect={vi.fn()} />);
    const select = screen.getByRole("combobox", { name: "Format Mode" });
    expect(select).toBeInTheDocument();

    const groups = select.querySelectorAll("optgroup");
    expect(groups).toHaveLength(3);
    expect(groups[0]).toHaveAttribute("label", "Debate");
    expect(groups[1]).toHaveAttribute(
      "label",
      "Speech (Commentary & Original)",
    );
    expect(groups[2]).toHaveAttribute("label", "Speech (Interpretation)");
  });

  it("disables formats that are not enabled and shows Coming Soon", () => {
    render(<FormatSelector formats={FORMATS} onSelect={vi.fn()} />);
    const select = screen.getByRole("combobox", { name: "Format Mode" });
    const options = select.querySelectorAll("option");

    // Find the PF option (disabled)
    const pfOption = Array.from(options).find((o) =>
      o.textContent?.includes("Public Forum"),
    );
    expect(pfOption).toBeDefined();
    expect(pfOption).toBeDisabled();
    expect(pfOption?.textContent).toContain("Coming Soon");

    // Find the DI option (disabled)
    const diOption = Array.from(options).find((o) =>
      o.textContent?.includes("Dramatic Interpretation"),
    );
    expect(diOption).toBeDefined();
    expect(diOption).toBeDisabled();
    expect(diOption?.textContent).toContain("Coming Soon");
  });

  it("enables formats that are enabled", () => {
    render(<FormatSelector formats={FORMATS} onSelect={vi.fn()} />);
    const select = screen.getByRole("combobox", { name: "Format Mode" });
    const options = select.querySelectorAll("option");

    const ooOption = Array.from(options).find((o) =>
      o.textContent?.includes("Original Oratory"),
    );
    expect(ooOption).toBeDefined();
    expect(ooOption).not.toBeDisabled();
    expect(ooOption?.textContent).not.toContain("Coming Soon");
  });

  it("calls onSelect with the format when a format is chosen", () => {
    const onSelect = vi.fn();
    render(<FormatSelector formats={FORMATS} onSelect={onSelect} />);
    const select = screen.getByRole("combobox", { name: "Format Mode" });
    fireEvent.change(select, { target: { value: "OO" } });
    expect(onSelect).toHaveBeenCalledWith(FORMATS[1]);
  });

  it("displays format name and default time limit after selection", () => {
    render(<FormatSelector formats={FORMATS} onSelect={vi.fn()} />);
    const select = screen.getByRole("combobox", { name: "Format Mode" });
    fireEvent.change(select, { target: { value: "OO" } });

    // The info panel should show the format name and time
    expect(screen.getByText("10 min")).toBeInTheDocument();
    expect(screen.getByLabelText(/Custom time limit/)).toBeInTheDocument();
  });

  it("calls onSelect with custom time in seconds when override is entered", () => {
    const onSelect = vi.fn();
    render(<FormatSelector formats={FORMATS} onSelect={onSelect} />);

    // Select a format first
    fireEvent.change(screen.getByRole("combobox", { name: "Format Mode" }), {
      target: { value: "IX" },
    });
    onSelect.mockClear();

    // Enter custom time
    const input = screen.getByLabelText(/Custom time limit/);
    fireEvent.change(input, { target: { value: "5" } });
    expect(onSelect).toHaveBeenCalledWith(FORMATS[2], 300);
  });

  it("passes undefined custom time when input is cleared", () => {
    const onSelect = vi.fn();
    render(<FormatSelector formats={FORMATS} onSelect={onSelect} />);

    fireEvent.change(screen.getByRole("combobox", { name: "Format Mode" }), {
      target: { value: "OO" },
    });

    const input = screen.getByLabelText(/Custom time limit/);
    // Set a value first, then clear it
    fireEvent.change(input, { target: { value: "5" } });
    onSelect.mockClear();
    fireEvent.change(input, { target: { value: "" } });
    expect(onSelect).toHaveBeenCalledWith(FORMATS[1], undefined);
  });
});
