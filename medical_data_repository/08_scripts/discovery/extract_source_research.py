"""Extract full text and embedded hyperlinks from input research PDF and document source inventory."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pymupdf

REPO_ROOT = Path(r"S:\SympAkin\medical_data_repository")
PDF_PATH = REPO_ROOT / "00_source_research" / "original_reports" / "Medical datasets for adaptive symptom assessment.pdf"
TEXT_OUT = REPO_ROOT / "00_source_research" / "extracted_text" / "medical_datasets_for_adaptive_symptom_assessment.txt"
LINKS_JSON_OUT = REPO_ROOT / "00_source_research" / "source_references" / "pdf_hyperlinks.json"
LINKS_CSV_OUT = REPO_ROOT / "00_source_research" / "source_references" / "pdf_hyperlinks.csv"


def extract_pdf() -> None:
    doc = pymupdf.open(PDF_PATH)
    pages_text: list[str] = []
    links: list[dict[str, object]] = []

    for page_num, page in enumerate(doc, start=1):
        text = page.get_text("text")
        pages_text.append(f"=== PAGE {page_num} ===\n{text.strip()}\n")
        for link in page.get_links():
            uri = link.get("uri")
            if uri:
                rect = pymupdf.Rect(link["from"])
                anchor = page.get_text("text", clip=rect).strip().replace("\n", " ")
                links.append(
                    {
                        "page": page_num,
                        "anchor_text": anchor,
                        "uri": uri,
                    }
                )

    TEXT_OUT.write_text("\n".join(pages_text), encoding="utf-8")
    LINKS_JSON_OUT.write_text(json.dumps(links, indent=2, ensure_ascii=False), encoding="utf-8")

    with LINKS_CSV_OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["page", "anchor_text", "uri"])
        writer.writeheader()
        writer.writerows(links)

    print(f"Extracted {len(doc)} pages and {len(links)} hyperlinks.")


if __name__ == "__main__":
    extract_pdf()
