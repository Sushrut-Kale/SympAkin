"""WDAC-safe pure-Python compatibility & offline runtime helpers.

Under Windows Defender Application Control (WDAC), unsigned third-party `.pyd`
extensions such as `regex._regex` may be blocked by OS policy. We NEVER bypass
or alter OS security controls; instead, when `import regex` is blocked by WDAC,
we bind `sys.modules["regex"]` to stdlib `re` so Hugging Face `transformers` and
Rust `tokenizers` operate cleanly. We also disable Hugging Face `hub_kernels`
dynamic downloads so 100% of training and inference uses native local PyTorch ops.
"""
from __future__ import annotations

import importlib
import os
import re
import sys
from typing import Any


def ensure_regex_compat() -> dict[str, Any]:
    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("DO_NOT_TRACK", "1")
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    os.environ.setdefault("USE_HUB_KERNELS", "NO")
    if "regex" in sys.modules:
        mod = sys.modules["regex"]
        return {
            "native_regex_loaded": mod is not re,
            "fallback_active": mod is re,
        }
    try:
        importlib.import_module("regex")
        return {"native_regex_loaded": True, "fallback_active": False}
    except ImportError as exc:
        if "_regex" in str(exc) or "Application Control" in str(exc):
            sys.modules["regex"] = re
            return {
                "native_regex_loaded": False,
                "fallback_active": True,
                "reason": str(exc),
            }
        raise


def disable_runtime_hub_kernels() -> None:
    """Prevent `transformers` 5.x from attempting runtime `kernels-community` downloads offline."""
    os.environ["USE_HUB_KERNELS"] = "NO"
    from transformers.utils import import_utils
    import_utils.is_kernels_available = lambda *args, **kwargs: False
    try:
        import transformers.modeling_utils as mu
        mu.is_kernels_available = lambda *args, **kwargs: False
        from transformers.integrations import hub_kernels as hk
        hk.is_kernels_available = lambda *args, **kwargs: False
        hk.kernelize = lambda model, *args, **kwargs: model
    except Exception:
        pass
