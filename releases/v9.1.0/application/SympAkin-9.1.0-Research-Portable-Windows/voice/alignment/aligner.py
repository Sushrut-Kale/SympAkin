"""Phoneme-to-audio alignment & validated versioned SpeechAnimationTimeline generator (V7.0-B).

Distinguishes strictly between:
- model_emitted_duration / MEASURED_EXACT (Kokoro-82M ONNX `create_timed` duration tensor output)
- acoustic_energy_dp_aligned / ALIGNED_APPROXIMATE (Piper eSpeak-NG IPA + RMS energy DP alignment)
"""
from __future__ import annotations

from typing import Any

import numpy as np

from voice.visemes.mapping import ENGLISH_VISEME_SET, VISEME_SPECS, ipa_to_viseme, is_suprasegmental

TIMELINE_VERSION = "1.0.0"


def _collapse_visemes(phoneme_spans: list[dict[str, Any]], min_viseme_sec: float = 0.025) -> list[dict[str, Any]]:
    """Merge adjacent identical visemes while strictly preserving bilabial closures and pauses."""
    visemes: list[dict[str, Any]] = []
    for ph in phoneme_spans:
        vid = ph["viseme_id"]
        st = float(ph["start_sec"])
        en = float(ph["end_sec"])
        if en < st:
            en = st
        if visemes and visemes[-1]["viseme_id"] == vid and st - visemes[-1]["end_sec"] <= 0.008:
            visemes[-1]["end_sec"] = round(max(visemes[-1]["end_sec"], en), 4)
            visemes[-1]["phonemes"].append(ph["phoneme"])
        else:
            visemes.append({
                "viseme_id": vid,
                "start_sec": round(st, 4),
                "end_sec": round(max(en, st + min(min_viseme_sec, 0.01)), 4),
                "jaw_hint": VISEME_SPECS[vid].jaw_hint,
                "is_bilabial": VISEME_SPECS[vid].is_bilabial,
                "phonemes": [ph["phoneme"]],
            })
    return visemes


def validate_timeline(tl: dict[str, Any]) -> tuple[bool, list[str]]:
    """Strict structural & boundary validator for SpeechAnimationTimeline (never trusts malformed timings)."""
    errors: list[str] = []
    dur = float(tl.get("audio_duration_sec", 0.0))
    if dur < 0.0:
        errors.append("Negative audio_duration_sec")
    for field in ("phonemes", "visemes"):
        items = tl.get(field, [])
        if not isinstance(items, list):
            errors.append(f"{field} must be a list")
            continue
        prev_start = -0.001
        for i, it in enumerate(items):
            st = float(it.get("start_sec", -1.0))
            en = float(it.get("end_sec", -1.0))
            vid = str(it.get("viseme_id", ""))
            if vid not in ENGLISH_VISEME_SET:
                errors.append(f"{field}[{i}] unknown viseme_id={vid}")
            if st < -0.005 or en < st - 0.002 or en > dur + 0.15:
                errors.append(f"{field}[{i}] out-of-bounds [{st}, {en}] vs dur={dur}")
            if st < prev_start - 0.02:
                errors.append(f"{field}[{i}] non-monotonic start {st} < {prev_start}")
            prev_start = st
    return (len(errors) == 0, errors)


def align_kokoro_timings(
    timings: list[Any],
    *,
    utterance_id: str,
    session_id: str | None,
    normalized_text: str,
    voice_id: str,
    sample_rate: int,
    audio_duration_sec: float,
    phonemizer_source: str = "kokoro_misaki_espeak",
) -> dict[str, Any]:
    """Convert Kokoro-82M model-emitted Timing(phoneme, start, end) entries into a validated timeline."""
    phonemes: list[dict[str, Any]] = []
    for t in timings:
        tok = str(getattr(t, "phoneme", "") or "")
        st = max(0.0, min(audio_duration_sec, float(getattr(t, "start", 0.0))))
        en = max(st, min(audio_duration_sec, float(getattr(t, "end", st))))
        if is_suprasegmental(tok):
            # Fold duration of stress/length marker into preceding vowel cleanly
            if phonemes:
                phonemes[-1]["end_sec"] = round(max(phonemes[-1]["end_sec"], en), 4)
            continue
        vid = ipa_to_viseme(tok)
        phonemes.append({
            "phoneme": tok.strip("ˈˌːˑ") or " ",
            "viseme_id": vid,
            "start_sec": round(st, 4),
            "end_sec": round(en, 4),
        })

    if not phonemes and audio_duration_sec > 0.0:
        phonemes.append({"phoneme": " ", "viseme_id": "viseme_sil", "start_sec": 0.0, "end_sec": round(audio_duration_sec, 4)})

    visemes = _collapse_visemes(phonemes)
    tl = {
        "timeline_version": TIMELINE_VERSION,
        "utterance_id": utterance_id,
        "session_id": session_id,
        "audio_id": utterance_id,
        "normalized_text": normalized_text,
        "voice_id": voice_id,
        "sample_rate": int(sample_rate),
        "audio_duration_sec": round(float(audio_duration_sec), 4),
        "alignment_method": "model_emitted_duration",
        "alignment_quality_status": "MEASURED_EXACT",
        "alignment_quality_label": "MODEL_DERIVED_DURATION",
        "alignment_quality_basis": "Model-emitted ONNX duration tensor (not independently validated acoustic phoneme boundary).",
        "independent_acoustic_validation": False,
        "phonemizer": phonemizer_source,
        "phonemes": phonemes,
        "visemes": visemes,
        "diagnostics": {"raw_timing_count": len(timings), "collapsed_viseme_count": len(visemes)},
    }
    ok, errs = validate_timeline(tl)
    tl["valid"] = ok
    if errs:
        tl["validation_errors"] = errs
    return tl


def _compute_energy_curve(samples: np.ndarray, sample_rate: int, hop_ms: float = 10.0) -> tuple[np.ndarray, float]:
    hop = max(1, int(round(sample_rate * hop_ms / 1000.0)))
    x = np.asarray(samples, dtype=np.float32)
    n_frames = max(1, int(np.ceil(len(x) / hop)))
    padded = np.pad(x, (0, n_frames * hop - len(x)))
    frames = padded.reshape(n_frames, hop)
    rms = np.sqrt(np.mean(np.square(frames, dtype=np.float64), axis=1) + 1e-12)
    peak = float(np.percentile(rms, 98)) if rms.size else 1.0
    norm = np.clip(rms / max(peak, 1e-5), 0.0, 1.0)
    return norm, hop / float(sample_rate)


def align_piper_acoustic_dp(
    phoneme_tokens: list[str],
    samples: np.ndarray,
    sample_rate: int,
    *,
    utterance_id: str,
    session_id: str | None,
    normalized_text: str,
    voice_id: str,
    phonemizer_source: str = "espeak_ng_piper",
) -> dict[str, Any]:
    """Align eSpeak-NG phoneme sequence to actual synthesized waveform via energy-weighted DP segmentation.

    Because rhasspy/piper-voices ONNX graphs omit an explicit duration output tensor, this method aligns
    phoneme classes (silence, stops, fricatives, vowels) against measured 10 ms waveform RMS frames.
    Explicitly tagged `acoustic_energy_dp_aligned` / `ALIGNED_APPROXIMATE`.
    """
    dur = float(len(samples)) / float(sample_rate) if sample_rate > 0 else 0.0
    if not phoneme_tokens or dur <= 0.02:
        vis = [{"viseme_id": "viseme_sil", "start_sec": 0.0, "end_sec": round(max(0.0, dur), 4), "jaw_hint": 0.0, "is_bilabial": False, "phonemes": [" "]}]
        return {
            "timeline_version": TIMELINE_VERSION,
            "utterance_id": utterance_id,
            "session_id": session_id,
            "audio_id": utterance_id,
            "normalized_text": normalized_text,
            "voice_id": voice_id,
            "sample_rate": int(sample_rate),
            "audio_duration_sec": round(dur, 4),
            "alignment_method": "acoustic_energy_dp_aligned",
            "alignment_quality_status": "ALIGNED_APPROXIMATE",
            "phonemizer": phonemizer_source,
            "phonemes": [],
            "visemes": vis,
            "diagnostics": {"note": "Empty phoneme list or near-zero audio"},
            "valid": True,
        }

    energy, hop_s = _compute_energy_curve(samples, sample_rate, hop_ms=10.0)
    n_frames = len(energy)

    # Detect actual active speech start/end bounds to avoid stretching edge silence over phonemes
    active_idx = np.where(energy > 0.045)[0]
    f_start = int(active_idx[0]) if active_idx.size else 0
    f_end = int(active_idx[-1]) + 1 if active_idx.size else n_frames
    f_span = max(1, f_end - f_start)

    # Clean phoneme tokens & ensure we never exceed available frames
    clean_toks = [t for t in phoneme_tokens if t]
    if len(clean_toks) > f_span:
        clean_toks = [t for t in clean_toks if t != " "] or clean_toks[:f_span]
    n_p = min(len(clean_toks), f_span)
    clean_toks = clean_toks[:n_p]
    vis_ids = [ipa_to_viseme(t) for t in clean_toks]
    rel_durs = np.array([VISEME_SPECS[v].rel_duration for v in vis_ids], dtype=np.float64)
    exp_e = np.array([VISEME_SPECS[v].energy_expectation for v in vis_ids], dtype=np.float64)

    # Expected cumulative frame positions under intrinsic phoneme durations
    cum_frac = np.cumsum(rel_durs) / np.sum(rel_durs)
    expected_ends = f_start + np.round(cum_frac * f_span).astype(int)
    expected_ends[-1] = f_end

    # Detect real internal acoustic silence valleys so clause pauses (commas/periods) never accumulate drift
    pause_indices = [i for i, t in enumerate(clean_toks) if t in (" ", ".", ",", "?", "!", ";", ":")]
    # Find contiguous low-energy valleys (>= 40 ms inside active speech)
    valleys: list[tuple[int, int]] = []
    in_v = False
    v_st = 0
    for fi in range(f_start, f_end):
        if energy[fi] < 0.065:
            if not in_v:
                v_st = fi
                in_v = True
        else:
            if in_v and fi - v_st >= 4:
                valleys.append((v_st, fi))
            in_v = False

    # Anchor strong punctuation pauses to the nearest unallocated acoustic silence valley (monotonic)
    anchor_map: dict[int, tuple[int, int]] = {}
    used_v = 0
    for p_idx in pause_indices:
        if clean_toks[p_idx] not in (".", ",", "?", "!", ";", ":"):
            continue
        est_f = int(expected_ends[p_idx])
        best_vi = None
        best_dist = 45  # search ±450 ms around intrinsic prediction for real phrase break
        for vi in range(used_v, len(valleys)):
            vc = (valleys[vi][0] + valleys[vi][1]) // 2
            dist = abs(vc - est_f)
            if dist < best_dist:
                best_dist = dist
                best_vi = vi
        if best_vi is not None:
            anchor_map[p_idx] = (valleys[best_vi][0] - f_start, valleys[best_vi][1] - f_start)
            used_v = best_vi + 1

    # Piecewise-anchored DP refinement matching each phoneme's mean energy to its class expectation
    seg_e = energy[f_start:f_end]
    prefix_e = np.concatenate([[0.0], np.cumsum(seg_e)])
    max_shift = max(3, min(14, f_span // max(4, n_p)))

    def _fill_segment(i_start: int, i_end: int, f_lo: int, f_hi: int) -> list[int]:
        """Fill internal boundaries [i_start+1 .. i_end-1] within frame span [f_lo, f_hi]."""
        cnt = i_end - i_start
        if cnt <= 1:
            return []
        local_span = max(1, f_hi - f_lo)
        sub_durs = rel_durs[i_start:i_end]
        sub_cum = np.cumsum(sub_durs) / np.sum(sub_durs)
        sub_ideals = f_lo + np.round(sub_cum * local_span).astype(int)
        sub_ideals[-1] = f_hi
        out_b: list[int] = []
        cur_pos = f_lo
        for k in range(cnt - 1):
            gi = i_start + k
            ideal = int(sub_ideals[k])
            lo = max(cur_pos + 1, ideal - max_shift)
            hi = min(f_hi - (cnt - 1 - k), ideal + max_shift)
            if lo >= hi:
                best_b = max(cur_pos + 1, min(f_hi - (cnt - 1 - k), ideal))
            else:
                best_cost = 1e18
                best_b = ideal
                target_cur = exp_e[gi]
                target_nxt = exp_e[gi + 1]
                nxt_ideal = int(sub_ideals[k + 1])
                for b in range(lo, hi + 1):
                    mean_cur = (prefix_e[b] - prefix_e[cur_pos]) / max(1, b - cur_pos)
                    hi_nxt = min(f_hi, max(b + 1, nxt_ideal))
                    mean_nxt = (prefix_e[hi_nxt] - prefix_e[b]) / max(1, hi_nxt - b)
                    prior_pen = 0.015 * abs(b - ideal) / max(1.0, float(max_shift))
                    cost = (mean_cur - target_cur) ** 2 + 0.65 * (mean_nxt - target_nxt) ** 2 + prior_pen
                    if cost < best_cost:
                        best_cost = cost
                        best_b = b
            out_b.append(best_b)
            cur_pos = best_b
        return out_b

    boundaries = [0]
    cur_i = 0
    cur_f = 0
    for p_idx in sorted(anchor_map.keys()):
        v_lo, v_hi = anchor_map[p_idx]
        if p_idx > cur_i and v_lo > cur_f + (p_idx - cur_i):
            boundaries.extend(_fill_segment(cur_i, p_idx, cur_f, v_lo))
            boundaries.append(v_lo)
            boundaries.append(max(v_lo + 1, v_hi))
            cur_i = p_idx + 1
            cur_f = max(v_lo + 1, v_hi)
    if cur_i < n_p:
        boundaries.extend(_fill_segment(cur_i, n_p, cur_f, f_span))
    boundaries.append(f_span)
    # Guarantee exact length n_p + 1 cleanly if any edge anchor overlapped
    if len(boundaries) != n_p + 1:
        boundaries = [0] + _fill_segment(0, n_p, 0, f_span) + [f_span]

    phonemes: list[dict[str, Any]] = []
    if f_start > 0:
        phonemes.append({"phoneme": " ", "viseme_id": "viseme_sil", "start_sec": 0.0, "end_sec": round(f_start * hop_s, 4)})
    for i, tok in enumerate(clean_toks):
        st = min(dur, (f_start + boundaries[i]) * hop_s)
        en = min(dur, max(st, (f_start + boundaries[i + 1]) * hop_s))
        phonemes.append({
            "phoneme": tok,
            "viseme_id": vis_ids[i],
            "start_sec": round(st, 4),
            "end_sec": round(en, 4),
        })
    if f_end * hop_s < dur - 0.01:
        phonemes.append({"phoneme": " ", "viseme_id": "viseme_sil", "start_sec": round(f_end * hop_s, 4), "end_sec": round(dur, 4)})

    visemes = _collapse_visemes(phonemes)
    tl = {
        "timeline_version": TIMELINE_VERSION,
        "utterance_id": utterance_id,
        "session_id": session_id,
        "audio_id": utterance_id,
        "normalized_text": normalized_text,
        "voice_id": voice_id,
        "sample_rate": int(sample_rate),
        "audio_duration_sec": round(dur, 4),
        "alignment_method": "acoustic_energy_dp_aligned",
        "alignment_quality_status": "ALIGNED_APPROXIMATE",
        "phonemizer": phonemizer_source,
        "phonemes": phonemes,
        "visemes": visemes,
        "diagnostics": {
            "active_speech_start_sec": round(f_start * hop_s, 4),
            "active_speech_end_sec": round(min(dur, f_end * hop_s), 4),
            "dp_max_shift_frames": max_shift,
            "collapsed_viseme_count": len(visemes),
        },
    }
    ok, errs = validate_timeline(tl)
    tl["valid"] = ok
    if errs:
        tl["validation_errors"] = errs
    return tl
