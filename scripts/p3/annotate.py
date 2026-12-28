"""Local, offline annotation + adjudication tooling (no model, no network, no external API).

Flow
  1. ``make_tasks``: list documents that lack verified QA -> private task file (ids + instructions only).
  2. Two INDEPENDENT annotators answer each task (authoring new QA) or review a machine candidate
     (accept / correct / reject). Submissions are JSONL files, one per annotator.
  3. ``merge``: agreement => final row; disagreement => adjudication queue. A third person resolves
     the queue through an adjudication file. Nothing becomes verified without two matching human
     judgements or an explicit adjudication.
  4. Output rows keep provenance separate from source-native QA:
       newly_authored_human            (authored from scratch)
       machine_candidate_human_verified (candidate accepted/corrected by two reviewers)
Evaluated VLMs must never author or verify labels; ``annotator_kind`` must be 'human'.
"""
from __future__ import annotations

import unicodedata
from collections import defaultdict

from .common import canonical_json, sha256_bytes
from . import schema


def _n(s: str) -> str:
    return " ".join(unicodedata.normalize("NFC", s).casefold().split())


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    ua = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / ua if ua else 0.0


def make_tasks(docs: list[dict], existing_qa: list[dict], per_doc: int = 5, *, candidates: list[dict] | None = None) -> list[dict]:
    have = defaultdict(int)
    for q in existing_qa:
        have[q["canonical_document_id"]] += 1
    tasks = []
    cand_by = defaultdict(list)
    for c in candidates or []:
        cand_by[c["canonical_document_id"]].append(c)
    for d in sorted(docs, key=lambda x: x["canonical_document_id"]):
        cid = d["canonical_document_id"]
        if d.get("role") in ("quarantine",) or d["license_status"] == "blocked":
            continue
        if cand_by.get(cid):
            for c in cand_by[cid]:
                tasks.append({"task_id": "rev-" + c["question_id"], "mode": "review_candidate", "canonical_document_id": cid,
                              "candidate": {k: c[k] for k in ("question_original", "answers_original")}, "question_id": c["question_id"]})
        else:
            need = per_doc - have[cid]
            for i in range(max(0, need)):
                tasks.append({"task_id": f"new-{cid}-{i}", "mode": "author", "canonical_document_id": cid,
                              "instructions": "Write one question answerable from this page alone, give the exact answer text as printed, and draw the evidence box in image pixels."})
    return tasks


def _final(task, ans_a, ans_b, adj=None):
    src = adj or ans_a
    cid = task["canonical_document_id"]
    qid = task.get("question_id") or "hq-" + sha256_bytes(canonical_json([task["task_id"], src.get("question"), src.get("answer")]).encode())[:16]
    row = {"question_id": qid, "canonical_document_id": cid,
           "question_original": src["question"] if "question" in src else task["candidate"]["question_original"],
           "question_language": src.get("question_language", "unknown"), "answers_original": [src["answer"]],
           "answerability": "answerable", "category": src.get("category", "unclassified"), "answer_type": src.get("answer_type", "extractive_text"),
           "provenance": "machine_candidate_human_verified" if task["mode"] == "review_candidate" else "newly_authored_human",
           "annotators": sorted({ans_a["annotator_id"], ans_b["annotator_id"]}) if not adj else sorted({ans_a["annotator_id"], ans_b["annotator_id"], adj["annotator_id"]}),
           "adjudicated": bool(adj)}
    if src.get("bbox_px"):
        row["evidence_input"] = {"bbox_px": src["bbox_px"]}
    return row


def merge(tasks: list[dict], sub_a: list[dict], sub_b: list[dict], adjudications: list[dict] | None = None,
          iou_min: float = 0.5) -> dict:
    """Returns {"final": [...], "adjudication_queue": [...], "rejected": [...], "stats": {...}}."""
    for s in sub_a + sub_b + (adjudications or []):
        if s.get("annotator_kind") != "human":
            raise ValueError("only human annotators may author/verify labels")
    A = {s["task_id"]: s for s in sub_a}
    B = {s["task_id"]: s for s in sub_b}
    J = {s["task_id"]: s for s in (adjudications or [])}
    if set(a["annotator_id"] for a in sub_a) & set(b["annotator_id"] for b in sub_b):
        raise ValueError("annotators A and B must be different people")
    final, queue, rejected, missing = [], [], [], 0
    for t in tasks:
        a, b = A.get(t["task_id"]), B.get(t["task_id"])
        if not a or not b:
            missing += 1
            continue
        if t["mode"] == "review_candidate":
            if a["decision"] == "reject" and b["decision"] == "reject":
                rejected.append(t["task_id"]); continue
            if a["decision"] == "accept" and b["decision"] == "accept":
                final.append(_final(t, {**a, "answer": t["candidate"]["answers_original"][0]}, {**b, "answer": t["candidate"]["answers_original"][0]})); continue
            if a["decision"] == "correct" and b["decision"] == "correct" and _n(a["answer"]) == _n(b["answer"]):
                final.append(_final(t, a, b)); continue
        else:
            agree = _n(a["answer"]) == _n(b["answer"]) and _n(a["question"]) == _n(b["question"])
            if agree and a.get("bbox_px") and b.get("bbox_px"):
                agree = iou(a["bbox_px"], b["bbox_px"]) >= iou_min
            if agree:
                final.append(_final(t, a, b)); continue
        if t["task_id"] in J:
            j = J[t["task_id"]]
            if j.get("decision") == "reject":
                rejected.append(t["task_id"])
            else:
                final.append(_final(t, a, b, j))
        else:
            queue.append({"task_id": t["task_id"], "a": a, "b": b})
    return {"final": final, "adjudication_queue": queue, "rejected": rejected,
            "stats": {"tasks": len(tasks), "missing_submissions": missing, "agreed_or_adjudicated": len(final),
                      "queue": len(queue), "rejected": len(rejected)}}


def finalize_rows(rows: list[dict], w_h: dict[str, tuple[int, int]]) -> list[dict]:
    """Attach evidence blocks (pixel + normalized) and validate with the shared schema."""
    out = []
    for r in rows:
        w, h = w_h[r["canonical_document_id"]]
        inp = r.pop("evidence_input", None)
        if inp:
            b = inp["bbox_px"]
            r["evidence"] = {"status": "available", "regions": [{"bbox_px": b, "bbox_norm": schema.to_bbox_norm(b, w, h),
                             "source_coordinate_space": "pixel_original_image", "conversion_provenance": "human_drawn_pixel_identity"}]}
        else:
            r["evidence"] = {"status": "unavailable", "reason": "annotator supplied no box"}
        schema.validate_qa(r, w, h)
        out.append(r)
    return out
