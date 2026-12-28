"""ChartQA (ahmed-masry/ChartQA parquet, GPL-3.0 per card; licence needs PI review).
Human-written questions => source_native. Machine-augmented questions (type=augmented) are generated text
=> machine_candidate_unverified so they never inflate the native QA count. No evidence boxes exist.
Rows are grouped per (split, imgname); official train/val/test splits preserved."""
from __future__ import annotations

from collections import OrderedDict
from hashlib import sha256
from pathlib import Path

import pyarrow.parquet as pq

from .base import Adapter

SPLIT = {"train": "train", "val": "val", "test": "test"}


class ChartQA(Adapter):
    name = "ChartQA"

    def _files(self):
        return sorted(Path(self.raw_root).glob("data/*.parquet"))

    def items(self):
        qa = OrderedDict()
        for f in self._files():
            split = SPLIT[f.name.split("-")[0]]
            t = pq.read_table(f, columns=["imgname", "query", "label", "type"]).to_pylist()
            for r in t:
                qa.setdefault((split, r["imgname"]), []).append(r)
        n = 0
        seen = set()
        for f in self._files():
            split = SPLIT[f.name.split("-")[0]]
            for batch in pq.ParquetFile(f).iter_batches(batch_size=32, columns=["imgname", "image"]):
                for r in batch.to_pylist():
                    key = (split, r["imgname"])
                    if key in seen:
                        continue
                    seen.add(key)
                    qas = []
                    for q in qa[key]:
                        human = q["type"] == "human"
                        qid = "chartqa-" + sha256(f"{split}|{r['imgname']}|{q['query']}|{q['type']}".encode()).hexdigest()[:20]
                        qas.append({"question_id": qid, "question_original": q["query"], "question_language": "en",
                                    "answers_original": [q["label"]], "answerability": "answerable",
                                    "provenance": "source_native" if human else "machine_candidate_unverified",
                                    "source_question_type": q["type"], "evidence": {"status": "unavailable", "reason": "ChartQA has no evidence boxes"}})
                    stem = r["imgname"].rsplit(".", 1)[0]
                    yield {"doc": {"source_dataset": "ChartQA", "source_revision": Path(self.raw_root).name,
                                   "original_source_id": f"{split}/{r['imgname']}", "upstream_source_id": f"chartqa:{r['imgname']}",
                                   "original_split": split, "domain": "charts_infographics", "language": "en",
                                   "language_verification": "unverified", "document_family_id": f"chartqa:{r['imgname']}",
                                   "page_label": "p1", "diversity_key": "chartqa:" + stem.rsplit("_", 1)[0],
                                   "license_status_hint": "needs_review"},
                           "image_bytes": r["image"], "image_ext": "png", "ocr": None, "kie": None, "qa": qas}
                    n += 1
                    if self.limit and n >= self.limit:
                        return


ADAPTER = ChartQA
