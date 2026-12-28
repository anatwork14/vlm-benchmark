"""Canonical P3 schemas and validators (pure Python, no third-party schema lib).

Design: one domain-independent canonical page record + task-specific
annotation files keyed by ``canonical_document_id``. Missing annotation is
always explicit ({"status": "unavailable", ...}); never an empty list posing
as "no annotations".
"""
from __future__ import annotations

import math
import re
import unicodedata

SCHEMA_VERSION = "p3-canonical-1"

DOMAINS = ("receipts_invoices", "financial_documents", "tables",
           "forms_structured", "charts_infographics", "general_documents")
LANGUAGES = ("vi", "en", "other", "unknown")
LANGUAGE_VERIFICATION = ("unverified", "source_stated", "heuristic_script", "human_verified")
LICENSE_STATUS = ("UNKNOWN", "permitted_research", "non_commercial_research",
                  "share_alike_research", "needs_review", "blocked")
PRIVACY_STATUS = ("pending_review", "unknown", "potential_pii_flagged",
                  "no_pii_verified", "redacted_verified")
LINEAGE_STATUS = ("unresolved", "internal_independent", "cross_project_hold",
                  "cross_project_clear", "quarantined")
REVIEW_STATUS = ("unreviewed", "in_review", "reviewed_accept", "reviewed_reject")
ROLE = ("engineering_fixture", "development", "evaluation_candidate",
        "frozen_evaluation", "quarantine")
SPLITS = ("train", "dev", "val", "test", "unspecified")
ANN_STATE = ("available", "unavailable", "unverified")
ANNOTATION_TYPES = ("ocr_regions", "ocr_transcript", "kie", "vqa", "grounded_evidence")
TASKS = ("ocr_region", "ocr_document", "kie_standard", "kie_grounded",
         "vqa_answer_only", "vqa_grounded")
ELIGIBILITY_TASKS = ("ocr", "region_ocr", "document_ocr", "standard_kie",
                     "grounded_kie", "answer_only_vqa", "grounded_vqa")
QA_CATEGORIES = (
    "direct_text_recognition", "entity_extraction", "single_region_lookup",
    "multi_region_retrieval", "key_value_association", "row_column_association",
    "repeated_value_disambiguation", "spatial_reasoning", "numerical_comparison",
    "arithmetic_reasoning", "multi_step_reasoning", "cross_region_evidence_retrieval",
    "unanswerable", "unclassified")
ANSWER_TYPES = ("extractive_text", "number", "date", "boolean", "list", "free_text", "none")
PROVENANCE = ("source_native", "newly_authored_human", "machine_candidate_unverified",
              "machine_candidate_human_verified")

REQUIRED_DOC = (
    "canonical_document_id", "document_family_id", "page_id", "source_dataset",
    "source_revision", "original_source_id", "upstream_source_id", "original_split",
    "domain", "language", "language_verification", "image_path", "image_width",
    "image_height", "file_sha256", "pixel_sha256", "perceptual_hashes",
    "annotation_types", "annotation_provenance", "license_status", "privacy_status",
    "lineage_status", "split_group_id", "review_status", "inference_authorization",
)

ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:\-]{2,127}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX16 = re.compile(r"^[0-9a-f]{16}$")


class SchemaError(ValueError):
    pass


def _req(cond, msg):
    if not cond:
        raise SchemaError(msg)


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def unavailable(reason: str) -> dict:
    return {"status": "unavailable", "reason": reason}


def validate_doc(r: dict) -> None:
    """Validate one canonical document record. Raises SchemaError."""
    _req(isinstance(r, dict), "record must be an object")
    miss = [k for k in REQUIRED_DOC if k not in r]
    _req(not miss, f"missing fields {miss}")
    cid = r["canonical_document_id"]
    _req(isinstance(cid, str) and ID_RE.match(cid), f"bad canonical_document_id {cid!r}")
    for k in ("document_family_id", "page_id", "split_group_id", "source_dataset",
              "source_revision", "original_source_id", "upstream_source_id", "image_path"):
        _req(isinstance(r[k], str) and r[k], f"{cid}: empty {k}")
    _req(r["domain"] in DOMAINS, f"{cid}: bad domain")
    _req(r["language"] in LANGUAGES, f"{cid}: bad language")
    _req(r["language_verification"] in LANGUAGE_VERIFICATION, f"{cid}: bad language_verification")
    _req(r["original_split"] in SPLITS, f"{cid}: bad original_split")
    _req(r["license_status"] in LICENSE_STATUS, f"{cid}: bad license_status")
    _req(r["privacy_status"] in PRIVACY_STATUS, f"{cid}: bad privacy_status")
    _req(r["lineage_status"] in LINEAGE_STATUS, f"{cid}: bad lineage_status")
    _req(r["review_status"] in REVIEW_STATUS, f"{cid}: bad review_status")
    _req(r.get("role", "evaluation_candidate") in ROLE, f"{cid}: bad role")
    _req(isinstance(r["image_width"], int) and r["image_width"] > 0, f"{cid}: bad width")
    _req(isinstance(r["image_height"], int) and r["image_height"] > 0, f"{cid}: bad height")
    _req(HEX64.match(str(r["file_sha256"])), f"{cid}: bad file_sha256")
    _req(HEX64.match(str(r["pixel_sha256"])), f"{cid}: bad pixel_sha256")
    ph = r["perceptual_hashes"]
    _req(isinstance(ph, dict) and ph, f"{cid}: perceptual_hashes empty")
    for k, v in ph.items():
        _req(HEX16.match(str(v)), f"{cid}: bad perceptual hash {k}")
    at = r["annotation_types"]
    _req(isinstance(at, dict) and set(at) <= set(ANNOTATION_TYPES), f"{cid}: bad annotation_types keys")
    for k, v in at.items():
        _req(v in ANN_STATE, f"{cid}: bad annotation state for {k}")
    ap = r["annotation_provenance"]
    _req(isinstance(ap, dict) and set(ap) <= set(ANNOTATION_TYPES), f"{cid}: bad annotation_provenance")
    for k, v in ap.items():
        _req(v in PROVENANCE or v == "UNKNOWN", f"{cid}: bad provenance for {k}")
    for k in at:
        if at[k] != "unavailable":
            _req(k in ap, f"{cid}: annotation {k} lacks provenance")
    ia = r["inference_authorization"]
    _req(isinstance(ia, dict) and ia.get("authorized") is False,
         f"{cid}: inference_authorization.authorized must be false")
    _req(r.get("origin", "real") in ("real", "synthetic"), f"{cid}: bad origin")


# ---- annotation validators -------------------------------------------------

def box_ok(b, w, h):
    return (isinstance(b, list) and len(b) == 4 and all(_num(x) and x >= 0 for x in b)
            and b[0] < b[2] <= w and b[1] < b[3] <= h)


def poly_ok(p, w, h):
    return (isinstance(p, list) and len(p) >= 3 and all(
        isinstance(q, list) and len(q) == 2 and _num(q[0]) and _num(q[1])
        and 0 <= q[0] <= w and 0 <= q[1] <= h for q in p))


def validate_ocr_page(a: dict, w: int, h: int) -> None:
    _req(a.get("canonical_document_id"), "ocr: missing canonical_document_id")
    cid = a["canonical_document_id"]
    st = a.get("status", "available")
    if st == "unavailable":
        return
    regs = a.get("regions")
    if st == "transcript_only":
        t = a.get("transcript")
        _req(isinstance(t, str) and t.strip(), f"{cid}: empty transcript")
        _req(a.get("transcript_nfc") == unicodedata.normalize("NFC", t), f"{cid}: transcript_nfc mismatch")
        _req("\ufffd" not in t, f"{cid}: replacement character in transcript")
        return
    _req(isinstance(regs, list) and regs, f"{cid}: ocr regions empty")
    for i, g in enumerate(regs):
        t = g.get("text_original")
        _req(isinstance(t, str), f"{cid}[{i}]: text_original not str")
        _req(g.get("text_nfc") == unicodedata.normalize("NFC", t), f"{cid}[{i}]: text_nfc mismatch")
        _req("�" not in t, f"{cid}[{i}]: replacement character in text")
        if "bbox" in g:
            _req(box_ok(g["bbox"], w, h), f"{cid}[{i}]: bbox out of bounds")
        if "polygon" in g:
            _req(poly_ok(g["polygon"], w, h), f"{cid}[{i}]: polygon out of bounds")
        _req("bbox" in g or "polygon" in g, f"{cid}[{i}]: region without geometry")


def validate_kie(a: dict) -> None:
    cid = a.get("canonical_document_id")
    _req(cid, "kie: missing canonical_document_id")
    if a.get("status") == "unavailable":
        return
    _req(a.get("source_native_schema"), f"{cid}: kie lacks source_native_schema")
    fl = a.get("fields")
    _req(isinstance(fl, list) and fl, f"{cid}: kie fields empty")
    for i, f in enumerate(fl):
        _req(isinstance(f.get("field_name"), str) and f["field_name"], f"{cid}[{i}]: field_name")
        _req(isinstance(f.get("value_original"), str), f"{cid}[{i}]: value_original")
        _req(f.get("evidence_status") in ("none", "source_native", "matched_unverified", "human_verified"),
             f"{cid}[{i}]: evidence_status")
        if f.get("canonical_value") is not None:
            _req(f.get("canonical_value_justification"), f"{cid}[{i}]: canonical value without justification")


def validate_qa(q: dict, w: int, h: int) -> None:
    qid = q.get("question_id")
    _req(isinstance(qid, str) and qid, "qa: missing question_id")
    _req(q.get("canonical_document_id"), f"{qid}: missing canonical_document_id")
    _req(isinstance(q.get("question_original"), str) and q["question_original"].strip(), f"{qid}: question")
    ans = q.get("answers_original")
    _req(isinstance(ans, list), f"{qid}: answers_original")
    _req(q.get("answerability") in ("answerable", "unanswerable", "UNKNOWN"), f"{qid}: answerability")
    if q["answerability"] == "answerable":
        _req(ans and all(isinstance(x, str) for x in ans), f"{qid}: answerable but no answers")
    _req(q.get("provenance") in PROVENANCE, f"{qid}: provenance")
    _req(q.get("category") in QA_CATEGORIES, f"{qid}: category")
    _req(q.get("answer_type") in ANSWER_TYPES, f"{qid}: answer_type")
    _req(q.get("question_language") in LANGUAGES, f"{qid}: question_language")
    ev = q.get("evidence")
    if ev is not None:
        _req(isinstance(ev, dict), f"{qid}: evidence must be object")
        if ev.get("status") == "available":
            regs = ev.get("regions")
            _req(isinstance(regs, list) and regs, f"{qid}: evidence regions")
            for rg in regs:
                _req(box_ok(rg.get("bbox_px"), w, h), f"{qid}: evidence bbox_px out of bounds")
                _req(rg.get("source_coordinate_space") and rg.get("conversion_provenance"),
                     f"{qid}: missing coordinate provenance")
                nb = rg.get("bbox_norm")
                _req(isinstance(nb, list) and len(nb) == 4 and all(0 <= x <= 1 for x in nb),
                     f"{qid}: bbox_norm")
                # round-trip check px <-> norm
                for a_, b_, dim in ((nb[0], rg["bbox_px"][0], w), (nb[2], rg["bbox_px"][2], w),
                                    (nb[1], rg["bbox_px"][1], h), (nb[3], rg["bbox_px"][3], h)):
                    _req(abs(a_ * dim - b_) <= 1.0, f"{qid}: invalid coordinate conversion")
        else:
            _req(ev.get("status") == "unavailable", f"{qid}: evidence.status")


def to_bbox_norm(b, w, h):
    return [b[0] / w, b[1] / h, b[2] / w, b[3] / h]


def eligibility(doc: dict, has: dict) -> dict:
    """Independent eligibility per task. ``has`` = what verified annotation exists:
    keys ocr_regions, ocr_transcript, kie, kie_evidence, vqa, vqa_evidence (bools).
    A task is eligible only if annotation exists AND doc-level gates pass.
    Eligibility != inference authorization."""
    gates = []
    if doc.get("license_status") in ("blocked", "UNKNOWN", "needs_review"):
        gates.append("license_" + doc["license_status"])
    if doc.get("lineage_status") in ("quarantined", "cross_project_hold", "unresolved"):
        gates.append("lineage_" + doc["lineage_status"])
    if doc.get("privacy_status") in ("unknown", "pending_review", "potential_pii_flagged"):
        gates.append("privacy_" + doc["privacy_status"])
    need = {
        "ocr": has.get("ocr_regions") or has.get("ocr_transcript"),
        "region_ocr": has.get("ocr_regions"),
        "document_ocr": has.get("ocr_transcript") or has.get("ocr_regions"),
        "standard_kie": has.get("kie"),
        "grounded_kie": has.get("kie") and has.get("kie_evidence"),
        "answer_only_vqa": has.get("vqa"),
        "grounded_vqa": has.get("vqa") and has.get("vqa_evidence"),
    }
    out = {}
    for t in ELIGIBILITY_TASKS:
        reasons = [] if need[t] else ["annotation_unavailable"]
        out[t] = {"annotation_ready": bool(need[t]), "gates_open": list(gates),
                  "eligible": bool(need[t]) and not gates, "reasons": reasons + gates}
    return out
