"""P3.2: quarantine follows source lineage only, identifier adjudication, geometric matching, orchestration."""
import io
import random

from PIL import Image, ImageDraw

from scripts.p3 import geomatch, lineage, pilot
from scripts.p3.pipeline import source_outcome


def _doc(cid, source="SROIE", oid="X00000000001", family=None, pixel=None, **kw):
    return dict({"canonical_document_id": cid, "source_dataset": source, "original_source_id": oid,
                 "upstream_source_id": f"{source}:{oid}", "document_family_id": family or f"{source}:{cid}",
                 "pixel_sha256": pixel or cid, "file_sha256": pixel or cid}, **kw)


def test_lineage_groups_ignore_issuer_and_template():
    docs = [_doc("a", family="r1", diversity_key="bank"), _doc("b", oid="X2", family="r2", diversity_key="bank"),
            _doc("c", oid="X3", family="r1"), _doc("d", oid="X4", family="r4", pixel="b")]
    g = lineage.lineage_groups(docs)["lineage"]
    assert g["a"] == g["c"]          # same source document
    assert g["a"] != g["b"]          # same issuer only
    assert g["b"] == g["d"]          # identical pixels


def test_identifier_adjudication():
    d = _doc("a", "CORD", "train-00002-521")
    assert lineage.doc_key(d) == ("cord", "train", 521)
    assert ("cord", "train", 521) in lineage.keys_in("images/cord_train_0521.png")
    assert ("cord", "val", 7) in lineage.keys_in("cord_v2_validation_007")
    identity = lambda name: lineage.keys_in(name)
    verdict = lambda refs, listed=None: lineage.adjudicate(d, refs, identity, listed)["verdict"]
    assert verdict(["cord_train_0009.png"]) == "distinct"
    assert verdict(["cord_train_0521.png"]) == "same_source"
    assert verdict(["cord_train_0009.png", "panel.png"]) == "unresolved"   # one suspect has no identity
    assert verdict([]) == "unresolved"
    assert verdict(["panel.png"], listed="manifest.jsonl") == "same_source"


def _page(seed):
    r = random.Random(seed)
    im = Image.new("RGB", (900, 1200), "white")
    d = ImageDraw.Draw(im)
    for y in range(40, 1160, 34):
        d.text((r.randint(30, 200), y), " ".join(str(r.randint(10, 10**7)) for _ in range(4)), fill="black", font_size=24)
    return im


def test_geometric_match_finds_padded_crop_and_rejects_other_page():
    page = _page(1)
    crop = page.crop((0, 0, 900, 700))
    padded = Image.new("RGB", (1000, 800), "white")
    padded.paste(crop, (50, 50))
    a = geomatch.features(page)
    assert geomatch.verify(a, geomatch.features(padded))
    assert geomatch.verify(a, geomatch.features(_page(2))) is None


def test_blocked_sources_are_not_failures(capsys):
    assert source_outcome({"A": {"state": "ACQUIRED"}, "F": {"state": "BLOCKED", "reason": "no licence"}}) == 0
    assert "no licence" in capsys.readouterr().out
    assert source_outcome({"A": {"state": "ERROR", "error": "x"}}) == 1


def test_eligibility_is_task_specific_and_excludes_held_records():
    doc = _doc("a", language="en", license_status="needs_review", annotation_provenance={"ocr_regions": "source_native"})
    ann = {"ocr": {"a": [{"regions": [{"text_nfc": "1"}]}]}, "kie": {}, "vqa": {"a": [
        {"provenance": "machine_candidate_unverified", "question_id": "q"}]}}
    assert set(pilot.eligibility(doc, {"role": "evaluation_candidate"}, ann)) == {"ocr"}
    assert pilot.eligibility(doc, {"role": "quarantine"}, ann) == {}


def test_pick_caps_family_and_is_order_independent():
    docs = [_doc(f"d{i}", family=f"f{i // 5}") for i in range(20)]
    overlay = {d["canonical_document_id"]: {"split_group_id": d["document_family_id"]} for d in docs}
    a = pilot.pick(docs, overlay, {"SROIE": 100})
    assert len(a) == 4 * pilot.CAP_FAMILY
    assert a == pilot.pick(docs[::-1], overlay, {"SROIE": 100})
