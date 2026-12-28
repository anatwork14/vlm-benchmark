"""SROIE (ICDAR 2019 Task 1/3 receipts) via the pinned HF mirror jsdnrs/ICDAR2019-SROIE.
OCR: line-level text+bbox (source native). KIE: company/date/address/total (header only, no field->box links).
Licence: mirror card says CC-BY-4.0; official competition terms were NOT verifiable (TLS failure on RRC portal)
=> licence stays needs_review. Receipts are Malaysian (English/Malay): language is flagged unverified."""
from __future__ import annotations

import re
from pathlib import Path

import pyarrow.parquet as pq

from .base import Adapter, ocr_region


class SROIE(Adapter):
    name = "SROIE"

    def items(self):
        n = 0
        for f in sorted(Path(self.raw_root).glob("data/*.parquet")):
            split = "train" if f.name.startswith("train") else "test"
            pf = pq.ParquetFile(f)
            for batch in pf.iter_batches(batch_size=16):
                for r in batch.to_pylist():
                    w, h = r["image_size"]["width"], r["image_size"]["height"]
                    regs = []
                    for t, b in zip(r["words"], r["bboxes"]):
                        if b[0] < b[2] <= w and b[1] < b[3] <= h and t.strip():
                            regs.append(ocr_region(t, bbox=b, lang="unknown", rtype="line"))
                    ent = r["entities"]
                    fields = [{"field_name": k, "value_original": ent[k], "field_type": "string", "entity_id": f"{r['key']}:{k}",
                               "evidence_status": "none", "canonical_value": None}
                              for k in ("company", "date", "address", "total") if ent.get(k)]
                    comp = re.sub(r"[^a-z0-9]+", " ", (ent.get("company") or "").lower()).strip()
                    yield {
                        "doc": {"source_dataset": "SROIE", "source_revision": Path(self.raw_root).name,
                                "original_source_id": r["key"], "upstream_source_id": "sroie:" + r["key"],
                                "original_split": split, "domain": "receipts_invoices", "language": "en",
                                "language_verification": "unverified", "document_family_id": "sroie:" + r["key"],
                                "page_label": "p1", "diversity_key": "sroie-merchant:" + (comp or r["key"]),
                                "license_status_hint": "needs_review"},
                        "image_bytes": r["image"]["bytes"], "image_ext": "jpg",
                        "ocr": {"regions": regs, "raw": None} if regs else None,
                        "kie": {"source_native_schema": "sroie_header_v1", "fields": fields, "raw": ent} if fields else None,
                        "qa": [],
                    }
                    n += 1
                    if self.limit and n >= self.limit:
                        return


ADAPTER = SROIE
