"""CORD v2 (naver-clova-ix/cord-v2, CC-BY-4.0 per card). Indonesian receipts => language ``other``
(not counted toward the VI/EN quotas). OCR: word quads+text from valid_line. KIE: category-labelled lines
with source-native evidence quads. Raw ground_truth preserved in ocr/kie ``raw`` is NOT copied (kept in raw/)."""
from __future__ import annotations

import io
import json
from pathlib import Path

import pyarrow.parquet as pq
from PIL import Image

from .base import Adapter, ocr_region


def _box(quad, w, h):
    xs = [quad[f"x{i}"] for i in range(1, 5)]
    ys = [quad[f"y{i}"] for i in range(1, 5)]
    b = [min(xs), min(ys), max(xs), max(ys)]
    clamped = b[0] < 0 or b[1] < 0 or b[2] > w or b[3] > h
    b = [max(0, b[0]), max(0, b[1]), min(w, b[2]), min(h, b[3])]
    return b, clamped


class CORD(Adapter):
    name = "CORD"

    def items(self):
        n = 0
        for f in sorted(Path(self.raw_root).glob("data/*.parquet")):
            split = {"train": "train", "validation": "val", "test": "test"}[f.name.split("-")[0]]
            for batch in pq.ParquetFile(f).iter_batches(batch_size=8):
                for r in batch.to_pylist():
                    gt = json.loads(r["ground_truth"])
                    with Image.open(io.BytesIO(r["image"]["bytes"])) as im:
                        w, h = im.size
                    iid = gt["meta"]["image_id"]
                    sid = f"{split}-{f.name.split('-')[1]}-{iid}"
                    regs, fields = [], []
                    for gi, line in enumerate(gt.get("valid_line", [])):
                        boxes = []
                        for wd in line["words"]:
                            b, cl = _box(wd["quad"], w, h)
                            if b[0] < b[2] and b[1] < b[3] and wd["text"].strip():
                                g = ocr_region(wd["text"], bbox=b, lang="other", rtype="word")
                                if cl:
                                    g["coord_clamped"] = True
                                regs.append(g)
                                boxes.append(b)
                        if boxes:
                            ub = [min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)]
                            fields.append({"field_name": line["category"], "value_original": " ".join(x["text"] for x in line["words"]),
                                           "field_type": "string", "entity_id": f"{sid}:g{line['group_id']}:{gi}",
                                           "evidence_status": "source_native", "evidence_bbox": ub, "canonical_value": None})
                    yield {
                        "doc": {"source_dataset": "CORD", "source_revision": Path(self.raw_root).name,
                                "original_source_id": sid, "upstream_source_id": "cord:" + sid, "original_split": split,
                                "domain": "receipts_invoices", "language": "other", "language_verification": "unverified",
                                "document_family_id": "cord:" + sid, "page_label": "p1", "diversity_key": "cord:" + sid,
                                "license_status_hint": "permitted_research"},
                        "image_bytes": r["image"]["bytes"], "image_ext": "png" if r["image"]["bytes"][:4] == b"\x89PNG" else "jpg",
                        "ocr": {"regions": regs, "raw": None} if regs else None,
                        "kie": {"source_native_schema": "cord_v2_valid_line", "fields": fields, "raw": None} if fields else None,
                        "qa": [],
                    }
                    n += 1
                    if self.limit and n >= self.limit:
                        return


ADAPTER = CORD
