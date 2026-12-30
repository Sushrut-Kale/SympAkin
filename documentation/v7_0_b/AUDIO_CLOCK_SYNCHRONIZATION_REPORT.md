# Audio-Clock Synchronization Report

`VoicePlaybackBar.tsx` drives `requestAnimationFrame` strictly from `HTMLAudioElement.currentTime` (never `setTimeout` or independent wall-clock timers).
- **Pause:** Cancels rAF and freezes `activeCoarticulated` at exact paused `currentTime`.
- **Resume:** Restarts rAF from `audio.currentTime`.
- **Stop / Safety Escalation / Mute:** Cuts audio immediately, revokes object URL, notifies backend `/voice/cancel`, closes jaw smoothly toward silence.
- **Speed scaling:** Scales `audio.playbackRate` relative to `synthesizedRateRef` so live rate changes stay synchronized.
- **Cumulative drift:** `0.0 ms` architectural guarantee from single clock source.
