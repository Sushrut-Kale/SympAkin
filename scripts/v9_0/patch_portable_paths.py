"""Replace hardcoded S:/SympAkin ROOT constants in runtime modules with SYMPAKIN_ROOT / relative resolution."""

from __future__ import annotations

import py_compile
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

TARGETS = [
    ("backend/app/anatomy/registry.py", 3),
    ("backend/app/knowledge_graph/retriever.py", 3),
    ("backend/app/reasoning/artifact_loader.py", 3),
    ("backend/app/reasoning/capability_registry.py", 3),
    ("backend/app/reasoning/configuration.py", 3),
    ("backend/app/reasoning/disease_identity.py", 3),
    ("backend/app/reasoning/evidence_dependency_graph.py", 3),
    ("backend/app/reasoning/evidence_projection.py", 3),
    ("backend/app/reasoning/knowledge_graph_adapter.py", 3),
    ("backend/app/reasoning/probabilistic_adapter.py", 3),
    ("backend/app/services/assessment_service.py", 3),
    ("backend/app/terminology/resolver.py", 3),
    ("nlp/core/configuration.py", 2),
    ("nlp/conversation/conversation_engine.py", 2),
    ("nlp/entity_recognition/trie_matcher.py", 2),
    ("nlp/cli.py", 1),
    ("nlp/conversation/cli.py", 2),
]

PATTERN = re.compile(r"""^ROOT\s*=\s*Path\([rR]?["']S:[/\\]+SympAkin["']\)""", re.MULTILINE)


def main() -> None:
    updated = []
    for rel, up in TARGETS:
        p = ROOT / rel
        txt = p.read_text(encoding="utf-8")
        repl = f'import os as _os_root\nROOT = Path(_os_root.environ.get("SYMPAKIN_ROOT", Path(__file__).resolve().parents[{up}])).resolve()'
        new_txt, n = PATTERN.subn(repl, txt, count=1)
        if n:
            p.write_text(new_txt, encoding="utf-8")
            py_compile.compile(str(p), doraise=True)
            updated.append(rel)
        else:
            print(f"SKIPPED (no match): {rel}")
    print(f"UPDATED {len(updated)}/{len(TARGETS)} files")


if __name__ == "__main__":
    main()
