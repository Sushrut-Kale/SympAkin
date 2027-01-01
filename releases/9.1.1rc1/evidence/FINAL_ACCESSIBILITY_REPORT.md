# Accessibility verification report (9.1.1rc1)

Automated `axe-core` WCAG 2.0/2.1 AA audits executed on the rebuilt Windows core across 6 routes:

| Route | Rules passed | Violations | Incomplete |
| --- | ---: | ---: | ---: |
| `reception` | 21 | 0 | 0 |
| `consultation` | 28 | 0 | 2 |
| `body-map` | 22 | 0 | 1 |
| `summary` | 20 | 0 | 0 |
| `settings` | 21 | 0 | 0 |
| `privacy` | 19 | 0 | 0 |

Total automated violations after contrast and form-labeling repairs: **0**. Responsive checks verified **0 horizontal overflows** across 8 viewports (360–2560 CSS px) on reception, consultation, body map, and summary. Keyboard Tab probe recorded 12 sequential focus targets. Explicit 2D fallback (`2D_FALLBACK`) and reduced-motion preferences are supported. Manual screen-reader evaluation (NVDA/JAWS/VoiceOver) and full WCAG 2.2 AA certification remain outside automated evidence.
