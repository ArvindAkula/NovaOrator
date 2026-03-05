import { render, screen, cleanup, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, afterEach, vi } from "vitest";
import AgentChat from "./AgentChat";

afterEach(cleanup);

const defaultProps = {
  sessionId: "test-session-1",
  onSendMessage: vi.fn().mockResolvedValue("Agent response here"),
};

describe("AgentChat", () => {
  it("renders the Agent Chat heading", () => {
    render(<AgentChat {...defaultProps} />);
    expect(screen.getByRole("heading", { name: "Agent Chat" })).toBeInTheDocument();
  });

  it("renders Judge and Coach tabs", () => {
    render(<AgentChat {...defaultProps} />);
    expect(screen.getByRole("tab", { name: "Judge" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Coach" })).toBeInTheDocument();
  });

  it("defaults to Judge as the active agent", () => {
    render(<AgentChat {...defaultProps} />);
    const judgeTab = screen.getByRole("tab", { name: "Judge" });
    expect(judgeTab).toHaveAttribute("aria-selected", "true");
    expect(screen.getByText("Judge", { selector: "span" })).toBeInTheDocument();
  });

  it("switches active agent when Coach tab is clicked", () => {
    render(<AgentChat {...defaultProps} />);
    fireEvent.click(screen.getByRole("tab", { name: "Coach" }));
    const coachTab = screen.getByRole("tab", { name: "Coach" });
    expect(coachTab).toHaveAttribute("aria-selected", "true");
  });

  it("shows empty state message", () => {
    render(<AgentChat {...defaultProps} />);
    expect(screen.getByText(/Send a message to start chatting/)).toBeInTheDocument();
  });

  it("sends a message and displays user message and agent response", async () => {
    const onSend = vi.fn().mockResolvedValue("I am the Judge.");
    render(<AgentChat sessionId="s1" onSendMessage={onSend} />);

    const input = screen.getByLabelText("Chat message input");
    fireEvent.change(input, { target: { value: "Hello Judge" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    expect(screen.getByText("Hello Judge")).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText("I am the Judge.")).toBeInTheDocument();
    });

    expect(onSend).toHaveBeenCalledWith("judge", "Hello Judge");
  });

  it("shows loading state while waiting for response", async () => {
    let resolveResponse: (value: string) => void;
    const onSend = vi.fn().mockReturnValue(
      new Promise<string>((resolve) => { resolveResponse = resolve; })
    );
    render(<AgentChat sessionId="s1" onSendMessage={onSend} />);

    const input = screen.getByLabelText("Chat message input");
    fireEvent.change(input, { target: { value: "Test" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    expect(screen.getByText(/Judge is thinking/)).toBeInTheDocument();

    resolveResponse!("Done");
    await waitFor(() => {
      expect(screen.queryByText(/is thinking/)).not.toBeInTheDocument();
    });
  });

  it("preserves chat history when switching agents", async () => {
    const onSend = vi.fn().mockResolvedValue("Response");
    render(<AgentChat sessionId="s1" onSendMessage={onSend} />);

    const input = screen.getByLabelText("Chat message input");
    fireEvent.change(input, { target: { value: "Hello" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    await waitFor(() => {
      expect(screen.getByText("Response")).toBeInTheDocument();
    });

    // Switch to Coach
    fireEvent.click(screen.getByRole("tab", { name: "Coach" }));

    // Previous messages should still be visible
    expect(screen.getByText("Hello")).toBeInTheDocument();
    expect(screen.getByText("Response")).toBeInTheDocument();
  });

  it("disables send button when input is empty", () => {
    render(<AgentChat {...defaultProps} />);
    const sendBtn = screen.getByRole("button", { name: "Send" });
    expect(sendBtn).toBeDisabled();
  });

  it("handles error from onSendMessage gracefully", async () => {
    const onSend = vi.fn().mockRejectedValue(new Error("Network error"));
    render(<AgentChat sessionId="s1" onSendMessage={onSend} />);

    const input = screen.getByLabelText("Chat message input");
    fireEvent.change(input, { target: { value: "Test" } });
    fireEvent.click(screen.getByRole("button", { name: "Send" }));

    await waitFor(() => {
      expect(screen.getByText(/something went wrong/)).toBeInTheDocument();
    });
  });
});
