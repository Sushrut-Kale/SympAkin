"""Multi-Channel Canonical Medical Concept Retrieval (Sections 11 & 12)."""
from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from rapidfuzz import fuzz

from nlp.entity_recognition.trie_matcher import LocalTerminologyIndex

SAFE_ABBR_EXPANSIONS: dict[str, str] = {
    "sob": "shortness of breath",
    "bp": "blood pressure",
    "temp": "temperature",
    "cp": "chest pain",
    "ha": "headache",
    "doe": "dyspnea on exertion",
    "uti": "urinary tract infection",
    "gerd": "gastroesophageal reflux disease",
    "hr": "heart rate",
    "htn": "hypertension",
    "dm": "diabetes mellitus",
    "uri": "upper respiratory infection",
    "n/v": "nausea and vomiting",
    "copd": "chronic obstructive pulmonary disease",
    "mi": "myocardial infarction",
    "dvt": "deep vein thrombosis",
    "pe": "pulmonary embolism",
    "abd": "abdominal",
    "palp": "palpitations",
}

ROOT = Path("S:/SympAkin")
TOKEN_RE = re.compile(r"[a-z0-9]+")


def _stem_token(t: str) -> str:
    if len(t) > 4 and t.endswith("ing"):
        return t[:-3]
    if len(t) > 4 and t.endswith("ed"):
        return t[:-2]
    if len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
        return t[:-1]
    return t


def _tokenize(text: str) -> list[str]:
    return [w for w in TOKEN_RE.findall(text.lower()) if w not in {"of", "the", "a", "an", "in", "on", "with", "to"}]


def _char_trigrams(text: str) -> set[str]:
    s = f"  {text.lower().strip()}  "
    if len(s) < 3:
        return {s}
    return {s[i : i + 3] for i in range(len(s) - 2)}


@dataclass
class MultiChannelCandidate:
    concept_id: str
    canonical_name: str
    surface_text: str
    entity_type: str
    source_dataset_id: str
    license_tier: str
    channels: set[str] = field(default_factory=set)
    exact_canonical: bool = False
    exact_alias: bool = False
    abbreviation_hit: bool = False
    bm25_score: float = 0.0
    char_jaccard: float = 0.0
    fuzz_score: float = 0.0
    dense_cosine: float = 0.0
    channel_ranks: dict[str, int] = field(default_factory=dict)


class MultiChannelConceptRetriever:
    """Thread-safe in-memory multi-channel retriever strictly partitioned by license tier."""

    def __init__(
        self,
        index_dir: Path,
        lex_index: LocalTerminologyIndex,
        allow_research: bool = True,
        load_dense_vectors: bool = True,
    ) -> None:
        self.index_dir = Path(index_dir)
        self.lex_index = lex_index
        self.allow_research = allow_research
        self.concepts: list[dict[str, Any]] = []
        with (self.index_dir / "concepts.jsonl").open("r", encoding="utf-8") as f:
            for ln in f:
                c = json.loads(ln)
                if not allow_research and c.get("license_tier") != "unrestricted":
                    continue
                self.concepts.append(c)

        self.vectors: np.ndarray | None = None
        if load_dense_vectors and (self.index_dir / "vectors.npz").is_file() and len(self.concepts) > 0:
            raw_v = np.load(self.index_dir / "vectors.npz")["vectors"]
            self.vectors = raw_v[: len(self.concepts)].astype(np.float32)

        # Build fast O(1) exact maps + normalized stem maps + inverted BM25 + stem maps
        self.exact_surface: dict[str, list[int]] = defaultdict(list)
        self.exact_canonical: dict[str, list[int]] = defaultdict(list)
        self.norm_surface: dict[str, list[int]] = defaultdict(list)
        self.norm_canonical: dict[str, list[int]] = defaultdict(list)
        self.inv_tokens: dict[str, list[int]] = defaultdict(list)
        self.inv_stems: dict[str, list[int]] = defaultdict(list)
        self.doc_tokens: list[list[str]] = []
        self.doc_len: list[int] = []
        df: Counter[str] = Counter()

        for i, c in enumerate(self.concepts):
            surf = c["surface_text"].strip().lower()
            can = c["canonical_name"].strip().lower()
            self.exact_surface[surf].append(i)
            self.exact_canonical[can].append(i)
            ns_key = " ".join(_stem_token(t) for t in _tokenize(surf))
            nc_key = " ".join(_stem_token(t) for t in _tokenize(can))
            if ns_key:
                self.norm_surface[ns_key].append(i)
            if nc_key:
                self.norm_canonical[nc_key].append(i)
            toks = list(dict.fromkeys(_tokenize(surf) + _tokenize(can)))
            self.doc_tokens.append(toks)
            self.doc_len.append(max(1, len(toks)))
            stems_seen = set()
            for tk in toks:
                self.inv_tokens[tk].append(i)
                df[tk] += 1
                st = _stem_token(tk)
                if st not in stems_seen:
                    stems_seen.add(st)
                    self.inv_stems[st].append(i)

        n_docs = max(1, len(self.concepts))
        self.avg_dl = sum(self.doc_len) / n_docs
        self.idf = {tk: math.log(1.0 + (n_docs - freq + 0.5) / (freq + 0.5)) for tk, freq in df.items()}

    def _expand_query_variants(self, query: str) -> tuple[list[str], bool]:
        ql = query.strip().lower()
        variants = [ql]
        abbr_hit = False
        toks = ql.split()
        # Check abbreviations dictionary expansion
        expanded_toks = []
        for t in toks:
            t_clean = t.strip(".,;:")
            if t_clean in SAFE_ABBR_EXPANSIONS:
                expanded_toks.append(SAFE_ABBR_EXPANSIONS[t_clean])
                abbr_hit = True
            else:
                expanded_toks.append(t)
        exp_q = " ".join(expanded_toks).strip().lower()
        if exp_q and exp_q not in variants:
            variants.append(exp_q)
        return variants, abbr_hit

    def retrieve_candidates(
        self,
        query: str,
        query_vec: np.ndarray | None = None,
        expected_entity_type: str | None = None,
        budget: int = 50,
    ) -> list[MultiChannelCandidate]:
        variants, abbr_hit = self._expand_query_variants(query)
        q_low = variants[0]
        q_grams = _char_trigrams(q_low)

        cand_by_cid: dict[str, MultiChannelCandidate] = {}

        def _ensure(idx: int) -> MultiChannelCandidate:
            c = self.concepts[idx]
            cid = str(c["concept_id"])
            # Merge/deduplicate strictly by canonical concept_id (preserving highest-priority metadata)
            if cid not in cand_by_cid:
                cand_by_cid[cid] = MultiChannelCandidate(
                    concept_id=cid,
                    canonical_name=c["canonical_name"],
                    surface_text=c["surface_text"],
                    entity_type=c["entity_type"],
                    source_dataset_id=c["source_dataset_id"],
                    license_tier=c["license_tier"],
                )
            return cand_by_cid[cid]

        # Channel 1 & 2: Exact canonical / surface alias / normalized-stem / expanded abbreviation lookup
        for v_i, var in enumerate(variants):
            for idx in self.exact_canonical.get(var, []):
                mc = _ensure(idx)
                mc.exact_canonical = True
                mc.abbreviation_hit = mc.abbreviation_hit or (abbr_hit and v_i > 0)
                mc.channels.add("exact_canonical" if v_i == 0 else "abbreviation_exact")
                mc.channel_ranks.setdefault("exact", 1)
            for idx in self.exact_surface.get(var, []):
                mc = _ensure(idx)
                mc.exact_alias = True
                mc.abbreviation_hit = mc.abbreviation_hit or (abbr_hit and v_i > 0)
                mc.channels.add("exact_alias" if v_i == 0 else "abbreviation_exact")
                mc.channel_ranks.setdefault("exact", 1)
            stem_var = " ".join(_stem_token(t) for t in _tokenize(var))
            if stem_var:
                for idx in self.norm_canonical.get(stem_var, [])[:12]:
                    mc = _ensure(idx)
                    mc.exact_alias = True
                    mc.channels.add("normalized_stem_canonical")
                    mc.channel_ranks.setdefault("exact", 2)
                for idx in self.norm_surface.get(stem_var, [])[:12]:
                    mc = _ensure(idx)
                    mc.exact_alias = True
                    mc.channels.add("normalized_stem_alias")
                    mc.channel_ranks.setdefault("exact", 2)

        # Channel 3: V4.0-B Curated Trie & Ontology crosswalk hits
        for _, _, rec in self.lex_index.search_text(q_low, include_research_only=self.allow_research):
            if rec.canonical_id not in cand_by_cid:
                cand_by_cid[rec.canonical_id] = MultiChannelCandidate(
                    concept_id=rec.canonical_id,
                    canonical_name=rec.preferred_term,
                    surface_text=rec.alias,
                    entity_type=rec.entity_type,
                    source_dataset_id=rec.source_dataset,
                    license_tier=rec.license_tier,
                )
            mc = cand_by_cid[rec.canonical_id]
            if rec.alias.lower() == q_low or rec.preferred_term.lower() == q_low:
                mc.exact_alias = True
            mc.channels.add("trie_curated")
            mc.channel_ranks.setdefault("trie", 1)

        # Channel 4: Inverted BM25 + Stem lookup
        bm25_scores: Counter[int] = Counter()
        k1, b_param = 1.2, 0.75
        q_toks_all = list(dict.fromkeys([tk for var in variants for tk in _tokenize(var)]))
        q_stems = [_stem_token(t) for t in q_toks_all]

        candidate_pool: set[int] = set()
        for tk in q_toks_all:
            hits = self.inv_tokens.get(tk, [])
            if len(hits) <= 4000:
                candidate_pool.update(hits)
            else:
                candidate_pool.update(hits[:1500])
        for st in q_stems:
            shits = self.inv_stems.get(st, [])
            if len(shits) <= 2500:
                candidate_pool.update(shits)
            else:
                candidate_pool.update(shits[:800])

        for doc_idx in candidate_pool:
            dtoks = set(self.doc_tokens[doc_idx])
            dstems = {_stem_token(t) for t in dtoks}
            dl = self.doc_len[doc_idx]
            sc = 0.0
            for tk, st in zip(q_toks_all, q_stems):
                idf = self.idf.get(tk, 1.5)
                if tk in dtoks:
                    sc += idf * ((k1 + 1.0) / (1.0 + k1 * (1.0 - b_param + b_param * (dl / self.avg_dl))))
                elif st in dstems:
                    sc += 0.75 * idf * ((k1 + 1.0) / (1.0 + k1 * (1.0 - b_param + b_param * (dl / self.avg_dl))))
            if sc > 0:
                bm25_scores[doc_idx] = sc

        top_bm25 = bm25_scores.most_common(max(budget * 2, 100))
        max_bm = top_bm25[0][1] if top_bm25 else 1.0
        for r_i, (idx, raw_sc) in enumerate(top_bm25, start=1):
            mc = _ensure(idx)
            mc.bm25_score = max(mc.bm25_score, round(raw_sc / max(1e-9, max_bm), 4))
            mc.channels.add("bm25_lexical")
            mc.channel_ranks.setdefault("bm25", r_i)

        # Channel 5: Dense Semantic Vector Channel (research_only index + vector only!)
        if query_vec is not None and self.vectors is not None and len(self.vectors) > 0:
            qv = query_vec.astype(np.float32).reshape(-1)
            sims = self.vectors @ qv
            k_dense = min(max(budget * 3, 150), len(sims))
            top_idx = np.argpartition(-sims, k_dense - 1)[:k_dense]
            top_idx = top_idx[np.argsort(-sims[top_idx])]
            for r_i, idx in enumerate(top_idx, start=1):
                sc = float(sims[idx])
                if sc < 0.25 and r_i > 25:
                    continue
                mc = _ensure(int(idx))
                if sc > mc.dense_cosine:
                    mc.dense_cosine = round(sc, 5)
                    # Keep the best semantically matched surface alias for downstream check & explainability
                    c_hit = self.concepts[int(idx)]
                    if not mc.exact_canonical and not mc.exact_alias:
                        mc.surface_text = c_hit["surface_text"]
                mc.channels.add("dense_semantic")
                mc.channel_ranks.setdefault("dense", r_i)

        # Compute Channel 6: Char n-gram Jaccard & RapidFuzz similarity on all pooled candidates
        for mc in cand_by_cid.values():
            target_str = mc.surface_text if len(mc.surface_text) <= len(mc.canonical_name) + 20 else mc.canonical_name
            fz = max(fuzz.token_sort_ratio(q_low, mc.surface_text.lower()), fuzz.token_sort_ratio(q_low, mc.canonical_name.lower())) / 100.0
            cg = _char_trigrams(target_str)
            jacc = len(q_grams & cg) / max(1, len(q_grams | cg))
            mc.fuzz_score = round(fz, 4)
            mc.char_jaccard = round(jacc, 4)

        # Return balanced multi-channel union up to budget so lexical noise never evicts top dense hits
        pooled = list(cand_by_cid.values())
        exact_list = [c for c in pooled if c.exact_canonical or c.exact_alias or c.abbreviation_hit]
        dense_sorted = sorted(pooled, key=lambda c: c.dense_cosine, reverse=True)
        bm25_sorted = sorted(pooled, key=lambda c: (c.bm25_score + 0.5 * c.fuzz_score), reverse=True)
        merged: list[MultiChannelCandidate] = []
        seen_cid: set[str] = set()
        for seq in (exact_list, dense_sorted[:max(budget // 2, 25)], bm25_sorted[:max(budget // 2, 25)], pooled):
            for item in seq:
                if item.concept_id not in seen_cid:
                    seen_cid.add(item.concept_id)
                    merged.append(item)
                    if len(merged) >= budget:
                        return merged
        return merged
