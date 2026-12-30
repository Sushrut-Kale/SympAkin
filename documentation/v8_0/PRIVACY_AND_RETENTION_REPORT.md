# Privacy and Retention Report

Raw patient text and audio are never written to backend audit logs; browser `localStorage` persists only language/UI preferences (no clinical transcripts); deleted sessions immediately return `401/403/404`.
