# FINAL DATASET COMPLETENESS REPORT V2

Generated: `2026-12-18T17:55:30Z`

## 1. Source Research Document Recovery (Task 1)

| Input Document | Local Availability | Records Extracted | Action / Status |
| --- | --- | --- | --- |
| `Medical datasets for adaptive symptom assessment.pdf` | Available (`00_source_research/original_reports/`) | 17 pages, 73 hyperlinks | Fully inspected line-by-line |
| `Pasted text(1).txt` | **MISSING / NOT ATTACHED** | 0 | Requested from user; documented in `00_source_research/source_references/missing_input_documents.md` |
| `Pasted text (2).txt` | **MISSING / NOT ATTACHED** | 0 | Requested from user |
| `Pasted text (3).txt` | **MISSING / NOT ATTACHED** | 0 | Requested from user |
| Standalone 6-dataset & 52-entry documents | **MISSING / NOT ATTACHED** | 0 | Requested from user |

> [!WARNING]
> Because `Pasted text(1).txt`, `Pasted text (2).txt`, and `Pasted text (3).txt` are absent on local storage, exhaustive reconciliation covers all 147 canonical sources and 203 mentions derived from `Medical datasets for adaptive symptom assessment.pdf` plus the prompt's 9-category seed checklist. Any datasets unique to the unattached text files must be appended once supplied.

## 2. Master Registry Acquisition Summary

- **Total Source Mentions:** 203
- **Total Canonical Sources:** 147
- **Task 3 Newly Acquired Public Blockers Resolved (`6` full + `2` partial/doc upgrades):**
  - `medlineplus_genetics` (`ghr-summaries.xml`, 1,307 genetic conditions)
  - `chv` (`CHV_concepts_terms_flatfile_20110204.tsv`, 158,515 UMLS consumer-health mappings)
  - `icd10` (`codes.csv`, 71,704 WHO ICD-10 disease codes)
  - `namcs` (`namcs2019.zip` + `doc2019-508.pdf` + `nam19inp.txt` SAS layout, 8,250 real visits)
  - `nhanes` (`DEMO_L.XPT` + `MCQ_L.XPT` + `MCQ_L.htm`, 11,744 clinical survey respondents)
  - `pro_ctcae` (`item-library.pdf`, 80 validated symptom items, 124 questions)
  - `nhamcs` upgraded with official 266-page `doc21-ed-508.Pdf` codebook -> 16,207 real ED visits parsed cleanly
  - `spoke` acquired live REST API metadata (`swagger_v1.json`, `types.json`); marked `PARTIALLY_DOWNLOADED`

| Download Status | Count |
| --- | --- |
| AUTHENTICATION_REQUIRED | 5 |
| CREDENTIALING_REQUIRED | 21 |
| DOWNLOADED_AND_VERIFIED | 102 |
| DUPLICATE_ALIAS | 1 |
| LICENSE_ACCEPTANCE_REQUIRED | 5 |
| MANUAL_ACTION_REQUIRED | 3 |
| METADATA_ONLY | 3 |
| NOT_A_DOWNLOADABLE_DATASET | 2 |
| PARTIALLY_DOWNLOADED | 1 |
| SOURCE_UNAVAILABLE | 4 |

## 3. Remaining Non-Downloaded / Restricted Blockers (44 entries)

| Category / Status | Count | Representative Datasets & Required Manual Action |
| --- | --- | --- |
| CREDENTIALING_REQUIRED | 21 | MIMIC-IV/ED/Note/III, eICU, HiRID, AmsterdamUMCdb, SDBench, MIETIC, n2c2, i2b2, ShARe/CLEF — PhysioNet / DBMI CITI training & DUA |
| AUTHENTICATION_REQUIRED | 5 | OMIM (API key), DisGeNET (API account), ICD-11 (WHO OAuth), DiseaseMatcher & Eka Care (HF_TOKEN gated) |
| LICENSE_ACCEPTANCE_REQUIRED | 5 | UMLS Metathesaurus, SNOMED CT, DrugBank (NLM UTS / UAlberta registration), DHS, NFHS India |
| MANUAL_ACTION_REQUIRED | 3 | DISNET (web portal/contact), CDC WONDER (interactive web tool), India IDSP (weekly bulletins), HPO text-mined PMC4572507 PDF supplements |
| PARTIALLY_DOWNLOADED | 1 | SPOKE (REST API metadata downloaded; full Neo4j dump requires UCSF Baranzini Lab collaboration) |
| SOURCE_UNAVAILABLE | 4 | IndicMedDialog, MedAidDialog (2026 preprints without public release), ReMeDi (unreleased subset links), etc. |
| METADATA_ONLY / NOT_DOWNLOADABLE / ALIAS | 6 | MTDiag, PrimeKG-Plus, LLM Emergency Triage Benchmark, Open Access Medical KB, SymCAT Synthetic, DDX-ES |
