"""Task 8: Build 8 dedicated source-aware, license-isolated research collections."""

from __future__ import annotations

import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
INT_DIR = REPO_ROOT / "05_integrated"
COL_DIR = INT_DIR / "research_collections"
AQB_DIR = INT_DIR / "adaptive_questioning_research"


def filter_parquet_to_file(
    src_paths: list[Path],
    out_path: Path,
    predicate_fn,
) -> int:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    writer: pq.ParquetWriter | None = None
    total = 0
    schema = None
    for sp in src_paths:
        if not sp.exists():
            continue
        pf = pq.ParquetFile(sp)
        schema = pf.schema_arrow
        for batch in pf.iter_batches(batch_size=300_000):
            df = batch.to_pandas()
            sub = predicate_fn(df)
            if sub.empty:
                continue
            tbl = pa.Table.from_pandas(sub, schema=schema, preserve_index=False)
            if writer is None:
                writer = pq.ParquetWriter(out_path, schema, compression="snappy")
            writer.write_table(tbl)
            total += len(sub)
    if writer is not None:
        writer.close()
    elif schema is not None:
        pq.write_table(pa.Table.from_arrays([pa.array([], type=f.type) for f in schema], schema=schema), out_path)
    return total


def main() -> None:
    COL_DIR.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, Any] = {}

    # 1. 01_adaptive_symptom_questioning
    c1 = COL_DIR / "01_adaptive_symptom_questioning"
    c1.mkdir(parents=True, exist_ok=True)
    m1 = {}
    for fn in [
        "patient_facing_questions_unrestricted.parquet",
        "patient_facing_questions_research_only.parquet",
        "excluded_non_patient_facing_questions.parquet",
    ]:
        sp = AQB_DIR / fn
        if sp.exists():
            shutil.copy2(sp, c1 / fn)
            m1[fn] = int(pq.read_metadata(c1 / fn).num_rows)
    m1["mddial_answers_research_only.parquet"] = filter_parquet_to_file(
        [INT_DIR / "research_only" / "question_answers.parquet"],
        c1 / "mddial_answers_research_only.parquet",
        lambda d: d[d["source_dataset_id"] == "mddial"],
    )
    manifest["01_adaptive_symptom_questioning"] = m1

    # 2. 02_probabilistic_ddx (strictly separated by probability & origin semantics!)
    c2 = COL_DIR / "02_probabilistic_ddx"
    c2.mkdir(parents=True, exist_ok=True)
    m2 = {}
    m2["ddxplus_synthetic_conditional_probs_unrestricted.parquet"] = filter_parquet_to_file(
        [INT_DIR / "unrestricted" / "disease_symptom_relations.parquet"],
        c2 / "ddxplus_synthetic_conditional_probs_unrestricted.parquet",
        lambda d: d[d["source_dataset_id"] == "ddxplus"],
    )
    m2["orphadata_hpo_frequency_bounds_unrestricted.parquet"] = filter_parquet_to_file(
        [INT_DIR / "unrestricted" / "disease_symptom_relations.parquet"],
        c2 / "orphadata_hpo_frequency_bounds_unrestricted.parquet",
        lambda d: d[d["source_dataset_id"].isin(["orphadata_phenotypes", "hoom"])],
    )
    m2["hpo_rare_disease_frequency_bounds_research_only.parquet"] = filter_parquet_to_file(
        [INT_DIR / "research_only" / "disease_symptom_relations.parquet"],
        c2 / "hpo_rare_disease_frequency_bounds_research_only.parquet",
        lambda d: d[d["source_dataset_id"] == "hpo_phenotype_hpoa"],
    )
    m2["bodhi_clinical_empirical_probs_research_only.parquet"] = filter_parquet_to_file(
        [INT_DIR / "research_only" / "disease_symptom_relations.parquet"],
        c2 / "bodhi_clinical_empirical_probs_research_only.parquet",
        lambda d: d[d["source_dataset_id"].isin(["bodhi_s", "bodhi_m"]) & d["probability_symptom_given_disease"].notna()],
    )
    m2["dxy_mz4_online_consult_probs_quarantine.parquet"] = filter_parquet_to_file(
        [INT_DIR / "unverified_quarantine" / "disease_symptom_relations.parquet"],
        c2 / "dxy_mz4_online_consult_probs_quarantine.parquet",
        lambda d: d[d["source_dataset_id"].isin(["dxy", "mz_4"])],
    )
    manifest["02_probabilistic_ddx"] = m2

    # 3. 03_disease_symptom_association (by evidence_type & license tier)
    c3 = COL_DIR / "03_disease_symptom_association"
    c3.mkdir(parents=True, exist_ok=True)
    m3 = {}
    m3["clinician_curated_unrestricted.parquet"] = filter_parquet_to_file(
        [INT_DIR / "unrestricted" / "disease_symptom_relations.parquet"],
        c3 / "clinician_curated_unrestricted.parquet",
        lambda d: d[d["evidence_type"] == "CLINICIAN_CURATED_KNOWLEDGE"],
    )
    m3["clinician_curated_research_only.parquet"] = filter_parquet_to_file(
        [INT_DIR / "research_only" / "disease_symptom_relations.parquet"],
        c3 / "clinician_curated_research_only.parquet",
        lambda d: d[d["evidence_type"].isin(["CLINICIAN_CURATED_KNOWLEDGE", "AGGREGATED_CLINICAL_STATISTICS"])],
    )
    m3["literature_mined_research_only.parquet"] = filter_parquet_to_file(
        [INT_DIR / "research_only" / "disease_symptom_relations.parquet"],
        c3 / "literature_mined_research_only.parquet",
        lambda d: d[d["evidence_type"] == "LITERATURE_MINED"],
    )
    m3["derived_kg_research_only.parquet"] = filter_parquet_to_file(
        [INT_DIR / "research_only" / "disease_symptom_relations.parquet"],
        c3 / "derived_kg_research_only.parquet",
        lambda d: d[d["evidence_type"] == "DERIVED"],
    )
    m3["synthetic_or_unverified_quarantine.parquet"] = filter_parquet_to_file(
        [INT_DIR / "unverified_quarantine" / "disease_symptom_relations.parquet"],
        c3 / "synthetic_or_unverified_quarantine.parquet",
        lambda d: d,
    )
    manifest["03_disease_symptom_association"] = m3

    # 4. 04_medical_terminology_normalization
    c4 = COL_DIR / "04_medical_terminology_normalization"
    c4.mkdir(parents=True, exist_ok=True)
    m4 = {}
    for tier in ("unrestricted", "research_only"):
        for tbl_name in ("diseases.parquet", "symptoms.parquet", "medical_entity_mappings.parquet", "anatomy_uberon.parquet"):
            sp = INT_DIR / tier / tbl_name
            if sp.exists():
                out_name = f"{tier}_{tbl_name}"
                shutil.copy2(sp, c4 / out_name)
                m4[out_name] = int(pq.read_metadata(c4 / out_name).num_rows)
    manifest["04_medical_terminology_normalization"] = m4

    # 5. 05_clinical_dialogue_research (partitioned by tier & origin)
    c5 = COL_DIR / "05_clinical_dialogue_research"
    c5.mkdir(parents=True, exist_ok=True)
    dlg_handles: dict[str, Any] = {}
    m5: Counter[str] = Counter()
    for tier in ("unrestricted", "research_only", "unverified_quarantine"):
        sp = INT_DIR / tier / "clinical_dialogues.jsonl"
        if not sp.exists():
            continue
        with sp.open("r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if not line.strip():
                    continue
                obj = json.loads(line)
                ori = (obj.get("data_origin") or "UNKNOWN").lower()
                fname = f"{tier}_{ori}_dialogues.jsonl"
                if fname not in dlg_handles:
                    dlg_handles[fname] = (c5 / fname).open("w", encoding="utf-8")
                dlg_handles[fname].write(line)
                m5[fname] += 1
    for h in dlg_handles.values():
        h.close()
    manifest["05_clinical_dialogue_research"] = dict(m5)

    # 6. 06_medical_knowledge_graph
    c6 = COL_DIR / "06_medical_knowledge_graph"
    c6.mkdir(parents=True, exist_ok=True)
    m6 = {}
    m6["kg_relations_research_only.parquet"] = filter_parquet_to_file(
        [INT_DIR / "research_only" / "disease_symptom_relations.parquet"],
        c6 / "kg_relations_research_only.parquet",
        lambda d: d[d["source_dataset_id"].isin(["primekg", "hetionet", "monarch_initiative", "hsdn", "ctd"])],
    )
    for tier in ("unrestricted", "research_only"):
        sp = INT_DIR / tier / "risk_factors.parquet"
        if sp.exists():
            shutil.copy2(sp, c6 / f"{tier}_risk_factors.parquet")
            m6[f"{tier}_risk_factors.parquet"] = int(pq.read_metadata(c6 / f"{tier}_risk_factors.parquet").num_rows)
    manifest["06_medical_knowledge_graph"] = m6

    # 7. 07_triage_research
    c7 = COL_DIR / "07_triage_research"
    c7.mkdir(parents=True, exist_ok=True)
    m7 = {}
    m7["real_clinical_ed_nhamcs_unrestricted.parquet"] = filter_parquet_to_file(
        [INT_DIR / "unrestricted" / "triage_evidence.parquet"],
        c7 / "real_clinical_ed_nhamcs_unrestricted.parquet",
        lambda d: d[d["source_dataset_id"] == "nhamcs"],
    )
    m7["clinician_authored_semigran45_unrestricted.parquet"] = filter_parquet_to_file(
        [INT_DIR / "unrestricted" / "triage_evidence.parquet"],
        c7 / "clinician_authored_semigran45_unrestricted.parquet",
        lambda d: d[d["source_dataset_id"] == "semigran_45"],
    )
    m7["clinician_curated_kb_ddxplus_unrestricted.parquet"] = filter_parquet_to_file(
        [INT_DIR / "unrestricted" / "triage_evidence.parquet"],
        c7 / "clinician_curated_kb_ddxplus_unrestricted.parquet",
        lambda d: d[d["source_dataset_id"] == "ddxplus"],
    )
    m7["real_clinical_ed_mimic_demo_research_only.parquet"] = filter_parquet_to_file(
        [INT_DIR / "research_only" / "triage_evidence.parquet"],
        c7 / "real_clinical_ed_mimic_demo_research_only.parquet",
        lambda d: d[d["source_dataset_id"] == "mimic_iv_ed_demo"],
    )
    manifest["07_triage_research"] = m7

    # 8. 08_independent_evaluation_benchmarks (strict held-out test & independent clinical benchmarks!)
    c8 = COL_DIR / "08_independent_evaluation_benchmarks"
    c8.mkdir(parents=True, exist_ok=True)
    m8 = {}
    m8["ddxplus_heldout_test_patients_unrestricted.parquet"] = filter_parquet_to_file(
        [INT_DIR / "unrestricted" / "patients.parquet"],
        c8 / "ddxplus_heldout_test_patients_unrestricted.parquet",
        lambda d: d[(d["source_dataset_id"] == "ddxplus") & (d["original_split"] == "test")],
    )
    m8["semigran_45_vignettes_eval_unrestricted.parquet"] = filter_parquet_to_file(
        [INT_DIR / "unrestricted" / "patients.parquet"],
        c8 / "semigran_45_vignettes_eval_unrestricted.parquet",
        lambda d: d[d["source_dataset_id"] == "semigran_45"],
    )
    m8["phenopacket_store_clinical_eval_unrestricted.parquet"] = filter_parquet_to_file(
        [INT_DIR / "unrestricted" / "patients.parquet"],
        c8 / "phenopacket_store_clinical_eval_unrestricted.parquet",
        lambda d: d[d["source_dataset_id"] == "phenopacket_store"],
    )
    m8["mimic_iv_ed_demo_eval_research_only.parquet"] = filter_parquet_to_file(
        [INT_DIR / "research_only" / "patients.parquet"],
        c8 / "mimic_iv_ed_demo_eval_research_only.parquet",
        lambda d: d[d["source_dataset_id"] == "mimic_iv_ed_demo"],
    )
    m8["scin_dermatology_eval_research_only.parquet"] = filter_parquet_to_file(
        [INT_DIR / "research_only" / "patients.parquet"],
        c8 / "scin_dermatology_eval_research_only.parquet",
        lambda d: d[d["source_dataset_id"] == "scin"],
    )
    m8["mddial_heldout_test_research_only.parquet"] = filter_parquet_to_file(
        [INT_DIR / "research_only" / "patients.parquet"],
        c8 / "mddial_heldout_test_research_only.parquet",
        lambda d: d[(d["source_dataset_id"] == "mddial") & (d["original_split"] == "test")],
    )
    m8["mz10_heldout_test_quarantine.parquet"] = filter_parquet_to_file(
        [INT_DIR / "unverified_quarantine" / "patients.parquet"],
        c8 / "mz10_heldout_test_quarantine.parquet",
        lambda d: d[(d["source_dataset_id"] == "mz_10") & (d["original_split"] == "test")],
    )
    manifest["08_independent_evaluation_benchmarks"] = m8

    (COL_DIR / "research_collections_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("RESEARCH_COLLECTIONS_MANIFEST:", json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
