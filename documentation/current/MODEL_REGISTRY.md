# Model Registry

The [weights inventory](../../releases/9.1.1rc1/evidence/FINAL_MODEL_REGISTRY.json) records paths, sizes and digests of discovered model files. The canonical Bayesian weights and metadata are separately verified against the protected manifest. The core embeds those weights. Speech and auxiliary models are separate local configurations. Identical weights in snapshots help reproduce earlier studies and should not be deleted solely on the basis of a duplicate hash.
