import unittest

from scripts.p3 import annotate, schema
from tests.p3 import fixtures as fx


def sub(tid, who, **kw):
    return {"task_id": tid, "annotator_id": who, "annotator_kind": "human", **kw}


DOC = {"canonical_document_id": "syn-00000", "license_status": "needs_review", "role": "evaluation_candidate"}


class AnnotateTests(unittest.TestCase):
    def test_author_agreement_and_disagreement(self):
        tasks = annotate.make_tasks([DOC], [], per_doc=2)
        self.assertEqual(len(tasks), 2)
        t0, t1 = [t["task_id"] for t in tasks]
        a = [sub(t0, "A", question="Tổng là bao nhiêu?", answer="12", bbox_px=[10, 10, 100, 40], question_language="vi"),
             sub(t1, "A", question="Ngày?", answer="05/03/2024", bbox_px=[10, 50, 100, 80], question_language="vi")]
        b = [sub(t0, "B", question="tổng là bao nhiêu?", answer="12", bbox_px=[12, 11, 98, 41], question_language="vi"),
             sub(t1, "B", question="Ngày?", answer="06/03/2024", bbox_px=[10, 50, 100, 80], question_language="vi")]
        r = annotate.merge(tasks, a, b)
        self.assertEqual(len(r["final"]), 1); self.assertEqual(len(r["adjudication_queue"]), 1)
        self.assertEqual(r["final"][0]["provenance"], "newly_authored_human")
        rows = annotate.finalize_rows(r["final"], {"syn-00000": (320, 240)})
        self.assertEqual(rows[0]["evidence"]["status"], "available")
        adj = [sub(t1, "C", decision="accept", question="Ngày?", answer="05/03/2024", bbox_px=[10, 50, 100, 80])]
        r2 = annotate.merge(tasks, a, b, adj)
        self.assertEqual(len(r2["final"]), 2); self.assertTrue(r2["final"][1]["adjudicated"] or r2["final"][0]["adjudicated"])

    def test_bbox_disagreement_goes_to_queue(self):
        tasks = annotate.make_tasks([DOC], [], per_doc=1)
        t = tasks[0]["task_id"]
        a = [sub(t, "A", question="q", answer="x", bbox_px=[0, 0, 50, 50])]
        b = [sub(t, "B", question="q", answer="x", bbox_px=[200, 200, 250, 250])]
        self.assertEqual(len(annotate.merge(tasks, a, b)["adjudication_queue"]), 1)

    def test_machine_candidate_requires_two_human_reviews(self):
        cand = [{"question_id": "mq1", "canonical_document_id": "syn-00000", "question_original": "Q?", "answers_original": ["7"]}]
        tasks = annotate.make_tasks([DOC], [], candidates=cand)
        t = tasks[0]["task_id"]
        r = annotate.merge(tasks, [sub(t, "A", decision="accept")], [sub(t, "B", decision="accept")])
        self.assertEqual(r["final"][0]["provenance"], "machine_candidate_human_verified")
        r = annotate.merge(tasks, [sub(t, "A", decision="accept")], [sub(t, "B", decision="reject")])
        self.assertEqual(len(r["adjudication_queue"]), 1)
        r = annotate.merge(tasks, [sub(t, "A", decision="reject")], [sub(t, "B", decision="reject")])
        self.assertEqual(r["rejected"], [t])

    def test_non_human_and_same_annotator_rejected(self):
        tasks = annotate.make_tasks([DOC], [], per_doc=1)
        t = tasks[0]["task_id"]
        bad = {"task_id": t, "annotator_id": "m", "annotator_kind": "model", "question": "q", "answer": "x"}
        with self.assertRaises(ValueError):
            annotate.merge(tasks, [bad], [sub(t, "B", question="q", answer="x")])
        with self.assertRaises(ValueError):
            annotate.merge(tasks, [sub(t, "A", question="q", answer="x")], [sub(t, "A", question="q", answer="x")])

    def test_quarantined_docs_get_no_tasks(self):
        self.assertEqual(annotate.make_tasks([dict(DOC, role="quarantine")], [], per_doc=3), [])


if __name__ == "__main__":
    unittest.main()
