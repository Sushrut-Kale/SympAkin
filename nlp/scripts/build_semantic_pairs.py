"""Stage 7: Build Semantic Symptom Matching Datasets (Positive, Hard Negative, Negative, Ambiguous Pairs)."""

from __future__ import annotations

import hashlib
import json
import random
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
from rapidfuzz import fuzz

ROOT = Path(r"S:\SympAkin")
TERM_DIR = ROOT / "nlp" / "data" / "terminology"
OUT_DIR = ROOT / "nlp" / "data" / "semantic_pairs"
STAT_PATH = ROOT / "nlp" / "data" / "quality_reports" / "semantic_pairs_summary.json"

# Explicit clinical hard-negative distinctions mandated for symptom disambiguation
CURATED_HARD_NEGATIVES: list[tuple[str, str, str, str]] = [
    ("dizziness", "vertigo", "CLINICALLY_DISTINCT_SENSATION", "Dizziness = lightheadedness/unsteadiness; Vertigo = rotational spinning."),
    ("nausea", "vomiting", "CLINICALLY_DISTINCT_EVENT", "Nausea = subjective urge; Vomiting = physical emesis."),
    ("chest pain", "chest tightness", "CLINICALLY_DISTINCT_QUALITY", "Pain vs pressure/constriction quality; different diagnostic profiles."),
    ("fatigue", "muscle weakness", "CLINICALLY_DISTINCT_FINDING", "Generalized tiredness vs focal objective motor weakness."),
    ("shortness of breath", "nasal congestion", "CLINICALLY_DISTINCT_ANATOMY", "Lower airway/respiratory dyspnea vs upper nasal obstruction."),
    ("orthopnea", "dyspnea on exertion", "CLINICALLY_DISTINCT_TRIGGER", "Positional supine dyspnea vs exertional dyspnea."),
    ("hematemesis", "hemoptysis", "CLINICALLY_DISTINCT_SYSTEM", "GI upper bleeding (vomiting blood) vs pulmonary bleeding (coughing blood)."),
    ("syncope", "dizziness", "CLINICALLY_DISTINCT_SEVERITY", "Transient loss of consciousness vs preserved consciousness dizziness."),
    ("dry cough", "productive cough", "CLINICALLY_DISTINCT_MODIFIER", "Non-productive vs sputum-producing cough."),
    ("arthralgia", "myalgia", "CLINICALLY_DISTINCT_ANATOMY", "Joint pain vs muscle pain."),
    ("abdominal pain", "flank pain", "CLINICALLY_DISTINCT_ANATOMY", "Anterior abdomen vs costovertebral flank."),
    ("side of the chest(L)", "side of the chest(R)", "CLINICALLY_DISTINCT_LATERALITY", "Left vs right thoracic laterality."),
    ("posterior chest wall(L)", "posterior chest wall(R)", "CLINICALLY_DISTINCT_LATERALITY", "Left vs right posterior chest laterality."),
    ("fever", "chills", "CLINICALLY_DISTINCT_SYMPTOM", "Elevated core temperature vs shivering rigors."),
    ("diarrhea", "constipation", "CLINICALLY_OPPOSITE_SYNDROME", "Opposite bowel habit abnormalities."),
]

# Explicit layperson-to-clinical positive paraphrases (illustrated + patient clinical expressions)
CURATED_POSITIVE_LAY_PAIRS: list[tuple[str, str, str, str]] = [
    ("my head hurts", "headache", "SYMPTOM", "PATIENT_EXPRESSION"),
    ("i feel like throwing up", "nausea", "SYMPTOM", "PATIENT_EXPRESSION"),
    ("my nose is blocked", "nasal congestion", "SYMPTOM", "PATIENT_EXPRESSION"),
    ("my heart is racing", "palpitations", "SYMPTOM", "PATIENT_EXPRESSION"),
    ("trouble catching my breath", "shortness of breath", "SYMPTOM", "PATIENT_EXPRESSION"),
    ("throwing up blood", "hematemesis", "SYMPTOM", "PATIENT_EXPRESSION"),
    ("coughing up blood", "hemoptysis", "SYMPTOM", "PATIENT_EXPRESSION"),
    ("passed out", "syncope", "SYMPTOM", "PATIENT_EXPRESSION"),
    ("burning when i pee", "dysuria", "SYMPTOM", "PATIENT_EXPRESSION"),
    ("tummy ache", "abdominal pain", "SYMPTOM", "PATIENT_EXPRESSION"),
    ("stomach ache", "abdominal pain", "SYMPTOM", "PATIENT_EXPRESSION"),
    ("ringing in my ears", "tinnitus", "SYMPTOM", "PATIENT_EXPRESSION"),
    ("spinning room feeling", "vertigo", "SYMPTOM", "PATIENT_EXPRESSION"),
    ("throwing up", "vomiting", "SYMPTOM", "PATIENT_EXPRESSION"),
    ("high temperature", "fever", "SYMPTOM", "PATIENT_EXPRESSION"),
    ("scratchy throat", "sore throat", "SYMPTOM", "PATIENT_EXPRESSION"),
    ("itchy skin", "pruritus", "SYMPTOM", "PATIENT_EXPRESSION"),
    ("loose stools", "diarrhea", "SYMPTOM", "PATIENT_EXPRESSION"),
]


def concept_disjoint_split(concept_key: str) -> str:
    """Assign split deterministically by canonical concept key -> guarantees unseen concepts in evaluation."""
    h = int(hashlib.sha256(concept_key.encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF
    if h < 0.75:
        return "train"
    if h < 0.80:
        return "calibration"
    if h < 0.90:
        return "validation"
    return "evaluation"


def _write_pq(path: Path, rows: list[dict[str, Any]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    tbl = pa.Table.from_pylist(rows)
    pq.write_table(tbl, path, compression="snappy")
    return len(rows)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(42)

    sym_tbl = pq.read_table(TERM_DIR / "symptom_lexicon.parquet", columns=["symptom_id", "canonical_name", "synonyms", "source_dataset_id", "license_tier"])
    cons_tbl = pq.read_table(TERM_DIR / "consumer_health_terms.parquet", columns=["consumer_term", "preferred_term", "entity_type", "target_code", "source_dataset_id", "license_tier"])
    amb_tbl = pq.read_table(TERM_DIR / "ambiguous_terms.parquet")

    pos_rows: list[dict[str, Any]] = []
    seen_pos: set[tuple[str, str]] = set()
    valid_syn_set: set[tuple[str, str]] = set()
    protected_hneg = {frozenset((a.lower(), b.lower())) for a, b, _, _ in CURATED_HARD_NEGATIVES}

    def add_pos(t1: str, t2: str, cid: str, src: str, origin: str, tier: str) -> None:
        a, b = t1.strip(), t2.strip()
        if not a or not b or len(a) < 3 or len(b) < 3 or len(a) > 90 or len(b) > 90:
            return
        k = (a.lower(), b.lower())
        if frozenset(k) in protected_hneg:
            return
        if k[0] == k[1] or k in seen_pos or (k[1], k[0]) in seen_pos:
            return
        seen_pos.add(k)
        valid_syn_set.add(k)
        valid_syn_set.add((k[1], k[0]))
        pos_rows.append({
            "pair_id": f"pos_{len(pos_rows)+1}",
            "text_a": a,
            "text_b": b,
            "label": 1,
            "pair_type": "POSITIVE_EQUIVALENT",
            "canonical_concept_id": cid,
            "source_dataset": src,
            "annotation_origin": origin,
            "license_tier": tier,
            "split": concept_disjoint_split(cid),
        })

    # Curated lay expressions (unrestricted)
    for t1, t2, _, orig in CURATED_POSITIVE_LAY_PAIRS:
        add_pos(t1, t2, f"CURATED:{t2}", "sympakin_curated_lay", orig, "unrestricted")

    # Ontology symptom synonyms
    sym_names_by_id: dict[str, tuple[str, str, str]] = {}
    for row in sym_tbl.to_pylist():
        sid = str(row["symptom_id"])
        cname = (row["canonical_name"] or "").strip()
        tier = str(row["license_tier"])
        src = str(row["source_dataset_id"])
        if cname and len(cname) >= 3:
            sym_names_by_id[sid] = (cname, src, tier)
        syns_raw = row.get("synonyms") or ""
        if syns_raw and cname:
            for s in re.split(r"[;|]", syns_raw):
                s_clean = s.strip()
                if s_clean and len(s_clean) <= 80:
                    add_pos(s_clean, cname, sid, src, "ONTOLOGY_SYNONYM", tier)
                if len(pos_rows) >= 65000:
                    break
        if len(pos_rows) >= 65000:
            break

    # CADEC human-annotated colloquial terms & CHV consumer health mappings
    for row in cons_tbl.to_pylist():
        src = str(row["source_dataset_id"])
        t1 = (row["consumer_term"] or "").strip()
        t2 = (row["preferred_term"] or "").strip()
        cid = str(row["target_code"] or t2.lower())
        tier = str(row["license_tier"])
        orig = "HUMAN_COLLOQUIAL_ANNOTATION" if src == "cadec" else "CONSUMER_HEALTH_VOCABULARY"
        if src == "cadec" or (src == "chv" and len(pos_rows) < 95000):
            add_pos(t1, t2, f"{src}:{cid}", src, orig, tier)

    # Hard negatives: curated + lexical token-sharing distinct concepts
    hard_neg_rows: list[dict[str, Any]] = []
    seen_neg: set[tuple[str, str]] = set()
    for t1, t2, reason, desc in CURATED_HARD_NEGATIVES:
        k = (t1.lower(), t2.lower())
        if k not in valid_syn_set:
            seen_neg.add(k)
            hard_neg_rows.append({
                "pair_id": f"hneg_{len(hard_neg_rows)+1}",
                "text_a": t1,
                "text_b": t2,
                "label": 0,
                "pair_type": "HARD_NEGATIVE",
                "confusion_reason": reason,
                "clinical_note": desc,
                "source_dataset": "sympakin_curated_hard_neg",
                "license_tier": "unrestricted",
                "split": concept_disjoint_split(f"HNEG:{k[0]}|{k[1]}"),
            })

    # Lexical token blocking over unrestricted symptoms to mine hard negatives automatically
    unres_syms = [(sid, nm, src) for sid, (nm, src, tr) in sym_names_by_id.items() if tr == "unrestricted" and len(nm) <= 55]
    token_buckets: dict[str, list[tuple[str, str, str]]] = defaultdict(list)
    for sid, nm, src in unres_syms:
        for tok in nm.lower().split():
            if len(tok) >= 4 and tok not in ("pain", "with", "type", "from"):
                if len(token_buckets[tok]) < 25:
                    token_buckets[tok].append((sid, nm, src))

    for tok, bucket in sorted(token_buckets.items()):
        if len(bucket) < 2:
            continue
        for i in range(len(bucket)):
            for j in range(i + 1, min(len(bucket), i + 4)):
                sid1, n1, s1 = bucket[i]
                sid2, n2, s2 = bucket[j]
                if sid1 == sid2:
                    continue
                k = (n1.lower(), n2.lower())
                if k[0] == k[1] or k in valid_syn_set or k in seen_neg or (k[1], k[0]) in seen_neg:
                    continue
                sim = fuzz.token_sort_ratio(k[0], k[1])
                if 62.0 <= sim < 96.0:
                    seen_neg.add(k)
                    hard_neg_rows.append({
                        "pair_id": f"hneg_{len(hard_neg_rows)+1}",
                        "text_a": n1,
                        "text_b": n2,
                        "label": 0,
                        "pair_type": "HARD_NEGATIVE",
                        "confusion_reason": f"LEXICAL_SIMILARITY_{int(sim)}_DISTINCT_CONCEPT",
                        "clinical_note": f"Distinct IDs {sid1} vs {sid2} sharing token '{tok}'.",
                        "source_dataset": f"{s1}+{s2}",
                        "license_tier": "unrestricted",
                        "split": concept_disjoint_split(f"{sid1}|{sid2}"),
                    })
                    if len(hard_neg_rows) >= 25000:
                        break
            if len(hard_neg_rows) >= 25000:
                break
        if len(hard_neg_rows) >= 25000:
            break

    # Standard cross-concept negatives (zero overlapping significant tokens)
    neg_rows: list[dict[str, Any]] = []
    if len(unres_syms) >= 200:
        attempts = 0
        while len(neg_rows) < 25000 and attempts < 80000:
            attempts += 1
            sid1, n1, s1 = unres_syms[rng.randrange(len(unres_syms))]
            sid2, n2, s2 = unres_syms[rng.randrange(len(unres_syms))]
            if sid1 == sid2:
                continue
            k = (n1.lower(), n2.lower())
            if k in valid_syn_set or k in seen_neg or (k[1], k[0]) in seen_neg:
                continue
            if set(k[0].split()) & set(k[1].split()):
                continue
            seen_neg.add(k)
            neg_rows.append({
                "pair_id": f"neg_{len(neg_rows)+1}",
                "text_a": n1,
                "text_b": n2,
                "label": 0,
                "pair_type": "RANDOM_UNRELATED_NEGATIVE",
                "source_dataset": f"{s1}+{s2}",
                "license_tier": "unrestricted",
                "split": concept_disjoint_split(f"{sid1}|{sid2}"),
            })

    # Ambiguous pairs from ambiguous_terms.parquet + curated underspecified expressions
    amb_rows: list[dict[str, Any]] = []
    curated_amb = [
        ("pain", "chest pain vs headache vs abdominal pain", "UNDERSPECIFIED_PAIN_SITE"),
        ("swelling", "peripheral edema vs angioedema / airway swelling", "UNDERSPECIFIED_ANATOMY_SEVERITY"),
        ("discharge", "nasal rhinorrhea vs ocular vs genitourinary discharge", "UNDERSPECIFIED_ANATOMY"),
        ("bleeding", "epistaxis vs hemoptysis vs hematemesis vs melena", "UNDERSPECIFIED_SOURCE_SEVERITY"),
        ("rash", "urticaria vs maculopapular viral exanthem vs cellulitis", "UNDERSPECIFIED_MORPHOLOGY"),
    ]
    for term, candidates, reason in curated_amb:
        amb_rows.append({
            "pair_id": f"amb_{len(amb_rows)+1}",
            "ambiguous_term": term,
            "competing_interpretations": candidates,
            "ambiguity_reason": reason,
            "requires_clarification": True,
            "license_tier": "unrestricted",
            "split": concept_disjoint_split(f"AMB:{term}"),
        })
    for r in amb_tbl.to_pylist()[:5000]:
        amb_rows.append({
            "pair_id": f"amb_{len(amb_rows)+1}",
            "ambiguous_term": r["surface_term"],
            "competing_interpretations": r["candidate_ids_sample"],
            "ambiguity_reason": f"POLYSEMOUS_MULTI_ID_{r['candidate_count']}",
            "requires_clarification": True,
            "license_tier": "research_only",
            "split": concept_disjoint_split(f"AMB:{r['surface_term']}"),
        })

    n_pos = _write_pq(OUT_DIR / "positive_pairs.parquet", pos_rows)
    n_hneg = _write_pq(OUT_DIR / "hard_negative_pairs.parquet", hard_neg_rows)
    n_neg = _write_pq(OUT_DIR / "negative_pairs.parquet", neg_rows)
    n_amb = _write_pq(OUT_DIR / "ambiguous_pairs.parquet", amb_rows)

    summary = {
        "positive_pairs": n_pos,
        "hard_negative_pairs": n_hneg,
        "negative_pairs": n_neg,
        "ambiguous_pairs": n_amb,
        "positive_split_counts": {sp: sum(1 for r in pos_rows if r["split"] == sp) for sp in ("train", "calibration", "validation", "evaluation")},
        "hard_negative_split_counts": {sp: sum(1 for r in hard_neg_rows if r["split"] == sp) for sp in ("train", "calibration", "validation", "evaluation")},
        "zero_contradicting_negatives_verified": len(valid_syn_set & seen_neg) == 0,
    }
    STAT_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
