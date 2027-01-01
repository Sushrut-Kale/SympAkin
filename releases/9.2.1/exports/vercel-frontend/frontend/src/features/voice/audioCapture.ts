/**
 * Browser Local Audio Capture & WAV PCM Encoder (Sections 11, 29, 30, 36).
 * Strictly local Web Audio API capture -> 16 kHz mono 16-bit PCM WAV -> zero cloud SDKs.
 */

export interface RecordedWavResult {
  wavBytes: Uint8Array;
  base64: string;
  durationSec: number;
  sampleRate: number;
}

export interface RecorderCallbacks {
  onProgress: (elapsedSeconds: number, waveformBins: number[]) => void;
  onAutoStop: (result: RecordedWavResult) => void;
  onDeviceDisconnected: (reason: string) => void;
}

export function encodeMonoPcm16Wav(samples: Float32Array, sourceRate: number, targetRate = 16000): Uint8Array {
  // Simple linear resample from AudioContext hardware rate (usually 44100/48000) to 16000 Hz
  const ratio = sourceRate / targetRate;
  const outLen = Math.max(1, Math.floor(samples.length / ratio));
  const pcm = new Int16Array(outLen);
  for (let i = 0; i < outLen; i++) {
    const srcIdx = Math.min(samples.length - 1, i * ratio);
    const lo = Math.floor(srcIdx);
    const hi = Math.min(samples.length - 1, lo + 1);
    const frac = srcIdx - lo;
    const s = (samples[lo] ?? 0) * (1 - frac) + (samples[hi] ?? 0) * frac;
    const clamped = Math.max(-1, Math.min(1, s));
    pcm[i] = clamped < 0 ? Math.round(clamped * 32768) : Math.round(clamped * 32767);
  }

  const dataByteLen = pcm.length * 2;
  const buf = new ArrayBuffer(44 + dataByteLen);
  const view = new DataView(buf);
  const writeStr = (off: number, str: string) => {
    for (let i = 0; i < str.length; i++) view.setUint8(off + i, str.charCodeAt(i));
  };
  writeStr(0, "RIFF");
  view.setUint32(4, 36 + dataByteLen, true);
  writeStr(8, "WAVE");
  writeStr(12, "fmt ");
  view.setUint32(16, 16, true); // PCM chunk size
  view.setUint16(20, 1, true); // PCM linear
  view.setUint16(22, 1, true); // Mono
  view.setUint32(24, targetRate, true);
  view.setUint32(28, targetRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, "data");
  view.setUint32(40, dataByteLen, true);

  new Uint8Array(buf, 44).set(new Uint8Array(pcm.buffer));
  return new Uint8Array(buf);
}

export function uint8ToBase64(bytes: Uint8Array): string {
  let binary = "";
  const chunk = 0x8000;
  for (let i = 0; i < bytes.length; i += chunk) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunk));
  }
  return btoa(binary);
}

export class LocalMicrophoneRecorder {
  private stream: MediaStream | null = null;
  private ctx: AudioContext | null = null;
  private processor: ScriptProcessorNode | null = null;
  private source: MediaStreamAudioSourceNode | null = null;
  private analyser: AnalyserNode | null = null;
  private chunks: Float32Array[] = [];
  private timerId: number | null = null;
  private startTs = 0;
  private maxSeconds = 60;
  private stopped = false;

  async start(callbacks: RecorderCallbacks, maxSeconds = 60): Promise<void> {
    if (typeof navigator === "undefined" || !navigator.mediaDevices?.getUserMedia) {
      throw Object.assign(new Error("Browser microphone API is unavailable in this environment."), { code: "UNAVAILABLE" });
    }
    this.maxSeconds = maxSeconds;
    this.stopped = false;
    this.chunks = [];

    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: true,
        channelCount: 1,
      },
    });
    if (this.stopped) {
      stream.getTracks().forEach((track) => track.stop());
      throw new DOMException("Recording cancelled.", "AbortError");
    }
    this.stream = stream;

    const track = stream.getAudioTracks()[0];
    if (track) {
      track.addEventListener("ended", () => {
        if (!this.stopped) {
          this.cancel();
          callbacks.onDeviceDisconnected("Microphone device was disconnected during recording.");
        }
      });
    }

    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    const ctx = new AudioCtx();
    this.ctx = ctx;
    if (ctx.state === "suspended") {
      await ctx.resume();
    }

    const src = ctx.createMediaStreamSource(stream);
    const analyser = ctx.createAnalyser();
    analyser.fftSize = 64;
    const proc = ctx.createScriptProcessor(4096, 1, 1);

    proc.onaudioprocess = (ev) => {
      if (this.stopped) return;
      const input = ev.inputBuffer.getChannelData(0);
      this.chunks.push(new Float32Array(input));
    };

    src.connect(analyser);
    analyser.connect(proc);
    proc.connect(ctx.destination);

    this.source = src;
    this.analyser = analyser;
    this.processor = proc;
    this.startTs = performance.now();

    const freqData = new Uint8Array(analyser.frequencyBinCount);
    this.timerId = window.setInterval(() => {
      if (this.stopped) return;
      const elapsed = (performance.now() - this.startTs) / 1000;
      analyser.getByteFrequencyData(freqData);
      const bins: number[] = [];
      for (let i = 0; i < 16; i++) {
        const v = freqData[i % freqData.length] ?? 0;
        bins.push(Math.round((v / 255) * 100));
      }
      callbacks.onProgress(Math.round(elapsed * 10) / 10, bins);
      if (elapsed >= this.maxSeconds) {
        const result = this.stop();
        if (result) callbacks.onAutoStop(result);
      }
    }, 90);
  }

  stop(): RecordedWavResult | null {
    if (this.stopped) return null;
    this.stopped = true;
    const sampleRate = this.ctx?.sampleRate ?? 48000;
    const total = this.chunks.reduce((acc, c) => acc + c.length, 0);
    const merged = new Float32Array(total);
    let offset = 0;
    for (const c of this.chunks) {
      merged.set(c, offset);
      offset += c.length;
    }
    this.cleanup();
    if (merged.length === 0) return null;
    const wavBytes = encodeMonoPcm16Wav(merged, sampleRate, 16000);
    const durationSec = Math.round((merged.length / sampleRate) * 1000) / 1000;
    return {
      wavBytes,
      base64: uint8ToBase64(wavBytes),
      durationSec,
      sampleRate: 16000,
    };
  }

  cancel(): void {
    this.stopped = true;
    this.chunks = [];
    this.cleanup();
  }

  private cleanup(): void {
    if (this.timerId !== null) {
      window.clearInterval(this.timerId);
      this.timerId = null;
    }
    try {
      this.processor?.disconnect();
      this.analyser?.disconnect();
      this.source?.disconnect();
    } catch {
      // ignore disconnect noise
    }
    this.stream?.getTracks().forEach((t) => {
      try {
        t.stop();
      } catch {
        // ignore stop noise
      }
    });
    if (this.ctx && this.ctx.state !== "closed") {
      void this.ctx.close().catch(() => {});
    }
    this.stream = null;
    this.ctx = null;
    this.processor = null;
    this.source = null;
    this.analyser = null;
  }
}
