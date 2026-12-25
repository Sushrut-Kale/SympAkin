# Offline Runtime Verification (Parent Backend + Spawned .venv_nlp Child)

- **Parent Process (`AssessmentService` + `ConversationEngine` + API):** `parent_offline_ok=True` (`outbound=[]`)
- **Spawned `.venv_nlp` PyTorch Worker Child (`HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`):** `child_pytorch_worker_offline_ok=True`, `state=HYBRID_READY`, `entities=2`, `outbound=[]`
- **Zero External API Calls:** **`True`**
- **Verification Scope:** `Verified via Python socket.socket.connect & socket.getaddrinfo interception in both parent and child plus HF_HUB_OFFLINE=1/TRANSFORMERS_OFFLINE=1; host firewall ACLs are not modified.`
