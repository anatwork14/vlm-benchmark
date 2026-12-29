import collections

from scripts.p3 import p36_qualify as q


def rows(n_docs, per_doc=2):
    return [{"instance_id": f"d{d}#{i}", "canonical_document_id": f"d{d}", "language": "vi", "task": "ocr",
             "annotation_provenance": "ai_reviewed"} for d in range(n_docs) for i in range(per_doc)]


def groups(n_docs, group, family=lambda d: f"f{d}"):
    return {f"d{d}": {"dependency_group": group(d), "family": family(d), "issuer": None} for d in range(n_docs)}


def test_caps_hold_and_selection_is_order_independent():
    g = groups(40, lambda d: f"g{d % 3}", lambda d: f"f{d % 10}")
    chosen = q.select(rows(40), g)
    for key in ("dependency_group", "family"):
        assert max(collections.Counter(g[d][key] for d in chosen).values()) <= q.CAPS[key]
    assert len(chosen) == 3 * q.CAPS["dependency_group"]
    assert chosen == q.select(rows(40)[::-1], g)


def test_selection_prefers_documents_carrying_more_instances():
    r = rows(5, 1) + [{**x, "instance_id": x["instance_id"] + "b"} for x in rows(5, 1)[:1]]
    chosen = q.select(r, groups(5, lambda d: "g"))
    assert "d0" in chosen and len(chosen) == q.CAPS["dependency_group"]


def test_audit_sample_uses_distinct_images_and_every_group():
    g = groups(60, lambda d: f"g{d % 20}")
    sample = q.audit_sample(rows(60), g)
    docs = [s["instance_id"].split("#")[0] for s in sample]
    assert len(docs) == len(set(docs)) == q.AUDIT_PER_CELL
    assert len({g[d]["dependency_group"] for d in docs}) == 20
    assert 1 - 0.05 ** (1 / q.AUDIT_PER_CELL) < 0.10
