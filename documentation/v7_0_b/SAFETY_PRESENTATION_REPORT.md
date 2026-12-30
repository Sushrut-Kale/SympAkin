# Safety Presentation Report

- Priority 1 safety escalation (`safety_status.escalation_required === true`) immediately halts active audio synthesis/playback via `VoicePlaybackBar` `useEffect`, cancels pending backend worker jobs, transitions `DoctorCharacter` to `CONCERNED` clip (`gazeTarget: "PATIENT"`), and displays the independent high-contrast HTML `SafetyAlertBanner` (`data-testid="safety-escalation-banner"`).
- **Clinical boundary preserved:** Four emergency red-flag rules remain `BLOCKED` pending licensed clinician review (`GATE_58`).
