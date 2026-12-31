"""Stage 6: Build modular source-aware NLP medical terminology dictionaries."""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

ROOT = Path(r"S:\SympAkin")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
REPO = ROOT / "medical_data_repository"
TERM_DIR = ROOT / "nlp" / "data" / "terminology"

# Curated layperson medical abbreviations and consumer health acronyms mapped cleanly
CURATED_ABBREVIATIONS: list[tuple[str, str, str, str]] = [
    ("SOB", "shortness of breath", "SYMPTOM", "SYMPAKIN_CLINICAL_CURATION"),
    ("DOE", "dyspnea on exertion", "SYMPTOM", "SYMPAKIN_CLINICAL_CURATION"),
    ("CP", "chest pain", "SYMPTOM", "SYMPAKIN_CLINICAL_CURATION"),
    ("HA", "headache", "SYMPTOM", "SYMPAKIN_CLINICAL_CURATION"),
    ("N/V", "nausea and vomiting", "SYMPTOM", "SYMPAKIN_CLINICAL_CURATION"),
    ("URI", "upper respiratory infection", "DISEASE", "DDXPLUS"),
    ("URTI", "upper respiratory tract infection", "DISEASE", "DDXPLUS"),
    ("GERD", "gastroesophageal reflux disease", "DISEASE", "DDXPLUS"),
    ("COPD", "chronic obstructive pulmonary disease", "DISEASE", "DDXPLUS"),
    ("PE", "pulmonary embolism", "DISEASE", "DDXPLUS"),
    ("ACS", "acute coronary syndrome", "DISEASE", "CLINICAL_TRIAGE"),
    ("MI", "myocardial infarction", "DISEASE", "CLINICAL_TRIAGE"),
    ("AFib", "atrial fibrillation", "DISEASE", "DDXPLUS"),
    ("SVT", "supraventricular tachycardia", "DISEASE", "DDXPLUS"),
    ("CHF", "congestive heart failure", "DISEASE", "HPO_MONDO"),
    ("DVT", "deep vein thrombosis", "DISEASE", "HPO_MONDO"),
    ("TIA", "transient ischemic attack", "DISEASE", "CLINICAL_TRIAGE"),
    ("UTI", "urinary tract infection", "DISEASE", "HPO_MONDO"),
    ("HTN", "hypertension", "DISEASE", "HPO_MONDO"),
    ("DM", "diabetes mellitus", "DISEASE", "HPO_MONDO"),
    ("BP", "blood pressure", "CLINICAL_MEASUREMENT", "CLINICAL_CURATION"),
    ("HR", "heart rate", "CLINICAL_MEASUREMENT", "CLINICAL_CURATION"),
    ("RR", "respiratory rate", "CLINICAL_MEASUREMENT", "CLINICAL_CURATION"),
    ("SpO2", "oxygen saturation", "CLINICAL_MEASUREMENT", "CLINICAL_CURATION"),
    ("LOC", "loss of consciousness", "SYMPTOM", "CLINICAL_TRIAGE"),
]


def parse_cadec_annotations() -> list[dict[str, str]]:
    """Extract CADEC human-annotated colloquial terms + MedDRA/SNOMED/AnnotatorNotes normalizations."""
    cadec_root = REPO / "03_extracted" / "cadec" / "csiro" / "CADEC.v1"
    orig_dir = cadec_root / "Original"
    sct_dir = cadec_root / "AMT-SCT"
    med_dir = cadec_root / "MedDRA"

    rows: list[dict[str, str]] = []
    for fpath in sorted(orig_dir.glob("*.ann")):
        doc_id = fpath.stem
        t_spans: dict[str, tuple[str, str]] = {}
        notes: dict[str, str] = {}
        for ln in fpath.read_text(encoding="utf-8", errors="ignore").splitlines():
            parts = ln.split("\t")
            if parts[0].startswith("T") and len(parts) >= 3:
                lbl = parts[1].split()[0]
                t_spans[parts[0]] = (lbl, parts[2].strip())
            elif parts[0].startswith("#") and len(parts) >= 3:
                ref_parts = parts[1].split()
                if len(ref_parts) >= 2:
                    notes[ref_parts[1]] = parts[2].strip()

        sct_map: dict[str, tuple[str, str]] = {}
        s_file = sct_dir / fpath.name
        if s_file.exists():
            for ln in s_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                parts = ln.split("\t")
                if parts[0].startswith("TT") and len(parts) >= 3:
                    tid = "T" + parts[0][2:]
                    meta_seg = parts[1]
                    if "|" in meta_seg:
                        cid = meta_seg.split("|", 1)[0].strip()
                        cname = meta_seg.split("|")[1].strip()
                        sct_map[tid] = (cid, cname)

        med_map: dict[str, str] = {}
        m_file = med_dir / fpath.name
        if m_file.exists():
            for ln in m_file.read_text(encoding="utf-8", errors="ignore").splitlines():
                parts = ln.split("\t")
                if parts[0].startswith("TT") and len(parts) >= 3:
                    tid = "T" + parts[0][2:]
                    med_code = parts[1].split()[0]
                    med_map[tid] = med_code

        for tid, (lbl, raw_span) in t_spans.items():
            sct_id, sct_name = sct_map.get(tid, ("", ""))
            note = notes.get(tid, "")
            pref = sct_name or note or raw_span
            rows.append({
                "doc_id": doc_id,
                "entity_type": lbl,
                "colloquial_term": raw_span,
                "preferred_term": pref,
                "snomed_id": sct_id,
                "meddra_code": med_map.get(tid, ""),
            })
    return rows


def extract_medmentions_acronyms(mm_pubtator: Path, limit: int = 5000) -> list[tuple[str, str, str, str]]:
    out: list[tuple[str, str, str, str]] = []
    seen: set[tuple[str, str]] = set()
    pat = re.compile(r"\b([A-Za-z][A-Za-z\s-]{4,45})\s+\(([A-Z][A-Z0-9]{1,7})\)")
    with mm_pubtator.open("r", encoding="utf-8", errors="ignore") as f:
        for ln in f:
            if "|t|" in ln or "|a|" in ln:
                txt = ln.split("|", 2)[2]
                for m in pat.finditer(txt):
                    long_f, short_f = m.group(1).strip(), m.group(2).strip()
                    words = long_f.split()
                    if 2 <= len(words) <= 6 and (short_f, long_f.lower()) not in seen:
                        # Check acronym initial alignment heuristic
                        initials = "".join(w[0].upper() for w in words if w and w[0].isalpha())
                        if len(short_f) >= 2 and (short_f[0] == initials[0]):
                            seen.add((short_f, long_f.lower()))
                            out.append((short_f, long_f, "BIOMEDICAL_ENTITY", "medmentions_full"))
                            if len(out) >= limit:
                                return out
    return out


def write_parquet(path: Path, rows: list[dict[str, Any]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return 0
    tbl = pa.Table.from_pylist(rows)
    pq.write_table(tbl, path, compression="snappy")
    return len(rows)


def main() -> None:
    TERM_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()

    # 1. Symptom lexicon (unrestricted vs research_only preserved)
    un_sym_p = (REPO / "05_integrated/unrestricted/symptoms.parquet").as_posix()
    ro_sym_p = (REPO / "05_integrated/research_only/symptoms.parquet").as_posix()
    sym_rows_raw = con.execute(f"""
        SELECT symptom_id, canonical_name, original_name, synonyms, layperson_description, medical_description,
               HPO_id, source_dataset_id, 'unrestricted' AS license_tier
        FROM read_parquet('{un_sym_p}')
        UNION ALL
        SELECT symptom_id, canonical_name, original_name, synonyms, layperson_description, medical_description,
               HPO_id, source_dataset_id, 'research_only' AS license_tier
        FROM read_parquet('{ro_sym_p}')
    """).fetchall()
    sym_rows = [
        {
            "symptom_id": r[0], "canonical_name": r[1], "original_name": r[2],
            "synonyms": r[3], "layperson_description": r[4], "medical_description": r[5],
            "hpo_id": r[6], "source_dataset_id": r[7], "license_tier": r[8],
        }
        for r in sym_rows_raw
    ]
    n_sym = write_parquet(TERM_DIR / "symptom_lexicon.parquet", sym_rows)

    # 2. Disease lexicon (unrestricted vs research_only preserved)
    un_dis_p = (REPO / "05_integrated/unrestricted/diseases.parquet").as_posix()
    ro_dis_p = (REPO / "05_integrated/research_only/diseases.parquet").as_posix()
    dis_rows_raw = con.execute(f"""
        SELECT disease_id, canonical_name, original_name, synonyms, ICD10_code, MONDO_id, DOID, ORPHA_code,
               source_dataset_id, 'unrestricted' AS license_tier
        FROM read_parquet('{un_dis_p}')
        UNION ALL
        SELECT disease_id, canonical_name, original_name, synonyms, ICD10_code, MONDO_id, DOID, ORPHA_code,
               source_dataset_id, 'research_only' AS license_tier
        FROM read_parquet('{ro_dis_p}')
    """).fetchall()
    dis_rows = [
        {
            "disease_id": r[0], "canonical_name": r[1], "original_name": r[2],
            "synonyms": r[3], "icd10_code": r[4], "mondo_id": r[5], "doid": r[6], "orpha_code": r[7],
            "source_dataset_id": r[8], "license_tier": r[9],
        }
        for r in dis_rows_raw
    ]
    n_dis = write_parquet(TERM_DIR / "disease_lexicon.parquet", dis_rows)

    # 3. Anatomy lexicon (UBERON + DDXPlus E_55 body sites)
    anat_p = (REPO / "05_integrated/unrestricted/anatomy_uberon.parquet").as_posix()
    anat_rows_raw = con.execute(f"SELECT anatomy_id, canonical_name, synonyms, definition, source_dataset_id FROM read_parquet('{anat_p}')").fetchall()
    anat_rows = [
        {"anatomy_id": r[0], "canonical_name": r[1], "synonyms": r[2], "definition": r[3], "source_dataset_id": r[4], "license_tier": "unrestricted"}
        for r in anat_rows_raw
    ]
    ddx_meta = json.loads((ROOT / "artifacts/cache/ddxplus_prepared/ddxplus_metadata.json").read_text(encoding="utf-8"))
    e55_map = ddx_meta["evidence_questions"].get("E_55", {}).get("value_meaning", {})
    for vc, vobj in e55_map.items():
        if isinstance(vobj, dict) and vobj.get("en"):
            anat_rows.append({
                "anatomy_id": f"DDXPLUS:E_55@{vc}",
                "canonical_name": vobj["en"],
                "synonyms": None,
                "definition": "DDXPlus pain/lesion anatomical site code",
                "source_dataset_id": "ddxplus",
                "license_tier": "unrestricted",
            })
    n_anat = write_parquet(TERM_DIR / "anatomy_lexicon.parquet", anat_rows)

    # 4. Consumer Health Terms (CHV research_only + CADEC colloquial gold + DDXPlus curated lay aliases)
    ro_map_p = (REPO / "05_integrated/research_only/medical_entity_mappings.parquet").as_posix()
    chv_raw = con.execute(f"""
        SELECT original_term, normalized_term, source_code, target_code, entity_type
        FROM read_parquet('{ro_map_p}')
        WHERE source_dataset_id = 'chv'
    """).fetchall()
    consumer_rows: list[dict[str, Any]] = [
        {
            "consumer_term": r[0],
            "preferred_term": r[1],
            "entity_type": r[4],
            "source_code": r[2],
            "target_code": r[3],
            "source_dataset_id": "chv",
            "license_tier": "research_only",
        }
        for r in chv_raw
    ]
    cadec_rows = parse_cadec_annotations()
    for cr in cadec_rows:
        consumer_rows.append({
            "consumer_term": cr["colloquial_term"],
            "preferred_term": cr["preferred_term"],
            "entity_type": cr["entity_type"],
            "source_code": cr["meddra_code"] or cr["doc_id"],
            "target_code": cr["snomed_id"] or cr["meddra_code"],
            "source_dataset_id": "cadec",
            "license_tier": "research_only",
        })
    from backend.app.terminology.resolver import COMMON_DDXPLUS_ALIASES
    for alias, eid in COMMON_DDXPLUS_ALIASES.items():
        qtxt = ddx_meta["evidence_questions"].get(eid, {}).get("question_en", eid)
        consumer_rows.append({
            "consumer_term": alias,
            "preferred_term": qtxt,
            "entity_type": "SYMPTOM",
            "source_code": alias,
            "target_code": eid,
            "source_dataset_id": "ddxplus_curated_alias",
            "license_tier": "unrestricted",
        })
    n_cons = write_parquet(TERM_DIR / "consumer_health_terms.parquet", consumer_rows)

    # 5. Medical abbreviations
    mm_abbrevs = extract_medmentions_acronyms(REPO / "03_extracted/medmentions/github_repo/full/data/corpus_pubtator.txt", limit=2000)
    abbr_rows = [
        {"abbreviation": a, "expansion": exp, "entity_type": et, "source_dataset_id": src, "license_tier": "unrestricted"}
        for a, exp, et, src in (CURATED_ABBREVIATIONS + mm_abbrevs)
    ]
    n_abbr = write_parquet(TERM_DIR / "medical_abbreviations.parquet", abbr_rows)

    # 6. Ambiguous terms (surface forms mapping to >= 2 distinct canonical IDs across symptoms or diseases)
    surface_to_ids: dict[str, set[str]] = defaultdict(set)
    surface_to_labels: dict[str, set[str]] = defaultdict(set)
    for r in sym_rows:
        nm = (r["canonical_name"] or "").strip().lower()
        if nm:
            surface_to_ids[nm].add(str(r["symptom_id"]))
            surface_to_labels[nm].add("SYMPTOM")
    for r in dis_rows:
        nm = (r["canonical_name"] or "").strip().lower()
        if nm:
            surface_to_ids[nm].add(str(r["disease_id"]))
            surface_to_labels[nm].add("DISEASE")

    ambig_rows = [
        {
            "surface_term": term,
            "candidate_count": len(ids),
            "candidate_ids_sample": ";".join(sorted(ids)[:8]),
            "entity_categories": ";".join(sorted(surface_to_labels[term])),
            "resolution_policy": "QUARANTINE_REQUIRES_CONTEXT_OR_USER_CLARIFICATION",
        }
        for term, ids in surface_to_ids.items()
        if len(ids) >= 2
    ]
    n_ambig = write_parquet(TERM_DIR / "ambiguous_terms.parquet", ambig_rows)

    manifest = {
        "terminology_version": "4.0.0-a",
        "counts": {
            "symptom_lexicon": n_sym,
            "disease_lexicon": n_dis,
            "anatomy_lexicon": n_anat,
            "consumer_health_terms": n_cons,
            "cadec_extracted_spans": len(cadec_rows),
            "chv_terms": len(chv_raw),
            "medical_abbreviations": n_abbr,
            "ambiguous_terms": n_ambig,
        },
        "sources": [
            "hpo", "hpo_phenotype_hpoa", "symptom_ontology", "mondo", "disease_ontology",
            "uberon", "orphadata_phenotypes", "primekg", "hetionet", "ctcae_v5",
            "icd10", "mesh", "ctd", "chv", "cadec", "ddxplus", "medmentions"
        ],
    }
    (TERM_DIR / "terminology_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
