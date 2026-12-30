# Multilingual Alignment Report

Reassessed V7.0-B `MEASURED_EXACT` honestly: added `alignment_quality_label: MODEL_DERIVED_DURATION` and `independent_acoustic_validation: false` to reflect that ONNX duration tensors are model-derived estimates rather than independently verified acoustic boundaries. Preserved legacy enum for backward compatibility with V7.0-B regression assertions.
