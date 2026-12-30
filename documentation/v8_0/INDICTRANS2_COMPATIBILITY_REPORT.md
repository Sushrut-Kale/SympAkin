# IndicTrans2 Compatibility Report

- Root cause of V7.1 `AttributeError: '_tie_or_clone_weights'` & FP32 NaN logits: `config.json` targets **`transformers==4.47.1`** (`share_decoder_input_output_embed=True`), whereas `.venv_nlp` runs `transformers 5.27.1`.
- **Resolution:** Built isolated **`.venv_mt`** (`transformers==4.47.1`, `torch 2.16.0+cpu`), leaving `.venv_nlp` CUDA completely untouched.
- Verified live across all 8 EN↔HI/MR clinical probes (`100%` numeric & negation preservation, zero hallucinations).
