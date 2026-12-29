"""P3.5 closeout: replacement OCR selection, review packets, version-bound receipts, bilingual cohort.

    python -m scripts.p3.p35_closeout round1     # replacement candidates -> review packets
    python -m scripts.p3.p35_closeout round2     # corrected + replacement content -> blind verification packets
    python -m scripts.p3.p35_closeout build      # receipts, VI cohort, bilingual pilot candidate

CPU only; no model is called here. All outputs stay under private/p3/cohort_p3_5 (git-ignored).
Nothing is ever marked human-verified.
"""
from __future__ import annotations

import collections
import json
import re
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from table_parser import parse_table  # noqa: E402
from vi_candidate_batch import is_vietnamese, question  # noqa: E402

from . import requests as R  # noqa: E402
from .common import canonical_json, sha256_bytes  # noqa: E402

BUILD = Path("private/p3/canonical/p3-b8b76404f1")
ISO = Path("private/p3/isolation/p3-b8b76404f1")
V3 = Path("private/p3/annotations/vi_candidates_p3_5")
REVIEW = V3 / "review"
PILOT = Path("private/p3/cohort_p3_5/en_snapshot")  # copy of pilot v0.1; P3.3 rewrites the original
OUT = Path("private/p3/cohort_p3_5")
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SEED = "p35-replace-1"
FAMILY_CAP = 3


def jl(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def dump(path: Path, rows) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.suffix == ".jsonl":
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    else:
        path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


def digest(obj) -> str:
    return sha256_bytes(canonical_json(obj).encode())


class Corpus:
    def __init__(self):
        self.docs = {d["canonical_document_id"]: d for d in jl(BUILD / "documents.jsonl")}
        self.ocr = collections.defaultdict(list)
        for r in jl(BUILD / "annotations/ocr.jsonl"):
            self.ocr[r["canonical_document_id"]] += r["regions"]
        self.screen = {r["canonical_document_id"]: r["status"] for r in jl(ISO / "overlap-v2.1.jsonl")}
        self.overlay = json.loads((ISO / "lineage_overlay.json").read_text())

    def image(self, d: str) -> Path:
        return BUILD / "images" / f"{d}.jpg"

    def eligible(self, d: str) -> bool:
        return self.screen.get(d) == "distinct" and self.overlay[d]["role"] == "evaluation_candidate"

    def dashes(self, d: str) -> list[tuple]:
        """Short flat strokes outside every OCR box, level with a text row and clear on both sides:
        printed nil dashes that the source never boxed."""
        g = cv2.imread(str(self.image(d)), 0)
        b = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
        ink = b.copy()
        regs = self.ocr[d]
        for r in regs:
            x1, y1, x2, y2 = [int(v) for v in r["bbox"]]
            b[max(0, y1 - 2):y2 + 2, max(0, x1 - 2):x2 + 2] = 0
        _, _, stats, _ = cv2.connectedComponentsWithStats(b)
        hs = np.median([r["bbox"][3] - r["bbox"][1] for r in regs])
        out = []
        for x, y, w, h, a in stats[1:]:
            if not (3 <= w <= 1.2 * hs and h <= max(4, 0.2 * hs) and w >= 2 * h and a >= 0.6 * w * h):
                continue
            cy = y + h / 2
            if not any(r["bbox"][1] + 0.15 * (r["bbox"][3] - r["bbox"][1]) < cy
                       < r["bbox"][3] - 0.15 * (r["bbox"][3] - r["bbox"][1]) for r in regs):
                continue
            m, y0, y3 = int(0.8 * hs), max(0, y - 3), y + h + 3
            if ink[y0:y3, max(0, x - m):max(0, x - 2)].any() or ink[y0:y3, x + w + 2:x + w + m].any():
                continue
            out.append((int(x), int(y), int(w), int(h)))
        return out

    def facts(self, d: str) -> list[dict]:
        regs = [r for r in self.ocr[d] if r.get("text_nfc", "").strip()]
        f = parse_table([{"text": r["text_nfc"], "bbox": r["bbox"]} for r in regs])["facts"]
        return f[:3] if is_vietnamese([x["row_path"][-1] for x in f]) else []

    def sheets(self, d: str, lines: list[str], stem: Path, per: int = 32) -> list[str]:
        """One row per OCR line: the image crop next to the text to check."""
        im = Image.open(self.image(d)).convert("RGB")
        font, out = ImageFont.truetype(FONT, 18), []
        stem.parent.mkdir(parents=True, exist_ok=True)
        for k in range(0, len(lines), per):
            chunk = lines[k:k + per]
            page = Image.new("RGB", (1500, len(chunk) * 46), "white")
            draw = ImageDraw.Draw(page)
            for j, text in enumerate(chunk):
                x1, y1, x2, y2 = self.ocr[d][k + j]["bbox"]
                crop = im.crop((max(0, x1 - 5), max(0, y1 - 2), x2 + 5, y2 + 2))
                s = min(42 / crop.height, 700 / crop.width)
                crop = crop.resize((max(1, int(crop.width * s)), max(1, int(crop.height * s))), Image.LANCZOS)
                y = j * 46
                draw.text((6, y + 12), str(k + j), fill=(0, 0, 200), font=font)
                page.paste(crop, (56, y + 2))
                draw.text((775, y + 12), text[:75], fill="black", font=font)
                if len(text) > 75:
                    draw.text((775, y + 28), text[75:150], fill="black", font=ImageFont.truetype(FONT, 13))
                draw.line([(0, y + 45), (1500, y + 45)], fill=(170, 170, 170))
            path = f"{stem}_{k // per}.png"
            page.save(path)
            out.append(str(Path(path).resolve()))
        return out


def first_review() -> tuple[dict, dict]:
    """(meta by doc id, OCR ledger entry by doc id) from the P3.5 image review."""
    meta = {m["doc_id"]: m for m in json.loads((REVIEW / "meta.json").read_text())}
    led = {e["canonical_document_id"]: e for e in jl(REVIEW / "review_ledger.jsonl") if e["task"] == "ocr"}
    return meta, led


def classify_v3(c: Corpus) -> dict[str, str]:
    """Disposition of each v3 OCR record: retained | symbol_only_auxiliary | unresolved | overlap_excluded."""
    meta, led = first_review()
    dashy = lambda s: bool(re.match(r"\s*['\"]?-", str(s))) or "dash" in str(s).lower()
    out = {}
    for d, e in led.items():
        missing = e["missing_text"]
        if not c.eligible(d):
            out[d] = "overlap_excluded"
        elif missing and not all(map(dashy, missing)):
            out[d] = "unresolved"
        elif missing or c.dashes(d):
            out[d] = "symbol_only_auxiliary"
        elif e["provenance_status"] == "unresolved":
            out[d] = "unresolved"
        else:
            out[d] = "retained"
    return out


def cell_line(cid: str, f: dict) -> dict:
    return {"id": cid, "row_path": f["row_path"], "col_path": f["col_path"], "value": f["value"],
            "value_bbox": f["value_bbox"]}


def round1() -> None:
    c = Corpus()
    meta, _ = first_review()
    disp = classify_v3(c)
    need = 150 - sum(v == "retained" for v in disp.values())
    fam = collections.Counter(c.docs[d]["document_family_id"] for d in meta if c.eligible(d))
    picked, with_cells = [], 0
    for d in sorted(c.docs, key=lambda d: sha256_bytes(f"{SEED}|{d}".encode())):
        x = c.docs[d]
        if len(picked) >= need + need // 4 + 6:
            break
        if (x.get("source_dataset") != "VietFinTab" or x.get("language") != "vi" or x.get("duplicate_of")
                or d in meta or x.get("license_status") == "blocked" or not c.eligible(d)):
            continue
        texts = [r["text_nfc"] for r in c.ocr[d] if r.get("text_nfc", "").strip()]
        words = [t for t in texts if re.search(r"[^\W\d_]{2,}", t)]
        if (not 10 <= len(texts) <= 120 or len(texts) != len(c.ocr[d]) or sum(bool(re.search(r"\d", t)) for t in texts) < 4
                or not is_vietnamese(words) or fam[x["document_family_id"]] >= FAMILY_CAP or c.dashes(d)):
            continue
        fam[x["document_family_id"]] += 1
        picked.append(d)
    index = []
    for n, d in enumerate(picked):
        key = f"R{n:03d}"
        facts = c.facts(d) if with_cells < 12 else []
        with_cells += bool(facts)
        sheets = c.sheets(d, [r["text_nfc"] for r in c.ocr[d]], OUT / "sheets1" / key)
        out = [f"# {key}", f"full image: {c.image(d).resolve()}", "line sheets:"] + sheets
        if facts:
            out += ["", "## cells to judge (proposals; may be wrong)"]
            out += [json.dumps(cell_line(f"c{i}", f), ensure_ascii=False) for i, f in enumerate(facts)]
        (OUT / "round1").mkdir(parents=True, exist_ok=True)
        (OUT / "round1" / f"{key}.md").write_text("\n".join(out) + "\n", encoding="utf-8")
        index.append({"key": key, "doc_id": d, "facts": facts, "n_lines": len(c.ocr[d])})
    dump(OUT / "round1_index.json", index)
    dump(OUT / "v3_ocr_disposition.json", disp)
    print(collections.Counter(disp.values()), "need", need, "candidates", len(index),
          "lines", sum(i["n_lines"] for i in index), "with cells", with_cells)


def composition(c: Corpus) -> dict:
    """VI cohort content before verification: OCR texts and table cells."""
    meta, led = first_review()
    disp = json.loads((OUT / "v3_ocr_disposition.json").read_text())
    # reclassifications found by the second pass (v3 records or replacement candidates)
    path = OUT / "overrides.json"
    moved = {d: o["to"] for d, o in json.loads(path.read_text()).items()} if path.exists() else {}
    disp.update({d: to for d, to in moved.items() if d in disp})
    ledger = jl(REVIEW / "review_ledger.jsonl")
    fixed = {r["canonical_document_id"]: r for r in jl(REVIEW / "corrected_annotations.jsonl") if r["task"] == "ocr"}

    ocr = {d: {"origin": e["candidate_id"], "status": e["provenance_status"], "disposition": disp[d],
               "regions": fixed[d]["regions"] if d in fixed else None} for d, e in led.items()}
    # 1. replacement OCR: first N candidates that pass the first review, in the fixed selection order
    need = 150 - sum(v == "retained" for v in disp.values())
    index = json.loads((OUT / "round1_index.json").read_text())
    taken, rejected_candidates = 0, {}
    for item in index:
        r = json.loads((OUT / "round1_out" / f"{item['key']}.json").read_text())
        d = item["doc_id"]
        why = ("not_vi" if r.get("language") != "vi" else "partial" if r.get("coverage") != "all_lines"
               else "missing_text" if r.get("missing_text") else "clipped" if r.get("clipped_text")
               else "reclassified" if d in moved else None)
        if why:
            rejected_candidates[d] = why
            continue
        if taken >= need:
            continue
        lines = [g["text_nfc"] for g in c.ocr[d]]
        for e in r.get("errors") or []:
            lines[e["line"]] = e["visible"]
        ocr[d] = {"origin": item["key"], "status": "ai_corrected" if r.get("errors") else "ai_reviewed",
                  "disposition": "replacement", "errors": r.get("errors") or [],
                  "regions": [{"text": t, "bbox": g["bbox"]} for t, g in zip(lines, c.ocr[d])]}
        taken += 1

    # 2. table cells already reviewed in P3.5 (first three parser facts per document)
    cells = {}
    for e in ledger:
        if e["task"] == "kie" and c.eligible(e["canonical_document_id"]):
            d = e["canonical_document_id"]
            cells[d] = [{"cell_id": x["cell_id"], "row_path": x["row_path"], "col_path": x["col_path"],
                         "value": x["visible_value"], "status": "ai_corrected" if x["verdict"] == "CORRECT" else "ai_reviewed",
                         "bbox": None} for x in e["cells"]]
    boxes = {(d, i): cell["bbox"] for d, m in meta.items() for i, cell in enumerate(m["cells"])}
    for d, rows in cells.items():
        for x in rows:
            x["bbox"] = boxes[(d, int(x["cell_id"][1:]))]
    # 3. new cells (first review in round 1), used only to fill what the retained documents cannot
    new = {}
    for item in index:
        r = json.loads((OUT / "round1_out" / f"{item['key']}.json").read_text())
        got = {x["id"]: x for x in r.get("cells") or []}
        rows = []
        for i, f in enumerate(item["facts"]):
            g = got.get(f"c{i}")
            if not g or g["verdict"] == "REJECT" or r.get("language") != "vi":
                continue
            rows.append({"cell_id": f"c{i}", "row_path": g.get("row_path") or f["row_path"],
                         "col_path": g.get("col_path") or f["col_path"],
                         "value": g["visible"] if g["verdict"] == "CORRECT" else f["value"],
                         "status": "ai_corrected" if g["verdict"] == "CORRECT" else "ai_reviewed", "bbox": f["value_bbox"]})
        if rows:
            new[item["doc_id"]] = rows

    # 4. assign cells to records: a cell (= one question) is used in exactly one VQA track
    kie = {d: rows for d, rows in cells.items()}
    gvqa = {d: rows[0] for d, rows in cells.items()}
    spare = [d for d in new]
    for d in spare:
        if len(kie) >= 150 and len(gvqa) >= 150:
            break
        kie[d] = new[d]
        gvqa[d] = new[d][0]
    ao = [(d, x) for d, rows in cells.items() for x in rows[1:]]
    ao += [(d, x) for d in kie if d in new for x in new[d][1:]]
    for d in new:
        if len(ao) >= 300:
            break
        if d not in kie:
            ao += [(d, x) for x in new[d]]
    return {"ocr": ocr, "kie": kie, "gvqa": gvqa, "ao": ao[:300], "new_docs": sorted(new),
            "rejected_candidates": rejected_candidates, "replacements": taken, "need": need}


def cell_claim(c: Corpus, d: str, x: dict) -> dict:
    return {"doc_id": d, "image_sha256": sha256_bytes(c.image(d).read_bytes()), "cell_id": x["cell_id"],
            "row_path": x["row_path"], "col_path": x["col_path"], "value": x["value"]}


def ocr_claim(c: Corpus, d: str, regions: list[dict]) -> dict:
    return {"doc_id": d, "image_sha256": sha256_bytes(c.image(d).read_bytes()), "regions": regions}


def verification_units(c: Corpus, comp: dict) -> tuple[dict, dict]:
    """Everything to verify: every ai_corrected OCR record and cell, every replacement OCR record, every new cell."""
    used = {(d, x["cell_id"]) for d, rows in comp["kie"].items() for x in rows}
    used |= {(d, x["cell_id"]) for d, x in comp["gvqa"].items()} | {(d, x["cell_id"]) for d, x in comp["ao"]}
    allrows = {(d, x["cell_id"]): x for d, rows in comp["kie"].items() for x in rows}
    allrows.update({(d, x["cell_id"]): x for d, x in comp["ao"]})
    cells = collections.defaultdict(list)
    for d, cid in sorted(used):
        x = allrows[(d, cid)]
        if x["status"] == "ai_corrected" or d in comp["new_docs"]:
            cells[d].append(x)
    ocr = {d: o["regions"] for d, o in comp["ocr"].items()
           if o["disposition"] == "replacement" or o["status"] == "ai_corrected"}
    return cells, ocr


def round2() -> None:
    import random
    c = Corpus()
    comp = composition(c)
    cells, ocr = verification_units(c, comp)
    rng = random.Random(9021)
    # controls: one digit altered in the packet only, so a verifier that rubber-stamps is visible
    def alter(value: str) -> str:
        pos = [i for i, ch in enumerate(value) if ch.isdigit()][1:]
        i = rng.choice(pos)
        return value[:i] + str((int(value[i]) + rng.randint(1, 8)) % 10) + value[i + 1:]
    numeric = [(d, i) for d, regs in sorted(ocr.items()) for i, g in enumerate(regs)
               if re.fullmatch(r"\(?\d{1,3}([.,]\d{3})+\)?", g["text"])]
    control = {f"ocr|{d}|{i}": {"true": ocr[d][i]["text"], "shown": alter(ocr[d][i]["text"])}
               for d, i in rng.sample(numeric, 45)}
    numcells = [(d, x) for d, rows in sorted(cells.items()) for x in rows if len(re.sub(r"\D", "", x["value"])) >= 4]
    control.update({f"cell|{d}|{x['cell_id']}": {"true": x["value"], "shown": alter(x["value"])}
                    for d, x in rng.sample(numcells, 15)})
    docs = sorted(set(cells) | set(ocr))
    index = []
    for n, d in enumerate(docs):
        key = f"V{n:03d}"
        out = [f"# {key}", f"full image: {c.image(d).resolve()}"]
        if d in ocr:
            lines = [control.get(f"ocr|{d}|{i}", {}).get("shown", g["text"]) for i, g in enumerate(ocr[d])]
            out += ["line sheets:"] + c.sheets(d, lines, OUT / "sheets2" / key)
        if d in cells:
            out += ["", "## cell claims to verify"]
            for x in cells[d]:
                shown = control.get(f"cell|{d}|{x['cell_id']}", {}).get("shown", x["value"])
                out.append(json.dumps({"id": x["cell_id"], "row_path": x["row_path"], "col_path": x["col_path"],
                                       "value": shown}, ensure_ascii=False))
        (OUT / "round2").mkdir(parents=True, exist_ok=True)
        path = OUT / "round2" / f"{key}.md"
        path.write_text("\n".join(out) + "\n", encoding="utf-8")
        index.append({"key": key, "doc_id": d, "packet_sha256": sha256_bytes(path.read_bytes()),
                      "cells": [x["cell_id"] for x in cells.get(d, [])], "n_lines": len(ocr.get(d, []))})
    dump(OUT / "round2_index.json", index)
    dump(OUT / "round2_control.json", control)
    dump(OUT / "round2_claims.json", {"cells": {f"{d}|{x['cell_id']}": cell_claim(c, d, x) for d, r in cells.items() for x in r},
                                      "ocr": {d: ocr_claim(c, d, r) for d, r in ocr.items()}})
    print("replacements", comp["replacements"], "of", comp["need"], "candidates rejected",
          collections.Counter(comp["rejected_candidates"].values()))
    print("kie", len(comp["kie"]), "gvqa", len(comp["gvqa"]), "ao", len(comp["ao"]), "new docs with cells", len(comp["new_docs"]))
    print("verify: docs", len(docs), "ocr records", len(ocr), "lines", sum(map(len, ocr.values())),
          "cells", sum(map(len, cells.values())), "controls", len(control))


def compare_round2(c: Corpus) -> tuple[list[dict], dict]:
    """(disagreements needing adjudication, control results)."""
    index = json.loads((OUT / "round2_index.json").read_text())
    control = json.loads((OUT / "round2_control.json").read_text())
    claims = json.loads((OUT / "round2_claims.json").read_text())
    disputes, seen = [], {}
    for item in index:
        key, d = item["key"], item["doc_id"]
        r = json.loads((OUT / "round2_out" / f"{key}.json").read_text())
        got = {x["id"]: x for x in r.get("cells") or []}
        for cid in item["cells"]:
            unit, x = f"cell|{d}|{cid}", got.get(cid)
            claim = claims["cells"][f"{d}|{cid}"]
            if x is None:
                disputes.append({"unit": unit, "key": key, "problem": "no verdict"})
            elif unit in control:
                t = control[unit]
                seen[unit] = x.get("visible") != t["shown"] and x["verdict"] == "FAIL"
                paths_changed = any(x.get(k) and x[k] != claim[k] for k in ("row_path", "col_path"))
                if x.get("visible") != t["true"] or paths_changed:
                    disputes.append({"unit": unit, "key": key, "claim": claim["value"], "verifier": x})
            elif x["verdict"] != "PASS" or x.get("visible") != claim["value"]:
                disputes.append({"unit": unit, "key": key, "claim": claim["value"],
                                 "row_path": claim["row_path"], "col_path": claim["col_path"], "verifier": x})
        if item["n_lines"]:
            o = r.get("ocr") or {}
            if o.get("coverage") != "all_lines":
                disputes.append({"unit": f"missing|{d}", "key": key, "problem": "partial coverage"})
            errs = {e["line"]: e for e in o.get("line_errors") or []}
            for unit, t in control.items():
                kind, doc, i = unit.split("|")
                if kind == "ocr" and doc == d:
                    e = errs.pop(int(i), None)
                    seen[unit] = e is not None and e["visible"] != t["shown"]
                    if e is None or e["visible"] != t["true"]:
                        disputes.append({"unit": unit, "key": key, "claim": t["true"], "verifier": e})
            for i, e in errs.items():
                claim = claims["ocr"][d]["regions"][i]["text"]
                if e["visible"] != claim:
                    disputes.append({"unit": f"ocr|{d}|{i}", "key": key, "claim": claim, "verifier": e})
            if o.get("missing_text") or o.get("clipped_text"):
                disputes.append({"unit": f"missing|{d}", "key": key, "problem": o.get("missing_text") or "clipped"})
    return disputes, seen


def round2_add() -> None:
    """Blind packets for units that have no claim yet (spares pulled in by a reclassification). Appends only."""
    c = Corpus()
    cells, ocr = verification_units(c, composition(c))
    claims = json.loads((OUT / "round2_claims.json").read_text())
    index = json.loads((OUT / "round2_index.json").read_text())
    if any(f"{d}|{x['cell_id']}" not in claims["cells"] for d, rows in cells.items() for x in rows):
        raise SystemExit("new cell units are not handled here")
    for d in sorted(set(ocr) - set(claims["ocr"])):
        key = f"V{len(index):03d}"
        sheets = c.sheets(d, [g["text"] for g in ocr[d]], OUT / "sheets2" / key)
        path = OUT / "round2" / f"{key}.md"
        path.write_text("\n".join([f"# {key}", f"full image: {c.image(d).resolve()}", "line sheets:", *sheets]) + "\n",
                        encoding="utf-8")
        claims["ocr"][d] = ocr_claim(c, d, ocr[d])
        index.append({"key": key, "doc_id": d, "packet_sha256": sha256_bytes(path.read_bytes()), "cells": [],
                      "n_lines": len(ocr[d])})
        print("added", key, d)
    dump(OUT / "round2_index.json", index)
    dump(OUT / "round2_claims.json", claims)


def disputes() -> None:
    d, seen = compare_round2(Corpus())
    dump(OUT / "round2_disputes.json", d)
    print("controls", sum(seen.values()), "caught of", len(seen), "| disputes", len(d))
    for x in d:
        v = x.get("verifier") or {}
        print(x["unit"].replace("vietfintab-", ""), x["key"], "|", x.get("claim"), "->", v.get("visible"),
              v.get("type") or "", x.get("problem") or "", end="")
        if x["unit"].startswith("cell") and v:
            for k in ("row_path", "col_path"):
                if v.get(k) and v[k] != x.get(k):
                    print(f" {k}: {x.get(k)} => {v[k]}", end="")
            print(" //", v.get("reason", "")[:120], end="")
        print()


def build() -> None:
    c = Corpus()
    comp = composition(c)
    cells, ocr_units = verification_units(c, comp)
    claims = json.loads((OUT / "round2_claims.json").read_text())
    index = {x["doc_id"]: x for x in json.loads((OUT / "round2_index.json").read_text())}
    adj = json.loads((OUT / "adjudications.json").read_text())
    found, seen = compare_round2(c)
    open_units = sorted({x["unit"] for x in found} - set(adj))
    if open_units:
        raise SystemExit(f"unadjudicated: {open_units}")
    disputed = {x["unit"] for x in found}
    receipts, checks = [], {}

    def receipt(unit: str, d: str, verified: dict, final: dict, hit: list[str]):
        claim = claims["cells"][unit[5:]] if unit.startswith("cell|") else claims["ocr"][d]
        if digest(verified) != digest(claim):
            raise SystemExit(f"{unit}: content changed since verification; rerun round2")
        changed = digest(final) != digest(claim)
        result = ("changed_after_adjudication" if changed else "disputed_claim_upheld" if hit else "pass")
        if unit.startswith("ocr|") and comp["ocr"][d]["disposition"] not in ("retained", "replacement"):
            result = "record_not_admitted"
        row = {"unit": unit, "doc_id": d, "image_sha256": claim["image_sha256"], "claim_sha256": digest(claim),
               "final_sha256": digest(final), "packet_sha256": index[d]["packet_sha256"], "result": result,
               "verifier": "ai_blind_second_pass", "adjudicator": "ai_orchestrator" if hit else None,
               "disputed_items": hit, "adjudication": {u: adj[u] for u in hit}, "human_verified": False}
        receipts.append(row)
        checks[unit] = {"result": result, "receipt_sha256": digest(row)}

    excluded = {}
    for d, regs in ocr_units.items():
        final = [dict(g) for g in regs]
        hit = sorted(u for u in disputed if u.split("|")[1] == d and not u.startswith("cell|"))
        for u in hit:
            a = adj[u]
            if a.get("drop"):
                excluded[u] = a["reason"]
            elif "text" in a:
                final[int(u.split("|")[2])]["text"] = a["text"]
        comp["ocr"][d]["regions"] = final
        receipt(f"ocr|{d}", d, ocr_claim(c, d, regs), ocr_claim(c, d, final), hit)
    cellmap = {}
    for rows in list(comp["kie"].values()) + [[x] for x in comp["gvqa"].values()] + [[x] for _, x in comp["ao"]]:
        for x in rows:
            cellmap.setdefault(id(x), x)
    by_doc_cell = collections.defaultdict(list)
    for d, rows in comp["kie"].items():
        for x in rows:
            by_doc_cell[(d, x["cell_id"])].append(x)
    for d, x in list(comp["gvqa"].items()) + comp["ao"]:
        by_doc_cell[(d, x["cell_id"])].append(x)
    for d, rows in cells.items():
        for x in rows:
            unit = f"cell|{d}|{x['cell_id']}"
            before = cell_claim(c, d, x)
            a = adj.get(unit, {}) if unit in disputed else {}
            if a.get("drop"):
                excluded[unit] = a["reason"]
            after = {**before, **{k: a[k] for k in ("value", "row_path", "col_path") if k in a}}
            receipt(unit, d, before, after, [unit] if unit in disputed else [])
            for y in by_doc_cell[(d, x["cell_id"])]:
                y.update({k: after[k] for k in ("value", "row_path", "col_path")})
                y["check"] = checks[unit]
                if after != before:
                    y["status"] = "ai_corrected"
    if excluded:
        raise SystemExit(f"excluded units need replacement: {excluded}")
    dump(OUT / "receipts.jsonl", receipts)
    assemble(c, comp, checks, seen, found)


def assemble(c: Corpus, comp: dict, checks: dict, seen: dict, found: list) -> None:
    """Write the VI cohort, the auxiliary and excluded sets, the bilingual candidate and its counts."""
    old = {r["candidate_id"]: r for f in sorted(V3.glob("*.jsonl")) for r in jl(f)}
    meta, led = first_review()

    def base(task: str, n: int, d: str, status: str, check, **extra) -> dict:
        x = c.docs[d]
        short = {"ocr": "ocr", "kie": "kie", "vqa_answer_only": "aovqa", "vqa_grounded": "gvqa"}[task]
        return {"instance_id": f"p35c-vi-{short}-{n:04d}", "canonical_document_id": d, "language": "vi", "task": task,
                "document_family_id": x["document_family_id"], "source_dataset": x["source_dataset"],
                "license_status": x["license_status"], "image_path": x["image_path"], "file_sha256": x["file_sha256"],
                "annotation_provenance": status, "second_pass": check, "human_verified": False, **extra}

    vi, aux, out = [], [], []
    keep = sorted((d for d, o in comp["ocr"].items() if o["disposition"] in ("retained", "replacement")),
                  key=lambda d: (comp["ocr"][d]["disposition"] != "retained", comp["ocr"][d]["origin"]))
    for n, d in enumerate(keep):
        o = comp["ocr"][d]
        vi.append(base("ocr", n, d, o["status"], checks.get(f"ocr|{d}"), origin=o["origin"],
                       regions=o["regions"]))
    for d, o in sorted(comp["ocr"].items(), key=lambda kv: kv[1]["origin"]):
        if o["disposition"] in ("retained", "replacement"):
            continue
        row = {"origin": o["origin"], "canonical_document_id": d, "status": o["disposition"], "human_verified": False,
               "missing_text": led[d]["missing_text"], "unboxed_dashes_detected": len(c.dashes(d)),
               "second_pass": checks.get(f"ocr|{d}")}
        (aux if o["disposition"] == "symbol_only_auxiliary" else out).append(row)

    def cellrow(x: dict) -> dict:
        return {"value": x["value"], "row_path": x["row_path"], "col_path": x["col_path"], "value_bbox": x["bbox"]}

    status_of = lambda xs: "ai_corrected" if any(x["status"] == "ai_corrected" for x in xs) else "ai_reviewed"
    for n, (d, xs) in enumerate(sorted(comp["kie"].items())):
        vi.append(base("kie", n, d, status_of(xs), [x["check"] for x in xs if "check" in x],
                       fields=[{"key": f"{' > '.join(x['row_path'])} | {' > '.join(x['col_path'])}", **cellrow(x)}
                               for x in xs]))
    for task, items in (("vqa_answer_only", comp["ao"]), ("vqa_grounded", sorted(comp["gvqa"].items()))):
        for n, (d, x) in enumerate(items):
            vi.append(base(task, n, d, x["status"], x.get("check"), question=question(x["row_path"], x["col_path"]),
                           answer=x["value"], cell_id=x["cell_id"], **cellrow(x)))

    # ---- English: the P3.3 pilot candidate's selection, unchanged
    pm = jl(PILOT / "manifest.jsonl")
    en_docs = [m for m in pm if m["selection"] == "selected" and m["language"] == "en"]
    qa = {q["question_id"]: q for q in jl(BUILD / "annotations/vqa.jsonl")}
    en = []
    for m in en_docs:
        for task, info in m["tasks"].items():
            for qid in info.get("qa_ids", [None]) if task.startswith("vqa") else [None]:
                d = m["canonical_document_id"]
                en.append({"instance_id": f"p35c-en-{sha256_bytes(f'{d}|{task}|{qid}'.encode())[:16]}",
                           "canonical_document_id": d, "language": "en", "task": task, "question_id": qid,
                           "question": qa[qid]["question_original"] if qid else None,
                           "document_family_id": m["document_family_id"], "source_dataset": m["source"],
                           "license_status": m["license_status"], "image_path": m["image_path"],
                           "file_sha256": m["file_sha256"], "annotation_provenance": "source_native",
                           "second_pass": None, "human_verified": False})

    # ---- checks and counts
    screen = {r["canonical_document_id"]: r["status"] for r in jl(OUT / "overlap_rescreen.jsonl")}
    pilot = en + vi
    tasks = ("ocr", "kie", "vqa_answer_only", "vqa_grounded")
    target = {"ocr": 150, "kie": 150, "vqa_answer_only": 300, "vqa_grounded": 150}
    deficits = []
    for lang in ("en", "vi"):
        for t in tasks:
            n = sum(x["language"] == lang and x["task"] == t for x in pilot)
            if n != target[t]:
                deficits.append(f"{lang}:{t} {n}/{target[t]}")
    bad = sorted({x["canonical_document_id"] for x in pilot if screen.get(x["canonical_document_id"]) != "distinct"})
    if bad:
        deficits.append(f"not distinct or not rescreened: {len(bad)} documents")
    pairs = collections.Counter((x["language"], x["canonical_document_id"], x.get("question")) for x in pilot
                                if x["task"].startswith("vqa"))
    if any(v > 1 for v in pairs.values()):
        deficits.append(f"repeated question on one image: {sum(v > 1 for v in pairs.values())}")

    reqs, sources = [], {}
    for x in vi:
        task = {"ocr": "ocr_document", "kie": "kie_standard"}.get(x["task"], x["task"])
        kw = ({"fields": [f["key"] for f in x["fields"]]} if x["task"] == "kie"
              else {"question": x["question"]} if x["task"].startswith("vqa") else {})
        gold = ([g["text"] for g in x["regions"]] if x["task"] == "ocr"
                else [f["value"] for f in x["fields"]] if x["task"] == "kie" else [x["answer"]])
        reqs.append(R.build_request(x["instance_id"], x["image_path"], task, "vi", **kw))
        sources[x["instance_id"]] = {"task": task, "language": "vi", "gold_strings": gold, **kw}
    errors = R.check_requests(reqs, sources)
    if errors:
        deficits.append(f"request leakage check: {len(errors)} errors")
    en_ids = {m["canonical_document_id"]: m["image_path"] for m in en_docs}
    en_reqs = [r for r in jl(PILOT / "requests.jsonl") if r["language"] == "en"]
    if len(en_reqs) != len(en) or {r["image"] for r in en_reqs} != set(en_ids.values()):
        deficits.append("EN requests do not match EN instances")

    overlay = c.overlay
    internal = json.loads((ISO / "internal_pairs.json").read_text())
    chosen = {x["canonical_document_id"] for x in pilot}
    lang_of = {x["canonical_document_id"]: x["language"] for x in pilot}
    related = collections.Counter(f"{'+'.join(sorted({lang_of[i] for i in p['pair'].split('|')}))}:{p['relation']}"
                                  for p in internal if set(p["pair"].split("|")) <= chosen)

    def stats(rows: list) -> dict:
        ids = {x["canonical_document_id"] for x in rows}
        count = lambda f: dict(sorted(collections.Counter(f(x) for x in rows).items()))
        per_doc = lambda f: dict(sorted(collections.Counter(f(d) for d in ids).items()))
        return {"instances": len(rows), "documents": len(ids), "images": len({x["file_sha256"] for x in rows}),
                "families": len({x["document_family_id"] for x in rows}),
                "dependency_groups": len({overlay[d]["split_group_id"] for d in ids}),
                "qa_pairs": sum(x["task"].startswith("vqa") for x in rows),
                "instances_by_task": count(lambda x: x["task"]), "provenance": count(lambda x: x["annotation_provenance"]),
                "licence_instances": count(lambda x: x["license_status"]), "sources": count(lambda x: x["source_dataset"]),
                "licence_documents": per_doc(lambda d: c.docs[d]["license_status"]),
                "privacy_documents": per_doc(lambda d: c.docs[d]["privacy_status"]),
                "overlap_documents": per_doc(lambda d: screen.get(d, "not_rescreened")),
                "evidence_level_documents": per_doc(lambda d: overlay[d]["evidence_level"]),
                "max_documents_per_family": max(collections.Counter(c.docs[d]["document_family_id"] for d in ids).values()),
                "second_passed_instances": sum(bool(x["second_pass"]) for x in rows),
                "caps": {name: {"cap": cap, "groups_over_cap": sum(v > cap for v in n.values()), "largest": max(n.values()),
                                "documents_over_cap": sum(v - cap for v in n.values() if v > cap)}
                         for name, cap, n in (
                             ("family", 2, collections.Counter(c.docs[d]["document_family_id"] for d in ids)),
                             ("dependency_group", 4, collections.Counter(overlay[d]["split_group_id"] for d in ids)),
                             ("vietfintab_issuer", 15, collections.Counter(c.docs[d].get("diversity_key") for d in ids
                                  if c.docs[d]["source_dataset"] == "VietFinTab" and c.docs[d].get("diversity_key")))) if n}}

    summary = {"inference_authorized": False, "human_verified": 0, "freeze_state": "candidate",
               "en": stats(en), "vi": stats(vi), "total": stats(pilot),
               "documents_in_both_languages": len({x["canonical_document_id"] for x in en}
                                                  & {x["canonical_document_id"] for x in vi}),
               "internal_related_pairs": dict(related),
               "receipts": dict(collections.Counter(r["result"] for r in jl(OUT / "receipts.jsonl"))),
               "receipt_units": dict(collections.Counter(r["unit"].split("|")[0] for r in jl(OUT / "receipts.jsonl"))),
               "controls": {"planted": len(seen), "caught": sum(seen.values())}, "disputed_items": len(found),
               "symbol_only_auxiliary": len(aux), "excluded": dict(collections.Counter(x["status"] for x in out)),
               "replacement_ocr": comp["replacements"],
               "replacement_provenance": dict(collections.Counter(
                   o["status"] for o in comp["ocr"].values() if o["disposition"] == "replacement")),
               "new_documents_for_cells": len({d for d in comp["new_docs"] if d in chosen}),
               "candidate_rejections": dict(collections.Counter(comp["rejected_candidates"].values())),
               "deficits": deficits}
    unchecked = [x["instance_id"] for x in vi if x["annotation_provenance"] == "ai_corrected" and not x["second_pass"]]
    unchecked += [x["instance_id"] for x in vi if x["task"] == "ocr" and comp["ocr"][x["canonical_document_id"]]
                  ["disposition"] == "replacement" and not x["second_pass"]]
    if unchecked:
        deficits.append(f"{len(unchecked)} corrected or replacement records without a second-pass receipt")
    dump(OUT / "vi_cohort.jsonl", vi)
    dump(OUT / "vi_symbol_only_auxiliary.jsonl", aux)
    dump(OUT / "vi_excluded.jsonl", out)
    dump(OUT / "bilingual_pilot.jsonl", pilot)
    dump(OUT / "requests.jsonl", en_reqs + reqs)
    summary["manifest_sha256"] = sha256_bytes((OUT / "bilingual_pilot.jsonl").read_bytes())
    dump(OUT / "summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    {"round1": round1, "round2": round2, "round2_add": round2_add, "disputes": disputes, "build": build}[sys.argv[1]]()
