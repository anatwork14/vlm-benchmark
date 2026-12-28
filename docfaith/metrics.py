"""Strict offline metrics. None denotes a missing denominator."""

import json
import unicodedata as ud
from collections import Counter

import numpy as np
import regex
from rapidfuzz.distance import Levenshtein
from scipy.optimize import linear_sum_assignment


def ratio(x, y):
    return x / y if y else None


def nfc(s):
    return ud.normalize("NFC", s)


def distance(a, b):
    return Levenshtein.distance(nfc(a), nfc(b))


def anls(a, b):
    a, b = nfc(a).lower(), nfc(b).lower()
    d = distance(a, b) / max(len(a), len(b), 1)
    return 1 - d if d < 0.5 else 0.0


def unique(pairs):
    d = dict(pairs)
    if len(d) != len(pairs):
        raise ValueError("duplicate key")
    return d


def invalid_number(s):
    raise ValueError(s)


def parse(s):
    return json.loads(s, object_pairs_hook=unique, parse_constant=invalid_number)


def parts(s):
    base, *marks = ud.normalize("NFD", s.lower())
    marks = set(marks)
    return (
        "d" if base == "đ" else base,
        marks & set("\u0300\u0301\u0303\u0309\u0323"),
        marks & set("\u0302\u0306\u031b"),
        base == "đ",
    )


def strip_marks(s):
    return "".join(
        x
        for x in ud.normalize("NFD", s.translate(str.maketrans("đĐ", "dD")))
        if x not in "\u0300\u0301\u0303\u0309\u0323\u0302\u0306\u031b"
    )


def aligned(a, b):
    # Linear score storage and one byte per cell for deterministic backtracking.
    # A tuple orders by edit cost, negative same-base count, negative exact count.
    left, right = [list(map(parts, x)) for x in (a, b)]
    prev = [(j, 0, 0) for j in range(len(b) + 1)]
    path = []
    for i, x in enumerate(a, 1):
        row = [(i, 0, 0)]
        back = bytearray()
        for j, y in enumerate(b, 1):
            c, u, v = prev[j - 1]
            opts = [
                (c + (x != y), u - (left[i - 1][0] == right[j - 1][0]), v - (x == y)),
                (prev[j][0] + 1, *prev[j][1:]),
                (row[-1][0] + 1, *row[-1][1:]),
            ]
            best = min(opts)
            row.append(best)
            back.append(opts.index(best))
        path.append(back)
        prev = row
    i, j = len(a), len(b)
    while i and j:
        action = path[i - 1][j - 1]
        if action == 0:
            yield left[i - 1], right[j - 1]
        i -= action != 2
        j -= action != 1


def ocr(gt, pred, vi):
    a, b = nfc(gt), nfc(pred)
    c = Counter(
        chars=len(a),
        edits=distance(a, b),
        words=len(a.split()),
        word_edits=Levenshtein.distance(a.split(), b.split()),
        base_edits=distance(strip_marks(a), strip_marks(b)),
        base_chars=len(strip_marks(a)),
    )
    if vi:
        x, y = [regex.findall(r"\X", s) for s in (a, b)]
        vowels = set("aeiouy")
        c.update(
            v_gt=sum(parts(k)[0] in vowels for k in x),
            d_gt=sum(parts(k)[0] == "d" for k in x),
        )
        for l, r in aligned(x, y):
            if l[0] != r[0]:
                continue
            if l[0] in vowels:
                c.update(
                    v=1,
                    tone=int(l[1] != r[1]),
                    quality=int(l[2] != r[2]),
                    v_err=int(l[1:3] != r[1:3]),
                )
            if l[0] == "d":
                c.update(d=1, bar=int(l[3] != r[3]))
    return c


def f1(tp, fp, fn):
    return ratio(2 * tp, 2 * tp + fp + fn)


def valid_header(x):
    return isinstance(x, dict) and all(
        isinstance(v, str) or v is None for v in x.values()
    )


def valid_gold_header_only(g):
    return (
        isinstance(g, dict)
        and set(g) == {"header"}
        and valid_header(g["header"])
        and bool(g["header"])
    )


def valid_gold(g, profile=None):
    if profile == "header_only":
        return valid_gold_header_only(g)
    if profile == "header_with_line_items":
        return _valid_gold_with_items(g)
    return _valid_gold_with_items(g)


def _valid_gold_with_items(g):
    return (
        isinstance(g, dict)
        and set(g) == {"header", "line_items"}
        and valid_header(g["header"])
        and isinstance(g["line_items"], list)
        and bool(g["line_items"])
        and all(
            valid_header(r)
            and set(r) == set(g["line_items"][0])
            and isinstance(r.get("sku"), str)
            and r["sku"]
            for r in g["line_items"]
        )
        and len({r["sku"] for r in g["line_items"]}) == len(g["line_items"])
    )


def _norm_field(s):
    return " ".join(nfc(s).casefold().split()) if isinstance(s, str) else s


def kie_header_only(g, raw):
    """Score header-only KIE (e.g. SROIE company/address/date/total)."""
    if not valid_gold_header_only(g):
        raise ValueError("invalid header_only gold")
    c = Counter()
    try:
        p = parse(raw)
        c["parsed"] = 1
    except ValueError:
        p = None
    gh = g["header"]
    valid = (
        isinstance(p, dict)
        and set(p) == {"header"}
        and valid_header(p["header"])
        and set(p["header"]) == set(gh)
    )
    c["valid"] = int(valid)
    ph = p["header"] if valid else {}
    pool = {v for v in gh.values() if v}

    norm_all_ok = valid
    for k in sorted(gh.keys() | ph.keys()):
        u, v = gh.get(k), ph.get(k)
        if k in gh:
            c[f"field_{k}_support"] += 1
        if k in gh and (k not in ph or ph.get(k) is None or ph.get(k) == ""):
            c["missing_field"] += 1
            c[f"field_{k}_missing"] += 1
        if k in gh and u is None:
            c.update(
                null=1, fill=int(v not in ("", None)), missing_null=int(k not in ph)
            )
        if u is not None:
            c["present"] += 1
        if u is not None and u == v:
            c["tp"] += 1
            c[f"field_{k}_tp"] += 1
            c[f"field_{k}_em"] += 1
        else:
            c["fn"] += int(u is not None)
            c["fp"] += int(v is not None)
            if u is not None:
                c[f"field_{k}_fn"] += 1
            if v is not None:
                c[f"field_{k}_fp"] += 1
            if u is not None and v:
                c.update(wrong=1, collision=int(v in pool))

        # Separate diagnostic normalized match (NFC + casefold + whitespace)
        nu, nv = _norm_field(u), _norm_field(v)
        if u is not None and nu == nv:
            c["norm_tp"] += 1
            c[f"field_{k}_norm_em"] += 1
        else:
            c["norm_fn"] += int(u is not None)
            c["norm_fp"] += int(v is not None)
            if k in gh:
                norm_all_ok = False

    c["doc_em"] = int(valid and gh == ph)
    c["norm_doc_em"] = int(valid and norm_all_ok)
    return c


def kie(g, raw, profile=None):
    if profile == "header_only" or (profile is None and valid_gold_header_only(g)):
        return kie_header_only(g, raw)
    if not _valid_gold_with_items(g):
        raise ValueError("invalid gold or ambiguous sku")
    c = Counter()
    try:
        p = parse(raw)
        c["parsed"] = 1
    except ValueError:
        p = None
    rows = g["line_items"]
    valid = (
        isinstance(p, dict)
        and set(p) == set(g)
        and valid_header(p["header"])
        and set(p["header"]) == set(g["header"])
        and isinstance(p["line_items"], list)
        and all(valid_header(r) and set(r) == set(rows[0]) for r in p["line_items"])
    )
    c["valid"] = int(valid)
    if not valid:
        p = {"header": {}, "line_items": []}
    other = p["line_items"]
    pool = {v for r in [g["header"], *rows] for v in r.values() if v}

    def fields(a, b):
        for k in a.keys() | b.keys():
            u, v = a.get(k), b.get(k)
            if k in a and u is None:
                c.update(
                    null=1, fill=int(v not in ("", None)), missing_null=int(k not in b)
                )
            if u is not None:
                c["present"] += 1
            if u is not None and u == v:
                c["tp"] += 1
            else:
                c["fn"] += int(u is not None)
                c["fp"] += int(v is not None)
                if u is not None and v:
                    c.update(wrong=1, collision=int(v in pool))

    fields(g["header"], p["header"])
    # Unique stable SKU, exact-key threshold. Never choose a row by its price.
    matches = {}
    if other:
        weights = np.array([[int(a["sku"] == b["sku"]) for b in other] for a in rows])
        for i, j in zip(*linear_sum_assignment(weights, maximize=True)):
            if weights[i, j]:
                matches[i] = j
    exact = 0
    for i, a in enumerate(rows):
        b = other[matches[i]] if i in matches else {}
        fields(a, b)
        exact += int(a == b)
    for j, b in enumerate(other):
        if j not in matches.values():
            fields({}, b)
    c.update(
        row_tp=exact,
        row_fp=len(other) - exact,
        row_fn=len(rows) - exact,
        doc_em=int(
            valid and g["header"] == p["header"] and exact == len(rows) == len(other)
        ),
    )
    return c


def iou(a, b):
    if not b:
        return 0.0

    def area(r):
        return max(0, r[2] - r[0]) * max(0, r[3] - r[1])

    inter = area([max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])])
    return inter / (area(a) + area(b) - inter)


def summarize_header_only(c):
    r = lambda a, b: ratio(c[a], c[b])
    fields = sorted(
        k[len("field_") : -len("_support")]
        for k in c
        if k.startswith("field_") and k.endswith("_support")
    )
    per_field = {}
    f1s = []
    for k in fields:
        sup = c[f"field_{k}_support"]
        ft = c[f"field_{k}_tp"]
        ffp = c[f"field_{k}_fp"]
        ffn = c[f"field_{k}_fn"]
        ff1 = f1(ft, ffp, ffn)
        if sup > 0 and ff1 is not None:
            f1s.append(ff1)
        per_field[k] = {
            "support": sup,
            "accuracy": ratio(c[f"field_{k}_em"], sup),
            "field_em": ratio(c[f"field_{k}_em"], sup),
            "field_norm_em": ratio(c[f"field_{k}_norm_em"], sup),
            "field_f1": ff1,
            "missing_rate": ratio(c[f"field_{k}_missing"], sup),
        }
    return {
        "micro_f1": f1(c["tp"], c["fp"], c["fn"]),
        "macro_f1": (sum(f1s) / len(f1s)) if f1s else None,
        "doc_em": r("doc_em", "n"),
        "parse_rate": r("parsed", "n"),
        "schema_rate": r("valid", "n"),
        "invalid_json_rate": ratio(c["n"] - c["parsed"], c["n"]),
        "missing_field_rate": ratio(c["missing_field"], c["present"] + c["null"]),
        "ffhr": r("fill", "null"),
        "collision_rate": r("collision", "present"),
        "collision_share": r("collision", "wrong"),
        "normalized_diagnostic": {
            "micro_f1": f1(c["norm_tp"], c["norm_fp"], c["norm_fn"]),
            "doc_em": r("norm_doc_em", "n"),
        },
        "per_field": per_field,
    }


def summarize(task, c):
    r = lambda a, b: ratio(c[a], c[b])
    if task == "ocr":
        return {
            "cer": r("edits", "chars"),
            "wer": r("word_edits", "words"),
            "bcer": r("base_edits", "base_chars"),
            "der_tone": r("tone", "v"),
            "der_quality": r("quality", "v"),
            "der_vowel": r("v_err", "v"),
            "der_d_bar": r("bar", "d"),
            "der_all": ratio(c["v_err"] + c["bar"], c["v"] + c["d"]),
            "v_coverage": r("v", "v_gt"),
            "d_coverage": r("d", "d_gt"),
        }
    if task == "kie":
        if any(k.startswith("field_") and k.endswith("_support") for k in c):
            return summarize_header_only(c)
        return {
            "micro_f1": f1(c["tp"], c["fp"], c["fn"]),
            "row_f1": f1(c["row_tp"], c["row_fp"], c["row_fn"]),
            "doc_em": r("doc_em", "n"),
            "parse_rate": r("parsed", "n"),
            "schema_rate": r("valid", "n"),
            "ffhr": r("fill", "null"),
            "collision_rate": r("collision", "present"),
            "collision_share": r("collision", "wrong"),
        }
    return {"em": r("em", "n"), "anls": r("anls", "n"), "joint": r("joint", "grounded")}


def tpot(first, last, n):
    return (last - first) / (n - 1) if n > 1 else None


def trace_flag(gold, visible, final):
    return None if visible is None else visible == gold and final != gold
