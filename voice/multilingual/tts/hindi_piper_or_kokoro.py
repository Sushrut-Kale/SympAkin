"""Offline Hindi Kokoro TTS wrapper reusing existing Apache-2.0 kokoro-v1.0.onnx + Indic visemes."""
from __future__ import annotations

import threading
import time
import uuid
from typing import Any

import numpy as np

from voice.alignment.aligner import TIMELINE_VERSION, validate_timeline
from voice.multilingual.pronunciation.indic_pronunciation import (
    normalize_for_multilingual_speech,
    segment_multilingual_clauses,
)
from voice.multilingual.visemes.indic_visemes import indic_ipa_to_viseme
from voice.tts.tts_engine import (
    KokoroTtsEngine,
    SentenceTiming,
    SynthesisCancelledError,
    SynthesisResult,
    _encode_wav_int16,
    compute_amplitude_envelope,
)
from voice.visemes.mapping import VISEME_SPECS, is_suprasegmental

KOKORO_HINDI_VOICES: tuple[str, ...] = ("hm_omega", "hm_psi", "hf_alpha", "hf_beta")


def synthesize_hindi_with_kokoro(
    kokoro_engine: KokoroTtsEngine,
    text: str,
    voice_id: str = "hm_omega",
    speed: float = 1.0,
    cancel_event: threading.Event | None = None,
    session_id: str | None = None,
) -> SynthesisResult:
    """Synthesize natural offline Hindi speech using Apache-2.0 Kokoro-82M v1.0 built-in voices."""
    t0 = time.perf_counter()
    orig = (text or "").strip()
    if not orig:
        raise ValueError("Cannot synthesize empty Hindi text.")
    if len(orig) > 1500:
        raise ValueError("TTS input text exceeds maximum 1500 character limit.")

    chosen_voice = voice_id if voice_id in KOKORO_HINDI_VOICES else "hm_omega"
    bounded_speed = max(0.75, min(1.35, float(speed)))
    norm_full = normalize_for_multilingual_speech(orig, "hi")
    clauses = segment_multilingual_clauses(norm_full, max_chunk_chars=180)
    if not clauses:
        raise ValueError("No speakable Hindi content after normalization.")

    chunks: list[np.ndarray] = []
    sent_timings: list[SentenceTiming] = []
    phonemes_tl: list[dict[str, Any]] = []
    sr = 24000
    cursor_sec = 0.0
    ttfa_ms = 0.0

    for idx, cl in enumerate(clauses):
        if cancel_event is not None and cancel_event.is_set():
            raise SynthesisCancelledError("Hindi TTS synthesis cancelled.")
        samples, sample_rate, raw_t = kokoro_engine.kokoro.create_timed(
            cl, voice=chosen_voice, speed=bounded_speed, lang="hi"
        )
        sr = int(sample_rate)
        if idx == 0:
            ttfa_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        arr = np.asarray(samples, dtype=np.float32)
        dur_s = float(arr.shape[0]) / float(sr)
        sent_timings.append(SentenceTiming(idx, cl, round(cursor_sec, 3), round(cursor_sec + dur_s, 3)))
        for tm in raw_t or []:
            tok = str(getattr(tm, "phoneme", "") or "")
            st = max(0.0, min(dur_s, float(getattr(tm, "start", 0.0))))
            en = max(st, min(dur_s, float(getattr(tm, "end", st))))
            if is_suprasegmental(tok):
                if phonemes_tl:
                    phonemes_tl[-1]["end_sec"] = round(max(phonemes_tl[-1]["end_sec"], cursor_sec + en), 4)
                continue
            vid = indic_ipa_to_viseme(tok)
            phonemes_tl.append({
                "phoneme": tok.strip("ˈˌːˑ") or " ",
                "viseme_id": vid,
                "start_sec": round(cursor_sec + st, 4),
                "end_sec": round(cursor_sec + en, 4),
            })
        chunks.append(arr)
        cursor_sec += dur_s
        if idx < len(clauses) - 1:
            p_sec = 0.14
            chunks.append(np.zeros(int(sr * p_sec), dtype=np.float32))
            phonemes_tl.append({"phoneme": " ", "viseme_id": "viseme_sil", "start_sec": round(cursor_sec, 4), "end_sec": round(cursor_sec + p_sec, 4)})
            cursor_sec += p_sec

    full = np.concatenate(chunks, axis=0) if chunks else np.zeros(0, dtype=np.float32)
    total_dur = float(full.shape[0]) / float(sr)
    wav_bytes = _encode_wav_int16(full, sr)
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    utt_id = f"utt_{uuid.uuid4().hex[:12]}"

    visemes: list[dict[str, Any]] = []
    for ph in phonemes_tl:
        vid = ph["viseme_id"]
        st, en = float(ph["start_sec"]), float(ph["end_sec"])
        if visemes and visemes[-1]["viseme_id"] == vid and st - visemes[-1]["end_sec"] <= 0.008:
            visemes[-1]["end_sec"] = round(max(visemes[-1]["end_sec"], en), 4)
            visemes[-1]["phonemes"].append(ph["phoneme"])
        else:
            visemes.append({
                "viseme_id": vid,
                "start_sec": round(st, 4),
                "end_sec": round(max(en, st + 0.01), 4),
                "jaw_hint": VISEME_SPECS[vid].jaw_hint,
                "is_bilabial": VISEME_SPECS[vid].is_bilabial,
                "phonemes": [ph["phoneme"]],
            })

    tl: dict[str, Any] = {
        "timeline_version": TIMELINE_VERSION,
        "utterance_id": utt_id,
        "session_id": session_id,
        "audio_id": utt_id,
        "normalized_text": " ".join(clauses),
        "voice_id": chosen_voice,
        "language": "hi",
        "sample_rate": sr,
        "audio_duration_sec": round(total_dur, 4),
        "alignment_method": "model_emitted_duration",
        "alignment_quality_status": "MODEL_DERIVED_DURATION",
        "alignment_quality_basis": "Kokoro-82M v1.0 ONNX duration tensor (Hindi via eSpeak-NG); not independently verified acoustic boundary.",
        "independent_acoustic_validation": False,
        "phonemizer": "kokoro_espeak_ng_hi",
        "phonemes": phonemes_tl,
        "visemes": visemes,
    }
    ok, errs = validate_timeline(tl)
    tl["valid"] = ok
    if errs:
        tl["validation_errors"] = errs

    return SynthesisResult(
        utterance_id=utt_id,
        wav_bytes=wav_bytes,
        sample_rate=sr,
        duration_seconds=round(total_dur, 3),
        latency_ms=latency_ms,
        time_to_first_audio_ms=ttfa_ms or latency_ms,
        first_playable_audio_ms=ttfa_ms or latency_ms,
        engine="kokoro_v1_0_onnx_hi",
        voice_id=chosen_voice,
        speech_rate=bounded_speed,
        original_text=orig,
        normalized_text=" ".join(clauses),
        sentence_timings=tuple(sent_timings),
        envelope_50ms=compute_amplitude_envelope(full, sr),
        speech_timeline=tl,
        voice_license="apache-2.0 (hexgrad/Kokoro-82M built-in Hindi voicepack)",
    )
