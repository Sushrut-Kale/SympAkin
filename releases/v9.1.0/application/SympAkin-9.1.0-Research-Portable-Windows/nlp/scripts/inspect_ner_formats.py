"""Inspect CADEC, NCBI Disease, MedMentions PubTator, and patient_facing_questions structures."""
from __future__ import annotations

import duckdb
from pathlib import Path

R = Path(r"S:\SympAkin\medical_data_repository")
con = duckdb.connect()
pfq_p = (R / "05_integrated/adaptive_questioning_research/patient_facing_questions_all_research.parquet").as_posix()
print("PFQ breakdown:")
for row in con.execute(f"SELECT source_dataset, license_tier, language, COUNT(*) FROM read_parquet('{pfq_p}') GROUP BY 1,2,3 ORDER BY 4 DESC").fetchall():
    print("  ", row)

cadec_root = R / "03_extracted/cadec/csiro/CADEC.v1"
print("\nCADEC subdirs:", [p.name for p in cadec_root.iterdir()])
for d in ["text", "original", "sct", "meddra"]:
    p = cadec_root / d
    if p.exists():
        fs = sorted(p.iterdir())
        print(f"CADEC/{d} count={len(fs)} sample={fs[0].name}:")
        print(fs[0].read_text(encoding="utf-8", errors="ignore")[:320])

for p_rel in [
    "03_extracted/medmentions/github_repo/st21pv/data/corpus_pubtator.txt",
    "03_extracted/ncbi_disease/direct/NCBItrainset_corpus/NCBItrainset_corpus.txt",
    "03_extracted/ncbi_disease/github_repo/conll/train.tsv",
]:
    fp = R / p_rel
    if fp.exists():
        print(f"\n--- {p_rel} ---")
        with fp.open("r", encoding="utf-8", errors="ignore") as f:
            for _ in range(12):
                print(f.readline().rstrip())
