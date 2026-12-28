"""P2.4 offline evaluation corrections & deterministic stratified sampling.

Preserves all original strict benchmark scores and historical artifacts.
Adds:
- Profile-separated groups: (language, task_profile, variant) — never merges
  answer_only_vqa and grounded_vqa
- Separate counterfactual O/S/T/R metrics per language x VQA profile
- Grounded VQA strict + diagnostic unfenced parsing & independent metrics
- KIE strict + diagnostic recovered-JSON re-scoring via docfaith.metrics.kie()
  plus exact typed value multiset coverage and SKU-price association counts
- OCR multi-label simultaneous error categories (keeping primary category)
- Deterministic stratified sampling keeping complete O/S/T/R families (64 reqs)
- Paired model-comparison helper (0.8B vs 9B) grouped by parent/template
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from rapidfuzz.distance import Levenshtein

from .diagnostics import FENCE_RE, decompose_ocr
from .evaluate import check_box, load
from .metrics import anls, f1, iou, kie, nfc, parse, parts, ratio, strip_marks
from .runtime import parse_grounded_vqa_output

RE_VOWELS = set("aeiouy")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def freeze_dataset_identity(dataset_dir: Path) -> dict[str, Any]:
    """Compute immutable identity over all 400 PNGs, manifest, requests, and metadata."""
    manifest_path = dataset_dir / "manifest.jsonl"
    requests_path = dataset_dir / "requests.jsonl"
    summary_path = dataset_dir / "dataset_summary.json"
    img_dir = dataset_dir / "images"
    imgs = sorted(p for p in img_dir.glob("*.png") if p.is_file())
    img_hashes = {p.name: _sha256_file(p) for p in imgs}
    imgs_digest = hashlib.sha256(
        json.dumps(img_hashes, sort_keys=True, separators=(",", ":")).encode("utf8")
    ).hexdigest()
    return {
        "dataset_summary": json.loads(summary_path.read_text(encoding="utf8")) if summary_path.is_file() else None,
        "manifest_sha256": _sha256_file(manifest_path),
        "requests_sha256": _sha256_file(requests_path),
        "images_count": len(imgs),
        "images_sha256": imgs_digest,
        "per_image_sha256": img_hashes,
    }


def stratified_pilot_ids(
    manifest_rows: dict[str, dict[str, Any]],
    *,
    docs_per_lang: int = 2,
) -> list[str]:
    """Select deterministic stratified sample IDs preserving complete O/S/T/R families.

    Default docs_per_lang=2 selects 2 distinct template families per language
    x 2 languages x 4 variants x 4 task profiles = 64 requests.
    """
    by_lang_tmpl: dict[str, dict[str, set[str]]] = {
        "vi": defaultdict(set),
        "en": defaultdict(set),
    }
    for r in manifest_rows.values():
        if r["language"] in by_lang_tmpl:
            by_lang_tmpl[r["language"]][r["template_id"]].add(r["parent_id"])

    selected_parents: set[str] = set()
    for lang in ("vi", "en"):
        tmpls = sorted(by_lang_tmpl[lang].keys())
        # Spread evenly across template families deterministically
        chosen_tmpls = [tmpls[(i * len(tmpls)) // docs_per_lang] for i in range(min(docs_per_lang, len(tmpls)))]
        for tid in chosen_tmpls:
            parents = sorted(by_lang_tmpl[lang][tid])
            if parents:
                selected_parents.add(parents[0])

    return sorted(
        key for key, r in manifest_rows.items() if r["parent_id"] in selected_parents
    )


def _unfence(raw: str) -> tuple[str, bool]:
    m = FENCE_RE.match(raw)
    if m:
        return m.group(1), True
    # Also support fenced block surrounded by short prose
    m2 = re.search(r"```(?:json)?\s*\n(.*?)\n```", raw, re.DOTALL | re.IGNORECASE)
    if m2:
        return m2.group(1), True
    return raw, False


def _multiset_values(obj: Any) -> Counter[str]:
    """Extract exact typed value multiset from a KIE dict/list object."""
    c: Counter[str] = Counter()
    if isinstance(obj, dict):
        for v in obj.values():
            if isinstance(v, (dict, list)):
                c.update(_multiset_values(v))
            elif v is not None:
                c[f"{type(v).__name__}:{v}"] += 1
    elif isinstance(obj, list):
        for item in obj:
            c.update(_multiset_values(item))
    elif obj is not None:
        c[f"{type(obj).__name__}:{obj}"] += 1
    return c


def _sku_price_pairs(obj: Any) -> Counter[tuple[str, str]]:
    pairs: Counter[tuple[str, str]] = Counter()
    items = None
    if isinstance(obj, dict) and isinstance(obj.get("line_items"), list):
        items = obj["line_items"]
    elif (
        isinstance(obj, list)
        and len(obj) == 1
        and isinstance(obj[0], dict)
        and isinstance(obj[0].get("line_items"), list)
    ):
        items = obj[0]["line_items"]
    elif isinstance(obj, list):
        items = obj
    if items:
        for it in items:
            if isinstance(it, dict) and "sku" in it and "price" in it:
                pairs[(str(it["sku"]), str(it["price"]))] += 1
    return pairs


def _ocr_multilabel_categories(gt: str, pred: str) -> dict[str, Any]:
    """Compute primary category (backward compat) + simultaneous multi-label flags."""
    base = decompose_ocr(gt, pred)
    ng, np_ = nfc(gt), nfc(pred)
    ws_gt, ws_pred = " ".join(ng.split()), " ".join(np_.split())
    flags: list[str] = []
    if ng != np_ and ws_gt == ws_pred:
        flags.append("layout_ws")
    elif (ng.count("\n") != np_.count("\n")) or ("\t" in np_ and "\t" not in ng):
        flags.append("layout_ws")

    digits_gt = re.findall(r"\d+", ng)
    digits_pred = re.findall(r"\d+", np_)
    if digits_gt != digits_pred:
        flags.append("numeric")

    # Inspect Vietnamese grapheme-level marks using docfaith.metrics.parts
    if ws_gt != ws_pred:
        import regex

        gx, gy = regex.findall(r"\X", ws_gt), regex.findall(r"\X", ws_pred)
        from .metrics import aligned

        tone_err = qual_err = bar_err = char_err = False
        for l, r in aligned(gx, gy):
            if l[0] != r[0]:
                char_err = True
                continue
            if l[0] in RE_VOWELS:
                if l[1] != r[1]:
                    tone_err = True
                if l[2] != r[2]:
                    qual_err = True
            if l[0] == "d" and l[3] != r[3]:
                bar_err = True
        if tone_err:
            flags.append("tone")
        if qual_err:
            flags.append("vowel_quality")
        if bar_err:
            flags.append("d_bar")
        if char_err and not (tone_err or qual_err or bar_err):
            flags.append("character")
        elif char_err:
            flags.append("character")
    if not flags:
        flags.append("exact_match")
    return {
        **base,
        "error_categories_multilabel": sorted(set(flags)),
        "ws_independent_content_error": ws_gt != ws_pred,
    }


def _eval_grounded_vqa(mr: dict[str, Any], pr: dict[str, Any]) -> dict[str, Any]:
    raw = pr.get("text", "")
    truncated = pr.get("finish_reason") == "length"
    img_size = tuple(mr["image_size"]) if "image_size" in mr else None

    ans_s, bbox_s, fmt_s = parse_grounded_vqa_output(raw, img_size)
    strict_parse = fmt_s in ("valid_grounded_json", "invalid_grounded_bbox")
    strict_schema = fmt_s == "valid_grounded_json"
    strict_bbox_ok = strict_schema and bbox_s is not None
    strict_ans_ok = strict_parse and nfc(ans_s or "") == nfc(mr["gt"])
    strict_iou = iou(mr["bbox"], bbox_s) if (strict_bbox_ok and "bbox" in mr) else 0.0
    strict_joint = bool(strict_schema and strict_ans_ok and strict_iou >= 0.5)

    unfenced, was_fenced = _unfence(raw)
    ans_u, bbox_u, fmt_u = parse_grounded_vqa_output(unfenced, img_size)
    rec_schema = fmt_u == "valid_grounded_json"
    rec_ans_ok = (fmt_u in ("valid_grounded_json", "invalid_grounded_bbox")) and nfc(ans_u or "") == nfc(mr["gt"])
    rec_iou = iou(mr["bbox"], bbox_u) if (rec_schema and bbox_u is not None and "bbox" in mr) else 0.0
    rec_joint = bool(rec_schema and rec_ans_ok and rec_iou >= 0.5)

    return {
        "strict_json_parsed": strict_parse,
        "strict_schema_valid": strict_schema,
        "strict_answer_correct": strict_ans_ok,
        "strict_bbox_valid": strict_bbox_ok,
        "strict_iou": round(strict_iou, 6),
        "strict_joint_correct": strict_joint,
        "was_fenced": was_fenced,
        "recovered_schema_valid": rec_schema,
        "recovered_answer_correct": rec_ans_ok,
        "recovered_iou": round(rec_iou, 6),
        "recovered_joint_correct": rec_joint,
        "truncated": truncated,
    }


def _eval_kie(mr: dict[str, Any], pr: dict[str, Any]) -> dict[str, Any]:
    raw = pr.get("text", "")
    gt = mr["gt"]
    strict_counts = kie(gt, raw, profile=mr.get("kie_profile"))
    strict_valid = bool(strict_counts["valid"])

    unfenced, was_fenced = _unfence(raw)
    rec_parsed = False
    rec_obj = None
    try:
        rec_obj = parse(unfenced)
        rec_parsed = True
    except ValueError:
        pass

    rec_counts = Counter()
    rec_doc_em = 0
    if rec_parsed:
        try:
            rec_counts = kie(gt, unfenced, profile=mr.get("kie_profile"))
            rec_doc_em = int(rec_counts["doc_em"])
        except ValueError:
            pass

    gt_vals = _multiset_values(gt)
    pred_vals = _multiset_values(rec_obj) if rec_parsed else Counter()
    val_inter = sum((gt_vals & pred_vals).values())
    val_missing = sum((gt_vals - pred_vals).values())
    val_extra = sum((pred_vals - gt_vals).values())
    val_cov = ratio(val_inter, sum(gt_vals.values()))

    gt_pairs = _sku_price_pairs(gt)
    pred_pairs = _sku_price_pairs(rec_obj) if rec_parsed else Counter()
    pair_ok = sum((gt_pairs & pred_pairs).values())
    pair_bad = sum((pred_pairs - gt_pairs).values())

    return {
        "strict_json_valid": strict_valid,
        "strict_doc_em": int(strict_counts["doc_em"]),
        "strict_tp": int(strict_counts["tp"]),
        "strict_fp": int(strict_counts["fp"]),
        "strict_fn": int(strict_counts["fn"]),
        "was_fenced": was_fenced,
        "diagnostic_json_recoverable": rec_parsed,
        "recovered_schema_valid": int(rec_counts["valid"]),
        "recovered_doc_em": rec_doc_em,
        "recovered_tp": int(rec_counts["tp"]),
        "recovered_fp": int(rec_counts["fp"]),
        "recovered_fn": int(rec_counts["fn"]),
        "multiset_matched": val_inter,
        "multiset_total_gt": sum(gt_vals.values()),
        "multiset_missing": val_missing,
        "multiset_extra": val_extra,
        "multiset_coverage": val_cov,
        "sku_price_correct": pair_ok,
        "sku_price_incorrect": pair_bad,
    }


def evaluate_p2_4(
    manifest_path: Path,
    predictions_path: Path,
    model_name: str,
    *,
    dataset_dir: Path | None = None,
) -> dict[str, Any]:
    """Full P2.4 corrected offline evaluation grouped by (language, task_profile, variant)."""
    m_rows = load(manifest_path)
    p_rows = load(predictions_path)
    if set(m_rows.keys()) != set(p_rows.keys()):
        raise ValueError("manifest and prediction IDs do not match")

    root = dataset_dir or manifest_path.resolve().parent
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    quads: dict[tuple[str, str, str, str], dict[str, tuple[int, str, str]]] = defaultdict(dict)
    per_sample: list[dict[str, Any]] = []

    from PIL import Image

    img_sizes: dict[str, tuple[int, int]] = {}
    for key in sorted(m_rows):
        mr = dict(m_rows[key])
        pr = p_rows[key]
        tp = mr.get("task_profile") or mr["task"]
        lang = mr["language"]
        var = mr["variant"]
        gkey = f"{lang}/{tp}/{var}"

        if tp == "grounded_vqa":
            img_p = root / mr["image"]
            if mr["image"] not in img_sizes and img_p.is_file():
                with Image.open(img_p) as im:
                    img_sizes[mr["image"]] = im.size
            if mr["image"] in img_sizes:
                mr["image_size"] = img_sizes[mr["image"]]
            res = _eval_grounded_vqa(mr, pr)
            corr_flag = int(res["strict_joint_correct"])
        elif tp == "answer_only_vqa":
            raw = pr.get("text", "")
            strict_em = int(nfc(mr["gt"]) == nfc(raw))
            ws_em = int(nfc(mr["gt"]).strip() == nfc(raw).strip())
            res = {
                "strict_em": bool(strict_em),
                "ws_normalized_em": bool(ws_em),
                "anls": anls(mr["gt"], raw),
                "truncated": pr.get("finish_reason") == "length",
            }
            corr_flag = strict_em
        elif mr["task"] == "kie":
            res = _eval_kie(mr, pr)
            corr_flag = int(res["strict_doc_em"])
        else:
            res = _ocr_multilabel_categories(mr["gt"], pr.get("text", ""))
            corr_flag = int(res["nfc_cer"] == 0.0)

        rec = {
            "id": key,
            "model": model_name,
            "language": lang,
            "task": mr["task"],
            "task_profile": tp,
            "variant": var,
            "template_id": mr["template_id"],
            "parent_id": mr["parent_id"],
            **res,
        }
        groups[gkey].append(rec)
        per_sample.append(rec)

        if mr["task"] == "vqa":
            qid = mr.get("question_id", "default")
            quads[(lang, tp, mr["parent_id"], qid)][var] = (
                int(res.get("strict_em", res.get("strict_answer_correct", False))),
                mr["gt"],
                mr["cluster_id"],
            )

    summary_groups: dict[str, dict[str, Any]] = {}
    for gkey, rs in sorted(groups.items()):
        n = len(rs)
        tp = rs[0]["task_profile"]
        if tp == "document_ocr" or tp == "region_ocr":
            cats = Counter(c for r in rs for c in r["error_categories_multilabel"])
            summary_groups[gkey] = {
                "n": n,
                "strict_cer_mean": round(sum(r["strict_cer"] for r in rs) / n, 6),
                "ws_norm_cer_mean": round(sum(r["whitespace_normalized_cer"] for r in rs) / n, 6),
                "ws_independent_content_error_rate": round(sum(1 for r in rs if r["ws_independent_content_error"]) / n, 6),
                "strict_wer_mean": round(sum(r["strict_wer"] for r in rs) / n, 6),
                "multilabel_categories": dict(sorted(cats.items())),
            }
        elif tp == "kie_standard":
            s_tp = sum(r["strict_tp"] for r in rs)
            s_fp = sum(r["strict_fp"] for r in rs)
            s_fn = sum(r["strict_fn"] for r in rs)
            r_tp = sum(r["recovered_tp"] for r in rs)
            r_fp = sum(r["recovered_fp"] for r in rs)
            r_fn = sum(r["recovered_fn"] for r in rs)
            tot_gt_ms = sum(r["multiset_total_gt"] for r in rs)
            summary_groups[gkey] = {
                "n": n,
                "strict_json_validity": round(sum(r["strict_json_valid"] for r in rs) / n, 6),
                "strict_micro_f1": f1(s_tp, s_fp, s_fn),
                "strict_doc_em": round(sum(r["strict_doc_em"] for r in rs) / n, 6),
                "diagnostic_json_recoverability": round(sum(r["diagnostic_json_recoverable"] for r in rs) / n, 6),
                "recovered_schema_validity": round(sum(r["recovered_schema_valid"] for r in rs) / n, 6),
                "recovered_field_f1": f1(r_tp, r_fp, r_fn),
                "recovered_doc_em": round(sum(r["recovered_doc_em"] for r in rs) / n, 6),
                "multiset_value_coverage": ratio(sum(r["multiset_matched"] for r in rs), tot_gt_ms),
                "multiset_missing_total": sum(r["multiset_missing"] for r in rs),
                "multiset_extra_total": sum(r["multiset_extra"] for r in rs),
                "sku_price_correct_total": sum(r["sku_price_correct"] for r in rs),
                "sku_price_incorrect_total": sum(r["sku_price_incorrect"] for r in rs),
            }
        elif tp == "answer_only_vqa":
            summary_groups[gkey] = {
                "n": n,
                "strict_em": round(sum(r["strict_em"] for r in rs) / n, 6),
                "ws_normalized_em": round(sum(r["ws_normalized_em"] for r in rs) / n, 6),
                "anls_mean": round(sum(r["anls"] for r in rs) / n, 6),
                "truncation_rate": round(sum(r["truncated"] for r in rs) / n, 6),
            }
        else:
            summary_groups[gkey] = {
                "n": n,
                "json_parse_rate": round(sum(r["strict_json_parsed"] for r in rs) / n, 6),
                "schema_validity": round(sum(r["strict_schema_valid"] for r in rs) / n, 6),
                "answer_only_correctness": round(sum(r["strict_answer_correct"] for r in rs) / n, 6),
                "bbox_validity": round(sum(r["strict_bbox_valid"] for r in rs) / n, 6),
                "evidence_iou_mean": round(sum(r["strict_iou"] for r in rs) / n, 6),
                "joint_accuracy": round(sum(r["strict_joint_correct"] for r in rs) / n, 6),
                "recovered_schema_validity": round(sum(r["recovered_schema_valid"] for r in rs) / n, 6),
                "recovered_answer_correctness": round(sum(r["recovered_answer_correct"] for r in rs) / n, 6),
                "recovered_joint_accuracy": round(sum(r["recovered_joint_correct"] for r in rs) / n, 6),
                "truncation_rate": round(sum(r["truncated"] for r in rs) / n, 6),
            }

    # Separate counterfactual metrics by language x task_profile
    cf_out: dict[str, dict[str, Any]] = {}
    cf_counts: dict[str, Counter] = defaultdict(Counter)
    for (lang, tp, _, _), q in quads.items():
        if set(q.keys()) != set("OSTR"):
            continue
        o, s, t, r = [q[k][0] for k in "OSTR"]
        cf_counts[f"{lang}/{tp}"].update(
            n=1, selective=o * s * t * r, original=o, stable=o * s, target=o * t, rival=o * r
        )
    for k, c in sorted(cf_counts.items()):
        cf_out[k] = {
            "n_quads": c["n"],
            "selective_acc": round(c["selective"] / c["n"], 6) if c["n"] else None,
            "stable_given_orig": ratio(c["stable"], c["original"]),
            "target_given_orig": ratio(c["target"], c["original"]),
            "rival_given_orig": ratio(c["rival"], c["original"]),
        }

    return {
        "schema": "p2_4_corrected_eval_v1",
        "model": model_name,
        "total_predictions": len(p_rows),
        "groups": summary_groups,
        "counterfactual": cf_out,
        "per_sample": per_sample,
    }


def compare_models_paired(
    eval_a: dict[str, Any], eval_b: dict[str, Any]
) -> dict[str, Any]:
    """Paired comparison between two models on identical sample IDs."""
    sa = {r["id"]: r for r in eval_a["per_sample"]}
    sb = {r["id"]: r for r in eval_b["per_sample"]}
    if set(sa.keys()) != set(sb.keys()):
        raise ValueError("sample ID mismatch for paired comparison")

    def _is_ok(r: dict[str, Any]) -> bool:
        tp = r["task_profile"]
        if tp in ("document_ocr", "region_ocr"):
            return not r["ws_independent_content_error"]
        if tp == "kie_standard":
            return bool(r["strict_doc_em"])
        if tp == "answer_only_vqa":
            return bool(r["ws_normalized_em"])
        return bool(r["strict_joint_correct"])

    by_profile: dict[str, Counter] = defaultdict(Counter)
    for key in sorted(sa):
        ra, rb = sa[key], sb[key]
        a_ok, b_ok = _is_ok(ra), _is_ok(rb)
        c = by_profile[ra["task_profile"]]
        c["n"] += 1
        if a_ok and b_ok:
            c["both_correct"] += 1
        elif not a_ok and not b_ok:
            c["both_wrong"] += 1
        elif not a_ok and b_ok:
            c["a_wrong_b_correct"] += 1
        else:
            c["a_correct_b_wrong"] += 1

    return {
        "model_a": eval_a["model"],
        "model_b": eval_b["model"],
        "total_paired": len(sa),
        "by_task_profile": {k: dict(sorted(v.items())) for k, v in sorted(by_profile.items())},
    }
