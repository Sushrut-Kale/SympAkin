"""Inspect raw biomedical NER/text files, CHV/terminology files, and integrated Parquet schemas/source counts."""
from __future__ import annotations

import duckdb
import pyarrow.parquet as pq
from pathlib import Path

ROOT = Path(r"S:\SympAkin\medical_data_repository")

for sub in [
    "medmentions", "ncbi", "cadec", "consumer", "chv", "mts_dialog", "aci_bench",
    "fareez", "primock", "meditod", "sully", "symptom2disease", "gretel",
    "liveqa", "medquad", "mtsamples", "pmc_patients", "phenopacket", "scin", "symp", "mondo", "hpo"
]:
    for bucket in ["02_raw", "03_extracted"]:
        matches = [m for m in (ROOT / bucket).rglob(f"*{sub}*") if m.is_dir()]
        for m in matches[:3]:
            files = [str(f.relative_to(ROOT)).replace("\\", "/") for f in m.rglob("*") if f.is_file()]
            print(f"DIR {str(m.relative_to(ROOT)).replace(chr(92), '/')} ({len(files)} files): {files[:6]}")

con = duckdb.connect()
for p_rel in [
    "05_integrated/research_ready_core/symptoms.parquet",
    "05_integrated/research_ready_core/diseases.parquet",
    "05_integrated/research_ready_core/questions.parquet",
    "05_integrated/research_ready_core/question_answers.parquet",
    "05_integrated/adaptive_questioning_research/patient_facing_questions_all_research.parquet",
    "05_integrated/unrestricted/anatomy_uberon.parquet",
    "05_integrated/unrestricted/medical_entity_mappings.parquet",
    "05_integrated/research_only/medical_entity_mappings.parquet",
    "05_integrated/research_ready_core/triage_evidence.parquet",
]:
    fp = ROOT / p_rel
    if fp.exists():
        meta = pq.read_metadata(fp)
        cols = [f.name for f in pq.read_schema(fp)]
        print(f"\nPARQUET {p_rel}: rows={meta.num_rows}, cols={cols}")
        if "source_dataset_id" in cols:
            top = con.execute(
                f"SELECT source_dataset_id, COUNT(*) c FROM read_parquet('{fp.as_posix()}') GROUP BY 1 ORDER BY 2 DESC LIMIT 12"
            ).fetchall()
            print("   top sources:", top)
        if "terminology_system" in cols:
            ts = con.execute(
                f"SELECT terminology_system, COUNT(*) c FROM read_parquet('{fp.as_posix()}') GROUP BY 1 ORDER BY 2 DESC LIMIT 12"
            ).fetchall()
            print("   terminology_system:", ts)
