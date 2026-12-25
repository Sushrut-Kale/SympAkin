# Optional Local Generative Model Decision
**Decision: Do NOT add a local LLM in V4.1 (`enable_local_generative_model: false`).**
Deterministic grounded templates satisfy all clinical safety/grounding constraints while keeping combined process-tree RAM (`2454.0 MB`) and GPU VRAM (`1056.79 MB` allocated on 8 GB RTX 5050) dedicated to the existing 4 transformer models.
