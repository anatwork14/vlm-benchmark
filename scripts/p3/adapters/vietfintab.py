"""VietFinTab (VietFinTabGroup/VietFinTab, CC-BY-NC-4.0 per card). Table images from 13 issuers'
financial reports. Structure XML for all tables; text+bbox OCR JSON for 1,000. No QA, no KIE.
Only nested paths images/<ISSUER>/<id>.jpg are used (flat paths duplicate IDs)."""
from __future__ import annotations

import json
from pathlib import Path

from .base import Adapter, ocr_region


class VietFinTab(Adapter):
    name = "VietFinTab"

    def items(self):
        root = Path(self.raw_root)
        meta = {}
        mp = root / "metadata.jsonl"
        if mp.exists():
            for line in mp.read_text(encoding="utf8").splitlines():
                if line.strip():
                    m = json.loads(line)
                    meta[m["id"]] = m
        n = 0
        for img in sorted((root / "images").glob("*/*.jpg")):
            stem, issuer = img.stem, img.parent.name
            parts = stem.split("_")
            report = "_".join(parts[:-1])  # e.g. EVF_CN_2023 / FPT_Q1_2023
            ocr_path = root / "contents" / issuer / (stem + ".json")
            ocr = None
            if ocr_path.exists():
                raw = json.loads(ocr_path.read_text(encoding="utf8"))
                regs = [ocr_region(o["text"], bbox=o["bbox"], lang="vi") for o in raw.get("ocr", [])]
                if regs:
                    ocr = {"regions": regs, "raw": raw}
            yield {
                "doc": {"source_dataset": "VietFinTab", "source_revision": root.name,
                        "original_source_id": f"{issuer}/{stem}", "upstream_source_id": f"vietfin-report:{report}",
                        "original_split": "unspecified", "domain": "tables", "language": "vi",
                        "language_verification": "source_stated",
                        "document_family_id": f"vietfintab:{report}", "page_label": stem,
                        "diversity_key": f"vietfintab:{issuer}", "license_status_hint": "non_commercial_research",
                        "meta": meta.get(stem)},
                "image_bytes": img.read_bytes(), "image_ext": "jpg", "ocr": ocr, "kie": None, "qa": [],
            }
            n += 1
            if self.limit and n >= self.limit:
                return
ADAPTER = VietFinTab
