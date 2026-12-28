"""P2.2 offline OCR, VQA, and KIE error decomposition.

Preserves original strict benchmark scores untouched.
Never silently repairs predictions or infers component-level causes
without controlled evidence.
"""

from __future__ import annotations

import json
import re
from typing import Any

from rapidfuzz.distance import Levenshtein

from .metrics import nfc, parse, strip_marks

FENCE_RE = re.compile(r"^\s*```(?:json)?\s*\n(.*?)\n```\s*$", re.DOTALL | re.IGNORECASE)


def _collapse_ws(s: str) -> str:
    return " ".join(s.split())


def decompose_ocr(gt: str, pred: str) -> dict[str, Any]:
    """Separate strict CER from NFC, whitespace, linebreak, digit, and diacritic errors."""
    strict_edits = Levenshtein.distance(gt, pred)
    nfc_gt, nfc_pred = nfc(gt), nfc(pred)
    nfc_edits = Levenshtein.distance(nfc_gt, nfc_pred)
    ws_gt, ws_pred = _collapse_ws(nfc_gt), _collapse_ws(nfc_pred)
    ws_edits = Levenshtein.distance(ws_gt, ws_pred)
    base_edits = Levenshtein.distance(strip_marks(ws_gt), strip_marks(ws_pred))

    ws_ops = {"insert": 0, "delete": 0, "replace": 0}
    non_ws_ops = {"insert": 0, "delete": 0, "replace": 0}
    for tag, i1, i2, j1, j2 in Levenshtein.opcodes(nfc_gt, nfc_pred):
        if tag == "equal":
            continue
        seg = nfc_gt[i1:i2] + nfc_pred[j1:j2]
        target = ws_ops if seg and all(ch.isspace() for ch in seg) else non_ws_ops
        target[tag] += max(i2 - i1, j2 - j1)

    lb_gt = nfc_gt.count("\n")
    lb_pred = nfc_pred.count("\n")
    digits_gt = re.findall(r"\d+", nfc_gt)
    digits_pred = re.findall(r"\d+", nfc_pred)

    if nfc_edits == 0:
        category = "exact_match"
    elif ws_edits == 0:
        category = "whitespace_only_difference"
    elif base_edits == 0:
        category = "vietnamese_diacritic_error"
    elif digits_gt != digits_pred:
        category = "numeric_recognition_error"
    else:
        category = "character_recognition_error"

    denom = max(len(nfc_gt), 1)
    return {
        "strict_cer": round(strict_edits / max(len(gt), 1), 6),
        "nfc_cer": round(nfc_edits / denom, 6),
        "whitespace_normalized_cer": round(ws_edits / max(len(ws_gt), 1), 6),
        "strict_wer": round(
            Levenshtein.distance(nfc_gt.split(), nfc_pred.split()) / max(len(nfc_gt.split()), 1),
            6,
        ),
        "ws_insertions": ws_ops["insert"],
        "ws_deletions": ws_ops["delete"],
        "ws_substitutions": ws_ops["replace"],
        "non_ws_edits": sum(non_ws_ops.values()),
        "linebreak_delta": lb_pred - lb_gt,
        "digits_match": digits_gt == digits_pred,
        "category": category,
        "raw_escaped": repr(pred),
        "confidence": "OBSERVED",
    }


def decompose_vqa(gt: str, pred: str) -> dict[str, Any]:
    """Distinguish exact, whitespace-only, punctuation-only, prose, and wrong value."""
    ng, np_ = nfc(gt), nfc(pred)
    strict_em = ng == np_
    ws_strip = ng.strip() == np_.strip()
    punct_strip = re.sub(r"[\s\.,;:!?\*`]+$", "", np_.strip()) == ng.strip()
    contains_gt = bool(ng.strip()) and re.search(
        rf"(?<!\w){re.escape(ng.strip())}(?!\w)", np_
    ) is not None

    if strict_em:
        cat = "exact_correct"
        sem_ok = True
    elif ws_strip:
        cat = "whitespace_only_difference"
        sem_ok = True
    elif punct_strip:
        cat = "punctuation_only_difference"
        sem_ok = True
    elif contains_gt and len(np_.strip()) > len(ng.strip()):
        cat = "correct_value_with_explanatory_text"
        sem_ok = True
    elif re.fullmatch(r"\s*[\+\-]?\d[\d\.,]*\s*", np_) and re.fullmatch(r"\s*[\+\-]?\d[\d\.,]*\s*", ng):
        cat = "incorrect_numeric_value"
        sem_ok = False
    else:
        cat = "unresolved"
        sem_ok = False

    return {
        "strict_em": strict_em,
        "diagnostic_semantic_correct": sem_ok,
        "category": cat,
        "raw_escaped": repr(pred),
        "confidence": "OBSERVED" if cat in ("exact_correct", "whitespace_only_difference", "punctuation_only_difference") else "UNRESOLVED",
    }


def decompose_kie(gt: dict[str, Any], raw_pred: str, *, finish_reason: str | None = None) -> dict[str, Any]:
    """Decompose KIE failure without replacing strict benchmark scores."""
    fenced = False
    candidate = raw_pred
    m = FENCE_RE.match(raw_pred)
    if m:
        fenced = True
        candidate = m.group(1)

    strict_parsed = False
    try:
        parse(raw_pred)
        strict_parsed = True
    except ValueError:
        pass

    recovered_obj = None
    recoverable_json = False
    try:
        recovered_obj = parse(candidate)
        recoverable_json = True
    except ValueError:
        pass

    if finish_reason == "length" and not recoverable_json:
        cat = "truncation"
    elif fenced and not strict_parsed:
        cat = "markdown_fencing"
    elif not strict_parsed:
        cat = "invalid_json_syntax"
    elif isinstance(recovered_obj, list):
        cat = "incorrect_schema_list_instead_of_object"
    elif isinstance(recovered_obj, dict) and set(recovered_obj.keys()) != set(gt.keys()):
        missing = sorted(set(gt.keys()) - set(recovered_obj.keys()))
        extra = sorted(set(recovered_obj.keys()) - set(gt.keys()))
        if missing and extra:
            cat = "incorrect_schema_missing_and_extra_keys"
        elif missing:
            cat = "missing_fields"
        else:
            cat = "additional_fields"
    elif recovered_obj == gt:
        cat = "exact_match"
    else:
        cat = "incorrect_field_values"

    # Check whether ground-truth numeric values appear anywhere inside recovered JSON
    gt_vals = []
    if isinstance(gt, dict):
        if isinstance(gt.get("header"), dict):
            gt_vals.extend(str(v) for v in gt["header"].values() if v is not None)
        for item in gt.get("line_items", []) if isinstance(gt.get("line_items"), list) else []:
            if isinstance(item, dict):
                gt_vals.extend(str(v) for v in item.values() if v is not None)
    cand_text = json.dumps(recovered_obj, ensure_ascii=False) if recoverable_json else raw_pred
    values_present = all(v in cand_text for v in gt_vals) if gt_vals else False

    return {
        "strict_parsed": strict_parsed,
        "strict_match": strict_parsed and recovered_obj == gt,
        "markdown_fenced": fenced,
        "recoverable_json_after_unfencing": recoverable_json,
        "all_gt_values_present_in_recovered": values_present,
        "category": cat,
        "raw_escaped": repr(raw_pred),
        "confidence": "OBSERVED",
    }
