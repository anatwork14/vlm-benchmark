import io
from collections import Counter

import numpy as np
from PIL import Image, ImageDraw

from scripts.p3 import isolation as iso
from scripts.p3.common import image_fingerprint
from scripts.p3.pipeline import set_aside_partial


def _doc(root, name, im, fmt="PNG", **kw):
    b = io.BytesIO()
    im.save(b, fmt, **({"quality": 60} if fmt == "JPEG" else {}))
    (root / name).write_bytes(b.getvalue())
    fp = image_fingerprint(b.getvalue())
    return {"canonical_document_id": name, "image_path": name, "source_dataset": "s", "original_source_id": name,
            "document_family_id": name, "upstream_source_id": "UNKNOWN", "file_sha256": fp["file_sha256"],
            "pixel_sha256": fp["pixel_sha256"], "perceptual_hashes": {k: fp[k] for k in ("ahash", "dhash", "phash")}, **kw}


def _page(value):
    rng = np.random.default_rng(0)
    im = Image.fromarray(np.kron(rng.integers(0, 2, (8, 8)) * 255, np.ones((64, 64))).astype(np.uint8))
    ImageDraw.Draw(im).rectangle([200, 200, 230, 230], fill=value)
    return im


def test_recompressed_copy_linked_changed_content_not(tmp_path):
    docs = [_doc(tmp_path, "a", _page(255)), _doc(tmp_path, "b", _page(255), "JPEG"), _doc(tmp_path, "c", _page(0))]
    stats = Counter()
    pairs = iso.internal_pairs(docs, verify=iso.pixel_verifier(docs, tmp_path), stats=stats)
    assert [p["pair"] for p in pairs] == ["a|b"]
    assert stats["multi_hash_failed_pixel_check"] == 2


def test_lineage_group_is_linear_and_still_one_group(tmp_path):
    docs = [_doc(tmp_path, f"d{i:02d}", _page(i * 10), document_family_id="f") for i in range(20)]
    pairs = iso.internal_pairs(docs, verify=lambda i, js: np.zeros(len(js), bool))
    assert len(pairs) == 19
    assert len(set(iso.build_groups(docs, pairs)["confirmed"].values())) == 1


def test_interrupted_build_is_renamed_not_deleted(tmp_path):
    out = tmp_path / "p3-x"
    (out / "images").mkdir(parents=True)
    dest = set_aside_partial(out)
    assert not out.exists() and (dest / "images").is_dir()


def test_repeated_and_broken_annotations_are_quarantined_not_repaired():
    from scripts.p3.build import quarantine_invalid
    docs = [{"canonical_document_id": c, "image_width": 10, "image_height": 10,
             "annotation_types": {"vqa": "available", "ocr_regions": "available"},
             "annotation_provenance": {"vqa": "source_native", "ocr_regions": "source_native"}} for c in ("a", "b")]
    q = lambda qid, cid, ans: {"question_id": qid, "canonical_document_id": cid, "answers_original": [ans]}
    ocr = [{"canonical_document_id": "a", "regions": [{"text_original": "\ufffd", "text_nfc": "\ufffd", "bbox": [0, 0, 1, 1]}]}]
    kept_ocr, qa, bad = quarantine_invalid(docs, ocr, [q("same", "a", "1"), q("same", "a", "1"),
                                                       q("clash", "b", "1"), q("clash", "b", "2")])
    assert kept_ocr == [] and [x["question_id"] for x in qa] == ["same"] and len(bad) == 3
    assert docs[0]["annotation_types"] == {"vqa": "available", "ocr_regions": "unavailable"}
    assert docs[1]["annotation_types"]["vqa"] == "unavailable"
