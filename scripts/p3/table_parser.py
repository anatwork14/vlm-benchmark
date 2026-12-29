"""Two-tier financial table parser over OCR line boxes (CPU only, no model).

Builds a grid from `[{"text", "bbox": [x1, y1, x2, y2]}]` and returns facts whose
column path (parent period + leaf header) and row path (row group + label) are
both explicit. It fails closed: anything it cannot name uniquely is dropped.
It cannot see wrong OCR text, apart from malformed or over/under-wide numbers.
"""
from __future__ import annotations

import re
import statistics
from dataclasses import dataclass

NUM = re.compile(r"^\(?-?(?:0|[1-9]\d{0,2}(?:([.,])\d{3}(?:\1\d{3})*)?|[1-9]\d*)(?:[.,]\d{1,4})?\)?\s?%?$")
NUMERIC_LIKE = re.compile(r"^\(?-?\d[\d.,]*\)?\s?%?$")
DATE = re.compile(r"^\d{1,2}[./]\d{1,2}[./]\d{4}$")
CODE_WORD = re.compile(r"^(mã( số)?|số|thuyết|minh|thuyết minh|tm|stt|chỉ tiêu)$", re.I)
NUMBERING = re.compile(r"\d{1,2}\.")
DASH = re.compile(r"^[-–—]$")
CODE_HEADER = re.compile(r"^(mã( số)?|thuyết minh|tm|stt)$", re.I)
MARKER = re.compile(r"[IVX]+\.?|\d{1,2}\.?|[A-Za-z]\.?|[▪•■-]")
PERIOD = re.compile(r"\d{1,2}[./]\d{1,2}[./]\d{4}|(19|20)\d{2}|quý|năm|tháng|kỳ|ngày|lũy kế", re.I)


@dataclass
class Box:
    text: str
    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def cx(self): return (self.x1 + self.x2) / 2

    @property
    def cy(self): return (self.y1 + self.y2) / 2

    @property
    def h(self): return self.y2 - self.y1

    @property
    def bbox(self): return [self.x1, self.y1, self.x2, self.y2]


def is_value(text: str) -> bool:
    return bool((NUMERIC_LIKE.match(text) and not DATE.match(text) and not NUMBERING.fullmatch(text)) or DASH.match(text))


def _lines(boxes):
    """Group boxes into visual lines by vertical centre."""
    lines = []
    for b in sorted(boxes, key=lambda b: b.cy):
        if lines and abs(b.cy - statistics.mean(o.cy for o in lines[-1])) < 0.5 * b.h:
            lines[-1].append(b)
        else:
            lines.append([b])
    return [sorted(l, key=lambda b: b.x1) for l in lines]


def _columns(values, h):
    """Cluster value cells into columns by horizontal overlap (most are right-aligned)."""
    cols = []
    for b in sorted(values, key=lambda b: b.x2):
        for c in cols:
            x1, x2 = statistics.median(o.x1 for o in c), statistics.median(o.x2 for o in c)
            if abs(b.x2 - x2) < 1.2 * h or min(b.x2, x2) - max(b.x1, x1) > 0.5 * (b.x2 - b.x1):
                c.append(b)
                break
        else:
            cols.append([b])
    return sorted(cols, key=lambda c: statistics.median(o.cx for o in c))


def _width_suspects(values):
    """Numbers whose box is too narrow or wide for their text (extra or lost digit)."""
    def units(t): return sum(0.5 if ch in ".,()- " else 1.0 for ch in t)
    nums = [b for b in values if len(b.text) >= 5]
    if len(nums) < 4:
        return set()
    # fit width = pad + unit * units, robustly (median of pairwise slopes)
    pts = [(units(b.text), b.x2 - b.x1) for b in nums]
    slopes = [(w2 - w1) / (u2 - u1) for i, (u1, w1) in enumerate(pts) for u2, w2 in pts[i + 1:] if u2 != u1]
    unit = statistics.median(slopes) if slopes else 0
    if unit <= 0:
        unit = statistics.median(w / u for u, w in pts)
        pad = 0.0
    else:
        pad = statistics.median(w - unit * u for u, w in pts)
    return {id(b) for b, (u, w) in zip(nums, pts) if abs((w - pad) / unit - u) > 0.75}


def _nearest(cols_x, x):
    return min(range(len(cols_x)), key=lambda i: abs(cols_x[i] - x))


def _headers(header, spans):
    """Return one list of header texts (top to bottom) per column.

    A header box is a parent when it sits above narrower headers and is centred
    on a run of two or more columns; otherwise it is a leaf of one column.
    """
    n = len(spans)
    centres = [(a + b) / 2 for a, b in spans]
    pitch = statistics.median(b - a for a, b in zip(centres, centres[1:])) if n > 1 else 0
    lines = _lines(header)
    leaf = [[] for _ in range(n)]
    parents = []  # (line index, box)
    for li, line in enumerate(lines):
        for b in line:
            below = {_nearest(centres, o.cx) for l in lines[li + 1:] for o in l}
            over = [i for i in range(n) if min(b.x2, spans[i][1]) - max(b.x1, spans[i][0]) > 0.3 * (spans[i][1] - spans[i][0])]
            i = _nearest(centres, b.cx)
            aligned = abs(b.x2 - spans[i][1]) < 1.5 * b.h or abs(b.cx - centres[i]) < 0.18 * pitch
            sibling_count = sum(1 for o in line if o is not b)
            # one short line above >=2 leaf columns that is off-centre from every column, or wider than one
            kids = [o.cx for l in lines[li + 1:] for o in l if abs(o.cx - b.cx) < max(pitch, b.x2 - b.x1)]
            two_sided = any(x < b.cx - 0.2 * pitch for x in kids) and any(x > b.cx + 0.2 * pitch for x in kids)
            is_parent = n > 1 and len(below) >= 2 and two_sided and (len(over) >= 2 or not aligned
                        or (PERIOD.search(b.text) and sibling_count < len(below) - 1 and _repeats(lines[li + 1:], centres)))
            (parents.append((li, b)) if is_parent else leaf[i].append(b.text))
    paths = [list() for _ in range(n)]
    if parents:
        period = _repeats(lines[parents[-1][0] + 1:], centres)
        for li in sorted({li for li, _ in parents}):
            tier = sorted((b for l, b in parents if l == li), key=lambda b: b.cx)
            for b, run in zip(tier, _runs(tier, centres, pitch, period)):
                for i in run:
                    paths[i].append(b.text)
    return [paths[i] + ([" ".join(leaf[i])] if leaf[i] else []) for i in range(n)]


def _repeats(lines, centres):
    """Group size k if the leaf headers repeat every k columns (A B | A B), else 0."""
    n = len(centres)
    leaf = [""] * n
    for l in lines:
        for o in l:
            leaf[_nearest(centres, o.cx)] += " " + o.text.lower()
    for k in range(2, n // 2 + 1):
        tail = leaf[n % k:]
        if all(tail) and len(set(tail[:k])) == k and all(tail[i] == tail[i % k] for i in range(len(tail))):
            return k
    return 0


def _runs(tier, centres, pitch, period):
    """Columns covered by each parent box of one tier."""
    n = len(centres)
    if period and len(tier) >= 2 and len(tier) * period <= n:
        first = n - len(tier) * period  # leading code/note columns are not grouped
        return [range(first + j * period, first + (j + 1) * period) for j in range(len(tier))]
    out = []
    for j, b in enumerate(tier):
        others = [o.cx for o in tier if o is not b]
        best = None
        for i in range(n):
            for k in range(i + 1, n):
                mid = (centres[i] + centres[k]) / 2
                if any(centres[i] - 0.25 * pitch < x < centres[k] + 0.25 * pitch for x in others):
                    continue
                err = abs(mid - b.cx)
                if err < 0.3 * pitch and (best is None or err < best[0] - 0.1 * pitch
                                          or (err < best[0] + 0.1 * pitch and k - i > best[2] - best[1])):
                    best = (err, i, k)
        out.append(range(best[1], best[2] + 1) if best else range(0))
    return out


def _stub(line, stub_right, h):
    """Label boxes of the leftmost text column on one line (code/STT marks and other text columns excluded)."""
    out = []
    for b in line:
        if b.x1 >= stub_right or is_value(b.text) or MARKER.fullmatch(b.text):
            continue
        if out and b.x1 - out[-1].x2 > 1.5 * h:
            break
        out.append(b)
    return out


def _conflicting_years(path):
    text = " ".join(path).lower()
    return len(set(re.findall(r"(?<!\d)(?:19|20)\d\d(?!\d)", text))) > 1 and not re.search(r"đến|và|từ|-", text)


def _row_paths(body, value_lines, stub_right, h):
    """Return {line index: (row path, label bbox)}, using headings as row groups."""
    blocks = []  # label text plus the boxes it is made of
    stubs = [(li, x) for li, x in ((li, _stub(l, stub_right, h)) for li, l in enumerate(body)) if x]
    value_cy = {li: statistics.mean(b.cy for b in body[li]) for li in value_lines}
    def mid(boxes): return statistics.mean(b.cy for b in boxes)
    def gap(upper, lower): return min(b.y1 for b in lower) - max(b.y2 for b in upper)
    for k, (li, boxes) in enumerate(stubs):
        text = " ".join(b.text for b in boxes)
        prev = blocks[-1] if blocks else None
        # wrapped label: tight line spacing and the second half reads as a continuation
        tight = prev and gap(prev[1], boxes) < 0.45 * h and not prev[0].endswith(":")
        straddled = tight and any(mid(prev[1][-1:]) + 0.3 * h < cy < mid(boxes) - 0.3 * h for cy in value_cy.values())
        upper_has = tight and any(abs(cy - mid(prev[1][:1])) < 0.5 * h for cy in value_cy.values())
        clings = (upper_has and li not in value_cy and k + 1 < len(stubs)
                  and gap(boxes, stubs[k + 1][1]) > gap(prev[1], boxes) + 0.2 * h)
        if tight and not re.match(r"(\d{1,2}|[IVX]+)\.", text) and (text[0].islower() or text[0] == "(" or straddled or clings):
            prev[0] += " " + text
            prev[1] += boxes
        else:
            blocks.append([text, list(boxes)])
    # give each line of numbers to the one label block that overlaps it vertically
    owner = {}
    for li in value_lines:
        cy = statistics.mean(b.cy for b in body[li])
        near = [(abs(cy - statistics.mean(o.cy for o in bl[1])), j) for j, bl in enumerate(blocks)
                if min(o.y1 for o in bl[1]) - 0.3 * h <= cy <= max(o.y2 for o in bl[1]) + 0.3 * h]
        if near:
            owner.setdefault(min(near)[1], []).append(li)
    group, parent, out = "", "", {}
    for j, (text, boxes) in enumerate(blocks):
        if j not in owner:
            if re.match(r"^trong đó", text, re.I):
                group = " > ".join(x for x in (group.split(" > ")[0], parent) if x)
            else:
                group, parent = text.rstrip(":"), ""
            continue
        if re.match(r"^[-–+▪•]", text) and parent:
            path = [group, parent, text.lstrip("-–+▪• ")]
        else:
            path = [group, text]
            parent = text
        key = [min(b.x1 for b in boxes), min(b.y1 for b in boxes), max(b.x2 for b in boxes), max(b.y2 for b in boxes)]
        for li in owner[j]:
            out[li] = (list(dict.fromkeys(p for p in path if p)), key)
    return out


def parse_table(regions) -> dict:
    """Parse OCR regions into {"columns": [...], "facts": [...], "rejected": {...}}."""
    boxes = [Box(r["text"].strip(), *map(float, r["bbox"])) for r in regions
             if r.get("text", "").strip() and r.get("bbox")]
    empty = {"columns": [], "facts": [], "rejected": {}}
    if len(boxes) < 4:
        return empty
    h = statistics.median(b.h for b in boxes)
    lines = _lines(boxes)
    # body starts at the first line with a real amount (not a year or date) right of the leftmost text
    def amount(b): return (NUMERIC_LIKE.match(b.text) and not DATE.match(b.text) and not re.fullmatch(r"(19|20)\d{2}", b.text)
                           and b.x1 > min(o.x1 for o in boxes) + 3 * h)
    start = next((i for i, l in enumerate(lines) if any(map(amount, l))), None)
    if start is None:
        return empty
    values = [b for l in lines[start:] for b in l if is_value(b.text)
              and not (b.x1 < min(o.x1 for o in boxes) + 3 * h)]
    cols = _columns([v for v in values if not DASH.match(v.text)], h)
    codes = [c for c in cols if all(re.fullmatch(r"\d{1,3}|\d{1,2}[.]\d{1,2}", v.text) for v in c)]
    if len(codes) < len(cols):
        cols = [c for c in cols if c not in codes]
        values = [v for v in values if not any(v is o for c in codes for o in c)]
    if not cols:
        return empty
    spans = [(statistics.median(b.x1 for b in c), statistics.median(b.x2 for b in c)) for c in cols]
    # headings between the header block and the first amount belong to the body
    stub_right = spans[0][0] - 0.5 * h
    while start > 0 and all(b.x2 < stub_right for b in lines[start - 1]) and len(lines[start - 1]) == 1:
        start -= 1
    # several descriptive columns (party, relationship, transaction...) make row labels unreliable
    if any(sum(b.x2 < stub_right and not CODE_WORD.match(b.text) for b in l) > 1 for l in lines[:start]):
        return {"columns": [], "facts": [], "rejected": {"multiple_text_columns": 1}}
    header = [b for l in lines[:start] for b in l if b.x2 > spans[0][0]
              and not (CODE_WORD.match(b.text) and not any(min(b.x2, x2) > max(b.x1, x1) for x1, x2 in spans))]
    def over(a, x1, x2): return min(a.x2, x2) > max(a.x1, x1)
    other = [b for l in lines[start:] for b in l if not is_value(b.text) and b.x1 > stub_right]
    header = [b for b in header if any(over(b, *sp) for sp in spans) or not any(over(b, o.x1, o.x2) for o in other)]
    paths = _headers(header, spans)
    keep = [i for i, p in enumerate(paths)
            if p and not any(CODE_HEADER.match(t) for t in p[-1:])
            and not _conflicting_years(p)
            and not all(re.fullmatch(r"\d{1,3}|[IVX]+\.\d+.*|\d{1,2}\.\d{1,2}", b.text) for b in cols[i])]
    names = [" > ".join(p) for p in paths]
    duplicated = {x for x in names if x and names.count(x) > 1}
    body = lines[start:]
    value_cells = {}
    for li, line in enumerate(body):
        for b in line:
            for i, c in enumerate(cols):
                if any(b is o for o in c):
                    value_cells.setdefault(li, []).append((i, b))
    dash_lines = {li for li, l in enumerate(body) for b in l if DASH.match(b.text)}
    labels = _row_paths(body, sorted(set(value_cells) | dash_lines), stub_right, h)
    row_names = [" > ".join(p) for p, _ in labels.values()]
    suspect = _width_suspects([b for c in cols for b in c])
    facts, rejected = [], {}
    def drop(why): rejected[why] = rejected.get(why, 0) + 1
    for li, cells in sorted(value_cells.items()):
        path, key_bbox = labels.get(li, (None, None))
        for i, b in cells:
            if i not in keep:
                drop("code_or_unnamed_column")
            elif names[i] in duplicated:
                drop("ambiguous_column")
            elif not path:
                drop("no_row_label")
            elif row_names.count(" > ".join(path)) > 1:
                drop("ambiguous_row")
            elif path[-1][0].islower():
                drop("row_label_fragment")
            elif not NUM.match(b.text):
                drop("malformed_number")
            elif id(b) in suspect:
                drop("width_mismatch")
            else:
                facts.append({"row_path": path, "col_path": paths[i], "value": b.text,
                              "value_bbox": b.bbox, "key_bbox": key_bbox})
    return {"columns": names, "facts": facts, "rejected": rejected}
