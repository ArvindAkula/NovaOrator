"use client";

import { useState, useRef, useEffect } from "react";
import ReactMarkdown from "react-markdown";

type AgentType = "judge" | "coach";

interface ChatMessage {
  role: "user" | "agent";
  agent_type: AgentType;
  content: string;
}

interface AgentChatProps {
  sessionId: string;
  onSendMessage: (agentType: string, message: string) => Promise<string>;
}

const AGENT_LABELS: Record<AgentType, string> = {
  judge: "Judge",
  coach: "Coach",
};

const AGENT_COLORS: Record<AgentType, string> = {
  judge:
    "bg-rose-100 text-rose-800 dark:bg-rose-900 dark:text-rose-200",
  coach:
    "bg-emerald-100 text-emerald-800 dark:bg-emerald-900 dark:text-emerald-200",
};

export default function AgentChat({ sessionId, onSendMessage }: AgentChatProps) {
  const [activeAgent, setActiveAgent] = useState<AgentType>("judge");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (typeof messagesEndRef.current?.scrollIntoView === "function") {
      messagesEndRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages]);

  async function handleSend() {
    const trimmed = input.trim();
    if (!trimmed || loading) return;

    const userMessage: ChatMessage = {
      role: "user",
      agent_type: activeAgent,
      content: trimmed,
    };
    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setLoading(true);

    try {
      const response = await onSendMessage(activeAgent, trimmed);
      const agentMessage: ChatMessage = {
        role: "agent",
        agent_type: activeAgent,
        content: response,
      };
      setMessages((prev) => [...prev, agentMessage]);
    } catch {
      const errorMessage: ChatMessage = {
        role: "agent",
        agent_type: activeAgent,
        content: "Sorry, something went wrong. Please try again.",
      };
      setMessages((prev) => [...prev, errorMessage]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="w-full max-w-2xl space-y-3">
      <h2 className="text-lg font-semibold text-zinc-900 dark:text-zinc-100">
        Agent Chat
      </h2>

      {/* Agent toggle tabs */}
      <div className="flex gap-1 rounded-md bg-zinc-100 p-1 dark:bg-zinc-800" role="tablist">
        {(["judge", "coach"] as AgentType[]).map((agent) => (
          <button
            key={agent}
            role="tab"
            aria-selected={activeAgent === agent}
            aria-controls="chat-panel"
            onClick={() => setActiveAgent(agent)}
            className={`flex-1 rounded px-3 py-1.5 text-sm font-medium transition-colors ${
              activeAgent === agent
                ? "bg-white text-zinc-900 shadow-sm dark:bg-zinc-700 dark:text-zinc-100"
                : "text-zinc-500 hover:text-zinc-700 dark:text-zinc-400 dark:hover:text-zinc-200"
            }`}
          >
            {AGENT_LABELS[agent]}
          </button>
        ))}
      </div>

      {/* Active agent indicator */}
      <p className="text-sm text-zinc-500 dark:text-zinc-400">
        Active agent:{" "}
        <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${AGENT_COLORS[activeAgent]}`}>
          {AGENT_LABELS[activeAgent]}
        </span>
      </p>

      {/* Chat messages */}
      <div
        id="chat-panel"
        role="tabpanel"
        className="h-96 overflow-y-auto rounded-md border border-zinc-200 bg-zinc-50 p-3 dark:border-zinc-700 dark:bg-zinc-900"
        aria-label="Chat messages"
      >
        {messages.length === 0 && (
          <p className="text-center text-sm text-zinc-400 dark:text-zinc-500">
            Send a message to start chatting with the {AGENT_LABELS[activeAgent]}.
          </p>
        )}

        <div className="space-y-2">
          {messages.map((msg, i) => (
            <div
              key={i}
              className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
            >
              <div
                className={`max-w-[80%] rounded-lg px-3 py-2 text-sm ${
                  msg.role === "user"
                    ? "bg-blue-600 text-white"
                    : "bg-white text-zinc-800 border border-zinc-200 dark:bg-zinc-800 dark:text-zinc-200 dark:border-zinc-700"
                }`}
              >
                {msg.role === "agent" && (
                  <span className={`mb-1 inline-block rounded-full px-1.5 py-0.5 text-[10px] font-medium ${AGENT_COLORS[msg.agent_type]}`}>
                    {AGENT_LABELS[msg.agent_type]}
                  </span>
                )}
                {msg.role === "user" ? (
                  <p>{msg.content}</p>
                ) : (
                  <div className="mt-1 prose prose-sm prose-zinc max-w-none dark:prose-invert prose-headings:text-base prose-headings:font-semibold prose-headings:mt-3 prose-headings:mb-1 prose-p:my-1 prose-ul:my-1 prose-ol:my-1 prose-li:my-0.5">
                    <ReactMarkdown>{msg.content}</ReactMarkdown>
                  </div>
                )}
              </div>
            </div>
          ))}

          {loading && (
            <div className="flex justify-start">
              <div className="rounded-lg border border-zinc-200 bg-white px-3 py-2 text-sm text-zinc-400 dark:border-zinc-700 dark:bg-zinc-800 dark:text-zinc-500">
                {AGENT_LABELS[activeAgent]} is thinking…
              </div>
            </div>
          )}
        </div>

        <div ref={messagesEndRef} />
      </div>

      {/* Input area */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          handleSend();
        }}
        className="flex gap-2"
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={`Ask the ${AGENT_LABELS[activeAgent]}…`}
          disabled={loading}
          className="flex-1 rounded-md border border-zinc-300 bg-white px-3 py-2 text-sm text-zinc-900 placeholder:text-zinc-400 focus:border-blue-500 focus:outline-none focus:ring-1 focus:ring-blue-500 disabled:opacity-50 dark:border-zinc-600 dark:bg-zinc-800 dark:text-zinc-100 dark:placeholder:text-zinc-500"
          aria-label="Chat message input"
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          Send
        </button>
      </form>
    </div>
  );
}
