import copy
import json
import tempfile
import unittest
from pathlib import Path

from docfaith.compare import compare
from docfaith.demo import generate, write
from docfaith.evaluate import evaluate, load, timing, validate


class Flow(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name) / "test"
        generate(self.d, "configs/demo.json", "DejaVuSans.ttf")
        self.m = self.d / "manifest.jsonl"
        self.p = self.d / "oracle.jsonl"

    def test_end_to_end(self):
        self.assertEqual(len(validate(self.m)), 24)
        self.assertTrue(
            all("gt" not in x for x in load(self.d / "requests.jsonl").values())
        )
        a = evaluate(self.m, self.p, "oracle")
        b = evaluate(self.m, self.d / "constant.jsonl", "constant")
        self.assertEqual(a["quads"]["vi"]["selective_acc"], 1)
        self.assertEqual(b["quads"]["en"]["selective_acc"], 0)
        with self.assertRaises(ValueError):
            compare(a, b, "vi/vqa/O", "em")
        for r in (a, b):
            extra = copy.deepcopy(r["samples"]["vi-O-vqa"])
            extra["cluster"] = "second"
            r["samples"]["example"] = extra
        self.assertEqual(compare(a, b, "vi/vqa/O", "em", 1000)["ci"], [0, 0])

    def test_missing(self):
        self.p.write_text(self.p.read_text().splitlines()[0])
        with self.assertRaises(ValueError):
            evaluate(self.m, self.p, "x")

    def test_duplicate(self):
        self.p.write_text(self.p.read_text() * 2)
        with self.assertRaises(ValueError):
            load(self.p)

    def test_unverified(self):
        self.m.write_text(self.m.read_text().replace("no_pii_verified", "unknown"))
        with self.assertRaises(ValueError):
            validate(self.m)

    def test_bad_quad(self):
        rows = load(self.m)
        rows["vi-T-vqa"]["gt"] = "75"
        write(self.m, rows.values())
        with self.assertRaises(ValueError):
            evaluate(self.m, self.p, "x")

    def test_error(self):
        rows = load(self.p)
        rows["vi-O-vqa"]["status"] = "timeout"
        write(self.p, rows.values())
        r = evaluate(self.m, self.p, "x")
        self.assertEqual(r["groups"]["vi/vqa/O"]["scores"]["em"], 0)
        json.dumps(r, allow_nan=False)

    def test_timing(self):
        self.assertEqual(
            timing(
                {"timing": {"first_ms": 5, "last_ms": 15, "e2e_ms": 18, "tokens": 3}}
            )["tpot_ms"],
            5,
        )

    def test_local_adapter(self):
        from docfaith.inference import run

        def predict(image, prompt):
            self.assertEqual(image.size, (520, 300))
            self.assertIsInstance(prompt, str)
            return "75"

        path = self.d / "pred.jsonl"
        run(self.d / "requests.jsonl", path, predict)
        self.assertEqual(
            evaluate(self.m, path, "stub")["quads"]["en"]["selective_acc"], 0
        )
        with self.assertRaises(ValueError):
            run(self.m, self.d / "bad.jsonl", predict)

    def test_image_change(self):
        from PIL import Image

        a = evaluate(self.m, self.p, "one")
        Image.new("RGB", (520, 300)).save(self.d / "vi-O.png")
        b = evaluate(self.m, self.p, "two")
        with self.assertRaisesRegex(ValueError, "incompatible"):
            compare(a, b, "vi/vqa/O", "em")
