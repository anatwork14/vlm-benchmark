import json
import unittest

from docfaith.evaluate import score
from docfaith.metrics import (
    anls,
    distance,
    kie,
    ocr,
    parse,
    summarize,
    tpot,
    trace_flag,
)


def table(*ids):
    return {
        "header": {"note": None},
        "line_items": [
            {"sku": str(i), "price": "75", "qty": "2", "tax": "0"} for i in ids
        ],
    }


def text(a, b):
    return summarize("ocr", ocr(a, b, True))


class Fixtures(unittest.TestCase):
    def test_01_nfc(self):
        self.assertEqual(text("á", "a\u0301")["cer"], 0)

    def test_02_tone(self):
        self.assertEqual(text("a", "á")["der_tone"], 1)

    def test_03_insert(self):
        self.assertEqual(text("áê", "báê")["der_all"], 0)

    def test_04_empty(self):
        self.assertIsNone(text("", "x")["cer"])

    def test_05_id(self):
        self.assertNotEqual(distance("001", "1"), 0)

    def test_06_duplicate(self):
        with self.assertRaises(ValueError):
            parse('{"x":1,"x":2}')

    def test_07_missing(self):
        p = table(1)
        p["header"] = {}
        self.assertEqual(kie(table(1), json.dumps(p))["valid"], 0)

    def test_08_wrong(self):
        p = table(1)
        p["line_items"][0]["price"] = "77"
        c = kie(table(1), json.dumps(p))
        self.assertEqual((c["fp"], c["fn"]), (1, 1))

    def test_09_ambiguous(self):
        c = kie(table(1, 2), json.dumps(table(2, 1)))
        self.assertEqual(c["doc_em"], 1)
        self.assertNotIn("source_accuracy", c)

    def test_10_threshold(self):
        self.assertEqual(anls("ab", "ac"), 0)

    def test_11_joint(self):
        c = score({"gt": "a", "task": "vqa", "bbox": [0, 0, 1, 1]}, {"text": "a"})
        self.assertEqual((c["em"], c["joint"]), (1, 0))

    def test_12_tpot(self):
        self.assertIsNone(tpot(1, 1, 1))

    def test_13_bar(self):
        for a, b in [("đ", "d"), ("Đ", "D")]:
            t = text(a, b)
            self.assertEqual((t["der_d_bar"], t["bcer"]), (1, 0))

    def test_14_matching(self):
        c = kie(table(1, 2, 3), json.dumps(table(3, 1)))
        self.assertEqual(
            (c["row_tp"], c["row_fp"], c["row_fn"], c["tp"], c["fn"]), (2, 0, 1, 8, 4)
        )

    def test_15_trace(self):
        self.assertTrue(trace_flag("82", "82", "75"))
        self.assertIsNone(trace_flag("82", None, "75"))

    def test_double(self):
        self.assertEqual(text("ấ", "a")["der_all"], 1)

    def test_tie(self):
        self.assertEqual(text("á", "ba")["v_coverage"], 1)

    def test_zero_denominator(self):
        self.assertIsNone(text("d", "đ")["der_tone"])
