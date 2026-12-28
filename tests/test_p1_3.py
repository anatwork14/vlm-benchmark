import json
import unittest
from collections import Counter

from docfaith.metrics import kie, summarize, valid_gold
from scripts import finalize_p1_3


class P13Tests(unittest.TestCase):
    def test_header_only_kie_exact_and_metrics(self):
        gold = {
            "header": {
                "company": "ACME SDN BHD",
                "address": "1 Main St",
                "date": "12/03/2018",
                "total": "45.00",
            }
        }
        self.assertTrue(valid_gold(gold, profile="header_only"))
        self.assertFalse(valid_gold(gold, profile="header_with_line_items"))

        pred_ok = json.dumps(gold)
        c_ok = kie(gold, pred_ok, profile="header_only")
        c_ok["n"] = 1
        s_ok = summarize("kie", c_ok)
        self.assertEqual(s_ok["micro_f1"], 1.0)
        self.assertEqual(s_ok["macro_f1"], 1.0)
        self.assertEqual(s_ok["doc_em"], 1.0)
        self.assertEqual(s_ok["invalid_json_rate"], 0.0)
        self.assertEqual(s_ok["missing_field_rate"], 0.0)

        # Case difference fails strict EM/F1 but passes normalized diagnostic
        pred_case = json.dumps(
            {
                "header": {
                    "company": "acme sdn bhd",
                    "address": "1 Main St",
                    "date": "12/03/2018",
                    "total": "45.00",
                }
            }
        )
        c_case = kie(gold, pred_case, profile="header_only")
        c_case["n"] = 1
        s_case = summarize("kie", c_case)
        self.assertLess(s_case["micro_f1"], 1.0)
        self.assertEqual(s_case["doc_em"], 0.0)
        self.assertEqual(s_case["normalized_diagnostic"]["doc_em"], 1.0)
        self.assertEqual(s_case["per_field"]["company"]["field_em"], 0.0)
        self.assertEqual(s_case["per_field"]["company"]["field_norm_em"], 1.0)
        self.assertEqual(s_case["per_field"]["address"]["field_em"], 1.0)

        # Invalid JSON and duplicate key handling
        c_bad = kie(gold, '{"header":{"company":"A","company":"B"}}', profile="header_only")
        c_bad["n"] = 1
        s_bad = summarize("kie", c_bad)
        self.assertEqual(s_bad["invalid_json_rate"], 1.0)
        self.assertEqual(s_bad["doc_em"], 0.0)
        self.assertEqual(s_bad["schema_rate"], 0.0)

        # Missing field counted separately
        pred_miss = json.dumps({"header": {"company": "ACME SDN BHD", "address": "1 Main St", "date": "12/03/2018"}})
        c_miss = kie(gold, pred_miss, profile="header_only")
        c_miss["n"] = 1
        s_miss = summarize("kie", c_miss)
        self.assertEqual(s_miss["schema_rate"], 0.0)
        self.assertEqual(s_miss["missing_field_rate"], 1.0)

    def test_existing_sku_profile_preserved(self):
        sku_gold = {
            "header": {"title": "PRICE LIST"},
            "line_items": [{"sku": "A", "price": "75"}],
        }
        self.assertTrue(valid_gold(sku_gold))
        self.assertTrue(valid_gold(sku_gold, profile="header_with_line_items"))
        self.assertFalse(valid_gold(sku_gold, profile="header_only"))
        c = kie(sku_gold, json.dumps(sku_gold))
        c["n"] = 1
        s = summarize("kie", c)
        self.assertEqual(s["row_f1"], 1.0)
        self.assertEqual(s["micro_f1"], 1.0)
        self.assertEqual(s["doc_em"], 1.0)

    def test_canonical_image_id_deterministic(self):
        h = "abcdef0123456789" * 4
        self.assertEqual(finalize_p1_3.canonical_image_id(h), "img-abcdef0123456789")

    def test_near_dup_classification_distinguishes_false_positives(self):
        rec_vf = {
            "canonical_image_id": "img-1",
            "source": "vietfin",
            "issuer_id": "PVS",
            "ahash": "0000000000000000",
            "width": 1000,
            "height": 500,
        }
        rec_mm = {
            "canonical_image_id": "img-2",
            "source": "mmdoc",
            "issuer_id": None,
            "ahash": "ffffff0000000000",
            "width": 1000,
            "height": 550,
        }
        res_fp = finalize_p1_3.classify_near_dup_pair(
            rec_vf, rec_mm, {"bao", "cao"}, {"revenue", "total"}, dhash_dist=5
        )
        self.assertEqual(res_fp["classification"], "dhash_false_positive_cross_source")
        self.assertFalse(res_fp["merge_for_split"])

        rec_vf2 = {
            **rec_vf,
            "canonical_image_id": "img-3",
            "issuer_id": "HPG",
            "ahash": "0f00000000000000",
        }
        res_tmpl = finalize_p1_3.classify_near_dup_pair(
            rec_vf, rec_vf2, {"doanh", "thu", "a"}, {"doanh", "thu", "b"}, dhash_dist=5
        )
        self.assertEqual(res_tmpl["classification"], "similar_template_different_issuer")
        self.assertFalse(res_tmpl["merge_for_split"])

        res_dup = finalize_p1_3.classify_near_dup_pair(
            rec_vf,
            {**rec_vf, "canonical_image_id": "img-4"},
            {"a", "b", "c", "d"},
            {"a", "b", "c", "d"},
            dhash_dist=2,
        )
        self.assertEqual(res_dup["classification"], "confirmed_near_duplicate")
        self.assertTrue(res_dup["merge_for_split"])

    def test_sroie_address_diagnosis(self):
        regions = [
            {"text": "NO. 12 JLN MAJU"},
            {"text": "50000 KL"},
        ]
        diag = finalize_p1_3.diagnose_sroie_address("NO 12 JALAN MAJU 50000 KUALA LUMPUR", regions)
        self.assertTrue(diag["abbreviation_match"])
        self.assertEqual(diag["bucket"], "abbreviation_variant")

        diag_miss = finalize_p1_3.diagnose_sroie_address("99 UNKNOWN STREET JOHOR", regions)
        self.assertEqual(diag_miss["bucket"], "severe_ocr_missing_or_mismatch")


if __name__ == "__main__":
    unittest.main()
