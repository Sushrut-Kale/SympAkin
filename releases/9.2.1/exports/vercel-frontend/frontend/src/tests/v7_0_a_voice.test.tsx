import { describe, it, expect, vi, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { encodeMonoPcm16Wav, uint8ToBase64 } from "@/features/voice/audioCapture";
import { VoiceControlsPanel } from "@/features/voice/VoiceControlsPanel";
import { VoicePlaybackBar } from "@/features/voice/VoicePlaybackBar";
import { useVoiceStore } from "@/stores/voiceStore";

describe("V7.0-A Offline Voice Audio Encoder, Stage-A Review & Playback Controls", () => {
  afterEach(() => {
    useVoiceStore.getState().resetAllVoiceState();
    vi.restoreAllMocks();
  });

  it("encodes valid 16 kHz mono PCM WAV header without external calls", () => {
    const samples = new Float32Array(1600);
    for (let i = 0; i < samples.length; i++) {
      samples[i] = Math.sin((2 * Math.PI * 440 * i) / 16000) * 0.25;
    }
    const wav = encodeMonoPcm16Wav(samples, 16000, 16000);
    const hdr = String.fromCharCode(...wav.slice(0, 4)) + String.fromCharCode(...wav.slice(8, 12));
    expect(hdr).toBe("RIFFWAVE");
    expect(wav.length).toBe(44 + 1600 * 2);
    expect(uint8ToBase64(wav).length).toBeGreaterThan(100);
  });

  it("displays Stage-A editable transcription review and requires explicit submit without auto-confirming", async () => {
    const onStop = vi.fn();
    const onSubmit = vi.fn().mockResolvedValue(undefined);

    useVoiceStore.getState().setTranscriptionResult({
      request_id: "vreq_1",
      has_speech: true,
      transcript: "I have mild chest pain for 2 days",
      raw_transcript: "I have mild chest pain for 2 days",
      segments: [],
      language: "en",
      confidence_signal: 0.72,
      low_confidence: false,
      confidence_note: "Raw acoustic signal only",
      model_id: "whisper-small.en",
      device: "cuda",
      latency_ms: 145,
      audio_duration_sec: 2.1,
      real_time_factor: 0.069,
      vad: { engine: "silero_vad_onnx", has_speech: true, speech_ratio: 0.88, speech_duration_sec: 1.85 },
      preprocessing_warnings: [],
      review_required: true,
      evidence_mutated: false,
      safety_preview: null,
    });

    render(
      <VoiceControlsPanel
        sessionId="sess_1"
        sessionToken="tok_1"
        onStopDoctorSpeech={onStop}
        onSubmitApprovedTranscript={onSubmit}
      />,
    );

    const reviewInput = screen.getByTestId("transcript-review-input") as HTMLTextAreaElement;
    expect(reviewInput.value).toBe("I have mild chest pain for 2 days");
    expect(onSubmit).not.toHaveBeenCalled();

    fireEvent.change(reviewInput, { target: { value: "I have mild chest pressure for 3 days" } });
    fireEvent.click(screen.getByTestId("transcript-submit-btn"));

    await waitFor(() => expect(onSubmit).toHaveBeenCalledWith("I have mild chest pressure for 3 days"));
  });

  it("surfaces preliminary safety notice for urgent unconfirmed transcript and interrupts TTS on mute", () => {
    useVoiceStore.getState().setTranscriptionResult({
      request_id: "vreq_2",
      has_speech: true,
      transcript: "crushing chest pain and unable to breathe",
      raw_transcript: "crushing chest pain and unable to breathe",
      segments: [],
      language: "en",
      confidence_signal: 0.81,
      low_confidence: false,
      confidence_note: "Raw signal only",
      model_id: "whisper-small.en",
      device: "cuda",
      latency_ms: 120,
      audio_duration_sec: 1.8,
      real_time_factor: 0.066,
      vad: { engine: "silero_vad_onnx", has_speech: true, speech_ratio: 0.9, speech_duration_sec: 1.6 },
      preprocessing_warnings: [],
      review_required: true,
      evidence_mutated: false,
      safety_preview: {
        status: "EMERGENCY_ESCALATION_REQUIRED",
        escalation_required: true,
        triggered_rules: [],
        warnings: ["Urgent symptoms"],
        ood_detected: false,
        contradictory_evidence: false,
        requires_clinician_review: true,
      },
    });

    render(
      <>
        <VoiceControlsPanel
          sessionId="sess_1"
          sessionToken="tok_1"
          onStopDoctorSpeech={vi.fn()}
          onSubmitApprovedTranscript={vi.fn()}
        />
        <VoicePlaybackBar
          sessionId="sess_1"
          sessionToken="tok_1"
          latestSpokenText="Please seek immediate care."
          isSafetyAlert={true}
        />
      </>,
    );

    expect(screen.getByTestId("voice-safety-preview")).toBeInTheDocument();
    fireEvent.click(screen.getByTestId("tts-mute-btn"));
    expect(useVoiceStore.getState().muted).toBe(true);
    expect(useVoiceStore.getState().activeViseme.speech_state).toBe("INTERRUPTED");
  });
});
