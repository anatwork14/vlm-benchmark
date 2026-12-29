"""Deterministic verification probe for machine-generated table QA (no models, no APIs).

Checks a VietnameseTableVQA question/answer against its own source table (text_csv):

  EXTREMUM_MATCH      question asks for a max/min, one numeric column is clearly named,
                      and the answer names a cell in the row holding that extremum
  EXTREMUM_DISAGREE   same as above but the answer does not match: a label or parsing
                      issue to adjudicate, not a verdict
  EXTREMUM_TIE        several rows share the extremal value: ambiguous, human-only
  EXTREMUM_NO_COLUMN  max/min keyword but no unique numeric column named in the question
  LOOKUP_EXACT        the normalized answer equals exactly one table cell
  LOOKUP_DUPLICATE    the normalized answer equals cells in several rows: ambiguous
  NUMERIC_PRESENT     a single numeric answer occurs in the table (weak, not proof)
  NOT_DETERMINISTIC   sentence answers, counts, multi-hop or anything else: human-only

A checker outcome is never a label approval. The probe's output must be validated by
a human-reviewed sample before any class is used as a verifier, and a sample never
certifies the rest of the population.

Usage:
    python -m scripts.p3.qa_verify_probe --raw <raw_root> --out <dir> [--sample N --seed S]
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
import re
import unicodedata
from collections import Counter
from pathlib import Path

MAX_KW = ("cao nhất", "lớn nhất", "nhiều nhất", "cao nhất")
MIN_KW = ("thấp nhất", "nhỏ nhất", "ít nhất")
CSV_FIELD_LIMIT = 1 << 30


def fold(text: str) -> str:
    """Canonical comparison form: NFC, Vietnamese Ð/Đ unified, lowercase, punctuation-light."""
    s = unicodedata.normalize("NFC", text or "")
    s = s.replace("\u00d0", "\u0110").replace("\u00f0", "\u0111")  # Ð/ð -> Đ/đ
    s = s.strip().lower()
    s = re.sub(r"\[\d+\]", "", s)  # wiki citation markers such as [19]
    s = re.sub(r"[\s]+", " ", s)
    return s.strip(" .;:!?\"'")


def tokens(text: str) -> set[str]:
    return set(re.findall(r"[^\W\d_]+", fold(text)))


NUM_RE = re.compile(r"^[+-]?\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?$|^[+-]?\d+(?:[.,]\d+)?$")


def parse_number(text: str):
    s = (text or "").strip()
    if not NUM_RE.match(s):
        return None
    if re.match(r"^[+-]?\d{1,3}(,\d{3})+$", s):  # 10,000 -> thousands separator
        s = s.replace(",", "")
    elif re.match(r"^[+-]?\d{1,3}(\.\d{3})+$", s):  # 10.000 -> thousands separator
        s = s.replace(".", "")
    else:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def read_table(text_csv: str):
    rows = list(csv.reader(io.StringIO(text_csv or "")))
    rows = [r for r in rows if any(c.strip() for c in r)]
    if not rows:
        return None, [], 0
    header = [h.strip() for h in rows[0]]
    body = rows[1:]
    width = len(header)
    malformed = sum(1 for r in body if len(r) != width)
    return header, body, malformed


def classify(question: str, answer: str, text_csv: str) -> dict:
    header, body, malformed = read_table(text_csv)
    result = {"malformed_rows": malformed, "class": None, "detail": {}}
    if header is None or not body:
        result["class"] = "NOT_DETERMINISTIC"
        result["detail"]["reason"] = "empty_table"
        return result
    q = fold(question)
    a = fold(answer)
    is_max = any(k in q for k in MAX_KW)
    is_min = any(k in q for k in MIN_KW)
    if is_max and is_min:
        result["class"] = "NOT_DETERMINISTIC"
        result["detail"]["reason"] = "both max and min keywords in one question"
        return result
    if is_max or is_min:
        # Choose the column whose header shares the most words with the question.
        qt = tokens(question)
        scores = [(len(tokens(h) & qt), i) for i, h in enumerate(header)]
        scores.sort(reverse=True)
        best, second = scores[0], scores[1] if len(scores) > 1 else (0, -1)
        numeric_cols = []
        for i in range(len(header)):
            vals = [parse_number(r[i]) for r in body if len(r) > i]
            if vals and sum(v is not None for v in vals) >= 0.8 * len(vals):
                numeric_cols.append(i)
        if best[0] == 0 or best[0] == second[0] or best[1] not in numeric_cols:
            result["class"] = "EXTREMUM_NO_COLUMN"
            result["detail"]["reason"] = "no unique numeric header named in question"
            return result
        col = best[1]
        pairs = [(parse_number(r[col]), r) for r in body if len(r) > col and parse_number(r[col]) is not None]
        # Rank-like headers: "vị trí cao nhất" (peak position) means the smallest rank number.
        rank_like = any(w in fold(header[col]) for w in ("vị trí", "xếp hạng", "thứ hạng"))
        want_max = is_max != rank_like
        target = max(pairs, key=lambda x: x[0])[0] if want_max else min(pairs, key=lambda x: x[0])[0]
        winners = [r for v, r in pairs if v == target]
        if len(winners) > 1:
            result["class"] = "EXTREMUM_TIE"
            result["detail"].update(column=header[col], value=target, rows=len(winners))
            return result
        row = winners[0]
        # The answer may be a bare name or a sentence that contains the name: match a
        # non-numeric cell of the winning row in either direction (ignoring very short cells).
        name_cells = [fold(c) for c in row if parse_number(c) is None and fold(c)]
        exact = a in name_cells
        inside = any(len(c) >= 3 and c in a for c in name_cells) or (len(a) >= 3 and any(a in c for c in name_cells))
        if a and (exact or inside):
            result["class"] = "EXTREMUM_MATCH"
        else:
            result["class"] = "EXTREMUM_DISAGREE"
        result["detail"].update(column=header[col], value=target, rank_inverted=rank_like)
        return result
    # Lookup: the answer equals a cell (after folding).
    hits = [(ri, ci) for ri, r in enumerate(body) for ci, c in enumerate(r) if fold(c) == a and a]
    if len(hits) == 1:
        result["class"] = "LOOKUP_EXACT"
        result["detail"].update(row=hits[0][0], column=header[hits[0][1]] if hits[0][1] < len(header) else None)
        return result
    if len(hits) > 1:
        result["class"] = "LOOKUP_DUPLICATE"
        result["detail"]["hits"] = len(hits)
        return result
    num = parse_number(answer.strip().rstrip("."))
    if num is not None:
        present = sum(1 for r in body for c in r if parse_number(c) == num)
        if present:
            result["class"] = "NUMERIC_PRESENT"
            result["detail"]["occurrences"] = present
            return result
    result["class"] = "NOT_DETERMINISTIC"
    result["detail"]["reason"] = "answer is not a single cell or a found numeric value"
    return result


def load_rows(raw: Path):
    import pyarrow.parquet as pq

    csv.field_size_limit(CSV_FIELD_LIMIT)
    rows = []
    for f in sorted(raw.glob("YuukiAsuna__VietnameseTableVQA/*/VNwtqa/*.parquet")):
        for r in pq.read_table(f, columns=["qa_id", "text_csv", "question", "answer"]).to_pylist():
            rows.append((f.name, r))
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--raw", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--sample", type=int, default=40, help="examples to print per class")
    ap.add_argument("--seed", type=int, default=20261229)
    args = ap.parse_args(argv)
    rows = load_rows(args.raw.resolve())
    results = []
    for fname, r in rows:
        if not (r.get("answer") or "").strip():
            results.append({"qa_id": r["qa_id"], "split": fname, "class": "INVALID_EMPTY_ANSWER"})
            continue
        out = classify(r["question"], r["answer"], r["text_csv"])
        out.update(qa_id=r["qa_id"], split=fname)
        results.append(out)
    counts = Counter(x["class"] for x in results)
    rng = random.Random(args.seed)
    examples = {}
    for cls in sorted(counts):
        pool = [x for x in results if x["class"] == cls]
        examples[cls] = rng.sample(pool, min(args.sample, len(pool)))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "probe_results.jsonl").write_text(
        "".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in results), encoding="utf8")
    summary = {"rows": len(results), "class_counts": dict(sorted(counts.items())),
               "malformed_table_rows": sum(x.get("malformed_rows", 0) for x in results),
               "certified_by_probe": 0, "note": "checker outcomes only; no class is a label approval"}
    (args.out / "probe_summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf8")
    (args.out / "probe_examples.json").write_text(
        json.dumps(examples, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf8")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
