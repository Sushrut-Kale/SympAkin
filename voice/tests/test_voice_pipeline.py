"""V7.0-A Offline Speech Pipeline Unit & Safety Verification Tests (Run in .venv_voice)."""
from __future__ import annotations

import io
import os
import tempfile
import threading
import wave
from pathlib import Path

import numpy as np
import pytest

from voice.audio.preprocessing import preprocess_audio
from voice.audio.validation import AudioValidationError, decode_validated_audio
from voice.configs.settings import VOICE_MODELS_DIR
from voice.integration.pronunciation_suite import audit_pronunciation_normalization
from voice.stt.vocabulary import extract_critical_medical_facets, load_medical_speech_glossary
from voice.stt.whisper_engine import LocalWhisperEngine, TranscriptionCancelledError
from voice.tts.pronunciation import normalize_for_speech, segment_sentences
from voice.tts.tts_engine import KokoroTtsEngine, PiperTtsEngine, SynthesisCancelledError
from voice.vad.vad_engine import SileroOnnxVad, WebRtcVadDetector


def _make_wav_bytes(samples: np.ndarray, sr: int = 16000, channels: int = 1) -> bytes:
    arr = np.clip(samples, -1.0, 1.0)
    if channels == 2:
        arr = np.column_stack([arr, arr]).reshape(-1)
    pcm = (arr * 32767.0).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


def test_audio_validation_rejects_empty_oversized_and_bad_headers() -> None:
    with pytest.raises(AudioValidationError) as e_empty:
        decode_validated_audio(b"", "audio/wav")
    assert e_empty.value.code == "EMPTY_AUDIO"

    with pytest.raises(AudioValidationError) as e_big:
        decode_validated_audio(b"RIFF" + b"\x00" * 100, "audio/wav", max_bytes=50)
    assert e_big.value.code == "AUDIO_TOO_LARGE"

    with pytest.raises(AudioValidationError) as e_sig:
        decode_validated_audio(b"NOT_A_REAL_AUDIO_FILE" * 4, "audio/wav")
    assert e_sig.value.code == "INVALID_AUDIO_SIGNATURE"

    with pytest.raises(AudioValidationError) as e_mime:
        decode_validated_audio(b"RIFF\x00\x00\x00\x00WAVE", "text/plain")
    assert e_mime.value.code == "UNSUPPORTED_CONTENT_TYPE"

    # Too short (<0.15s) rejected safely
    short_wav = _make_wav_bytes(np.zeros(800, dtype=np.float32), sr=16000)
    with pytest.raises(AudioValidationError) as e_short:
        decode_validated_audio(short_wav, "audio/wav")
    assert e_short.value.code == "AUDIO_TOO_SHORT"


def test_audio_decoding_stereo_and_preprocessing_resampling_and_dc_removal() -> None:
    t = np.linspace(0, 1.0, 48000, endpoint=False, dtype=np.float32)
    sig = 0.08 * np.sin(2 * np.pi * 440.0 * t) + 0.15  # deliberate +0.15 DC offset
    wav = _make_wav_bytes(sig, sr=48000, channels=2)
    dec = decode_validated_audio(wav, "audio/wav")
    assert dec.sample_rate == 48000
    assert dec.original_channels == 2
    assert abs(dec.duration_seconds - 1.0) < 0.02

    prep = preprocess_audio(dec.samples, dec.sample_rate, target_sample_rate=16000)
    assert prep.samples_16k.shape[0] == 16000
    assert abs(float(np.mean(prep.samples_16k))) < 1e-3
    assert prep.gain_applied_db > 0.0 and prep.gain_applied_db <= 12.0


def test_vad_silero_and_webrtc_reject_silence_and_tolerate_pauses() -> None:
    silero = SileroOnnxVad(VOICE_MODELS_DIR / "vad" / "silero_vad.onnx")
    webrtc = WebRtcVadDetector()

    silence = np.zeros(32000, dtype=np.float32)
    assert silero.detect(silence, 16000).has_speech is False
    assert webrtc.detect(silence, 16000).has_speech is False

    # Load actual synthesized medical sample & check mid-utterance 350ms pause bridging
    med_wav = Path(r"S:\SympAkin\artifacts\voice_v7_0_a\evaluation\synthetic_medical\MED_001.wav")
    if med_wav.is_file():
        dec = decode_validated_audio(med_wav.read_bytes(), "audio/wav")
        prep = preprocess_audio(dec.samples, dec.sample_rate, 16000)
        res = silero.detect(prep.samples_16k, 16000)
        assert res.has_speech is True
        assert res.speech_ratio > 0.15


def test_medical_pronunciation_and_vocabulary_preservation() -> None:
    norm = normalize_for_speech("Patient reports SOB, BP 140/90, HR 108 bpm, ibuprofen 400 mg, severity 7/10 on DDXPlus.")
    assert "shortness of breath" in norm
    assert "blood pressure" in norm
    assert "108 beats per minute" in norm
    assert "400 milligrams" in norm
    assert "7 out of 10" in norm
    assert "D D X Plus" in norm
    assert len(segment_sentences("First sentence. Second sentence!")) == 2
    assert len(audit_pronunciation_normalization()) == 12

    glossary = load_medical_speech_glossary()
    assert len(glossary["symptom_terms"]) >= 20
    facets = extract_critical_medical_facets("No fever, but severe pain in my left knee for 5 days")
    assert "no" in facets["negations"]
    assert "left" in facets["laterality"]
    assert "5" in facets["numbers"]
    assert "5 days" in facets["durations"]


def test_kokoro_and_piper_tts_local_synthesis_and_cancellation() -> None:
    kokoro = KokoroTtsEngine(
        VOICE_MODELS_DIR / "tts" / "kokoro_v1_0" / "kokoro-v1.0.onnx",
        VOICE_MODELS_DIR / "tts" / "kokoro_v1_0" / "voices-v1.0.bin",
    )
    res = kokoro.synthesize("Do you have fever or cough?", voice_id="am_michael", speed=1.0)
    assert res.wav_bytes[:4] == b"RIFF"
    assert res.duration_seconds > 0.5
    assert len(res.envelope_50ms) > 5

    ev = threading.Event()
    ev.set()
    with pytest.raises(SynthesisCancelledError):
        kokoro.synthesize("Cancelled speech.", cancel_event=ev)

    piper = PiperTtsEngine(VOICE_MODELS_DIR / "tts" / "piper" / "en_US-ryan-medium.onnx")
    p_res = piper.synthesize("Please confirm your symptoms.", speed=1.05)
    assert p_res.wav_bytes[:4] == b"RIFF"
    assert p_res.duration_seconds > 0.5


def test_local_whisper_silence_guard_transcription_and_cancellation() -> None:
    eng = LocalWhisperEngine(VOICE_MODELS_DIR / "asr" / "whisper-small.en")
    sil_res = eng.transcribe_array(np.zeros(16000, dtype=np.float32), 16000)
    assert sil_res.has_speech is False
    assert sil_res.text == ""

    ev = threading.Event()
    ev.set()
    with pytest.raises(TranscriptionCancelledError):
        eng.transcribe_array(np.ones(16000, dtype=np.float32) * 0.1, 16000, cancel_event=ev)

    med_wav = Path(r"S:\SympAkin\artifacts\voice_v7_0_a\evaluation\synthetic_medical\MED_001.wav")
    if med_wav.is_file():
        dec = decode_validated_audio(med_wav.read_bytes(), "audio/wav")
        prep = preprocess_audio(dec.samples, dec.sample_rate, 16000)
        tr = eng.transcribe_array(prep.samples_16k, 16000)
        assert tr.has_speech is True
        assert "chest" in tr.text.lower()
        assert tr.real_time_factor > 0
