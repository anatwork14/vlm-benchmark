import json

from scripts.p3 import p37_owner as o
from scripts.p3.common import sha256_bytes


def write(tmp_path, ids, status="distinct", complete=True, **override):
    screen = tmp_path / "SCOPE.screen.jsonl"
    screen.write_text("".join(json.dumps({"canonical_document_id": i, "status": status, "hits": []}) + "\n" for i in ids))
    m = {"protocol": "owner-screen-v2", "project": "SCOPE", "config": "c", "references": 3,
         "unreadable_references": 0, "owner_declares_complete": complete, "excluded_populations": [],
         "results_sha256": sha256_bytes(screen.read_bytes()),
         "candidate_list_sha256": sha256_bytes("\n".join(sorted(ids)).encode()), **override}
    (tmp_path / "SCOPE.screen.manifest.json").write_text(json.dumps(m))


def test_missing_result_is_not_received(tmp_path):
    assert o.check("SCOPE", tmp_path, ["a"], "c")["state"] == "NOT_RECEIVED"


def test_valid_result_holds_every_non_distinct_candidate(tmp_path):
    write(tmp_path, ["a", "b"], status="ambiguous")
    r = o.check("SCOPE", tmp_path, ["a", "b"], "c")
    assert r["state"] == "COMPLETE" and r["held"] == ["a", "b"]


def test_declared_omission_is_partial(tmp_path):
    write(tmp_path, ["a"], complete=False)
    assert o.check("SCOPE", tmp_path, ["a"], "c")["state"] == "PARTIAL"


def test_tampered_or_stale_results_are_rejected(tmp_path):
    write(tmp_path, ["a", "b"])
    for ids, config in ((["a", "b", "c"], "c"), (["a", "b"], "other-detector")):
        assert o.check("SCOPE", tmp_path, ids, config)["state"] == "REJECTED"
    with open(tmp_path / "SCOPE.screen.jsonl", "a") as f:
        f.write(json.dumps({"canonical_document_id": "z", "status": "distinct", "hits": []}) + "\n")
    assert o.check("SCOPE", tmp_path, ["a", "b"], "c")["state"] == "REJECTED"


# --- SROIE transcript recovery ---------------------------------------------
import pytest

from scripts.p3 import p37_sroie as s
from scripts.p3.adapters.base import ocr_region

BOX = "1,2,3,2,3,4,1,4,"


@pytest.mark.parametrize("text", [
    "NO 2 & 4, JALAN BAYU 4, BANDAR SERI ALAM,",       # embedded and trailing commas
    ",", ",,leading", "",                               # empty fields around or instead of text
    '"SDN, BHD" said \'x\'', 'unbalanced " quote, here',  # quotes are literal text, not CSV quoting
    "RM 1,234.50; (GST @6%): -0.01 ... *** //",         # several punctuation marks
    "Số 12, đường Lê Lợi, Quận 1", "收据，合计, 10",      # Unicode, including a full-width comma
    "  padded, text  ",
])
def test_transcript_survives_parsing_and_ingestion(text):
    box, out = s.parse_box_line(BOX + text + "\r\n")
    assert box == [1, 2, 3, 2, 3, 4, 1, 4] and out == text
    if text.strip():
        region = ocr_region(out, bbox=[1, 2, 3, 4], lang="unknown", rtype="line")
        assert region["text_original"] == text and region["text_nfc"].count(",") == text.count(",")


def test_multiline_file_keeps_every_line_apart():
    got = s.parse_box_file("\ufeff" + BOX + "a, b\r\n\r\n" + BOX + "c,d\n")
    assert [t for _, t in got] == ["a, b", "c,d"]


@pytest.mark.parametrize("bad", ["1,2,3,4,text", "1,2,3,2,3,4,1,,x"])
def test_missing_or_empty_coordinates_are_errors(bad):
    with pytest.raises(ValueError):
        s.parse_box_line(bad)


def test_the_mirror_parser_would_fail_these():
    line = BOX + "NO 2, JALAN"
    assert line.strip().split(",")[8] != s.parse_box_line(line)[1]


# corrections, redaction and selection ---------------------------------------------------------------------------------
from scripts.p3 import p37_correct, p37_qualify, p37_redact  # noqa: E402


def _audited(kie, verdicts, planted=()):
    return {"rec": {"id": "d1", "kie": kie}, "planted": set(planted),
            "items": {f"kie:{f}": {"verdict": v, **p} for f, (v, p) in verdicts.items()}}


def test_corrected_kie_applies_proposals_only_when_usable():
    a = _audited({"origin": "Viet Nam", "net_weight": "50 g", "empty": ""},
                 {"origin": ("OK", {}), "net_weight": ("WRONG", {"proposed": "500 g"})})
    assert p37_correct.corrected_kie(a) == ({"origin": "Viet Nam", "net_weight": "500 g"}, True)
    a["items"]["kie:net_weight"] = {"verdict": "WRONG", "proposed": ["500 g"]}  # wrong type: unusable
    assert p37_correct.corrected_kie(a)[1] is False
    assert not p37_correct.publisher_kie_ok(a)


def test_planted_field_is_not_publisher_audited_and_takes_the_readers_value():
    a = _audited({"origin": "Viet Nam"}, {"origin": ("WRONG", {"proposed": "Viet Nam."})}, planted={"kie:origin"})
    assert p37_correct.corrected_kie(a) == ({"origin": "Viet Nam."}, True)  # still needs the second reviewer
    a["items"]["kie:origin"] = {"verdict": "OK"}  # a missed planted error must not count as publisher-audited
    assert not p37_correct.publisher_kie_ok(a)


def test_evidence_needs_exactly_one_occurrence():
    w = [{"text": "Net:", "box_pct": [0, 0, 5, 2]}, {"text": "500g", "box_pct": [6, 0, 5, 2]}]
    assert p37_correct.evidence("500g", w) == [6, 0, 11, 2]
    assert p37_correct.evidence("500g", w + w) is None
    assert p37_correct.evidence("250g", w) is None


def test_redaction_drops_touched_unlocated_and_failed_fields():
    kie = {"a": "1", "b": "2", "c": "3", "d": "4"}
    ev = {"a": [0.0, 0.0, 0.1, 0.1], "b": [0.5, 0.5, 0.6, 0.6], "d": [0.8, 0.8, 0.9, 0.9]}
    got = p37_redact.surviving_fields(kie, ev, [[55, 55, 70, 70]], (100, 100),
                                      {"kie:a": "OK", "kie:b": "OK", "kie:c": "OK", "kie:d": "WRONG"})
    assert got == {"a": "1"}


def test_balanced_takes_the_smallest_cell_from_each():
    rows = [{"instance_id": f"{k}-{n}", "language": k.split(":")[0], "task": k.split(":")[1]}
            for j, k in enumerate(p37_qualify.CELLS) for n in range(2 + j)]
    assert set(p37_qualify.cells(p37_qualify.balanced(rows)).values()) == {2}


def test_public_tier_needs_an_identified_chart_publisher():
    docs = {"c1": {"original_source_id": "x"}}
    r = {"canonical_document_id": "c1", "source_dataset": "ChartQA"}
    assert p37_qualify.public_ok(r, docs, {}, {"c1": "Pew"})
    assert not p37_qualify.public_ok(r, docs, {}, {"c1": "Statista"})
    assert not p37_qualify.public_ok(r, docs, {}, {})
    other = {"canonical_document_id": "v", "source_dataset": "VRDU-AdBuy"}
    assert not p37_qualify.public_ok(other, {}, {"VRDU-AdBuy": {"redistribute_images": "UNCLEAR"}}, {})


def test_linked_images_count_once_and_the_base_document_wins():
    rows = [{"canonical_document_id": d} for d in ("a", "b", "c", "d")]
    got = p37_qualify.one_per_image(rows, [{"a": "a", "b": "b"}, {"a": "b", "b": "c"}], fixed={"c"})
    assert [r["canonical_document_id"] for r in got] == ["c", "d"]


def test_review_queue_lists_a_redacted_image_once_and_never_fills_a_verdict():
    from scripts.p3 import p37_review_queue as rq
    def r(i, d, task, prov):
        return {"instance_id": i, "canonical_document_id": d, "task": task, "annotation_provenance": prov,
                "document_family_id": "f" + d}
    rows = [r("1", "form", "kie", "publisher_human_ai_redacted"), r("2", "chart", "vqa_answer_only", "source_native_ai_redacted"),
            r("3", "chart", "vqa_grounded", "source_native_ai_redacted"), r("4", "t", "ocr", "ai_corrected"),
            r("5", "u", "ocr", "publisher_human"), r("6", "v", "ocr", "ai_corrected")]
    q = rq.build(rows, {"5"}, {"v"}, [], {d: d for d in ("form", "chart", "t", "u", "v")})
    assert [(x["tier"], x["instance_ids"]) for x in q] == [(1, ["1"]), (2, ["2", "3"]), (3, ["5"]), (3, ["4"]), (4, [])]
    assert all(x["human_verdict"] is None and x["reviewer"] is None for x in q)
