"""MMDocBench (next-tat/MMDocBench, CC-BY-SA-4.0 per card) QA tasks with grounded evidence.

Rows are grouped per (sub_task, image number) so one image = one canonical page with several QA.
Bounding boxes are native 0-1000 normalized and converted to pixels with rounding recorded.
Upstream lineage: DocVQA/InfographicVQA => DocVQA family (development-only by project policy).
Sub-tasks aggregate other public datasets (WTQ, TAT-DQA, ChartQA, CharXiv): lineage overlap with
other P3 sources is resolved by the isolation audit, not here."""
from __future__ import annotations

import base64
import csv
import json
from hashlib import sha256
from pathlib import Path

from PIL import Image
import io

from .base import Adapter

TASK_FILES = ("Document Question Answering", "Chart Question Answering", "Infographic Question Answering")
DOMAIN = {"DocVQA": "general_documents", "WTQ": "tables", "TAT-DQA": "financial_documents",
          "ChartQA": "charts_infographics", "CharXiv": "charts_infographics", "InfographicVQA": "charts_infographics"}
FAMILY = {"DocVQA": "DocVQA", "InfographicVQA": "DocVQA"}  # project policy: DocVQA family is development-only


def to_px(b, w, h):
    x1, y1, x2, y2 = b
    f = [x1 * w / 1000.0, y1 * h / 1000.0, x2 * w / 1000.0, y2 * h / 1000.0]
    px = [max(0, min(w, round(f[0]))), max(0, min(h, round(f[1]))), max(0, min(w, round(f[2]))), max(0, min(h, round(f[3])))]
    return px, px != [round(v) for v in f]


class MMDocBench(Adapter):
    name = "MMDocBench"

    def items(self):
        csv.field_size_limit(1 << 30)
        groups, images = {}, {}
        for t in TASK_FILES:
            p = Path(self.raw_root) / "data_by_task" / f"{t}.tsv"
            with p.open(encoding="utf8", newline="") as f:
                for row in csv.DictReader(f, delimiter="\t"):
                    st = row["index"].rsplit("_", 2)[0]
                    raw = base64.b64decode(row["image"], validate=True)
                    key = (st, sha256(raw).hexdigest())
                    images.setdefault(key, raw)
                    groups.setdefault(key, []).append((row["index"], row))
                    row["image"] = None  # free memory
        n = 0
        for (st, digest), rows in sorted(groups.items()):
            rows.sort(key=lambda x: x[0])
            raw = images[(st, digest)]
            num = digest[:16]
            with Image.open(io.BytesIO(raw)) as im:
                w, h = im.size
            qas = []
            for _, row in rows:
                answers = json.loads(row["answer"])
                regions, notes = [], []
                for a in answers:
                    b = a.get("bbox")
                    if isinstance(b, list) and len(b) == 4 and 0 <= b[0] < b[2] <= 1000 and 0 <= b[1] < b[3] <= 1000:
                        px, clamped = to_px(b, w, h)
                        if px[0] < px[2] and px[1] < px[3]:
                            regions.append({"bbox_px": px, "bbox_norm": [v / 1000.0 for v in b],
                                            "source_coordinate_space": "normalized_0_1000",
                                            "conversion_provenance": "px=round(v*dim/1000) clamped to image; norm=v/1000" + ("; clamped" if clamped else "")})
                ev = {"status": "available", "regions": regions} if regions else {"status": "unavailable", "reason": "no valid source bbox"}
                texts = [str(a.get("answer", "")) for a in answers]
                qas.append({"question_id": f"mmdoc-{row['index']}", "question_original": row["raw_question"],
                            "question_language": "en", "answers_original": texts,
                            "answerability": "answerable" if any(t.strip() for t in texts) else "UNKNOWN",
                            "provenance": "source_native", "evidence": ev, "source_capability": row.get("capability")})
            d = {"source_dataset": "MMDocBench", "source_revision": Path(self.raw_root).name,
                 "original_source_id": f"{st}_{num}", "upstream_source_id": f"{st}:{num}", "original_split": "unspecified",
                 "domain": DOMAIN[st], "language": "en", "language_verification": "unverified",
                 "document_family_id": f"mmdoc:{st}_{num}", "page_label": "p1", "diversity_key": f"mmdoc:{st}",
                 "license_status_hint": "share_alike_research"}
            if st in FAMILY:
                d["upstream_family"] = FAMILY[st]
            ext = "png" if raw[:4] == b"\x89PNG" else "jpg"
            yield {"doc": d, "image_bytes": raw, "image_ext": ext, "ocr": None, "kie": None, "qa": qas}
            n += 1
            if self.limit and n >= self.limit:
                return


ADAPTER = MMDocBench
