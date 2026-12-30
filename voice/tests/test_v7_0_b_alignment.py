"""Automated unit & integration tests for V7.0-B phoneme alignment, visemes, and multi-voice TTS."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from voice.alignment.aligner import (
    TIMELINE_VERSION,
    align_kokoro_timings,
    align_piper_acoustic_dp,
    validate_timeline,
)
from voice.configs.settings import load_voice_settings
from voice.phonemes.phonemizer import fallback_phonemize, filter_speakable_phonemes, phonemize_with_piper
from voice.tts.tts_engine import KokoroTtsEngine, PiperTtsEngine
from voice.visemes.mapping import ENGLISH_VISEMES, ENGLISH_VISEME_SET, ipa_to_viseme, viseme_registry_payload


def test_fifteen_distinct_english_visemes() -> None:
    assert len(ENGLISH_VISEMES) == 15
    assert len(ENGLISH_VISEME_SET) == 15
    payload = viseme_registry_payload()
    assert payload["registry_version"] == "1.0.0"
    assert len(payload["visemes"]) == 15
    # Verify key articulatory distinctions
    assert ipa_to_viseme("p") == "viseme_PP"
    assert ipa_to_viseme("b") == "viseme_PP"
    assert ipa_to_viseme("m") == "viseme_PP"
    assert ipa_to_viseme("f") == "viseme_FF"
    assert ipa_to_viseme("θ") == "viseme_TH"
    assert ipa_to_viseme("s") == "viseme_SS"
    assert ipa_to_viseme("ɑ") == "viseme_aa"
    assert ipa_to_viseme("i") == "viseme_I"
    assert ipa_to_viseme("oʊ") == "viseme_O"
    assert ipa_to_viseme("u") == "viseme_U"
    assert ipa_to_viseme(" ") == "viseme_sil"


def test_phonemizer_piper_and_fallback() -> None:
    fb = fallback_phonemize("Persistent fever with chest tightness for three days.")
    clean = filter_speakable_phonemes(fb)
    assert len(clean) >= 20
    toks, src = phonemize_with_piper(None, "Mild headache and nausea.")
    assert src == "rule_fallback"
    assert len(toks) >= 10


def test_align_kokoro_timings_measured_exact() -> None:
    mock_timings = [
        SimpleNamespace(phoneme="m", start=0.05, end=0.14),
        SimpleNamespace(phoneme="ˈ", start=0.14, end=0.15),
        SimpleNamespace(phoneme="ɑ", start=0.14, end=0.30),
        SimpleNamespace(phoneme="p", start=0.30, end=0.40),
        SimpleNamespace(phoneme=" ", start=0.40, end=0.52),
        SimpleNamespace(phoneme="s", start=0.52, end=0.68),
        SimpleNamespace(phoneme="i", start=0.68, end=0.88),
    ]
    tl = align_kokoro_timings(
        mock_timings,
        utterance_id="utt_test",
        session_id="sess_1",
        normalized_text="mop see",
        voice_id="am_michael",
        sample_rate=24000,
        audio_duration_sec=0.95,
    )
    assert tl["valid"] is True
    assert tl["timeline_version"] == TIMELINE_VERSION
    assert tl["alignment_quality_status"] == "MEASURED_EXACT"
    assert tl["alignment_method"] == "model_emitted_duration"
    # Bilabial closures must survive collapsing intact
    vids = [v["viseme_id"] for v in tl["visemes"]]
    assert "viseme_PP" in vids
    assert "viseme_sil" in vids
    assert "viseme_SS" in vids
    assert "viseme_I" in vids


def test_validate_timeline_rejects_malformed() -> None:
    bad = {
        "audio_duration_sec": 1.0,
        "phonemes": [
            {"viseme_id": "viseme_UNKNOWN", "start_sec": 0.1, "end_sec": 0.3},
            {"viseme_id": "viseme_aa", "start_sec": 0.5, "end_sec": 0.2},
            {"viseme_id": "viseme_O", "start_sec": 0.1, "end_sec": 2.5},
        ],
        "visemes": [],
    }
    ok, errs = validate_timeline(bad)
    assert ok is False
    assert len(errs) >= 3


def test_align_piper_acoustic_dp_approximate() -> None:
    sr = 22050
    t = np.linspace(0, 1.0, sr, endpoint=False, dtype=np.float32)
    env = np.where((t > 0.1) & (t < 0.85), 0.4, 0.0).astype(np.float32)
    wav = (np.sin(2 * np.pi * 220 * t) * env).astype(np.float32)
    toks = ["p", "ɑ", "t", " ", "f", "i", "v", "ɚ"]
    tl = align_piper_acoustic_dp(
        toks,
        wav,
        sr,
        utterance_id="utt_p1",
        session_id="sess_2",
        normalized_text="pot fever",
        voice_id="en_US-ryan-medium",
    )
    assert tl["valid"] is True
    assert tl["alignment_quality_status"] == "ALIGNED_APPROXIMATE"
    assert tl["alignment_method"] == "acoustic_energy_dp_aligned"
    assert tl["visemes"][0]["viseme_id"] == "viseme_sil"
    assert tl["visemes"][-1]["viseme_id"] == "viseme_sil"


def test_kokoro_multivoice_live_measured_exact() -> None:
    settings = load_voice_settings()
    if not settings.tts_kokoro_model.is_file():
        pytest.skip("Kokoro local model absent")
    eng = KokoroTtsEngine(settings.tts_kokoro_model, settings.tts_kokoro_voices, default_voice="am_michael")
    for vid in ("am_michael", "bm_george", "af_heart"):
        res = eng.synthesize("Please confirm whether your fever lasted three days.", voice_id=vid, speed=1.0)
        assert res.duration_seconds > 0.8
        assert "apache-2.0" in res.voice_license.lower()
        tl = res.speech_timeline
        assert tl["valid"] is True
        assert tl["alignment_quality_status"] == "MEASURED_EXACT"
        assert tl["alignment_method"] == "model_emitted_duration"
        assert len(tl["visemes"]) >= 12
        assert res.first_playable_audio_ms is not None and res.first_playable_audio_ms >= 0


def test_piper_live_acoustic_dp_and_honest_license() -> None:
    settings = load_voice_settings()
    if not settings.tts_piper_model.is_file():
        pytest.skip("Piper local model absent")
    eng = PiperTtsEngine(settings.tts_piper_model)
    res = eng.synthesize("Do you have shortness of breath or chest discomfort?", speed=1.0)
    assert res.duration_seconds > 0.8
    assert "noncommercial" in res.voice_license.lower() or "research_only" in res.voice_license.lower()
    tl = res.speech_timeline
    assert tl["valid"] is True
    assert tl["alignment_quality_status"] == "ALIGNED_APPROXIMATE"
    assert tl["alignment_method"] == "acoustic_energy_dp_aligned"
    assert tl["phonemizer"] == "espeak_ng_piper"
    assert len(tl["visemes"]) >= 10
