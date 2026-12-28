"""One-to-one offline join. Never include raw predictions or labels in reports."""

import math
import sys
import unicodedata
from collections import Counter, defaultdict
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path

import numpy as np
from PIL import Image

from . import __version__
from .metrics import (
    anls,
    iou,
    kie,
    nfc,
    ocr,
    parse,
    ratio,
    summarize,
    tpot,
    trace_flag,
    valid_gold,
)


def require(value, msg):
    if not value:
        raise ValueError(msg)


def load(path):
    result = {}
    for i, line in enumerate(Path(path).read_text(encoding="utf8").splitlines(), 1):
        x = parse(line)
        require(
            isinstance(x, dict)
            and isinstance(x.get("id"), str)
            and x["id"]
            and x["id"] not in result,
            f"invalid or duplicate ID at line {i}",
        )
        result[x["id"]] = x
    require(result, "empty file")
    return result


def number(x):
    return type(x) in (int, float) and math.isfinite(x) and x >= 0


def check_box(b, w, h):
    return (
        isinstance(b, list)
        and len(b) == 4
        and all(map(number, b))
        and b[0] < b[2] <= w
        and b[1] < b[3] <= h
    )


def validate(path, *, allow_unverified=False):
    rows = load(path)
    root = Path(path).resolve().parent
    dims = {}
    hashes = {}
    allowed_pii = (
        ("redacted_verified", "no_pii_verified", "unknown", "potential_pii_flagged", "pending_review")
        if allow_unverified
        else ("redacted_verified", "no_pii_verified")
    )
    for key, r in rows.items():
        require(
            all(
                isinstance(r.get(k), str) and r[k]
                for k in [
                    "doc_id",
                    "cluster_id",
                    "template_id",
                    "parent_id",
                    "source",
                    "revision",
                    "split",
                    "language",
                    "task",
                    "variant",
                    "prompt",
                    "image",
                ]
            ),
            "missing metadata " + key,
        )
        require(
            r.get("pii_status") in allowed_pii
            and r.get("origin") in ("real", "synthetic")
            and r.get("source_access") in ("public", "restricted", "internal"),
            "unchecked data " + key,
        )
        require(
            r["language"] in ("vi", "en")
            and r["task"] in ("ocr", "kie", "vqa")
            and r["variant"] in ("O", "S", "T", "R"),
            key,
        )
        if not allow_unverified:
            require(r["origin"] == "synthetic" and r["split"] != "p1_candidate",
                    "real or candidate records are isolated")
        g = r.get("gt")
        kprof = r.get("kie_profile")
        if kprof is not None:
            require(
                r["task"] == "kie"
                and kprof in ("header_only", "header_with_line_items"),
                "invalid kie_profile " + key,
            )
        require(
            valid_gold(g, profile=kprof)
            if r["task"] == "kie"
            else isinstance(g, str) and (r["task"] == "ocr" or bool(g)),
            "bad gold " + key,
        )
        f = (root / r["image"]).resolve()
        require(
            f.is_relative_to(root) and f.is_file(),
            "image outside manifest directory or missing",
        )
        if f not in dims:
            with Image.open(f) as im:
                im.load()
                dims[f] = im.size
            hashes[f] = sha256(f.read_bytes()).hexdigest()
        r["_hash"] = hashes[f]
        r["_size"] = dims[f]
        if "bbox" in r:
            require(
                r["task"] == "vqa" and check_box(r["bbox"], *r["_size"]),
                "invalid gold box",
            )
    require(
        len({(r["source"], r["revision"], r["split"]) for r in rows.values()}) == 1,
        "evaluate one dataset revision and split at a time",
    )
    return rows


def score(r, p):
    g = r["gt"]
    ok = p.get("status", "ok") == "ok"
    require(
        p.get("status", "ok") in ("ok", "timeout", "error")
        and isinstance(p.get("text"), str),
        "invalid prediction",
    )
    t = p["text"] if ok else ""
    if r["task"] == "ocr":
        c = ocr(g, t, r["language"] == "vi")
    elif r["task"] == "kie":
        c = kie(g, t, profile=r.get("kie_profile"))
    else:
        t_eval = t
        b_eval = p.get("bbox")
        if r.get("task_profile") == "grounded_vqa" and ok:
            from .runtime import parse_grounded_vqa_output

            ans, bbox_parsed, fmt = parse_grounded_vqa_output(t, r["_size"])
            if fmt == "valid_grounded_json":
                t_eval = ans
                b_eval = bbox_parsed
            else:
                t_eval = ""
                b_eval = None
        if b_eval is not None:
            require(check_box(b_eval, *r["_size"]), "invalid predicted box")
        correct = int(ok and nfc(g) == nfc(t_eval))
        c = Counter(em=correct, anls=anls(g, t_eval))
        # Only compute grounding metrics when bbox is requested / present on grounded VQA
        if "bbox" in r and r.get("task_profile") != "answer_only_vqa":
            c.update(
                grounded=1, joint=int(correct and iou(r["bbox"], b_eval) >= 0.5)
            )
        if "visible_value" in p and p["visible_value"] is not None:
            c.update(
                visible=1,
                trace_right_output_wrong=int(trace_flag(g, p["visible_value"], t_eval)),
            )
    c.update(n=1, completed=int(ok))
    return c


def timing(p):
    d = p.get("timing")
    if d is None:
        return {}
    require(
        isinstance(d, dict)
        and all(number(d.get(k)) for k in ("first_ms", "last_ms", "e2e_ms", "tokens"))
        and d["first_ms"] <= d["last_ms"] <= d["e2e_ms"]
        and type(d["tokens"]) is int
        and d["tokens"] > 0,
        "invalid timing",
    )
    result = {
        "ttft_ms": d["first_ms"],
        "e2e_ms": d["e2e_ms"],
        "tpot_ms": tpot(d["first_ms"], d["last_ms"], d["tokens"]),
    }
    for k in (
        "peak_mib",
        "vision_ms",
        "merge_ms",
        "prefill_ms",
        "decode_ms",
        "visual_tokens",
    ):
        if k in d:
            require(number(d[k]), k)
            result[k] = d[k]
    return result


def evaluate(path, pred, model):
    rows = validate(path)
    answers = load(pred)
    require(
        rows.keys() == answers.keys(),
        "ID mismatch, use explicit error rows for failed requests",
    )
    groups = defaultdict(Counter)
    data = {}
    costs = defaultdict(lambda: defaultdict(list))
    quads = defaultdict(dict)
    for key, r in rows.items():
        p = answers[key]
        name = r["language"] + "/" + r["task"] + "/" + r["variant"]
        c = score(r, p)
        groups[name].update(c)
        data[key] = {"group": name, "cluster": r["cluster_id"], "counts": c}
        if "wall_ms" in p:
            require(number(p["wall_ms"]), "wall_ms")
            costs[name]["wall_ms"].append(p["wall_ms"])
        for k, v in timing(p).items():
            if v is not None:
                costs[name][k].append(v)
        if r["task"] == "vqa":
            group = (r["language"], r["parent_id"], r.get("question_id", "default"))
            q = quads[group]
            require(r["variant"] not in q, "duplicate variant, supply question_id")
            q[r["variant"]] = (c["em"], r["gt"], r["cluster_id"])
    paired = defaultdict(Counter)
    for (lang, _, _), q in quads.items():
        if set(q) == {"O"}:
            continue
        require(
            set(q) == set("OSTR")
            and q["O"][1] == q["R"][1] == q["S"][1] != q["T"][1]
            and len({x[2] for x in q.values()}) == 1,
            "invalid quadruple",
        )
        o, s, t, r = [q[k][0] for k in "OSTR"]
        paired[lang].update(
            n=1,
            selective=o * s * t * r,
            original=o,
            stable=o * s,
            target=o * t,
            rival=o * r,
        )
    summary = {}
    for name, c in groups.items():
        summary[name] = {
            "counts": c,
            "completion": c["completed"] / c["n"],
            "scores": summarize(name.split("/")[1], c),
            "timing": {
                k: {
                    "n": len(v),
                    "p50": float(np.percentile(v, 50)),
                    "p95": float(np.percentile(v, 95)),
                }
                for k, v in costs[name].items()
            },
        }
    return {
        "version": __version__,
        "model": model,
        "images_sha256": sha256(
            "".join(r["_hash"] for r in rows.values()).encode()
        ).hexdigest(),
        "environment": {
            "python": sys.version.split()[0],
            "unicode": unicodedata.unidata_version,
            "packages": {
                k: version(k)
                for k in ["regex", "rapidfuzz", "scipy", "numpy", "Pillow"]
            },
        },
        "manifest_sha256": sha256(Path(path).read_bytes()).hexdigest(),
        "predictions_sha256": sha256(Path(pred).read_bytes()).hexdigest(),
        "groups": summary,
        "quads": {
            lang: dict(
                counts=c,
                selective_acc=c["selective"] / c["n"],
                **{
                    k: ratio(c[k], c["original"]) for k in ("stable", "target", "rival")
                },
            )
            for lang, c in paired.items()
        },
        "samples": data,
    }
