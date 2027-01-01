"""Stage 9: Fast Cached Aho-Corasick / Token-Trie Multi-Pattern Terminology Indexer."""

from __future__ import annotations

import json
import re
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from nlp.core.configuration import NLPConfig
from nlp.core.exceptions import TerminologyIndexUnavailableError

import os as _os_root
ROOT = Path(_os_root.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[2])).resolve()
WORD_RE = re.compile(r"[a-z0-9]+(?:[-'][a-z0-9]+)*")

# Stopwords & generic non-clinical CHV noise identified in WEAK_SUPERVISION_ROOT_CAUSE_REPORT
NOISE_BLOCKLIST: frozenset[str] = frozenset({
    "cells", "cell", "children", "child", "adult", "adults", "behavior", "drug",
    "drugs", "acid", "aged", "community", "costs", "cost", "youth", "diet", "none",
    "other", "area", "body", "test", "tests", "year", "years", "time", "times",
    "days", "day", "week", "weeks", "month", "months", "more", "high", "low", "well", "normal",
    "unknown", "patient", "patients", "doctor", "history", "system", "finding", "findings",
    "disorder", "disease", "syndrome", "condition", "symptom", "symptoms", "sign",
    "problem", "problems", "issue", "issues", "feeling", "feel", "feels", "felt",
    "father", "mother", "sister", "brother", "parent", "family", "friend", "son", "daughter",
    "move", "moving", "moved", "make", "take", "give", "good", "help", "care", "work",
    "study", "group", "method", "model", "level", "type", "rate", "risk", "value", "effect",
    "human", "person", "male", "female", "age", "present", "absent", "acute", "chronic",
    "left", "right", "upper", "lower", "side", "part", "severe", "mild", "moderate",
    "pressure",  # handled explicitly as ambiguous single noun unless paired e.g. "blood pressure"
})

STOPWORDS: frozenset[str] = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "have", "has", "had",
    "are", "was", "were", "been", "being", "will", "would", "should", "could",
    "can", "may", "might", "not", "but", "into", "over", "under", "than", "then",
})


@dataclass(frozen=True)
class ConceptRecord:
    canonical_id: str
    preferred_term: str
    alias: str
    entity_type: str
    source_dataset: str
    license_tier: str


class TokenTrieNode:
    __slots__ = ("children", "fail", "outputs")

    def __init__(self) -> None:
        self.children: dict[str, TokenTrieNode] = {}
        self.fail: TokenTrieNode | None = None
        self.outputs: list[tuple[int, ConceptRecord]] = []  # (num_tokens, ConceptRecord)


class AhoCorasickTokenMatcher:
    """Word-token Aho-Corasick multi-pattern matcher yielding O(N_tokens) exact & nested phrase hits."""

    def __init__(self) -> None:
        self.root = TokenTrieNode()
        self.phrase_count = 0
        self.single_vocab: set[str] = set()

    def add_phrase(self, phrase: str, record: ConceptRecord) -> None:
        toks = WORD_RE.findall(phrase.lower())
        if not toks:
            return
        if len(toks) == 1:
            t0 = toks[0]
            if len(t0) < 3 or t0 in STOPWORDS or t0 in NOISE_BLOCKLIST or t0.isdigit():
                return
            self.single_vocab.add(t0)
        node = self.root
        for tk in toks:
            if tk not in node.children:
                node.children[tk] = TokenTrieNode()
            node = node.children[tk]
        node.outputs.append((len(toks), record))
        self.phrase_count += 1

    def finalize(self) -> None:
        q: deque[TokenTrieNode] = deque()
        for child in self.root.children.values():
            child.fail = self.root
            q.append(child)
        while q:
            cur = q.popleft()
            for tk, nxt in cur.children.items():
                q.append(nxt)
                f = cur.fail
                while f is not None and tk not in f.children:
                    f = f.fail
                nxt.fail = f.children[tk] if (f is not None and tk in f.children) else self.root
                if nxt.fail and nxt.fail.outputs:
                    nxt.outputs = nxt.outputs + nxt.fail.outputs

    def search_all(self, norm_text: str) -> list[tuple[int, int, ConceptRecord]]:
        """Return ALL matching (start_char, end_char, ConceptRecord) spans in O(N_tokens), stopping at punctuation boundaries."""
        tokens = [(m.group(0), m.start(), m.end()) for m in WORD_RE.finditer(norm_text.lower())]
        if not tokens:
            return []
        node = self.root
        hits: list[tuple[int, int, ConceptRecord]] = []
        prev_end = 0
        for idx, (tk, start_c_tok, end_c) in enumerate(tokens):
            if idx > 0 and re.search(r"[,.;!?()\[\]\n]", norm_text[prev_end:start_c_tok]):
                node = self.root
            prev_end = end_c
            while node is not self.root and tk not in node.children:
                node = node.fail or self.root
            if tk in node.children:
                node = node.children[tk]
            else:
                node = self.root
            if node.outputs:
                for n_tok, rec in node.outputs:
                    start_tok_idx = idx - n_tok + 1
                    start_c = tokens[start_tok_idx][1]
                    hits.append((start_c, end_c, rec))
        return hits


class LocalTerminologyIndex:
    """Compact, license-separated, lazy-cached terminology index built from V4.0-A Parquet dictionaries."""

    def __init__(self, cfg: NLPConfig) -> None:
        self.cfg = cfg
        self.matcher_unrestricted = AhoCorasickTokenMatcher()
        self.matcher_research_only = AhoCorasickTokenMatcher()
        self.ambiguous_surface_set: dict[str, dict[str, Any]] = {}
        self.abbreviations: dict[str, list[dict[str, str]]] = {}
        self.ddxplus_evidence_questions: dict[str, Any] = {}
        self.known_medications: set[str] = set()
        self.build_stats: dict[str, Any] = {}

    @classmethod
    def build_from_v4a_parquet(cls, cfg: NLPConfig) -> "LocalTerminologyIndex":
        t0 = time.perf_counter()
        term_dir = ROOT / "nlp" / "data" / "terminology"
        required = [
            term_dir / "symptom_lexicon.parquet",
            term_dir / "disease_lexicon.parquet",
            term_dir / "anatomy_lexicon.parquet",
            term_dir / "consumer_health_terms.parquet",
            term_dir / "medical_abbreviations.parquet",
            term_dir / "ambiguous_terms.parquet",
        ]
        default_mode = "curated" if (ROOT / "configs" / "portable-core.json").is_file() else "full"
        curated_only = _os_root.environ.get("SYMPAKIN_TERMINOLOGY_MODE", default_mode) == "curated"
        for p in required:
            if not curated_only and not p.is_file():
                raise TerminologyIndexUnavailableError(f"Missing required terminology Parquet: {p.name}")

        inst = cls(cfg)
        try:
            meta = json.loads(cfg.ddxplus_metadata_path.read_text(encoding="utf-8"))
            inst.ddxplus_evidence_questions = meta["evidence_questions"]
        except Exception as exc:
            raise TerminologyIndexUnavailableError("Cannot load DDXPlus evidence metadata.") from exc

        unique_concepts_unres: set[str] = set()
        unique_concepts_ro: set[str] = set()
        aliases_unres: set[str] = set()
        aliases_ro: set[str] = set()

        def _add(phrase: str, rec: ConceptRecord) -> None:
            key = " ".join(phrase.strip().lower().split())
            # Keep the assertion cue outside the matched symptom span. Otherwise
            # a dictionary entry like "no cough" masks both "no" and "cough".
            if key.startswith(("no ", "denies ", "absence of ", "without ")):
                return
            if len(key) < 3 or key in NOISE_BLOCKLIST or key in STOPWORDS:
                return
            if rec.license_tier == "unrestricted":
                inst.matcher_unrestricted.add_phrase(key, rec)
                unique_concepts_unres.add(rec.canonical_id)
                aliases_unres.add(key)
            elif "research_only" in cfg.allowed_license_tiers:
                inst.matcher_research_only.add_phrase(key, rec)
                unique_concepts_ro.add(rec.canonical_id)
                aliases_ro.add(key)

        # 1. Core lay symptom safety & curated phrases + DDXPlus aliases (always unrestricted)
        curated_core: list[tuple[str, str, str, str, str]] = [
            ("headache", "HP:0002315", "Headache", "SYMPTOM", "curated_core"),
            ("head aches", "HP:0002315", "Headache", "SYMPTOM", "curated_core"),
            ("head hurts", "HP:0002315", "Headache", "SYMPTOM", "curated_core"),
            ("fever", "HP:0001945", "Pyrexia / Fever", "SYMPTOM", "curated_core"),
            ("high temperature", "HP:0001945", "Pyrexia / Fever", "SYMPTOM", "curated_core"),
            ("cough", "HP:0012735", "Cough", "SYMPTOM", "curated_core"),
            ("coughing", "HP:0012735", "Cough", "SYMPTOM", "curated_core"),
            ("chills", "HP:0025143", "Chills", "SYMPTOM", "curated_core"),
            ("nausea", "HP:0002018", "Nausea", "SYMPTOM", "curated_core"),
            ("feel sick", "HP:0002018", "Nausea", "SYMPTOM", "curated_core"),
            ("vomiting", "HP:0002013", "Vomiting", "SYMPTOM", "curated_core"),
            ("throwing up", "HP:0002013", "Vomiting", "SYMPTOM", "curated_core"),
            ("chest pain", "HP:0100749", "Chest pain", "SYMPTOM", "curated_core"),
            ("chest tightness", "HP:0030148", "Chest tightness", "SYMPTOM", "curated_core"),
            ("chest feels tight", "HP:0030148", "Chest tightness", "SYMPTOM", "curated_core"),
            ("shortness of breath", "HP:0002094", "Dyspnea", "SYMPTOM", "curated_core"),
            ("difficulty breathing", "HP:0002094", "Dyspnea", "SYMPTOM", "curated_core"),
            ("short of breath", "HP:0002094", "Dyspnea", "SYMPTOM", "curated_core"),
            ("trouble breathing", "HP:0002094", "Dyspnea", "SYMPTOM", "curated_core"),
            ("breathe normally", "HP:0002094", "Dyspnea", "SYMPTOM", "curated_core"),
            ("dizziness", "HP:0002321", "Dizziness", "SYMPTOM", "curated_core"),
            ("dizzy", "HP:0002321", "Dizziness", "SYMPTOM", "curated_core"),
            ("everything is spinning", "HP:0002321_VERTIGO", "Vertigo", "SYMPTOM", "curated_core"),
            ("vertigo", "HP:0002321_VERTIGO", "Vertigo", "SYMPTOM", "curated_core"),
            ("stomach pain", "HP:0002027", "Abdominal pain", "SYMPTOM", "curated_core"),
            ("abdominal pain", "HP:0002027", "Abdominal pain", "SYMPTOM", "curated_core"),
            ("belly pain", "HP:0002027", "Abdominal pain", "SYMPTOM", "curated_core"),
            ("sore throat", "HP:0033050", "Pharyngalgia / Sore throat", "SYMPTOM", "curated_core"),
            ("throat hurts", "HP:0033050", "Pharyngalgia / Sore throat", "SYMPTOM", "curated_core"),
            ("runny nose", "HP:0031417", "Rhinorrhea", "SYMPTOM", "curated_core"),
            ("nasal congestion", "HP:0001742", "Nasal congestion", "SYMPTOM", "curated_core"),
            ("nose is blocked", "HP:0001742", "Nasal congestion", "SYMPTOM", "curated_core"),
            ("blocked nose", "HP:0001742", "Nasal congestion", "SYMPTOM", "curated_core"),
            ("fatigue", "HP:0012378", "Fatigue", "SYMPTOM", "curated_core"),
            ("muscle weakness", "HP:0001324", "Muscle weakness", "SYMPTOM", "curated_core"),
            ("wheezing", "HP:0030828", "Wheezing", "SYMPTOM", "curated_core"),
            ("palpitations", "HP:0001962", "Palpitations", "SYMPTOM", "curated_core"),
            ("rash", "HP:0000988", "Skin rash", "SYMPTOM", "curated_core"),
            ("diarrhea", "HP:0002014", "Diarrhea", "SYMPTOM", "curated_core"),
            ("shoulder hurts", "DDXPLUS:SHOULDER_PAIN", "Shoulder pain", "SYMPTOM", "curated_core"),
            ("metformin", "RXNORM:6809", "Metformin", "MEDICATION", "curated_core"),
            ("ibuprofen", "RXNORM:5640", "Ibuprofen", "MEDICATION", "curated_core"),
            ("aspirin", "RXNORM:1191", "Aspirin", "MEDICATION", "curated_core"),
            ("acetaminophen", "RXNORM:161", "Acetaminophen", "MEDICATION", "curated_core"),
            ("penicillin", "RXNORM:7980", "Penicillin", "MEDICATION", "curated_core"),
            ("diabetes", "MONDO:0005015", "Diabetes mellitus", "DISEASE", "curated_core"),
            ("asthma", "MONDO:0004979", "Asthma", "DISEASE", "curated_core"),
            ("hypertension", "MONDO:0005044", "Hypertension", "DISEASE", "curated_core"),
            ("pneumonia", "MONDO:0005249", "Pneumonia", "DISEASE", "curated_core"),
            ("shoulder", "UBERON:0001467", "Shoulder", "ANATOMY", "curated_core"),
            ("temperature", "LOINC:8310-5", "Body temperature", "CLINICAL_MEASUREMENT", "curated_core"),
            ("blood pressure", "LOINC:85354-9", "Blood pressure", "CLINICAL_MEASUREMENT", "curated_core"),
        ]
        for al, cid, pref, et, src in curated_core:
            _add(al, ConceptRecord(cid, pref, al, et, src, "unrestricted"))
            if et == "MEDICATION":
                inst.known_medications.add(al.lower())

        if curated_only:
            inst.matcher_unrestricted.finalize()
            inst.matcher_research_only.finalize()
            inst.build_stats = {
                "terminology_mode": "curated",
                "build_time_ms": round((time.perf_counter() - t0) * 1000, 2),
                "unrestricted_phrases": inst.matcher_unrestricted.phrase_count,
                "research_only_phrases": 0,
                "unique_concepts_unrestricted": len(unique_concepts_unres),
            }
            return inst

        # 2. Load Symptom Lexicon (57,526)
        sym_tbl = pq.read_table(term_dir / "symptom_lexicon.parquet", columns=["symptom_id", "canonical_name", "synonyms", "source_dataset_id", "license_tier"])
        for r in sym_tbl.slice(0, cfg.max_symptom_lexicon_index).to_pylist():
            cid = str(r["symptom_id"])
            pref = str(r["canonical_name"] or "").strip()
            src = str(r["source_dataset_id"] or "symptom_lexicon")
            tier = str(r["license_tier"] or "research_only")
            if pref:
                _add(pref, ConceptRecord(cid, pref, pref, "SYMPTOM", src, tier))
            syns = r.get("synonyms") or ""
            if syns and pref:
                for syn in syns.split(";"):
                    s_clean = syn.strip()
                    if 4 <= len(s_clean) <= 60:
                        _add(s_clean, ConceptRecord(cid, pref, s_clean, "SYMPTOM", src, tier))

        # 3. Load Bounded Disease Lexicon (35,000 curated disease entries keeping DISEASE distinct from SYMPTOM)
        dis_tbl = pq.read_table(term_dir / "disease_lexicon.parquet", columns=["disease_id", "canonical_name", "source_dataset_id", "license_tier"])
        for r in dis_tbl.slice(0, cfg.max_disease_lexicon_index).to_pylist():
            cid = str(r["disease_id"])
            pref = str(r["canonical_name"] or "").strip()
            src = str(r["source_dataset_id"] or "disease_lexicon")
            tier = str(r["license_tier"] or "research_only")
            if 4 <= len(pref) <= 65 and pref.lower() not in {"pain", "fever", "cough", "headache", "nausea", "vomiting", "dizziness"}:
                _add(pref, ConceptRecord(cid, pref, pref, "DISEASE", src, tier))

        # 4. Load Anatomy Lexicon (UBERON 15,047)
        anat_tbl = pq.read_table(term_dir / "anatomy_lexicon.parquet", columns=["anatomy_id", "canonical_name", "source_dataset_id", "license_tier"])
        for r in anat_tbl.to_pylist():
            cid = str(r["anatomy_id"])
            pref = str(r["canonical_name"] or "").strip()
            if 4 <= len(pref) <= 45:
                _add(pref, ConceptRecord(cid, pref, pref, "ANATOMY", str(r["source_dataset_id"]), str(r["license_tier"])))

        # 5. Consumer Health Terms (CADEC + DDXPlus curated; filter CHV to known symptom/disease targets)
        valid_clinical_targets: set[str] = set(aliases_unres) | set(aliases_ro)
        if cfg.include_research_only_consumer_terms:
            cons_tbl = pq.read_table(term_dir / "consumer_health_terms.parquet", columns=["consumer_term", "preferred_term", "entity_type", "target_code", "source_dataset_id", "license_tier"])
            for r in cons_tbl.to_pylist():
                src = str(r["source_dataset_id"])
                if src not in ("cadec", "ddxplus_curated_alias", "chv"):
                    continue
                ct = str(r["consumer_term"] or "").strip()
                pt = str(r["preferred_term"] or "").strip()
                if len(ct) < 4 or len(ct) > 55 or ct.lower() in NOISE_BLOCKLIST:
                    continue
                if src == "chv" and pt.lower() not in valid_clinical_targets and " " not in ct:
                    continue
                raw_et = str(r["entity_type"] or "SYMPTOM").upper()
                et = "MEDICATION" if raw_et in ("DRUG", "MEDICATION") else ("DISEASE" if raw_et == "DISEASE" else "SYMPTOM")
                if et == "MEDICATION":
                    inst.known_medications.add(ct.lower())
                cid = str(r["target_code"] or pt)
                _add(ct, ConceptRecord(cid, pt or ct, ct, et, src, str(r["license_tier"])))

        # 6. Medical Abbreviations & Ambiguous Terms
        abbr_tbl = pq.read_table(term_dir / "medical_abbreviations.parquet")
        for r in abbr_tbl.to_pylist():
            ab = str(r["abbreviation"]).strip()
            inst.abbreviations.setdefault(ab.upper(), []).append({
                "expansion": str(r["expansion"]),
                "entity_type": str(r["entity_type"]),
                "source": str(r["source_dataset_id"]),
            })

        amb_tbl = pq.read_table(term_dir / "ambiguous_terms.parquet")
        for r in amb_tbl.to_pylist():
            inst.ambiguous_surface_set[str(r["surface_term"]).lower()] = {
                "candidate_count": int(r["candidate_count"]),
                "sample_ids": str(r["candidate_ids_sample"]),
                "categories": str(r["entity_categories"]),
            }

        inst.matcher_unrestricted.finalize()
        inst.matcher_research_only.finalize()

        build_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        inst.build_stats = {
            "build_time_ms": build_ms,
            "unrestricted_phrases": inst.matcher_unrestricted.phrase_count,
            "research_only_phrases": inst.matcher_research_only.phrase_count,
            "unique_concepts_unrestricted": len(unique_concepts_unres),
            "unique_concepts_research_only": len(unique_concepts_ro),
            "unique_aliases_unrestricted": len(aliases_unres),
            "unique_aliases_research_only": len(aliases_ro),
            "ambiguous_surface_entries": len(inst.ambiguous_surface_set),
            "abbreviations_indexed": len(inst.abbreviations),
        }
        return inst

    def search_text(self, norm_text: str, include_research_only: bool = True) -> list[tuple[int, int, ConceptRecord]]:
        hits = self.matcher_unrestricted.search_all(norm_text)
        if include_research_only:
            hits.extend(self.matcher_research_only.search_all(norm_text))
        return hits
