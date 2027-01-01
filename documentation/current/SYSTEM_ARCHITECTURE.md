# System Architecture

The browser loads the compiled React application from FastAPI. The conversation service resolves text using the active terminology profile and stages signed evidence proposals in the session database. The user confirms or rejects a proposal. The reasoning service updates the log posterior and the question policy evaluates expected information gain. Separate local workers supply optional speech or neural text inference. The portable-core marker selects curated terminology and omits optional graph enrichment.

```mermaid
flowchart TD
  UI[React and Three.js] --> API[FastAPI on loopback]
  API --> C[Conversation and safety screening]
  C --> NLP[Local NLP and optional workers]
  C --> P[Pending proposals in SQLite]
  P -->|User confirms| B[Bayesian inference]
  B --> Q[Expected information gain]
  Q --> UI
  C -->|Urgent cue| UI
```
