import csv
import json
import unittest
from pathlib import Path
from collections import Counter


class Intake(unittest.TestCase):
    def test_register(self):
        with Path("data/sources.csv").open(encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(set(r["reference"] for r in rows)), 53)
        self.assertEqual(
            Counter(r["status"] for r in rows),
            {"selected_for_review": 3, "access_error": 4, "deferred": 44, "gated": 2},
        )

    def test_vietfin_pairs(self):
        cfg = json.loads(Path("configs/vietfin.json").read_text())
        self.assertEqual(len(set(cfg["ids"])), 100)
        self.assertEqual(
            set(cfg["files"]),
            {f"images/{i}.jpg" for i in cfg["ids"]}
            | {f"contents/{i}.json" for i in cfg["ids"]},
        )
        for digest in cfg["files"].values():
            self.assertRegex(digest, "^[a-f0-9]{64}$")
