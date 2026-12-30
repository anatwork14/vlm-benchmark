"""P3.7: AI correction of ViFoodLabel records, then independent verification.

    python -m scripts.p3.p37_correct ocr        # word-fix packets for records wrong in only 1-3 words
    python -m scripts.p3.p37_correct verify     # packets for a second reviewer: corrected KIE, corrected OCR, derived QA
A corrected record counts only if the second reviewer accepts it (provenance ai_corrected). Questions are templates
filled from the publisher or corrected value and count only if accepted (provenance ai_derived_verified).
"""
import collections
import json
import re
import sys
from pathlib import Path

from .common import sha256_bytes
from .p36_newsources import words

WORK = Path("private/p3/p3_7")
REVIEWS = [Path("private/p3/p3_6/new/review"), WORK / "vifood"]
FIX, VER = WORK / "ocr_fix", WORK / "verify"


def h(s: str) -> str:
    return sha256_bytes(s.encode())


def jl(p) -> list[dict]:
    return [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()]


def audited() -> dict:
    """ViFoodLabel first-pass result per image id: record, privacy, verdicts, planted-field names."""
    inv = {r["id"]: r for r in jl("private/p3/p3_6/new/inventory.jsonl") if r["source"] == "ViFoodLabel"}
    distinct = {r["canonical_document_id"] for r in jl("private/p3/p3_6/new/overlap.jsonl") if r["status"] == "distinct"}
    out = {}
    for rv in REVIEWS:
        controls = json.loads((rv / "control_key.json").read_text())
        for m in json.loads((rv / "meta.json").read_text()):
            p = rv / "out" / f"{m['key']}.json"
            if m["id"] in inv and m["id"] in distinct and p.exists():
                r = json.loads(p.read_text())
                out[m["id"]] = {"rec": inv[m["id"]], "privacy": r["privacy"]["level"],
                                "items": {x["id"]: x for x in r.get("items") or []},
                                "planted": {k.split("|")[1] for k in controls if k.startswith(m["id"] + "|")}}
    return out


def spread(ids: list[str], data: dict, n: int, tag: str) -> list[str]:
    """One per manufacturer before any manufacturer repeats, never more than 4."""
    ids = sorted(ids, key=lambda i: h(tag + i))
    picked, per = [], collections.Counter()
    for limit in range(1, 5):
        for i in ids:
            g = data[i]["rec"]["group"]
            if len(picked) < n and i not in picked and per[g] < limit:
                picked.append(i)
                per[g] += 1
    return picked


def ocr_fix_packets() -> None:
    data, tokens = audited(), words()
    ids = []
    for i, a in data.items():
        o = a["items"].get("ocr", {})
        if (a["privacy"] != "personal" and o.get("verdict") == "WRONG" and not o.get("missing")
                and 0 < len(o.get("lines") or []) <= 3):
            ids.append(i)
    for d in ("packets", "out"):
        (FIX / d).mkdir(parents=True, exist_ok=True)
    meta = []
    for n, i in enumerate(spread(ids, data, 70, "ocrfix|"), 1):
        a, key = data[i], f"R{n:03d}"
        w = tokens[a["rec"]["source_id"]]
        bad = [j for j in a["items"]["ocr"]["lines"] if isinstance(j, int) and 0 <= j < len(w)]
        text = [f"# {key}", f"image: {Path(a['rec']['path']).resolve()}", "",
                f"flagged word indices: {bad}", "reviewer note: " + str(a["items"]["ocr"].get("issue", "")), "",
                "[index, text, x%, y% of top-left corner]"]
        text += [f"{j}\t{x['text']}\t{x['box_pct'][0]}\t{x['box_pct'][1]}" for j, x in enumerate(w)]
        (FIX / "packets" / f"{key}.md").write_text("\n".join(text) + "\n", encoding="utf-8")
        meta.append({"key": key, "id": i, "flagged": bad})
    (FIX / "meta.json").write_text(json.dumps(meta, indent=0))
    (FIX / "INSTRUCTIONS.md").write_text("""# Word-level OCR correction
For each key: Read packets/KEY.md, VIEW the image (crop/enlarge the flagged places with
/home/anbui/projects/vlm-benchmark-p3/.venv-p3/bin/python -I), and write out/KEY.json:
{"key":"R001","fixes":[{"index":12,"text":"correct printed text of that word box"}],"cannot":false}
Copy exactly what is printed (keep the source's spelling; do not tidy). Fix only words that are wrong; check the
flagged indices but do not assume the note is right. A word box that holds no printed text gets "text": "".
If any flagged word is illegible, or the record also lacks visible text or has misplaced boxes, set "cannot": true.
Write only into out/ and your scratch folder. No network, no git.
""", encoding="utf-8")
    print(len(ids), "eligible,", len(meta), "packets")


QUESTIONS = {"net_weight": "Khối lượng tịnh hoặc thể tích thực ghi trên nhãn là bao nhiêu?",
             "origin": "Theo nhãn, sản phẩm có xuất xứ từ đâu?",
             "manufacturer": "Đơn vị nào sản xuất sản phẩm này?",
             "product_name": "Tên sản phẩm ghi trên nhãn là gì?"}


def corrected_kie(a: dict) -> tuple[dict, bool]:
    """Publisher record with the first reviewer's proposals applied; False if a failing field has no usable proposal.

    A field that carried a planted error gets the first reviewer's reading of the image, like any other; either way the
    value counts only if the second reviewer accepts it."""
    kie, complete = {}, True
    for field, value in a["rec"].get("kie", {}).items():
        if value in ("", [], {}, None):
            continue
        x = a["items"].get(f"kie:{field}", {"verdict": "UNVERIFIABLE"})
        if x["verdict"] == "OK":
            kie[field] = value
        elif x["verdict"] == "WRONG" and type(x.get("proposed")) is type(value) and x.get("proposed"):
            kie[field] = x["proposed"]
        else:
            complete = False
    return kie, complete and bool(kie)


def publisher_kie_ok(a: dict) -> bool:
    fields = [f for f, v in a["rec"].get("kie", {}).items() if v not in ("", [], {}, None)]
    return bool(fields) and not a["planted"] & {f"kie:{f}" for f in fields} and all(
        a["items"].get(f"kie:{f}", {}).get("verdict") == "OK" for f in fields)


def fixed_words() -> dict:
    """image id -> corrected word list (only records the corrector did not give up on)."""
    tokens, out = words(), {}
    data = audited()
    for m in json.loads((FIX / "meta.json").read_text()):
        p = FIX / "out" / f"{m['key']}.json"
        if not p.exists():
            continue
        r = json.loads(p.read_text())
        if r.get("cannot") or not r.get("fixes"):
            continue
        w = [dict(x) for x in tokens[data[m["id"]]["rec"]["source_id"]]]
        for f in r["fixes"]:
            w[f["index"]]["text"] = f["text"]
        out[m["id"]] = [x for x in w if x["text"].strip()]
    return out


def norm_tokens(s: str) -> list[str]:
    return [t for t in (re.sub(r"[^\w%]+", "", x.casefold()) for x in s.split()) if t]


def evidence(value: str, w: list[dict]) -> list[float] | None:
    """Box (percent) of the one place where the value's words occur consecutively; None if absent or repeated."""
    want = norm_tokens(value)
    seq = [(norm_tokens(x["text"]), x["box_pct"]) for x in w]
    flat = [(t, b) for toks, b in seq for t in toks]
    hits = [i for i in range(len(flat) - len(want) + 1) if want and [t for t, _ in flat[i:i + len(want)]] == want]
    if len(hits) != 1:
        return None
    boxes = [b for _, b in flat[hits[0]:hits[0] + len(want)]]
    x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
    x1, y1 = max(b[0] + b[2] for b in boxes), max(b[1] + b[3] for b in boxes)
    return [round(v, 2) for v in (x0, y0, x1, y1)] if y1 - y0 < 25 else None


def candidate_questions(a: dict, w: list[dict]) -> list[dict]:
    kie, _ = corrected_kie(a)
    out = []
    for field, question in QUESTIONS.items():
        v = kie.get(field)
        if isinstance(v, str) and 0 < len(v.split()) <= 14:
            out.append({"field": field, "question": question, "answer": v.strip()})
    for k, v in (kie.get("nutrition_value") or {}).items():
        if isinstance(v, str) and v.strip() and len(v.split()) <= 4:
            out.append({"field": f"nutrition:{k}", "question": f"Theo bảng dinh dưỡng trên nhãn, giá trị ghi cho "
                        f"\"{k.strip(' :')}\" là bao nhiêu?", "answer": v.strip()})
    for q in out:
        q["evidence_pct"] = evidence(q["answer"], w)
    return sorted(out, key=lambda q: h(f"q|{a['rec']['id']}|{q['field']}"))


def verify_packets() -> None:
    from PIL import Image, ImageDraw
    data, tokens, fixed = audited(), words(), fixed_words()
    safe = [i for i, a in data.items() if a["privacy"] in ("none", "organisation_only")]
    kie_ids = spread([i for i in safe if not publisher_kie_ok(data[i]) and corrected_kie(data[i])[1]
                      and "kie" in data[i]["rec"]["tasks"]], data, 70, "kie|")
    ocr_ids = [i for i in safe if i in fixed]
    qa = {}
    for i in safe:
        if "kie" not in data[i]["rec"]["tasks"]:
            continue
        qs = candidate_questions(data[i], fixed.get(i) or tokens[data[i]["rec"]["source_id"]])
        grounded = next((q for q in qs if q["evidence_pct"]), None)
        rest = [q for q in qs if q is not grounded]
        if grounded and rest:
            qa[i] = [dict(grounded, task="vqa_grounded"), dict(rest[0], task="vqa_answer_only", evidence_pct=None)]
    # reuse the images already being verified, then add others, one manufacturer at a time
    first = [i for i in qa if i in set(kie_ids) | set(ocr_ids)]
    qa_ids = spread(first, data, 160, "qa|")
    qa_ids += spread([i for i in qa if i not in qa_ids], data, 160 - len(qa_ids), "qa|")
    images = sorted(set(kie_ids) | set(ocr_ids) | set(qa_ids), key=lambda i: h("ver|" + i))
    for d in ("packets", "out", "overlay"):
        (VER / d).mkdir(parents=True, exist_ok=True)
    pool = [f"{i}|qa:{n}" for i in qa_ids for n, q in enumerate(qa[i]) if re.search(r"\d", q["answer"])]
    planted = set(sorted(pool, key=lambda x: h("vctl|" + x))[:30])
    controls, meta = {}, []
    for n, i in enumerate(images, 1):
        a, key = data[i], f"W{n:03d}"
        path = Path(a["rec"]["path"]).resolve()
        text, items = [f"# {key}", f"image: {path}", ""], []
        record = {"key": key, "id": i}
        if i in qa_ids:
            record["qa"] = qa[i]
            boxed = next(q for q in qa[i] if q["evidence_pct"])
            im = Image.open(path).convert("RGB")
            x0, y0, x1, y1 = boxed["evidence_pct"]
            ImageDraw.Draw(im).rectangle([x0 * im.width / 100, y0 * im.height / 100, x1 * im.width / 100,
                                          y1 * im.height / 100], outline=(255, 0, 0), width=max(3, im.width // 400))
            im.thumbnail((2000, 2000))
            over = (VER / "overlay" / f"{key}.jpg").resolve()
            im.save(over, quality=90)
            text += [f"evidence box of the grounded question, drawn in red: {over}", "", "## questions"]
            for k, q in enumerate(qa[i]):
                shown = q["answer"]
                if f"{i}|qa:{k}" in planted:
                    pos = [j for j, c in enumerate(shown) if c.isdigit()]
                    j = pos[int(h(key)[:6], 16) % len(pos)]
                    shown = shown[:j] + str((int(shown[j]) + 3) % 10) + shown[j + 1:]
                    controls[f"{i}|qa:{k}"] = {"true": q["answer"], "shown": shown}
                items.append(f"qa:{k}")
                text.append(json.dumps({"id": f"qa:{k}", "question": q["question"], "answer": shown,
                                        "grounded": bool(q["evidence_pct"])}, ensure_ascii=False))
        if i in kie_ids:
            record["kie"] = corrected_kie(a)[0]
            text += ["", "## key information record"]
            for field, value in record["kie"].items():
                items.append(f"kie:{field}")
                text.append(json.dumps({"id": f"kie:{field}", "field": field, "value": value}, ensure_ascii=False))
        if i in ocr_ids:
            record["ocr"] = fixed[i]
            items.append("ocr")
            text += ["", f"## item id `ocr`: {len(fixed[i])} words [index, text, x%, y%]"]
            text += [f"{j}\t{x['text']}\t{x['box_pct'][0]}\t{x['box_pct'][1]}" for j, x in enumerate(fixed[i])]
        (VER / "packets" / f"{key}.md").write_text("\n".join(text) + "\n", encoding="utf-8")
        record["items"] = items
        meta.append(record)
    (VER / "meta.json").write_text(json.dumps(meta, ensure_ascii=False))
    (VER / "control_key.json").write_text(json.dumps(controls, ensure_ascii=False, indent=0))
    (VER / "INSTRUCTIONS.md").write_text("""# Independent verification
The image is the only ground truth. These records were produced by another AI; some contain errors.
For each key: Read packets/KEY.md, VIEW the image (and the overlay if listed), judge EVERY item id, write out/KEY.json:
{"key":"W001","items":[{"id":"qa:0","verdict":"OK"},{"id":"kie:origin","verdict":"WRONG","issue":"short reason"}]}
Verdicts: OK, WRONG, AMBIGUOUS, UNVERIFIABLE.
- qa: the question has exactly one defensible answer on this label and the given answer is it, character for character
  in digits, units and diacritics (letter case aside). If the label gives several values (per 100 g and per serving, two
  columns, two languages with different numbers) and the question does not say which: AMBIGUOUS. If grounded, the red
  box must cover exactly where the answer is printed (and belong to the asked row), otherwise WRONG.
- kie: the value is complete and exactly what is printed for that field; a missing or scrambled item is WRONG.
- ocr: every word right and no clearly legible text missing.
Write only into out/ and your scratch folder. No network, no git. No scripted verdicts. Crop and enlarge with
/home/anbui/projects/vlm-benchmark-p3/.venv-p3/bin/python -I when text is small.
""", encoding="utf-8")
    keys = [m["key"] for m in meta]
    print("images", len(meta), "kie", len(kie_ids), "ocr", len(ocr_ids), "qa images", len(qa_ids), "controls",
          len(controls), "batches", [(keys[j], keys[min(j + 45, len(keys)) - 1]) for j in range(0, len(keys), 45)])


if __name__ == "__main__":
    {"ocr": ocr_fix_packets, "verify": verify_packets}[sys.argv[1]]()
