# Multilingual Safety Report

Fixed critical airway-negation bug where `'सांस नहीं ले पा रहा'` / `'श्वास घेता येत नाही'` could be suppressed by internal negation words. Safety alerts interrupt TTS immediately, localize in EN/HI/MR, and work in 2D accessible mode. Four rules remain `BLOCKED` pending clinician review (`GATE_58`).
