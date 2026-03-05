import { render, screen, fireEvent, act, cleanup } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import SpeechRecorder from "./SpeechRecorder";

// --- MediaRecorder mock ---

class MockMediaRecorder {
  state: string = "inactive";
  ondataavailable: ((e: { data: Blob }) => void) | null = null;
  onstop: (() => void) | null = null;

  constructor(
    public stream: MediaStream,
    public options?: { mimeType?: string },
  ) {}

  start() {
    this.state = "recording";
  }

  stop() {
    if (this.state === "inactive") return;
    this.state = "inactive";
    // Simulate a data chunk
    this.ondataavailable?.({ data: new Blob(["audio-data"], { type: "audio/webm" }) });
    this.onstop?.();
  }

  static isTypeSupported(type: string) {
    return type === "audio/webm;codecs=opus" || type === "audio/webm";
  }
}

// --- Helpers ---

function createMockStream(): MediaStream {
  const track = { stop: vi.fn(), kind: "audio" } as unknown as MediaStreamTrack;
  return { getTracks: () => [track] } as unknown as MediaStream;
}

function mockGetUserMedia(stream: MediaStream) {
  Object.defineProperty(navigator, "mediaDevices", {
    value: { getUserMedia: vi.fn().mockResolvedValue(stream) },
    writable: true,
    configurable: true,
  });
}

function mockGetUserMediaError(name: string) {
  const err = new DOMException("denied", name);
  Object.defineProperty(navigator, "mediaDevices", {
    value: { getUserMedia: vi.fn().mockRejectedValue(err) },
    writable: true,
    configurable: true,
  });
}

// --- Tests ---

beforeEach(() => {
  vi.useFakeTimers();
  (globalThis as Record<string, unknown>).MediaRecorder = MockMediaRecorder;
  // Stub AudioContext so playBeep doesn't throw
  (globalThis as Record<string, unknown>).AudioContext = vi.fn().mockImplementation(() => ({
    createOscillator: () => ({
      type: "",
      frequency: { value: 0 },
      connect: vi.fn(),
      start: vi.fn(),
      stop: vi.fn(),
      onended: null,
    }),
    createGain: () => ({
      gain: { value: 0 },
      connect: vi.fn(),
    }),
    destination: {},
    currentTime: 0,
    close: vi.fn(),
  }));
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("SpeechRecorder", () => {
  it("renders a Record button in idle state", () => {
    mockGetUserMedia(createMockStream());
    render(<SpeechRecorder onRecordingComplete={vi.fn()} />);
    expect(screen.getByRole("button", { name: /record/i })).toBeInTheDocument();
  });

  it("shows Stop button while recording", async () => {
    const stream = createMockStream();
    mockGetUserMedia(stream);
    const onComplete = vi.fn();
    render(<SpeechRecorder onRecordingComplete={onComplete} />);

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /record/i }));
    });

    expect(screen.getByRole("button", { name: /stop/i })).toBeInTheDocument();
  });

  it("displays elapsed timer while recording", async () => {
    const stream = createMockStream();
    mockGetUserMedia(stream);
    render(<SpeechRecorder onRecordingComplete={vi.fn()} />);

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /record/i }));
    });

    expect(screen.getByText("00:00")).toBeInTheDocument();

    // Advance 5 seconds
    await act(async () => {
      vi.advanceTimersByTime(5000);
    });

    expect(screen.getByText("00:05")).toBeInTheDocument();
  });

  it("calls onRecordingComplete with a Blob on manual stop", async () => {
    const stream = createMockStream();
    mockGetUserMedia(stream);
    const onComplete = vi.fn();
    render(<SpeechRecorder onRecordingComplete={onComplete} />);

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /record/i }));
    });

    // Advance past minimum recording duration
    await act(async () => {
      vi.advanceTimersByTime(2000);
    });

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /stop/i }));
    });

    expect(onComplete).toHaveBeenCalledTimes(1);
    expect(onComplete.mock.calls[0][0]).toBeInstanceOf(Blob);
    expect(onComplete.mock.calls[0][1]).toBe(false);
  });

  it("shows countdown timer when timeLimitSeconds is provided", async () => {
    const stream = createMockStream();
    mockGetUserMedia(stream);
    render(
      <SpeechRecorder timeLimitSeconds={120} onRecordingComplete={vi.fn()} />,
    );

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /record/i }));
    });

    expect(screen.getByText(/remaining/i)).toBeInTheDocument();
    expect(screen.getByText("02:00")).toBeInTheDocument();
  });

  it("auto-stops and shows notification when time limit expires", async () => {
    const stream = createMockStream();
    mockGetUserMedia(stream);
    const onComplete = vi.fn();
    render(
      <SpeechRecorder timeLimitSeconds={3} onRecordingComplete={onComplete} />,
    );

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /record/i }));
    });

    // Advance past the time limit
    await act(async () => {
      vi.advanceTimersByTime(4000);
    });

    expect(onComplete).toHaveBeenCalledTimes(1);
    expect(screen.getByText(/time's up/i)).toBeInTheDocument();
  });

  it("shows visual warning at 30s remaining", async () => {
    const stream = createMockStream();
    mockGetUserMedia(stream);
    render(
      <SpeechRecorder timeLimitSeconds={60} onRecordingComplete={vi.fn()} />,
    );

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /record/i }));
    });

    // Advance to 31 seconds elapsed (29s remaining) — warning zone
    await act(async () => {
      vi.advanceTimersByTime(31000);
    });

    // The remaining text should have the warning styling (red)
    const remainingLabel = screen.getByText(/remaining/i);
    expect(remainingLabel.className).toContain("text-red");
  });

  it("shows error when microphone permission is denied", async () => {
    mockGetUserMediaError("NotAllowedError");
    render(<SpeechRecorder onRecordingComplete={vi.fn()} />);

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /record/i }));
    });

    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByText(/permission was denied/i)).toBeInTheDocument();
  });

  it("shows error when no microphone is found", async () => {
    mockGetUserMediaError("NotFoundError");
    render(<SpeechRecorder onRecordingComplete={vi.fn()} />);

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /record/i }));
    });

    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByText(/no microphone found/i)).toBeInTheDocument();
  });

  it("does not show countdown when no time limit is set", async () => {
    const stream = createMockStream();
    mockGetUserMedia(stream);
    render(<SpeechRecorder onRecordingComplete={vi.fn()} />);

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /record/i }));
    });

    expect(screen.queryByText(/remaining/i)).not.toBeInTheDocument();
  });

  it("renders consent checkbox unchecked by default", () => {
    mockGetUserMedia(createMockStream());
    render(<SpeechRecorder onRecordingComplete={vi.fn()} />);
    const checkbox = screen.getByRole("checkbox", {
      name: /store my audio recording for playback/i,
    });
    expect(checkbox).toBeInTheDocument();
    expect(checkbox).not.toBeChecked();
  });

  it("passes consent=true when checkbox is checked before recording", async () => {
    const stream = createMockStream();
    mockGetUserMedia(stream);
    const onComplete = vi.fn();
    render(<SpeechRecorder onRecordingComplete={onComplete} />);

    // Check the consent checkbox
    fireEvent.click(
      screen.getByRole("checkbox", {
        name: /store my audio recording for playback/i,
      }),
    );

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /record/i }));
    });

    // Advance past minimum recording duration
    await act(async () => {
      vi.advanceTimersByTime(2000);
    });

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /stop/i }));
    });

    expect(onComplete).toHaveBeenCalledTimes(1);
    expect(onComplete.mock.calls[0][1]).toBe(true);
  });

  it("disables consent checkbox while recording", async () => {
    const stream = createMockStream();
    mockGetUserMedia(stream);
    render(<SpeechRecorder onRecordingComplete={vi.fn()} />);

    const checkbox = screen.getByRole("checkbox", {
      name: /store my audio recording for playback/i,
    });
    expect(checkbox).not.toBeDisabled();

    await act(async () => {
      fireEvent.click(screen.getByRole("button", { name: /record/i }));
    });

    expect(checkbox).toBeDisabled();
  });
});
