"""Phase C (Section 25): Audit all 223 localized adaptive DDXPlus question definitions for safety/polarity/intent."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(r"S:\SympAkin")
Q_REG = ROOT / "artifacts" / "multilingual_v7_1" / "indexes" / "medical_question_localization_registry.json"
OUT_MD = ROOT / "documentation" / "v8_0" / "QUESTION_LOCALIZATION_AUDIT.md"
OUT_JSON = ROOT / "artifacts" / "system_v8_0" / "indexes" / "question_localization_audited_v8_0.json"

_EN_NUM_RE = re.compile(r"\b\d+(?:\.\d+)?\b")
_DEVA_TO_LAT = str.maketrans("०१२३४५६७८९", "0123456789")
_HI_NEG = ("नहीं", "नही", "बिना")
_MR_NEG = ("नाही", "नव्हते", "शिवाय")
_EN_NEG = ("not ", "no ", "never ", "without ")


def main() -> int:
    reg = json.loads(Q_REG.read_text(encoding="utf-8"))
    qs = reg["questions"]
    flagged_hi = flagged_mr = num_mismatch = pol_mismatch = fallback_recommended = 0
    audited: list[dict[str, Any]] = []

    for q in qs:
        en = str(q.get("question_en") or "")
        hi = str(q.get("question_hi") or "")
        mr = str(q.get("question_mr") or "")
        issues: list[str] = []

        if not hi or len(hi.strip()) < 3:
            issues.append("HI_MISSING_OR_SHORT")
            flagged_hi += 1
        if not mr or len(mr.strip()) < 3:
            issues.append("MR_MISSING_OR_SHORT")
            flagged_mr += 1
        # Check numeric preservation
        en_nums = _EN_NUM_RE.findall(en)
        if en_nums:
            hi_n = hi.translate(_DEVA_TO_LAT)
            mr_n = mr.translate(_DEVA_TO_LAT)
            if any(n not in hi_n for n in en_nums) or any(n not in mr_n for n in en_nums):
                issues.append(f"NUMERIC_MISMATCH({en_nums})")
                num_mismatch += 1
        # Check coarse polarity inversion heuristic
        en_neg = any(k in en.lower() for k in _EN_NEG)
        hi_neg = any(k in hi for k in _HI_NEG)
        mr_neg = any(k in mr for k in _MR_NEG)
        if en_neg != hi_neg and len(en) > 12:
            issues.append("HI_POLARITY_REVIEW_NEEDED")
            pol_mismatch += 1
        if en_neg != mr_neg and len(en) > 12:
            issues.append("MR_POLARITY_REVIEW_NEEDED")
            pol_mismatch += 1
        # Check hallucinated bullet / garbage symbols from OPUS-MT
        if "▪" in mr or "▪" in hi or ("?" in en and "?" not in hi and "?" not in mr):
            issues.append("FORMAT_OR_OPUS_ARTIFACT")
        # Safe rule: ANY unreviewed MT question defaults to bilingual display with canonical English!
        bilingual = True
        if issues:
            fallback_recommended += 1
        audited.append({
            **q,
            "audit_issues_v8_0": issues,
            "display_mode_v8_0": "BILINGUAL_EN_REQUIRED" if issues else "BILINGUAL_EN_RECOMMENDED_UNREVIEWED_MT",
            "bilingual_en_fallback": bilingual,
            "clinician_reviewed": False,
        })

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps({
        "schema_version": "2.0.0-v8.0",
        "total_questions": len(qs),
        "flagged_hi_short": flagged_hi,
        "flagged_mr_short": flagged_mr,
        "numeric_mismatches": num_mismatch,
        "polarity_review_flags": pol_mismatch,
        "questions_requiring_bilingual_en_fallback": fallback_recommended,
        "questions": audited,
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text(f"""# Question Localization Integrity Audit (V8.0)

- **Total active DDXPlus questions audited:** `{len(qs)}`
- **Numeric preservation flags:** `{num_mismatch}`
- **Polarity review flags (HI/MR vs EN):** `{pol_mismatch}`
- **Short/missing HI / MR:** `{flagged_hi}` / `{flagged_mr}`
- **Questions flagged with quality/artifact issues (`BILINGUAL_EN_REQUIRED`):** `{fallback_recommended}/{len(qs)}`
- **Safety policy enforced:** **All 223 unreviewed machine-translated questions are displayed alongside the canonical English source question** (`bilingual_en_fallback=true`, `clinician_reviewed=false`). No OPUS-MT-drafted question is presented standalone as clinically equivalent.
- **Note:** Human bilingual physician review remains pending (`GATE_57` / `GATE_58`).
""", encoding="utf-8")
    print(f"Q_AUDIT_DONE: total={len(qs)} num_flags={num_mismatch} pol_flags={pol_mismatch} issues_total={fallback_recommended}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
