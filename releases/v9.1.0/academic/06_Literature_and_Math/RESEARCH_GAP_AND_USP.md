# SympAkin V9.1.0 — Research Gap & Unique Selling Proposition (USP)

## Identified Research Gaps
1. **Cloud Dependency & Privacy Exposure:** Most conversational symptom checkers rely on external LLM, ASR, or TTS APIs, transmitting sensitive symptom descriptions off-device.
2. **Unconfirmed NLP Commitments:** End-to-end LLM pipelines often silently treat extracted or hallucinated symptoms as ground truth without explicit user verification.
3. **Opaque Questioning & Unisolated Scores:** Many systems neither expose information-theoretic question selection (EIG) nor separate heuristic knowledge-graph associations from calibrated probabilistic posteriors.
4. **Fragmented Multilingual & Multimodal Access:** Offline support combining English, Hindi, and Marathi text, local speech, 3D anatomy, and a 2D-fallback digital human in one reproducible package is rarely engineered with explicit license/audit boundaries.

## SympAkin Engineering Contributions
- **Integrated Offline Architecture:** Full loopback-only (`127.0.0.1`) execution with OS-level zero-egress verification.
- **Confirmation-First Evidence Gate:** HMAC-signed `Pending Proposals` ensure zero unconfirmed evidence ever enters the Bayesian state.
- **Honest Capability & License Boundaries:** Explicit separation of research-qualified English ASR, restricted HI/MR ASR, GPL-3.0-free Edition A, and open clinical blockers (`GATE_57`–`GATE_59`).
