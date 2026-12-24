"""Stage 5: Extract gold human-annotated NER datasets (MedMentions FULL + NCBI Disease) with verified spans & BIO/BIOES."""

from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

ROOT = Path(r"S:\SympAkin")
REPO = ROOT / "medical_data_repository"
OUT_JSONL = ROOT / "nlp" / "data" / "standardized" / "ner_gold.jsonl"
OUT_MAP = ROOT / "nlp" / "data" / "manifests" / "NER_LABEL_MAPPING.csv"
OUT_STAT = ROOT / "nlp" / "data" / "quality_reports" / "ner_gold_summary.json"

TOKEN_RE = re.compile(r"[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)*|[^\s]")

# Explicit UMLS Semantic Type T-code -> SympAkin Schema Label mapping (documenting lost granularity)
MEDMENTIONS_TMAP: dict[str, tuple[str, str, str, str]] = {
    "T184": ("SYMPTOM", "Direct UMLS Sign or Symptom semantic type.", "NONE", "LOW"),
    "T033": ("CLINICAL_SIGN", "UMLS Clinical Finding / Objective Exam Sign.", "May overlap borderline symptom/lab findings.", "MEDIUM"),
    "T047": ("DISEASE", "UMLS Disease or Syndrome.", "NONE", "LOW"),
    "T048": ("DISEASE", "UMLS Mental or Behavioral Dysfunction -> DISEASE.", "Behavioral sub-category collapsed into DISEASE.", "LOW"),
    "T046": ("DISEASE", "UMLS Pathologic Function -> DISEASE.", "Includes pathophysiologic processes alongside named diseases.", "MEDIUM"),
    "T191": ("DISEASE", "UMLS Neoplastic Process -> DISEASE.", "Oncology specialty collapsed into DISEASE.", "LOW"),
    "T037": ("DISEASE", "UMLS Injury or Poisoning -> DISEASE.", "Trauma/toxicology distinct from infectious/chronic illness.", "MEDIUM"),
    "T121": ("MEDICATION", "UMLS Pharmacologic Substance -> MEDICATION.", "Includes investigational agents.", "LOW"),
    "T200": ("MEDICATION", "UMLS Clinical Drug -> MEDICATION.", "NONE", "LOW"),
    "T023": ("ANATOMY", "UMLS Body Part, Organ, or Organ Component.", "NONE", "LOW"),
    "T029": ("ANATOMY", "UMLS Body Location or Region.", "NONE", "LOW"),
    "T024": ("ANATOMY", "UMLS Tissue.", "NONE", "LOW"),
    "T022": ("ANATOMY", "UMLS Body System.", "NONE", "LOW"),
    "T017": ("ANATOMY", "UMLS Anatomical Structure.", "NONE", "LOW"),
    "T034": ("CLINICAL_MEASUREMENT", "UMLS Laboratory or Test Result.", "Mixed analyte name vs result qualitative phrase.", "MEDIUM"),
    "T060": ("MEDICAL_PROCEDURE", "UMLS Diagnostic Procedure.", "Diagnostic vs therapeutic collapsed into MEDICAL_PROCEDURE.", "LOW"),
    "T061": ("MEDICAL_PROCEDURE", "UMLS Therapeutic or Preventive Procedure.", "Diagnostic vs therapeutic collapsed into MEDICAL_PROCEDURE.", "LOW"),
}

NCBI_MAP: dict[str, tuple[str, str, str, str]] = {
    "SpecificDisease": ("DISEASE", "Specific named disease entity.", "NONE", "LOW"),
    "DiseaseClass": ("DISEASE", "Disease class / umbrella disorder.", "Umbrella class vs specific disease collapsed.", "LOW"),
    "Modifier": ("DISEASE", "Disease modifier span in NCBI corpus.", "Modifier noun/adjective treated as DISEASE mention span.", "MEDIUM"),
    "CompositeMention": ("DISEASE", "Composite coordinated disease mention (split CUI pipe).", "Coordinated span kept intact; multiple CUIs preserved in canonical_id.", "MEDIUM"),
}


def tokenize_with_offsets(text: str) -> list[tuple[str, int, int]]:
    return [(m.group(0), m.start(), m.end()) for m in TOKEN_RE.finditer(text)]


def assign_bio_and_bioes(tokens: list[tuple[str, int, int]], entities: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    # Longest non-overlapping primary entities sorted by span length desc for clean token-level BIO/BIOES
    n_tok = len(tokens)
    bio = ["O"] * n_tok
    occupied = [False] * n_tok
    sorted_ents = sorted(entities, key=lambda e: (-(e["end"] - e["start"]), e["start"]))
    for ent in sorted_ents:
        s, e, lbl = ent["start"], ent["end"], ent["label"]
        t_idxs = [i for i, (_, ts, te) in enumerate(tokens) if max(ts, s) < min(te, e)]
        if not t_idxs or any(occupied[i] for i in t_idxs):
            continue
        for k, ti in enumerate(t_idxs):
            occupied[ti] = True
            bio[ti] = f"B-{lbl}" if k == 0 else f"I-{lbl}"

    bioes = list(bio)
    i = 0
    while i < n_tok:
        if bio[i].startswith("B-"):
            lbl = bio[i][2:]
            j = i + 1
            while j < n_tok and bio[j] == f"I-{lbl}":
                j += 1
            length = j - i
            if length == 1:
                bioes[i] = f"S-{lbl}"
            else:
                bioes[i] = f"B-{lbl}"
                for k in range(i + 1, j - 1):
                    bioes[k] = f"I-{lbl}"
                bioes[j - 1] = f"E-{lbl}"
            i = j
        else:
            i += 1
    return bio, bioes


def split_train_vs_cal(source_id: str) -> str:
    # ~5/80 = 6.25% of official train -> calibration, remaining 93.75% -> train
    h = int(hashlib.sha256(source_id.encode("utf-8")).hexdigest()[:8], 16) / 0xFFFFFFFF
    return "calibration" if h < 0.0625 else "train"


def parse_pubtator_file(path: Path) -> list[dict[str, Any]]:
    docs: list[dict[str, Any]] = []
    cur_id: str | None = None
    title = ""
    abstract = ""
    anns: list[list[str]] = []

    def flush() -> None:
        nonlocal cur_id, title, abstract, anns
        if cur_id is not None:
            docs.append({"pmid": cur_id, "title": title, "abstract": abstract, "anns": anns})
        cur_id, title, abstract, anns = None, "", "", []

    with path.open("r", encoding="utf-8", errors="replace") as f:
        for raw in f:
            line = raw.rstrip("\r\n")
            if not line.strip():
                flush()
                continue
            if "|t|" in line:
                pmid, t = line.split("|t|", 1)
                cur_id = pmid.strip()
                title = t
            elif "|a|" in line:
                _, a = line.split("|a|", 1)
                abstract = a
            elif "\t" in line:
                anns.append(line.split("\t"))
    flush()
    return docs


def main() -> None:
    OUT_JSONL.parent.mkdir(parents=True, exist_ok=True)
    OUT_MAP.parent.mkdir(parents=True, exist_ok=True)
    OUT_STAT.parent.mkdir(parents=True, exist_ok=True)

    mm_dir = REPO / "03_extracted" / "medmentions" / "github_repo" / "full" / "data"
    tr_pmids = set((mm_dir / "corpus_pubtator_pmids_trng.txt").read_text(encoding="utf-8").split())
    dv_pmids = set((mm_dir / "corpus_pubtator_pmids_dev.txt").read_text(encoding="utf-8").split())
    te_pmids = set((mm_dir / "corpus_pubtator_pmids_test.txt").read_text(encoding="utf-8").split())

    label_counts = Counter()
    split_counts = Counter()
    source_doc_counts = Counter()
    excluded_t_counts = Counter()
    span_mismatch_count = 0
    records_written = 0
    cadec_note = "CADEC.v1 excluded from full-text sentence NER because AskAPatient prose .txt files are absent locally; preserved in terminology & semantic pairs."

    with OUT_JSONL.open("w", encoding="utf-8") as out_f:
        # 1. MedMentions FULL
        mm_docs = parse_pubtator_file(mm_dir / "corpus_pubtator.txt")
        for doc in mm_docs:
            pmid = doc["pmid"]
            full_text = f"{doc['title']} {doc['abstract']}".strip()
            if pmid in dv_pmids:
                split = "validation"
            elif pmid in te_pmids:
                split = "evaluation"
            else:
                split = split_train_vs_cal(f"medmentions:{pmid}")

            entities: list[dict[str, Any]] = []
            for idx, row in enumerate(doc["anns"]):
                if len(row) < 6:
                    continue
                s, e, span_txt, tcodes_raw, cui = int(row[1]), int(row[2]), row[3], row[4], row[5]
                if s < 0 or e > len(full_text) or full_text[s:e] != span_txt:
                    span_mismatch_count += 1
                    continue
                tcodes = [tc.strip() for tc in tcodes_raw.split(",") if tc.strip()]
                mapped_lbl = None
                matched_tc = None
                for tc in tcodes:
                    if tc in MEDMENTIONS_TMAP:
                        mapped_lbl = MEDMENTIONS_TMAP[tc][0]
                        matched_tc = tc
                        break
                if mapped_lbl is None:
                    for tc in tcodes:
                        excluded_t_counts[tc] += 1
                    continue
                entities.append({
                    "entity_id": f"e{len(entities)+1}",
                    "start": s,
                    "end": e,
                    "text": span_txt,
                    "label": mapped_lbl,
                    "original_label": matched_tc,
                    "canonical_id": cui,
                    "assertion": "PRESENT",
                    "temporality": "UNKNOWN",
                    "experiencer": "UNKNOWN",
                })
                label_counts[mapped_lbl] += 1

            toks = tokenize_with_offsets(full_text)
            bio, bioes = assign_bio_and_bioes(toks, entities)
            rec = {
                "record_id": f"ner_gold_medmentions_{pmid}",
                "source_dataset": "medmentions",
                "source_version": "full_2017AA",
                "source_record_id": pmid,
                "conversation_id": None,
                "patient_group_id": f"pmid:{pmid}",
                "language": "en",
                "text": full_text,
                "entities": entities,
                "tokens": [t[0] for t in toks],
                "bio_tags": bio,
                "bioes_tags": bioes,
                "relations": [],
                "annotation_origin": "HUMAN_EXPERT_ANNOTATED",
                "annotation_confidence": None,
                "review_status": "GOLD_PUBLISHED_CORPUS",
                "data_origin": "BIOMEDICAL_ABSTRACT",
                "license_tier": "unrestricted",
                "split": split,
            }
            out_f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            records_written += 1
            source_doc_counts["medmentions"] += 1
            split_counts[split] += 1

        # 2. NCBI Disease Corpus (train/dev/test)
        ncbi_files = [
            (REPO / "03_extracted/ncbi_disease/direct/NCBItrainset_corpus/NCBItrainset_corpus.txt", "official_train"),
            (REPO / "03_extracted/ncbi_disease/direct/NCBIdevelopset_corpus/NCBIdevelopset_corpus.txt", "validation"),
            (REPO / "03_extracted/ncbi_disease/direct/NCBItestset_corpus/NCBItestset_corpus.txt", "evaluation"),
        ]
        for npath, nsplit_tag in ncbi_files:
            for doc in parse_pubtator_file(npath):
                pmid = doc["pmid"]
                full_text = f"{doc['title']} {doc['abstract']}".strip()
                split = split_train_vs_cal(f"ncbi_disease:{pmid}") if nsplit_tag == "official_train" else nsplit_tag
                entities = []
                for row in doc["anns"]:
                    if len(row) < 6:
                        continue
                    s, e, span_txt, orig_lbl, mesh_id = int(row[1]), int(row[2]), row[3], row[4].strip(), row[5].strip()
                    if s < 0 or e > len(full_text) or full_text[s:e] != span_txt:
                        span_mismatch_count += 1
                        continue
                    tgt_lbl = NCBI_MAP.get(orig_lbl, ("DISEASE",))[0]
                    entities.append({
                        "entity_id": f"e{len(entities)+1}",
                        "start": s,
                        "end": e,
                        "text": span_txt,
                        "label": tgt_lbl,
                        "original_label": orig_lbl,
                        "canonical_id": mesh_id,
                        "assertion": "PRESENT",
                        "temporality": "UNKNOWN",
                        "experiencer": "UNKNOWN",
                    })
                    label_counts[tgt_lbl] += 1

                toks = tokenize_with_offsets(full_text)
                bio, bioes = assign_bio_and_bioes(toks, entities)
                rec = {
                    "record_id": f"ner_gold_ncbi_{pmid}",
                    "source_dataset": "ncbi_disease",
                    "source_version": "NCBI_v1",
                    "source_record_id": pmid,
                    "conversation_id": None,
                    "patient_group_id": f"pmid:{pmid}",
                    "language": "en",
                    "text": full_text,
                    "entities": entities,
                    "tokens": [t[0] for t in toks],
                    "bio_tags": bio,
                    "bioes_tags": bioes,
                    "relations": [],
                    "annotation_origin": "HUMAN_EXPERT_ANNOTATED",
                    "annotation_confidence": None,
                    "review_status": "GOLD_PUBLISHED_CORPUS",
                    "data_origin": "BIOMEDICAL_ABSTRACT",
                    "license_tier": "unrestricted",
                    "split": split,
                }
                out_f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                records_written += 1
                source_doc_counts["ncbi_disease"] += 1
                split_counts[split] += 1

    # Write NER_LABEL_MAPPING.csv
    map_rows: list[list[str]] = []
    for tc, (tgt, rat, loss, amb) in sorted(MEDMENTIONS_TMAP.items()):
        map_rows.append(["medmentions", tc, tgt, rat, loss, amb, "NONE"])
    for orig, (tgt, rat, loss, amb) in sorted(NCBI_MAP.items()):
        map_rows.append(["ncbi_disease", orig, tgt, rat, loss, amb, "NONE"])
    for tc, cnt in excluded_t_counts.most_common():
        map_rows.append(["medmentions", tc, "EXCLUDED_NON_CLINICAL", "Genomic/molecular/protein/organism/occupation UMLS semantic type excluded to prevent non-symptom noise.", "Non-clinical spans excluded from NER.", "NONE", f"{cnt} spans excluded"])
    map_rows.append(["cadec", "Original(.ann)", "EXCLUDED_FROM_PROSE_NER", cadec_note, "No raw prose text available locally.", "NONE", "Preserved in terminology & semantic pairs"])

    with OUT_MAP.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["source_dataset", "original_label", "target_label", "mapping_rationale", "information_lost", "ambiguity", "excluded_cases"])
        w.writerows(map_rows)

    summary = {
        "total_gold_documents": records_written,
        "by_source": dict(source_doc_counts),
        "by_split": dict(split_counts),
        "total_gold_entity_spans": sum(label_counts.values()),
        "entity_counts_by_label": dict(label_counts),
        "span_alignment_mismatches_skipped": span_mismatch_count,
        "excluded_medmentions_non_clinical_spans": sum(excluded_t_counts.values()),
        "cadec_limitation_note": cadec_note,
    }
    OUT_STAT.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
