"""Eleven separately-tracked counts. Derived/crop/translated/counterfactual items never
count as independent images; a QA pair counts once regardless of VQA profile."""
from __future__ import annotations

from collections import Counter


def tally(docs: list[dict], ocr: list[dict], kie: list[dict], qa: list[dict], requests: list[dict],
          derived_images: int = 0) -> dict:
    originals = {(d["source_dataset"], d["original_source_id"]) for d in docs if d.get("is_derived") is not True}
    fams = {d["document_family_id"] for d in docs if d.get("is_derived") is not True}
    canon = [d for d in docs if d.get("is_derived") is not True]
    native = [q for q in qa if q["provenance"] == "source_native"]
    new = [q for q in qa if q["provenance"] == "newly_authored_human"]
    cand = [q for q in qa if q["provenance"] == "machine_candidate_unverified"]
    verified_cand = [q for q in qa if q["provenance"] == "machine_candidate_human_verified"]
    grounded = {q["question_id"] for q in qa
                if (q.get("evidence") or {}).get("status") == "available"}
    ocr_regions = sum(len(o.get("regions", [])) for o in ocr)
    kie_fields = sum(len(k.get("fields", [])) for k in kie)
    cleared = sum(1 for d in docs if d.get("clearance", {}).get("cleared") is True)
    return {
        "original_source_documents": len(originals),
        "independent_document_families": len(fams),
        "canonical_page_images": len(canon),
        "derived_images": derived_images + sum(1 for d in docs if d.get("is_derived") is True),
        "ocr_text_regions": ocr_regions,
        "kie_fields": kie_fields,
        "native_qa_pairs": len(native),
        "newly_authored_qa_pairs": len(new),
        "machine_candidate_unverified_qa_pairs": len(cand),
        "machine_candidate_human_verified_qa_pairs": len(verified_cand),
        "grounded_qa_pairs": len(grounded),
        "evaluation_requests": len(requests),
        "cleared_evaluation_samples": cleared,
        "unique_qa_question_ids": len({q["question_id"] for q in qa}),
        "by_language_images": dict(Counter(d["language"] for d in canon)),
        "by_domain_images": dict(Counter(d["domain"] for d in canon)),
    }
