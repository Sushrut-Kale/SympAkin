# SympAkin V9.1.0 — Viva Preparation Guide (105 Questions & Answers)

**Candidate:** Sushrut Kale | **PRN:** 202501110147 | **Division:** B

---

## Claims to Avoid During Viva (CRITICAL)
- **DO NOT** claim SympAkin is a clinically validated diagnostic tool or medical device.
- **DO NOT** claim 99.6% DDXPlus accuracy equals real-world clinical diagnostic accuracy.
- **DO NOT** claim Hindi or Marathi voice ASR is enabled or clinically accurate (both are restricted/disabled by default).
- **DO NOT** claim full WCAG 2.2 AA certification without independent human assistive-technology testing.
- **DO NOT** claim the entire repository is MIT-licensed (third-party models and BodyParts3D CC-BY-SA-2.1-JP carry their own licenses).
- **DO NOT** claim Knowledge Graph association scores are disease probabilities.

---

## Project Motivation & Scope

**Q1. What is SympAkin?**  
An offline, multilingual, Akinator-inspired adaptive medical symptom assessment research platform combining Bayesian EIG reasoning, local medical NLP, 3D anatomy, and a digital human doctor.

**Q2. Why did you make SympAkin 100% offline?**  
To eliminate patient data transmission to external cloud APIs and ensure reproducible local research execution on loopback 127.0.0.1.

**Q3. Is SympAkin a medical device or clinically validated?**  
No. It is a controlled research prototype. Clinical gates GATE_57, GATE_58, and GATE_59 remain open.

**Q4. Why the name SympAkin?**  
It combines 'Symptom' and 'Akinator', reflecting adaptive information-gain questioning to narrow down candidate conditions.

**Q5. What are the 5 final deliverables of V9.1?**  
Standalone portable application, clean developer source package, academic submission package, professional portfolio package, and verified historical archive.

## Literature Review & Research Gap

**Q6. What is DDXPlus?**  
A large-scale synthetic differential diagnosis dataset (Fansi Tchango et al., 2022) covering 49 pathologies and structured evidences.

**Q7. Why not use a cloud LLM like GPT-4 for symptom checking?**  
Cloud LLMs violate the offline privacy constraint, introduce non-deterministic hallucinations, and lack calibrated EIG transparency.

**Q8. What is the main research gap SympAkin addresses?**  
The engineering integration of offline EIG reasoning, confirmation-first NLP/3D proposals, multilingual Indic support, and strict license/security auditing.

**Q9. How does SympAkin differ from Ada or Babylon?**  
Those are proprietary cloud clinical products; SympAkin is an open-architecture, offline research framework with explicit confirmation gates and zero cloud telemetry.

**Q10. What is NegEx and how does it relate to SympAkin?**  
Chapman et al. (2001) introduced rule-based clinical negation detection, which inspired SympAkin's assertion/negation filtering before proposal staging.

## Datasets, Licensing & Leakage Prevention

**Q11. How many dataset entries were audited in the registry?**  
147 historical dataset registry entries: 111 excluded from distribution, 35 research-distributable with attribution, and 1 DDXPlus-derived frozen-model-only entry.

**Q12. How did you prevent train-test data leakage?**  
By using hash-isolated frozen splits (V2_FROZEN_2026_12_24): 923,032 train-fit rows, 102,570 calibration rows, and 134,529 locked test rows.

**Q13. Why is eSpeak-NG excluded from Edition A?**  
eSpeak-NG and phonemizer carry GPL-3.0 obligations; Edition A excludes them and documents this in GPL_SOURCE_OFFER.txt.

**Q14. What licenses govern the 3D anatomy assets?**  
BodyParts3D (DBCLS) is CC-BY-SA-2.1-JP and MakeHuman surface meshes are CC0-1.0.

**Q15. What license covers original SympAkin code?**  
MIT License, while third-party models, datasets, and assets retain their respective licenses.

## Bayesian Reasoning & Expected Information Gain

**Q16. Which probabilistic model does SympAkin use?**  
Log-space Bernoulli Naive Bayes with Laplace smoothing (alpha=1.0) and temperature scaling (T=1.0073).

**Q17. Why compute in log-space?**  
To prevent floating-point underflow when multiplying likelihoods across hundreds of evidence tokens.

**Q18. What does temperature scaling T=1.0073 achieve?**  
It calibrates posterior probabilities, reducing 15-bin ECE on validation from 0.00040 to 0.00038 without altering Top-1 argmax.

**Q19. How is Expected Information Gain (EIG) defined?**  
EIG(q|E) = H(D|E) - E_v[H(D|E, q=v)], measuring the expected reduction in Shannon entropy of the disease posterior.

**Q20. How are unknown or unconfirmed evidences handled?**  
They are omitted from the Naive Bayes likelihood sum rather than treated as absent.

**Q21. What is the difference between explicit negative evidence and missing evidence?**  
Explicit negative evidence contributes log(1 - P(e=1|D_k)), actively ruling out conditions; missing evidence contributes 0.

**Q22. What accuracy did V3.1 achieve on DDXPlus?**  
99.602% full-information Top-1 and 97.30% adaptive Top-1 on 134,529 locked test cases.

**Q23. Why are DDXPlus probabilities not clinical probabilities?**  
DDXPlus is a synthetic Canadian benchmark; its priors do not represent real-world epidemiology.

**Q24. How do you ensure frozen V3.1 weights were not altered?**  
By verifying SHA-256 hash bed9633e70e3895b4f1917de858e113ac62dffb73d391f25713f8d3e8d771462 before and after cleanup.

**Q25. What is the difference between the Knowledge Graph and the Bayesian engine?**  
The 226,782-node Knowledge Graph provides association relevance rankings that are strictly isolated from Bayesian posteriors.

## NLP, Negation & Multilingual Processing

**Q26. What NLP models are used in SympAkin?**  
BiomedBERT for biomedical NER, BGE embeddings for semantic retrieval across 3,647 canonical concepts, and assertion/negation rules.

**Q27. Why is confirmation-first architecture critical?**  
NLP models can misclassify negation, uncertainty, or historical/family symptoms; requiring explicit user CONFIRM/CORRECT/REJECT prevents silent corruption.

**Q28. How does SympAkin handle Hindi and Marathi?**  
Typed Devanagari and restricted Romanized inputs are processed via offline IndicTrans2 and Aksharantar transliteration.

**Q29. What are the documented limitations of multilingual mode?**  
Romanized transliteration is heuristic on informal spellings, and IndicTrans2 translations lack licensed clinician review.

**Q30. How are emergency red flags handled?**  
Dedicated RF_* safety rules trigger immediate escalation notices and pause adaptive questioning; 4 rules await clinician review (GATE_58).

## Speech Intelligence (ASR & TTS)

**Q31. Which offline ASR model is used?**  
Whisper Large V3 Turbo, achieving 5.04% WER on the locked English benchmark.

**Q32. Why are Hindi and Marathi ASR disabled by default?**  
They are restricted experimental capabilities; the backend enforces HTTP 403 VOICE_LANGUAGE_RESTRICTED and provides typed fallback.

**Q33. Is ASR output committed automatically?**  
No. Transcription is displayed in an editable review box and must be explicitly submitted as Pending Proposals.

**Q34. Which offline TTS engines are used?**  
Kokoro-82M ONNX for English and Hindi, and quantized Marathi Bol Q8 ONNX (6 intra-op threads) for Marathi.

**Q35. What does MODEL_DERIVED_DURATION mean in TTS?**  
It honestly indicates that lip-sync/audio timing is approximate and not independently measured for phoneme-level accuracy.

## 3D Digital Human & Interactive Anatomy

**Q36. How is the 3D digital doctor animated?**  
A 163-bone rigged character driven by a deterministic state machine (BOOTING, IDLE, LISTENING, THINKING, NOTE_TAKING, SPEAKING, SAFETY_ALERT).

**Q37. What happens on low-end hardware without WebGL?**  
SympAkin automatically or manually switches to 2D_FALLBACK mode with an accessible 2D region list.

**Q38. How many anatomical regions are supported?**  
66 patient-perspective regions across Skin Surface, Skeletal, Muscular, and Major Organ layers.

**Q39. Why is patient-perspective left/right important?**  
In clinical anatomy, viewer's left corresponds to the patient's right; labeling this prevents laterality errors.

**Q40. Can clicking the 3D body map bypass evidence confirmation?**  
No. Body map selections only generate Pending Proposals requiring explicit confirmation.

## System Architecture, Security & Packaging

**Q41. How is session state persisted?**  
Locally in SQLite WAL mode under SYMPAKIN_DATA_DIR, separate from immutable application source.

**Q42. How are Pending Proposals protected against tampering?**  
Proposals are HMAC-signed and validated alongside X-Session-Token and expected_revision (409 on stale revision).

**Q43. What rate limit is enforced?**  
120 requests per minute on the FastAPI backend.

**Q44. How did you verify zero external network egress?**  
Via OS-level netstat process audits during independent two-path relocation runs (0 external connections).

**Q45. Why is the Windows EXE installer gate BLOCKED?**  
Inno Setup/NSIS/WiX toolchains are absent and WDAC blocks unsigned installers; a verified portable ZIP + Start-SympAkin.bat is delivered instead.

## Testing, Performance & Clinical Blockers

**Q46. How many tests passed post-cleanup in V9.1?**  
167/167 Python tests across 5 JUnit suites and 41/41 frontend Vitest unit tests, plus TypeScript and eslint src checks.

**Q47. Why were V8.0 and V9.0 historical failures preserved?**  
For scientific honesty: V8.0 sustained workload failure and V9.0 15879s sleep-interrupted workload are documented rather than rewritten.

**Q48. What are GATE_57, GATE_58, and GATE_59?**  
External clinical blockers: 0/750 clinician NLP reviews, 4 red-flag rules awaiting clinician sign-off, and no prospective clinical evaluation.

**Q49. What is the purpose of Start-SympAkin.bat?**  
Portable one-click launcher that resolves SYMPAKIN_ROOT, checks port conflicts (exit 2), starts Uvicorn on 127.0.0.1, and opens the browser.

**Q50. What future work is needed before any clinical pilot?**  
Closing GATE_57–59 with licensed clinicians, prospective IRB-approved evaluation, and native-speaker Hindi/Marathi clinical validation.

## Additional Cross-Questions & Deep Dives

**Q51. Cross-Question: What happens if a user enters 'no chest pain'?**  
Assertion/negation rules stage an ABSENT proposal; once confirmed, log(1 - P(e=1|D_k)) is applied.

**Q52. Cross-Question: What if a user clicks Confirm twice with stale revision?**  
The backend rejects the stale expected_revision with HTTP 409 Conflict.

**Q53. Cross-Question: Can a user delete their local session?**  
Yes, via DELETE /api/v1/conversation/{id} or the 'Delete Local Session' button in Summary.

**Q54. Cross-Question: Where is the HMAC key stored?**  
In SYMPAKIN_DATA_DIR/sessions/.sympakin_proposal_hmac.key, outside immutable source.

**Q55. Cross-Question: How does portable path resolution work?**  
SYMPAKIN_ROOT and SYMPAKIN_DATA_DIR env vars, falling back to relative resolution from launcher.

**Q56. Cross-Question: Why separate .venv, .venv_nlp, and .venv_voice?**  
CUDA PyTorch versions, Whisper/Kokoro dependencies, and WDAC constraints require isolated environments.

**Q57. Cross-Question: What is the difference between Top-1 full-info and adaptive Top-1?**  
Full-info observes all DDXPlus evidences; adaptive Top-1 uses only EIG-selected questions.

**Q58. Cross-Question: Why not quantize the Bayesian weights?**  
They are already compact NumPy arrays (~few MB) and frozen; quantizing would alter calibrated probabilities.

**Q59. Cross-Question: What is the size of the Knowledge Graph?**  
226,782 nodes and 1,121,757 edges across 13,079 association candidates.

**Q60. Cross-Question: How do you prevent KG scores from biasing Bayes?**  
They are computed by separate endpoints/structures and never multiplied into Bayesian posteriors.

**Q61. Cross-Question: What happens if port 8000 is already in use?**  
launch_sympakin.py detects the conflict and exits with code 2 (or uses --auto-port when requested).

**Q62. Cross-Question: Why was ffmpeg blocked during demo recording?**  
Windows Defender Application Control (WDAC) blocks unsigned ffmpeg.exe; continuous WebM was preserved.

**Q63. Cross-Question: How many screenshots are in the canonical collection?**  
13 canonical screenshots covering Reception, Consultation, Doctor, Confirmation, EIG, Anatomy, Voice, HI, MR, Summary, Mobile, and System Status.

**Q64. Cross-Question: What WCAG target did you audit against?**  
WCAG 2.2 AA baseline via automated DOM/keyboard checks and Vitest, with manual screen-reader review documented as remaining.

**Q65. Cross-Question: What is the cold vs warm startup time?**  
Measured at 15,168 ms cold startup and 33,579 ms warm/full-browser check in V9.1 qualification.

**Q66. Cross-Question: How is VRAM managed on an 8 GB RTX 5050 Laptop GPU?**  
Quality tiers (AUTO/HIGH/BALANCED/LOW/2D_FALLBACK) and separate worker processes keep VRAM bounded.

**Q67. Cross-Question: What is the Marathi TTS optimization?**  
INT8/Q8 quantization (Marathi Bol Q8) with 6 ONNX intra-op threads and 1 inter-op thread.

**Q68. Cross-Question: What happens if a model file is missing or corrupted?**  
Health/readiness reports degraded status cleanly without silently falling back to any cloud API.

**Q69. Cross-Question: How much disk space was freed on S: drive during V9.1 cleanup?**  
3.128 GB actual S: drive space freed by deleting 1,054 verified duplicate/cache files after archiving 139 unique files.

**Q70. Cross-Question: Why does moving files to S:/SympAkin-Archive not free S: space?**  
Moving within the same NTFS volume only updates directory entries; space is freed only when verified duplicates/caches are deleted.

**Q71. Cross-Question: What is CycloneDX / SPDX SBOM?**  
A machine-readable Software Bill of Materials (FINAL_SBOM.json) listing packages, versions, licenses, and hashes.

**Q72. Cross-Question: Why not label the whole repo MIT?**  
Because third-party weights (Whisper, Kokoro, IndicTrans2) and assets (BodyParts3D CC-BY-SA-2.1-JP) have their own binding licenses.

**Q73. Cross-Question: What is the difference between Edition A and Edition C?**  
Edition A is the end-user portable research application; Edition C is the developer source package with tests and lockfiles.

**Q74. Cross-Question: How is idempotency handled on message submission?**  
Requests include expected_revision and idempotency checks to prevent duplicate evidence mutations.

**Q75. Cross-Question: What does 'abstain' mean in Bayesian reasoning?**  
When posterior entropy remains high or top probability is below threshold, the system avoids overconfident conclusions.

**Q76. Cross-Question: How are family-member symptoms handled?**  
NLP assertion rules distinguish patient vs family history so family history is not silently logged as active patient pathology.

**Q77. Cross-Question: How are durations and numerical values handled?**  
Extracted as structured proposal attributes and verified via numericalSafety.ts before submission.

**Q78. Cross-Question: What browser engines were used for E2E testing?**  
Chromium via Playwright with Vulkan/ANGLE WebGL flags for 3D rendering verification.

**Q79. Cross-Question: Why did V9.1 keep 42 canonical evidence deliverables?**  
To provide an auditable, non-redundant trace from raw tests and checksums to final freeze.

**Q80. Cross-Question: Can SympAkin run on a path with spaces and Unicode characters?**  
Yes, verified in RELOCATION_TEST_REPORT.json across two independent paths (689/689 checksums).

**Q81. Cross-Question: What is the default production rate limit?**  
120 requests per minute.

**Q82. Cross-Question: How do you verify no patient text leaks into diagnostics?**  
Diagnostics export (/api/v1/system/about) only outputs version, hardware profile, and subsystem readiness flags.

**Q83. Cross-Question: What is the role of BGE embeddings?**  
Dense semantic retrieval to map free-text symptom phrases to 3,647 canonical medical concepts.

**Q84. Cross-Question: What was the BiomedBERT NER micro-F1 in V4.0-E?**  
0.5981 micro-F1 on 745 evaluation documents, motivating the confirmation-first architecture.

**Q85. Cross-Question: What was the BGE semantic F1 on 8,658 pairs?**  
0.8595 F1 with 0.9166 Recall@50 on 3,647 canonical concepts.

**Q86. Cross-Question: Why is confirmation-first essential given 0.5981 NER F1?**  
Because imperfect NER cannot be trusted to auto-commit medical facts; human confirmation raises precision to user-verified levels.

**Q87. Cross-Question: How does the 3D doctor indicate speaking vs thinking?**  
Through DoctorStateMachine transitions synced with API loading and TTS playback states, without fake delays.

**Q88. Cross-Question: What is the Archive SHA-256 verification?**  
S:/SympAkin-Archive/ARCHIVE_SHA256SUMS.txt verifies every archived unique file.

**Q89. Cross-Question: What is the Project Freeze Manifest?**  
PROJECT_FREEZE_MANIFEST.json locks final source, model, data, and release hashes with zero V10.0 development.

**Q90. Cross-Question: Why is V10.0 not started?**  
Per project closure policy, V9.1.0 is the final frozen engineering release.

**Q91. Cross-Question: What is the single most important ethical rule of SympAkin?**  
Transparency: never present research outputs as clinical diagnosis or hide documented limitations.

**Q92. Cross-Question: How are invalid session tokens handled?**  
Rejected with HTTP 401/404 and zero session data leakage.

**Q93. Cross-Question: What happens if microphone permission is denied?**  
VoiceControlsPanel surfaces a clear error and keeps typed multilingual input fully operational.

**Q94. Cross-Question: How does the system handle oversized request bodies?**  
FastAPI/Pydantic validation rejects oversized or malformed payloads before processing.

**Q95. Cross-Question: What is the difference between Engineering Gates and Clinical Gates?**  
60 Engineering Gates verify software, security, packaging, and benchmarks; 3 Clinical Gates require licensed human clinicians.

**Q96. Cross-Question: What is your personal contribution vs third-party models?**  
Original architecture, FastAPI backend, confirmation-first HMAC engine, EIG pipeline, React/Three.js UI, multilingual/voice integration, and verification suites; third-party weights (DDXPlus, BiomedBERT, BGE, Whisper, Kokoro, IndicTrans2, BodyParts3D) are attributed.

**Q97. Cross-Question: How would you deploy SympAkin in a clinic?**  
It cannot be deployed clinically until GATE_57-59, prospective clinical trials, and regulatory medical-device approvals are completed.

**Q98. Cross-Question: What is the final release classification?**  
FINAL CONTROLLED PORTABLE RESEARCH RELEASE — INSTALLER BLOCKED (assuming all 59 non-installer engineering gates pass).

**Q99. Cross-Question: What did you learn from the V8.0 sustained workload failure?**  
That continuous non-sleeping hardware runs and memory/SQLite monitoring are essential to catch long-run stability issues.

**Q100. Cross-Question: How can an evaluator reproduce your results?**  
Using SympAkin-9.1.0-Developer-Source.zip, the pinned lockfiles, frozen V2/V3.1 hashes, and the documented pytest/vitest commands.

**Q101. Cross-Question: What is the purpose of CITATION.cff?**  
Provides standardized academic citation metadata for the repository.

**Q102. Cross-Question: Why use SQLite WAL mode?**  
Write-Ahead Logging supports concurrent reads during API requests while maintaining local ACID durability.

**Q103. Cross-Question: What is the role of Pydantic schemas in the backend?**  
Strict request/response validation and error sanitization.

**Q104. Cross-Question: How does the frontend ensure safe rendering of medical disclaimers?**  
Persistent top banner, reception card, summary disclosure, and system status metadata.

**Q105. Cross-Question: What is the final takeaway of SympAkin V9.1?**  
A rigorous, honest, offline-first research platform proving that privacy-preserving, confirmation-first adaptive symptom assessment is engineering-feasible.
