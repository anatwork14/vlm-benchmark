"""Synthetic regression tests for scripts.p3.conservation (no real data).

Every fixture is generated in a temporary directory. The end-to-end test builds a
tiny raw tree with the same file names the counter looks for, then checks that the
counts and identities match the hand-computed expectations.
"""

import base64
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from scripts.p3 import conservation as C


def png_bytes(color):
    buf = io.BytesIO()
    Image.new("RGB", (4, 4), color).save(buf, format="PNG")
    return buf.getvalue()


class Normalization(unittest.TestCase):
    def test_nfc_and_whitespace(self):
        self.assertEqual(C.norm("e\u0301"), "\u00e9")  # decomposed e + acute -> NFC
        self.assertEqual(C.norm("  a \t b\n"), "a b")

    def test_list_answers_are_sorted_unique(self):
        self.assertEqual(C.canon_answer(["b", "a", "a "]), "a\x1fb")
        self.assertEqual(C.canon_answer(0), "0")  # numeric zero is a valid answer


class Identities(unittest.TestCase):
    def _src(self, records, original=None, invalid=None):
        src = C.Source("Synthetic")
        src.records = records
        src.original_rows = original if original is not None else len(records)
        for reason, n in (invalid or {}).items():
            for _ in range(n):
                src.fail_invalid(reason, "x")
        return src

    def test_identical_repeat_and_conflict_are_separated(self):
        recs = [
            ("f1", "doc", "q", "A"),
            ("f1", "doc", "q", "A"),  # identical repeat, same file
            ("f2", "doc", "q", "A"),  # identical repeat, cross file
            ("f1", "doc", "q2", "B"),
            ("f1", "doc", "q2", "C"),  # conflict on the same question
        ]
        qa = C.summarize_qa(self._src(recs))
        self.assertEqual(qa["qa_valid_rows"], 5)
        self.assertEqual(qa["distinct_qa_identities"], 3)  # (q,A), (q2,B), (q2,C)
        self.assertEqual(qa["identical_repeat_rows"], 2)
        self.assertEqual(qa["identical_repeat_rows_within_file"], 1)
        self.assertEqual(qa["identical_repeat_rows_cross_file"], 1)
        self.assertEqual(qa["conflict_question_groups"], 1)
        self.assertEqual(qa["conflict_rows"], 2)

    def test_invalid_rows_are_counted_not_dropped(self):
        src = self._src([("f", "d", "q", "a")], original=3, invalid={"empty_answer": 1})
        src.fail_parse("answer_json", "bad")
        out = C.finalize(src)
        self.assertEqual(out["original_rows"], 3)
        self.assertEqual(out["parse_failed"], 1)
        self.assertEqual(out["parsed_rows"], 2)
        self.assertEqual(out["invalid_rows"], 1)
        self.assertEqual(out["valid_rows"], 1)
        self.assertTrue(out["checks"]["all_passed"])

    def test_broken_identity_is_detected(self):
        out = {"original_rows": 5, "parsed_rows": 4, "parse_failed": 0, "invalid_rows": 0,
               "labelled_rows": 4, "unlabelled_rows": 0, "valid_rows": 4, "retained_rows": 4,
               "explicit_exclusions": 0}
        self.assertFalse(C.identities(out)["original = parsed + parse_failed"])


class EndToEnd(unittest.TestCase):
    def test_small_synthetic_tree(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            img_a = png_bytes((255, 0, 0))
            img_b = png_bytes((0, 255, 0))
            # MMDocBench: three task TSVs. Document QA holds 3 rows on 2 images.
            root = raw / "next-tat__MMDocBench" / "rev" / "data_by_task"
            root.mkdir(parents=True)
            tasks = {
                "Document Question Answering": [
                    ("DocVQA_1_1", img_a, "What is X?", '[{"answer": "7", "bbox": [1, 2, 3, 4]}]'),
                    ("DocVQA_1_2", img_a, "What is X?", '[{"answer": "7", "bbox": [1, 2, 3, 4]}]'),
                    ("DocVQA_2_1", img_b, "Who?", "not json"),  # parse failure, must be counted
                ],
                "Chart Question Answering": [],
                "Infographic Question Answering": [],
            }
            for task, rows in tasks.items():
                with (root / f"{task}.tsv").open("w", encoding="utf8", newline="") as f:
                    w = csv.writer(f, delimiter="\t")
                    w.writerow(["index", "image", "raw_question", "question", "answer", "task", "sub_task", "capability"])
                    for index, img, q, a in rows:
                        w.writerow([index, base64.b64encode(img).decode(), q, q, a, "t", "DocVQA", "c"])
            # TAT-DQA: one labelled file (2 questions, one identical repeat) and one unlabelled file.
            tat = raw / "next-tat__TAT-DQA" / "rev"
            tat.mkdir(parents=True)
            # q1 appears twice with the same answer (identical repeat). q2 has the same wording
            # but its own uid, so it is a different question, not a repeat or a conflict.
            labelled = [{"doc": {"uid": "d1"}, "questions": [
                {"uid": "q1", "question": "How much?", "answer": 0},
                {"uid": "q1", "question": "How much?", "answer": 0},
                {"uid": "q2", "question": "How much?", "answer": 0},
            ]}]
            (tat / "tatdqa_dataset_train.json").write_text(json.dumps(labelled), encoding="utf8")
            unlabelled = [{"doc": {"uid": "d1"}, "questions": [{"uid": "q3", "question": "How much?"}]}]
            (tat / "tatdqa_dataset_test.json").write_text(json.dumps(unlabelled), encoding="utf8")

            report = C.run(raw)
            mm = report["sources"]["MMDocBench"]
            self.assertEqual(mm["original_rows"], 3)
            self.assertEqual(mm["parse_failed"], 1)
            self.assertEqual(mm["valid_rows"], 2)
            self.assertEqual(mm["qa"]["identical_repeat_rows"], 1)
            self.assertEqual(mm["image"]["distinct_image_bytes"], 2)
            self.assertEqual(mm["files"][0]["distinct_image_bytes"], 2)

            tat_out = report["sources"]["TAT-DQA"]
            self.assertEqual(tat_out["original_rows"], 4)
            self.assertEqual(tat_out["unlabelled_rows"], 1)  # unlabelled is not an invalid annotation
            self.assertEqual(tat_out["invalid_rows"], 0)
            self.assertEqual(tat_out["valid_rows"], 3)
            self.assertEqual(tat_out["qa"]["identical_repeat_rows"], 1)
            self.assertEqual(tat_out["qa"]["conflict_question_groups"], 0)
            self.assertTrue(report["all_identities_passed"])


if __name__ == "__main__":
    unittest.main()
