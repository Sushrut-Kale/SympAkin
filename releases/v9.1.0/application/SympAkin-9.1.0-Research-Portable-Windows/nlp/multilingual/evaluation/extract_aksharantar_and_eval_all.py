"""Build compact Aksharantar (hin/mar) transliteration indexes + evaluate LID, transliteration, translation, & semantic retrieval."""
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

BASE = ROOT / "artifacts" / "multilingual_v7_1"
AK_DIR = BASE / "datasets" / "aksharantar" / "extracted"
IDX_DIR = BASE / "indexes"
EVAL_DIR = BASE / "evaluation"
IDX_DIR.mkdir(parents=True, exist_ok=True)
EVAL_DIR.mkdir(parents=True, exist_ok=True)


def build_aksharantar_index(lang: str, max_entries: int = 350000) -> dict[str, Any]:
    """Read extracted Aksharantar JSON files (`hin` / `mar`) into top-3 Roman->Deva dict + held-out eval pairs."""
    src_dir = AK_DIR / lang
    if not src_dir.is_dir():
        return {"loaded": False, "reason": f"{src_dir} missing"}
    counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    test_pairs: list[tuple[str, str]] = []
    files = sorted(src_dir.rglob("*.json"))
    raw_rows = 0
    for fp in files:
        is_test = "test" in fp.name.lower()
        with fp.open("r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                nat = str(obj.get("native word") or "").strip()
                eng = str(obj.get("english word") or "").strip().lower()
                if not nat or not eng or not eng.isascii():
                    continue
                raw_rows += 1
                if is_test and len(test_pairs) < 500:
                    test_pairs.append((eng, nat))
                elif not is_test and len(counts) < max_entries:
                    counts[eng][nat] += 1
    top_map = {
        k: [w for w, _ in sorted(v.items(), key=lambda x: -x[1])[:3]]
        for k, v in counts.items()
    }
    out_p = IDX_DIR / f"aksharantar_{lang}_top.json"
    out_p.write_text(json.dumps(top_map, ensure_ascii=False), encoding="utf-8")
    return {
        "loaded": True,
        "files_read": [f.name for f in files],
        "raw_rows": raw_rows,
        "indexed_unique_roman": len(top_map),
        "held_out_test_pairs": len(test_pairs),
        "sample_test_pairs": test_pairs,
        "index_path": str(out_p),
    }


def eval_transliteration(hin_info: dict[str, Any], mar_info: dict[str, Any]) -> dict[str, Any]:
    from nlp.multilingual.transliteration.transliterator import LocalTransliterator

    xl = LocalTransliterator(index_dir=IDX_DIR)
    results = {}
    for lang_key, short, info in (("hi", "hin", hin_info), ("mr", "mar", mar_info)):
        pairs = info.get("sample_test_pairs", [])
        top1 = top3 = 0
        for roman, gold_deva in pairs:
            cand = xl.transliterate_word(roman, target_lang=lang_key)
            if cand.candidates and cand.candidates[0] == gold_deva:
                top1 += 1
            if gold_deva in cand.candidates:
                top3 += 1
        n = max(1, len(pairs))
        results[short] = {
            "test_pairs": len(pairs),
            "top1_accuracy": round(top1 / n, 4),
            "top3_accuracy": round(top3 / n, 4),
            "indexed_keys": info.get("indexed_unique_roman", 0),
            "raw_rows_scanned": info.get("raw_rows", 0),
        }
    return results


def eval_semantic_retrieval() -> dict[str, Any]:
    """Benchmark local Apache-2.0 paraphrase-multilingual-MiniLM-L12-v2 on EN/HI/MR canonical symptoms + hard negatives."""
    emb_dir = BASE / "models" / "embeddings" / "paraphrase-multilingual-MiniLM-L12-v2"
    if not emb_dir.is_dir():
        return {"skipped": True, "reason": "MiniLM directory missing"}
    import numpy as np
    from sentence_transformers import SentenceTransformer

    from nlp.multilingual.terminology.lexicon_seed import CURATED_EVIDENCE_LEXICON

    t0 = time.perf_counter()
    model = SentenceTransformer(str(emb_dir), device="cpu", local_files_only=True)
    catalog = [e for e in CURATED_EVIDENCE_LEXICON if e["canonical_id"].startswith("E_")]
    # Deduplicate by canonical_id for strict canonical retrieval
    uniq_cat = {}
    for e in catalog:
        if e["canonical_id"] not in uniq_cat:
            uniq_cat[e["canonical_id"]] = e["en_preferred"]
    cids = list(uniq_cat.keys())
    cat_texts = [uniq_cat[c] for c in cids]
    cat_vecs = model.encode(cat_texts, normalize_embeddings=True)

    queries = [
        ("hi", "मुझे तेज बुखार है", "E_91"),
        ("mr", "मला खूप ताप आलाय", "E_91"),
        ("hi", "सूखी खांसी हो रही है", "E_201"),
        ("mr", "खोकला येतोय", "E_201"),
        ("hi", "सांस लेने में बहुत तकलीफ है", "E_66"),
        ("mr", "धाप लागतेय", "E_66"),
        ("hi", "उल्टी जैसा लग रहा है", "E_148"),
        ("mr", "मळमळ होतेय", "E_148"),
        ("hi", "पेट में जलन हो रही है", "E_173"),
        ("mr", "पोटात जळजळ होतेय", "E_173"),
        ("hi", "बहुत थकान और कमजोरी है", "E_175"),
        ("mr", "खूप थकवा वाटतोय", "E_175"),
        ("hi", "जुकाम और बहती नाक है", "E_181"),
        ("mr", "सर्दी झालीय", "E_181"),
        ("hi", "त्वचा पर लाल चकत्ते हैं", "E_129"),
        ("mr", "अंगावर पुरळ आले आहे", "E_129"),
        ("hi", "सूजन आ गई है", "E_151"),
        ("mr", "सूज आली आहे", "E_151"),
        ("hi", "बदन दर्द कर रहा है", "E_144"),
        ("mr", "अंगदुखी होत आहे", "E_144"),
        ("hi", "दिल की धड़कन तेज है", "E_155"),
        ("mr", "छातीत धडधड होतेय", "E_155"),
        ("hi", "हाथ सुन्न हो रहा है", "E_177"),
        ("mr", "हाताला मुंग्या येतायत", "E_177"),
        ("hi", "मुंह में छाले हैं", "E_206"),
        ("mr", "तोंड आलंय", "E_206"),
        ("hi", "गंध नहीं आ रही", "E_103"),
        ("mr", "वास येत नाही", "E_103"),
        ("hi", "भूख नहीं लग रही", "E_161"),
        ("mr", "भूक लागत नाही", "E_161"),
    ]
    q_vecs = model.encode([q[1] for q in queries], normalize_embeddings=True)
    sims = np.matmul(q_vecs, cat_vecs.T)

    stats: dict[str, dict[str, Any]] = {"hi": {"t1": 0, "t3": 0, "n": 0}, "mr": {"t1": 0, "t3": 0, "n": 0}}
    details = []
    for i, (lg, txt, gold) in enumerate(queries):
        order = np.argsort(-sims[i])
        top3_ids = [cids[j] for j in order[:3]]
        stats[lg]["n"] += 1
        if top3_ids[0] == gold:
            stats[lg]["t1"] += 1
        if gold in top3_ids:
            stats[lg]["t3"] += 1
        details.append({"lang": lg, "text": txt, "gold": gold, "top3": top3_ids, "top1_sim": round(float(sims[i, order[0]]), 4)})

    # Hard negative polarity test (demonstrating embeddings alone DO NOT reliably separate negation!)
    neg_sim = float(np.dot(model.encode(["I have a fever"], normalize_embeddings=True)[0],
                           model.encode(["I do not have a fever"], normalize_embeddings=True)[0]))
    return {
        "model": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        "license": "apache-2.0",
        "elapsed_sec": round(time.perf_counter() - t0, 2),
        "catalog_size": len(cids),
        "by_lang": {
            lg: {"n": s["n"], "top1_acc": round(s["t1"] / s["n"], 4), "top3_acc": round(s["t3"] / s["n"], 4)}
            for lg, s in stats.items()
        },
        "hard_negative_polarity_cosine": round(neg_sim, 4),
        "polarity_warning": "Dense cosine similarity collapses affirmative vs negated fever — ALWAYS pair with clause-scoped negation rules!",
        "details": details,
    }


def main() -> int:
    hin = build_aksharantar_index("hin")
    mar = build_aksharantar_index("mar")
    xl_eval = eval_transliteration(hin, mar)
    sem_eval = eval_semantic_retrieval()
    out = {"transliteration": xl_eval, "semantic_retrieval": sem_eval}
    (EVAL_DIR / "aksharantar_and_semantic_eval.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    print("XLIT:", json.dumps(xl_eval))
    print("SEM:", json.dumps({k: v for k, v in sem_eval.items() if k != "details"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
