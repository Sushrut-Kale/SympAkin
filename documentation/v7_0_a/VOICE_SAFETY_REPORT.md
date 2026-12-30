# Voice Safety Integration Report
- Stage-A transcripts screen read-only against existing `SafetyScreener` (`safety_preview`), warning immediately without committing unconfirmed evidence. Submitted urgent chest-pain + sweating triggers `RF_ACUTE_CHEST_CARDIORESPIRATORY`, displays `safety-escalation-banner`, interrupts TTS, and holds `SAFETY_ALERT`. Preserves all 4 clinician-review flags.
