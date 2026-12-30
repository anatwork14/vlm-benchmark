"""P3.7: inventory and audit packets for the English replacements.

    python -m scripts.p3.p37_english_packets
VRDU ad-buy: first page of documents whose header fields all appear on that page (line items are not used).
HierText validation: text-dense pages with few illegible, vertical or handwritten lines.
Writes private/p3/p3_7/english/.
"""
import collections
import gzip
import json
import re
import tarfile
from pathlib import Path

import pypdfium2 as pdfium

from .common import canonical_json, sha256_bytes

ENG = Path("private/p3/p3_7/english")
ACQ = ENG / "acq"
HEADER = ["advertiser", "agency", "contract_num", "flight_from", "flight_to", "gross_amount", "product",
          "tv_address", "property"]
N_VRDU, N_HIER = 240, 300
BATCH = {"K": 40, "H": 60}


def h(s: str) -> str:
    return sha256_bytes(s.encode())


def vrdu() -> list[dict]:
    ok = []
    for line in gzip.open(ACQ / "vrdu/dataset.jsonl.gz", "rt", encoding="utf-8"):
        x = json.loads(line)
        ann = {e[0]: e[1] for e in x["annotations"] if len(e) == 2 and isinstance(e[0], str)}
        first = {n: [m for m in ann[n] if m[1][0] == 0] for n in HEADER if n in ann}
        if not first or not all(first.values()):
            continue
        kie = {n: " ".join(v[0][0].split()) for n, v in first.items()}
        station = re.sub(r"\W", "", kie.get("property") or kie.get("tv_address") or x["filename"]).upper()[:12]
        ok.append({"file": x["filename"], "kie": kie, "group": f"vrdu-station:{station}",
                   "evidence": {n: v[0][1][1:] for n, v in first.items()}})
    ok.sort(key=lambda r: h("p37|" + r["file"]))
    picked, per = [], collections.Counter()
    for limit in range(1, 5):
        for r in ok:
            if len(picked) < N_VRDU and r not in picked and per[r["group"]] < limit:
                picked.append(r)
                per[r["group"]] += 1
    out = []
    for r in picked:
        cid = "vrdu-" + Path(r["file"]).stem[:18]
        path = ENG / "images" / f"{cid}.png"
        if not path.exists():
            doc = pdfium.PdfDocument(ACQ / "vrdu" / Path(r["file"]).name)
            doc[0].render(scale=2).to_pil().convert("RGB").save(path)
            doc.close()
        out.append({"id": cid, "source": "VRDU-AdBuy", "path": str(path), "family": f"vrdu:{r['file']}",
                    "group": r["group"], "tasks": ["kie"], "provenance": "publisher_human", "kie": r["kie"],
                    "evidence_norm": r["evidence"]})
    return out


def hiertext() -> list[dict]:
    data = json.load(gzip.open(ACQ / "hiertext/validation.jsonl.gz", "rt", encoding="utf-8"))["annotations"]
    cand = []
    for a in data:
        lines = [x for p in a["paragraphs"] for x in p["lines"]]
        legible = [x for x in lines if x["legible"]]
        if (25 <= len(legible) <= 110 and (len(lines) - len(legible)) / len(lines) <= 0.08
                and sum(x["vertical"] or x["handwritten"] for x in legible) / len(legible) <= 0.05):
            cand.append((a["image_id"], legible, [x for x in lines if not x["legible"]]))
    cand.sort(key=lambda r: h("p37|" + r[0]))
    want = {i: (leg, ill) for i, leg, ill in cand[:N_HIER]}
    with tarfile.open(ACQ / "hiertext/validation.tgz", "r|gz") as tar:
        for m in tar:
            name = Path(m.name).stem
            if m.isfile() and name in want and m.name.endswith(".jpg"):
                (ENG / "images" / f"hiertext-{name}.jpg").write_bytes(tar.extractfile(m).read())
    out = []
    for i, (legible, illegible) in sorted(want.items()):
        path = ENG / "images" / f"hiertext-{i}.jpg"
        if path.exists():
            out.append({"id": f"hiertext-{i}", "source": "HierText", "path": str(path), "family": f"hiertext:{i}",
                        "group": f"hiertext:{i}", "tasks": ["ocr"], "provenance": "publisher_human",
                        "lines": [{"text": x["text"], "vertices": x["vertices"]} for x in legible],
                        "ignore_regions": [x["vertices"] for x in illegible]})
    return out


def alter(value: str, key: str) -> str:
    pos = [i for i, c in enumerate(value) if c.isdigit()] or [i for i, c in enumerate(value) if c.isalpha()]
    i = pos[int(h(key)[:6], 16) % len(pos)]
    c = value[i]
    new = str((int(c) + 3) % 10) if c.isdigit() else ("e" if c.lower() != "e" else "a")
    return value[:i] + new + value[i + 1:]


HIER_RULES = """
## HierText packets (keys H###)
First decide "document": true only if the image is mainly flat printed or displayed matter meant to be read (page,
poster, menu, label, packaging, sign board, certificate, slide, screenshot, book cover) filling most of the frame; a
street or interior scene with incidental signs is false. Add it as a top-level field "document".
If document is false, or privacy level is "personal", set "items": [{"id":"ocr","verdict":"UNVERIFIABLE"}] and move on.
Otherwise audit `ocr`: WRONG if any listed line has a wrong word, digit or character that changes content, or if
clearly legible text is absent from the list (tiny unreadable text does not count). Case is as printed.
"""
KIE_RULES = """
## VRDU packets (keys K###): TV political-advertising order forms (page 1)
Audit every kie item: the value must be what the form states for that field (advertiser, agency, contract number,
flight start/end dates, gross amount, product, TV station address, station/property). Line breaks and case do not matter.
Additionally, for privacy level "personal", add to "privacy": "boxes": [[x0,y0,x1,y1],...] - pixel rectangles (of the
image as stored) that together cover EVERY personal item completely - and "kie_overlap": true if any of them touches
text that is one of the kie values, else false. Be exhaustive: a missed name makes the redacted copy unsafe.
"""


def main():
    (ENG / "images").mkdir(parents=True, exist_ok=True)
    rows = vrdu() + hiertext()
    for r in rows:
        r["file_sha256"] = sha256_bytes(Path(r["path"]).read_bytes())
    (ENG / "inventory.jsonl").write_text("".join(canonical_json(r) + "\n" for r in rows), encoding="utf-8")
    rv = ENG / "review"
    for d in ("packets", "out"):
        (rv / d).mkdir(parents=True, exist_ok=True)
    kpool = [f"{r['id']}|{k}" for r in rows if r["source"] == "VRDU-AdBuy" for k, v in r["kie"].items()
             if re.search(r"\d", v)]
    hpool = [r["id"] for r in rows if r["source"] == "HierText"]
    planted = set(sorted(kpool, key=lambda x: h("ctl|" + x))[:24]) | set(sorted(hpool, key=lambda x: h("ctl|" + x))[:30])
    controls, meta, n = {}, [], collections.Counter()
    for r in sorted(rows, key=lambda r: h("order|" + r["id"])):
        prefix = "K" if r["source"] == "VRDU-AdBuy" else "H"
        n[prefix] += 1
        key = f"{prefix}{n[prefix]:03d}"
        text = [f"# {key}", f"image: {Path(r['path']).resolve()}", "", "## annotation items to audit"]
        if prefix == "K":
            ids = []
            for field, value in r["kie"].items():
                if f"{r['id']}|{field}" in planted:
                    shown = alter(value, key + field)
                    controls[f"{r['id']}|kie:{field}"] = {"true": value, "shown": shown}
                    value = shown
                ids.append(f"kie:{field}")
                text.append(json.dumps({"id": f"kie:{field}", "field": field, "value": value}, ensure_ascii=False))
        else:
            ids = ["ocr"]
            lines = [x["text"] for x in r["lines"]]
            if r["id"] in planted:
                i = max(range(len(lines)), key=lambda j: (bool(re.search(r"\d", lines[j])), len(lines[j])))
                shown = alter(lines[i], key)
                controls[f"{r['id']}|ocr"] = {"true": lines[i], "shown": shown, "line": i}
                lines[i] = shown
            text += [f"## item id `ocr`: {len(lines)} lines [index, text]"]
            text += [f"{i}\t{t}" for i, t in enumerate(lines)]
        (rv / "packets" / f"{key}.md").write_text("\n".join(text) + "\n", encoding="utf-8")
        meta.append({"key": key, "id": r["id"], "source": r["source"], "ids": ids})
    (rv / "meta.json").write_text(json.dumps(meta, indent=0))
    (rv / "control_key.json").write_text(json.dumps(controls, ensure_ascii=False, indent=0))
    base = Path("private/p3/p3_6/review/INSTRUCTIONS.md").read_text(encoding="utf-8")
    (rv / "INSTRUCTIONS.md").write_text(base + KIE_RULES + HIER_RULES, encoding="utf-8")
    for p, size in BATCH.items():
        keys = sorted(m["key"] for m in meta if m["key"].startswith(p))
        print(p, len(keys), [(keys[i], keys[min(i + size, len(keys)) - 1]) for i in range(0, len(keys), size)])
    print("controls", len(controls), "groups", len({r["group"] for r in rows if r["source"] == "VRDU-AdBuy"}))


if __name__ == "__main__":
    main()
