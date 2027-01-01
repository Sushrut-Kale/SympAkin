# SympAkin consultation walkthrough

[Watch the local browser recording](consultation.webm) · [Sixteen application screenshots](screenshots/) · [Original reception and consultation](before/)

## Case study

A synthetic patient says “I have fever but no cough.” The interface places each extracted observation in a review queue. The user rejects the cough proposal and confirms fever. The question scheduler uses the confirmed ledger. The walkthrough then records uncertainty, pause and resume, language selection, anatomy layers, summary and deletion.

The work addressed a specific mismatch between the interface and an older API entry point. The older path could commit its closest text match immediately. Both entry points now stage evidence for review. A separate correction repaired the interpretation of negation within short phrases. The comparison is reproducible using the seven opening cases in the [engineering evidence](../evidence/core-cases.json).

```mermaid
flowchart LR
  Text[Typed history] --> Review[Review proposals]
  Map[Body map] --> Review
  Review -->|Confirm| Ledger[Evidence ledger]
  Ledger --> Rank[Bayesian inference]
  Rank --> EIG[Next question]
  EIG --> Text
```

The display uses real local 3D assets. The voice-control image shows the available controls. The recording demonstrates typed input and contains no patient data. The local research checkout supplies additional capabilities whose verification is recorded separately. [Release decision](../evidence/FINAL_PROJECT_REPORT.md)
