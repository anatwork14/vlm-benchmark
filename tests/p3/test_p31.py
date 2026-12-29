import io
import json

import numpy as np
import pytest
from PIL import Image

from scripts.p3 import evidence, exclusions, review_ui
from scripts.p3.common import image_fingerprint, read_jsonl, write_jsonl
from scripts.p3.dupval import entry, synth_template, wilson
from scripts.p3.splits import assign_roles
from tests.p3 import fixtures as fx


def _level(cand: bytes, ref: dict, ref_raw: bytes | None):
    with Image.open(io.BytesIO(cand)) as im:
        c = evidence.Candidates([image_fingerprint(cand)], evidence.thumb(im)[None])
    image = Image.open(io.BytesIO(ref_raw)) if ref_raw else None
    return max((r[1] for r in evidence.signals(c, ref, image)), default=0)


def test_levels_exact_recompressed_unrelated_and_never_auto_l3():
    a, other = synth_template(1, 0, "none"), fx.render(99)
    jpg = io.BytesIO()
    Image.open(io.BytesIO(a)).save(jpg, "JPEG", quality=60)
    assert _level(a, entry(a), a) == 4
    assert _level(jpg.getvalue(), entry(a), a) == 2
    assert _level(other, entry(a), a) == 0
    assert _level(synth_template(1, 5, "one"), entry(a), a) == 2  # one changed value: adjudicate, never "confirmed"


def test_opaque_export_round_trip_is_hash_only(tmp_path):
    (tmp_path / "secret-folder").mkdir()
    raw = synth_template(2, 0, "none")
    (tmp_path / "secret-folder" / "patient-name.png").write_bytes(raw)
    (tmp_path / "ids.txt").write_text("doc-42\n")
    rows = exclusions.export([tmp_path / "secret-folder"], tmp_path / "ids.txt")
    assert "patient" not in json.dumps(rows) and "doc-42" not in json.dumps(rows)
    write_jsonl(tmp_path / "x.jsonl", rows)
    ex = exclusions.load(tmp_path / "x.jsonl")
    assert exclusions.hid("doc-42") in ex["source_id_sha256"]
    assert max(_level(raw, e, None) for e in ex["entries"]) == 4
    write_jsonl(tmp_path / "bad.jsonl", [{"kind": "source_id_sha256", "value": "plain-text-id"}])
    with pytest.raises(ValueError):
        exclusions.load(tmp_path / "bad.jsonl")


def test_publisher_split_conflict_never_reaches_evaluation():
    d = lambda c, f, s: {"canonical_document_id": c, "document_family_id": f, "original_split": s, "license_status": "x",
                         "lineage_status": "unresolved", "source_dataset": "S"}
    docs = [d("a", "f", "test"), d("b", "f", "val"), d("c", "g", "test")]
    roles = assign_roles(docs, {"a": "1", "b": "2", "c": "3"})
    assert roles == {"a": "development", "b": "development", "c": "evaluation_candidate"}


def test_decision_import_keeps_only_valid_verdicts(tmp_path):
    exp = tmp_path / "d.json"
    exp.write_text(json.dumps({"schema": "p3_review_decisions_v1", "decisions": {
        "a": {"verdicts": {"BIND": "distinct", "STARLIGHT": "maybe"}}, "b": {"privacy": "accept"}}}))
    assert review_ui.import_decisions(exp, tmp_path / "o.jsonl", "r1") == 1
    assert read_jsonl(tmp_path / "o.jsonl")[0]["reference_label"] == "BIND"
    with pytest.raises(ValueError):
        review_ui.import_decisions(exp, tmp_path / "o2.jsonl", " ")


def test_wilson_interval_does_not_claim_certainty():
    p, lo, hi = wilson(50, 50)
    assert p == 1.0 and lo < 0.95 and hi == 1.0
    assert np.isclose(wilson(0, 10)[1], 0.0)
