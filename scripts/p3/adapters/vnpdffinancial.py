"""kiethuynhanh/vnpdf-financial-reports-dataset (MIT per card): 401 Vietnamese bank-report pages + page text.
Text extraction method is undocumented => transcript provenance UNKNOWN and state ``unverified``.
Family = report_id (pages of one report stay together)."""
from __future__ import annotations

from pathlib import Path

import pyarrow.parquet as pq

from .base import Adapter


class VnPDFFinancial(Adapter):
    name = "VnPDFFinancial"

    def items(self):
        n = 0
        for f in sorted(Path(self.raw_root).glob("data/*.parquet")):
            for batch in pq.ParquetFile(f).iter_batches(batch_size=8):
                for r in batch.to_pylist():
                    img = r["image"]
                    raw = img["bytes"] if isinstance(img, dict) else img
                    bank = r["custom_id"].split("/")[0]
                    yield {"doc": {"source_dataset": "VnPDFFinancial", "source_revision": Path(self.raw_root).name,
                                   "original_source_id": r["custom_id"], "upstream_source_id": "vn-report:" + r["report_id"],
                                   "original_split": "unspecified", "domain": "financial_documents", "language": "vi",
                                   "language_verification": "source_stated", "document_family_id": "vnpdf:" + r["report_id"],
                                   "page_label": f"p{r['page_number']}", "diversity_key": "vnpdf-bank:" + bank,
                                   "license_status_hint": "permitted_research"},
                           "image_bytes": raw, "image_ext": "png" if raw[:4] == b"\x89PNG" else "jpg",
                           "ocr": {"transcript": r["text"], "regions": [], "provenance": "UNKNOWN", "state": "unverified"},
                           "kie": None, "qa": []}
                    n += 1
                    if self.limit and n >= self.limit:
                        return


ADAPTER = VnPDFFinancial
