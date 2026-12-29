"""Public statistical profile of the pilot candidate (counts and quantiles only; no ids or content).

    python -m scripts.p3.pilot_profile <canonical-build>   -> docs/p3/p3_3_pilot_composition.md"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

from .common import read_json, read_jsonl, sha256_bytes, sub

OUT = Path("docs/p3/p3_3_pilot_composition.md")


def quantiles(v: list) -> list:
    v = sorted(v)
    return [v[0], v[len(v) // 4], v[len(v) // 2], v[3 * len(v) // 4], v[-1]] if v else ["-"] * 5


def table(head: list, rows: list) -> str:
    line = lambda r: "| " + " | ".join(str(x) for x in r) + " |"
    return "\n".join([line(head), "|" + "---|" * len(head)] + [line(r) for r in rows])


def main(argv=None):
    build = Path((argv or sys.argv[1:])[0])
    pdir = sub("reports").parent / "pilot" / f"v0.1-{build.name}"
    s = read_json(pdir / "summary.json")
    sel = [m for m in read_jsonl(pdir / "manifest.jsonl") if m["selection"] == "selected"]
    docs = {d["canonical_document_id"]: d for d in read_jsonl(build / "documents.jsonl")}
    qa = {q["question_id"]: q for q in read_jsonl(build / "annotations" / "vqa.jsonl")}
    ann = read_json(sub("reports") / f"annotation_qa_{build.name}.json")
    items = [(m, t, i) for m in sel for t, v in m["tasks"].items() for i in v.get("qa_ids", [])]
    area = []
    for m, t, i in items:
        if t == "vqa_grounded":
            d = docs[m["canonical_document_id"]]
            area += [round(100 * (b[2] - b[0]) * (b[3] - b[1]) / (d["image_width"] * d["image_height"]), 2)
                     for b in (r["bbox_px"] for r in qa[i]["evidence"]["regions"])]
    per_image = Counter(sum(len(v.get("qa_ids", [])) for v in m["tasks"].values()) for m in sel)
    fams = Counter(m["document_family_id"] for m in sel)
    count = lambda f: sorted(Counter(f(m) for m in sel).items(), key=lambda x: -x[1])
    q = ["min", "p25", "median", "p75", "max"]
    text = [
        "# P3.3 pilot candidate: composition and statistical profile", "",
        f"State `{s['state']}`, build `{build.name}`. Selected from metadata and hashes only; no model output used. "
        f"**Human-verified annotations: 0.** Digest of the private manifest: `{sha256_bytes((pdir / 'manifest.jsonl').read_bytes())}`.",
        "", "## Cells (instances: OCR and KIE = one image; VQA = one QA pair, in one track only)",
        table(["cell", "instances", "target"], [[k, c["instances"], c["target"]] for k, c in sorted(s["cells"].items())]),
        "", f"Total **{s['instances']}** instances on **{s['images']}** images ({s['reserve']} reserve), {s['qa_pairs']} QA pairs, "
        f"{s['ocr_regions']:,} OCR regions, {s['kie_fields']} KIE fields. Infeasible: {', '.join(s['infeasible_cells'])} "
        "(Vietnamese KIE and VQA: no source-native annotation in any eligible source; English OCR: SROIE OCR excluded as "
        "truncated at commas).",
        "", "## Images by source, language, document type",
        table(["source", "images", "instances"], [[k, v, s["instances_by_source"][k]] for k, v in count(lambda m: m["source"])]), "",
        table(["language", "images"], count(lambda m: m["language"])), "",
        table(["document type", "images"], count(lambda m: m["domain"])), "",
        f"Unique images {len({m['pixel_sha256'] for m in sel})}; document families {s['families']}; dependency groups "
        f"{s['dependency_groups']}; families with more than one image {sum(v > 1 for v in fams.values())}. "
        f"Largest source: {s['largest_source_share'][0]} ({s['largest_source_share'][1]} images). "
        f"Largest issuer or template key: {s['largest_template_or_issuer_count']} images.",
        "", "## Distributions", table(["measure"] + q, [
            ["question length (characters)"] + quantiles([len(qa[i]["question_original"]) for *_, i in items]),
            ["answer length (characters)"] + quantiles([len(str(qa[i]["answers_original"][0])) for *_, i in items]),
            ["image resolution (megapixels)"] + quantiles([round(docs[m["canonical_document_id"]]["image_width"]
                                                                 * docs[m["canonical_document_id"]]["image_height"] / 1e6, 2) for m in sel]),
            ["evidence region area (% of image)"] + quantiles(area)]), "",
        f"Numeric-typed answers {sum(qa[i].get('answer_type') == 'number' for *_, i in items)} of {len(items)} QA; "
        f"evidence regions {len(area)}.", "",
        table(["QA per image", "images"], sorted(per_image.items())),
        "", "## Eligibility, licence and privacy",
        table(["licence screen", "images"], count(lambda m: m["license_status"])), "",
        table(["privacy screen", "images"], count(lambda m: m["privacy_status"])), "",
        table(["evidence level", "images"], count(lambda m: m["evidence_level"])), "",
        f"Overlap screen `{s['screen_detector']}`: every selected image is `distinct` against the local references only. "
        f"Images with items dropped for failing annotation checks: {s['images_with_items_failing_contract_checks']}.",
        "", "## Annotation completeness", table(["source and type", "items", "hard failures"],
                                               [[k, v["items"], v.get("hard_fail", 0)] for k, v in ann["checks"].items()]), ""]
    OUT.write_text("\n".join(text), encoding="utf8")
    print(OUT)


if __name__ == "__main__":
    main()
