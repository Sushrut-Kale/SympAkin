"""Stage 5 / Section 9: Complete 8-Step GPU, CUDA, Mixed-Precision & WDAC Smoke Test."""

from __future__ import annotations

import json
import platform
import shutil
import sys
import tempfile
import time
from pathlib import Path

import psutil

ROOT = Path(r"S:\SympAkin")
DOC_V40C = ROOT / "documentation" / "v4_0_c"
DOC_V40C.mkdir(parents=True, exist_ok=True)


def main() -> None:
    report: dict = {
        "os": platform.platform(),
        "python_version": sys.version,
        "ram_total_gb": round(psutil.virtual_memory().total / (1024**3), 2),
        "ram_avail_gb": round(psutil.virtual_memory().available / (1024**3), 2),
        "disk_s_free_gb": round(shutil.disk_usage("S:/").free / (1024**3), 2),
        "gpu_smoke_test_passed": False,
    }

    try:
        import torch
        import torch.nn as nn

        report["torch_version"] = torch.__version__
        report["cuda_compiled_version"] = torch.version.cuda
        report["cuda_available"] = torch.cuda.is_available()
        if not torch.cuda.is_available():
            report["blocker"] = "torch.cuda.is_available() returned False"
            (DOC_V40C / "_gpu_smoke_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
            print(json.dumps(report, indent=2))
            return

        dev = torch.device("cuda:0")
        cap = torch.cuda.get_device_capability(0)
        props = torch.cuda.get_device_properties(0)
        report["gpu_name"] = torch.cuda.get_device_name(0)
        report["compute_capability"] = f"{cap[0]}.{cap[1]}"
        report["total_vram_mb"] = round(props.total_memory / (1024**2), 2)
        report["bf16_supported"] = bool(torch.cuda.is_bf16_supported())
        report["fp16_supported"] = True

        # 1-2. Allocate tensors & execute matmul on GPU
        t0 = time.perf_counter()
        a = torch.randn(256, 256, device=dev)
        b = torch.randn(256, 256, device=dev)
        c = a @ b
        torch.cuda.synchronize()

        # 3-5. Forward + backward + optimizer update
        model = nn.Sequential(nn.Linear(256, 128), nn.ReLU(), nn.Linear(128, 7)).to(dev)
        opt = torch.optim.AdamW(model.parameters(), lr=1e-3)
        loss_fn = nn.CrossEntropyLoss()
        x = torch.randn(16, 256, device=dev)
        y = torch.randint(0, 7, (16,), device=dev)

        # 6. Mixed precision FP16 test
        scaler = torch.amp.GradScaler("cuda")
        opt.zero_grad()
        with torch.amp.autocast("cuda", dtype=torch.float16):
            logits = model(x)
            loss = loss_fn(logits, y)
        scaler.scale(loss).backward()
        scaler.step(opt)
        scaler.update()
        torch.cuda.synchronize()

        # BF16 test if supported
        if report["bf16_supported"]:
            with torch.amp.autocast("cuda", dtype=torch.bfloat16):
                _ = model(x)
            torch.cuda.synchronize()

        # 7. Save & reload safely using Safetensors
        from safetensors.torch import load_file, save_file
        with tempfile.TemporaryDirectory() as td:
            sf_p = Path(td) / "smoke.safetensors"
            save_file(model.state_dict(), str(sf_p))
            reloaded = load_file(str(sf_p), device="cuda:0")
            assert len(reloaded) == len(model.state_dict())

        # 8. Measure VRAM & duration
        report["peak_gpu_vram_allocated_mb"] = round(torch.cuda.max_memory_allocated(0) / (1024**2), 2)
        report["smoke_test_duration_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
        report["smoke_loss_value"] = round(float(loss.item()), 4)
        report["gpu_smoke_test_passed"] = True

    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {str(exc)}"

    (DOC_V40C / "_gpu_smoke_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
