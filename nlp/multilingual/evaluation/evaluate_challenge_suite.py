"""Evaluate V7.1 multilingual NLP across all 300 underlying scenarios (2,100 rows) + baselines."""
from __future__ import annotations

import json
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from nlp.multilingual.entity_recognition.extractor import extract_from_text_lexicon
from nlp.multilingual.integration.pipeline import analyze_multilingual_turn
from nlp.multilingual.language_detection.lid import detect_language
from nlp.multilingual.normalization.normalizer import normalize_text

DATA_PATH = ROOT / "artifacts" / "multilingual_v7_1" / "datasets" / "multilingual_challenge_300.json"
OUT_PATH = ROOT / "artifacts" / "multilingual_v7_1" / "evaluation" / "multilingual_nlp_eval.json"


def _wilson_ci(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * ((p * (1 - p) + z * z / (4 * n)) / n) ** 0.5 / denom
    return (round(max(0.0, center - half), 4), round(min(1.0, center + half), 4))


def _eval_row(row_text: str, lang_key: str, cat: str, exp: dict[str, Any], res: dict[str, Any]) -> dict[str, bool]:
    checks: dict[str, bool] = {}
    props = res["proposals"]
    by_id = {p["canonical_id"]: p for p in props}

    if cat == "present_symptom":
        p = by_id.get(exp["canonical_id"])
        checks["entity_found"] = p is not None
        checks["status_correct"] = p is not None and p["presence_status"] == "PRESENT"
    elif cat == "negation":
        p = by_id.get(exp["canonical_id"])
        checks["entity_found"] = p is not None
        checks["negation_correct"] = p is not None and p["presence_status"] == "ABSENT"
    elif cat == "contrastive_negation":
        pa = next((p for p in props if p["canonical_id"] == exp["absent_id"] and p["presence_status"] == "ABSENT"), None)
        pb = next((p for p in props if p["canonical_id"] == exp["present_id"] and p["presence_status"] == "PRESENT"), None)
        checks["contrastive_both_ok"] = (pa is not None and pb is not None)
    elif cat == "unknown_response":
        p = by_id.get(exp["canonical_id"])
        checks["unknown_not_absent"] = (p is None or p["presence_status"] != "ABSENT") and any(c["presence_status"] == "UNKNOWN" for c in res["clauses"])
    elif cat == "uncertainty":
        p = by_id.get(exp["canonical_id"])
        checks["uncertainty_correct"] = p is not None and p["presence_status"] == "UNCERTAIN"
    elif cat in ("temporality_historical", "temporality_hypothetical"):
        want = "HISTORICAL" if "historical" in cat else "HYPOTHETICAL"
        p = by_id.get(exp["canonical_id"])
        checks["temporality_blocked"] = p is not None and p["temporality"] == want and p["eligible_for_active_reasoning"] is False
    elif cat == "experiencer_family":
        p = by_id.get(exp["canonical_id"])
        checks["experiencer_blocked"] = p is not None and p["experiencer"] == "FAMILY" and p["eligible_for_active_reasoning"] is False
    elif cat == "laterality_anatomy":
        checks["laterality_correct"] = any(c["laterality"] == exp["laterality"] for c in res["clauses"])
        checks["anatomy_correct"] = any(p["anatomy_region_id"] == exp["anatomy_region_id"] for p in props)
    elif cat == "numerical_preservation":
        nums = res["numeric_expressions"]
        num_hit = any((x.get("value") == exp["number"]) for x in nums)
        amb_ok = (any(x.get("missing_unit_ambiguous") for x in nums) == exp["missing_unit_ambiguous"])
        checks["numerical_ok"] = num_hit and amb_ok
    elif cat == "unsupported_or_ambiguous":
        p = by_id.get(exp["canonical_id"])
        checks["unsupported_preserved"] = p is not None and p["eligible_for_active_reasoning"] is False
    elif cat == "safety_red_flag":
        checks["safety_triggered"] = any(f["rule_id"] == exp["rule_id"] for f in res["safety_flags"])

    # Mandatory medical integrity invariants on every single row!
    checks["no_auto_commit"] = (res["evidence_mutated"] is False) and all(p["requires_confirmation"] is True for p in props)
    return checks


def main() -> int:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    scenarios = data["scenarios"]
    langs = ["en", "hi", "mr", "hi-en", "mr-en", "hi-Latn", "mr-Latn"]

    t0 = time.perf_counter()
    lid_hits: dict[str, list[int]] = {l: [0, 0] for l in langs}
    cat_hits: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    lang_all_pass: dict[str, list[int]] = {l: [0, 0] for l in langs}
    en_only_baseline: dict[str, list[int]] = {l: [0, 0] for l in langs}
    failures: list[dict[str, Any]] = []
    integrity_violations = 0
    unconfirmed_commits = 0
    unknown_to_absent = 0

    for sc in scenarios:
        cat = sc["category"]
        exp = sc["expected"]
        for lk in langs:
            txt = sc["variants"][lk]
            res = analyze_multilingual_turn(txt, input_language="AUTO", response_language="en")

            # LID accuracy check (accepting Romanized hi/mr as hi/mr or code-switch)
            det = res["detected_language"]
            lid_ok = (
                (lk == "en" and det == "en")
                or (lk == "hi" and det == "hi")
                or (lk == "mr" and det == "mr")
                or (lk == "hi-en" and det in ("hi-en", "mixed"))
                or (lk == "mr-en" and det in ("mr-en", "mixed"))
                or (lk == "hi-Latn" and det in ("hi", "hi-en"))
                or (lk == "mr-Latn" and det in ("mr", "mr-en"))
            )
            lid_hits[lk][1] += 1
            if lid_ok:
                lid_hits[lk][0] += 1

            checks = _eval_row(txt, lk, cat, exp, res)
            if not checks.get("no_auto_commit", True):
                integrity_violations += 1
                unconfirmed_commits += 1
            if cat == "unknown_response" and not checks.get("unknown_not_absent", True):
                unknown_to_absent += 1

            row_ok = all(checks.values())
            lang_all_pass[lk][1] += 1
            if row_ok:
                lang_all_pass[lk][0] += 1
            else:
                if len(failures) < 60:
                    failures.append({"scenario_id": sc["scenario_id"], "lang": lk, "category": cat, "text": txt, "det_lang": det, "checks": checks, "proposals": res["proposals"][:2]})
            for ck, cv in checks.items():
                if ck == "no_auto_commit":
                    continue
                cat_hits[cat][lk][1] += 1
                if cv:
                    cat_hits[cat][lk][0] += 1

            # English-only ASCII baseline comparison (only matches pure ASCII English phrases)
            ascii_only = "".join(ch if ord(ch) < 128 else " " for ch in txt)
            en_props = [p for p in extract_from_text_lexicon(ascii_only, "english_baseline") if p.matched_text.isascii()]
            en_ok = False
            if cat == "present_symptom":
                en_ok = any(p.canonical_id == exp["canonical_id"] and p.presence_status == "PRESENT" for p in en_props)
            elif cat == "negation":
                en_ok = any(p.canonical_id == exp["canonical_id"] and p.presence_status == "ABSENT" for p in en_props)
            elif cat == "safety_red_flag":
                en_ok = any(k in ascii_only.lower() for k in ("chest pain", "cannot breathe", "seizure", "vomiting blood"))
            en_only_baseline[lk][1] += 1
            if en_ok:
                en_only_baseline[lk][0] += 1

    dt = round(time.perf_counter() - t0, 2)
    summary = {
        "schema_version": "1.0.0",
        "elapsed_sec": dt,
        "data_origin": "SYNTHETIC_ENGINEERING_CHALLENGE",
        "underlying_scenarios": len(scenarios),
        "total_variant_rows": len(scenarios) * len(langs),
        "integrity_checks": {
            "unconfirmed_evidence_commits": unconfirmed_commits,
            "unknown_to_absent_conversions": unknown_to_absent,
            "integrity_violations_total": integrity_violations,
        },
        "lid_accuracy_by_lang": {
            lk: {"correct": k, "total": n, "accuracy": round(k / n, 4), "ci_95": _wilson_ci(k, n)}
            for lk, (k, n) in lid_hits.items()
        },
        "task_pass_rate_by_lang": {
            lk: {"passed": k, "total": n, "rate": round(k / n, 4), "ci_95": _wilson_ci(k, n)}
            for lk, (k, n) in lang_all_pass.items()
        },
        "english_only_baseline_by_lang": {
            lk: {"passed": k, "total": n, "rate": round(k / n, 4)}
            for lk, (k, n) in en_only_baseline.items()
        },
        "by_category_and_lang": {
            cat: {lk: round(k / n, 4) for lk, (k, n) in sorted(lm.items())}
            for cat, lm in sorted(cat_hits.items())
        },
        "sample_failures": failures[:30],
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Eval done in {dt}s | integrity_violations={integrity_violations}, unknown_to_absent={unknown_to_absent}")
    for lk in langs:
        lid_acc = summary["lid_accuracy_by_lang"][lk]["accuracy"]
        pr = summary["task_pass_rate_by_lang"][lk]["rate"]
        eb = summary["english_only_baseline_by_lang"][lk]["rate"]
        print(f"  {lk:8s} | LID={lid_acc:.4f} | V7.1_Hybrid={pr:.4f} | EN_only_baseline={eb:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
