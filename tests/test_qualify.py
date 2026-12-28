import io
import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from scripts import qualify


def _make_png(color=(255, 255, 255), size=(100, 100), stripe=False) -> bytes:
    im = Image.new("RGB", size, color)
    if stripe:
        draw = ImageDraw.Draw(im)
        draw.rectangle([0, 0, size[0] // 2, size[1]], fill=(20, 20, 20))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


class QualifyTests(unittest.TestCase):
    def test_unicode_and_language_vietnamese_preserved(self):
        nfd = "Doanh thu thu\u0302\u0300n"  # decomposed Vietnamese
        nfc_str = "Doanh thu thuần"
        self.assertEqual(qualify.detect_language(nfc_str), "vi")
        self.assertEqual(qualify.detect_language("Total Amount Due"), "en")
        self.assertEqual(qualify.detect_language("1,234,567"), "numeric_or_symbol")
        issues = qualify.check_unicode_issues([nfd, nfc_str, "a\u200bb"])
        self.assertEqual(issues["non_nfc_count"], 1)
        self.assertEqual(issues["zero_width_count"], 1)
        self.assertGreaterEqual(issues["vi_diacritic_strings"], 1)

    def test_numeric_and_period_helpers(self):
        self.assertTrue(qualify.is_numeric_value("1,234,567"))
        self.assertTrue(qualify.is_numeric_value("(45.67)"))
        self.assertTrue(qualify.is_numeric_value("RM 12.50"))
        self.assertTrue(qualify.is_numeric_value("12,5%"))
        self.assertFalse(qualify.is_numeric_value("Total Revenue"))
        self.assertEqual(qualify.normalize_numeric_key("1 234,56"), "1234,56")
        self.assertEqual(qualify.parse_vietfin_period("FPT/FPT_Q2_2023_33"), "Q2_2023")
        self.assertEqual(qualify.parse_vietfin_period("MB/MB_CN_2024_93"), "CN_2024")

    def test_date_and_currency_normalization(self):
        self.assertEqual(qualify.parse_date_tuple("12/03/2018"), (2018, 3, 12))
        self.assertEqual(qualify.parse_date_tuple("12-03-18"), (2018, 3, 12))
        self.assertEqual(qualify.parse_date_tuple("2018-03-12"), (2018, 3, 12))
        self.assertEqual(qualify.parse_date_tuple("12 Mar 2018"), (2018, 3, 12))
        self.assertIsNone(qualify.parse_date_tuple("not a date"))

        self.assertEqual(
            qualify.parse_currency_decimal("RM 1,234.50"),
            qualify.parse_currency_decimal("1234.5"),
        )
        self.assertEqual(
            qualify.parse_currency_decimal("12,50"),
            qualify.parse_currency_decimal("12.50"),
        )
        self.assertIsNone(qualify.parse_currency_decimal("TOTAL"))

    def test_pii_regex_synthetic(self):
        hits = qualify.scan_pii(
            [
                "Contact: test@example.com",
                "Phone: 03-1234-5678",
                "MST: 0101234567",
                "Web: https://example.org",
            ]
        )
        self.assertIn("email", hits)
        self.assertIn("phone", hits)
        self.assertIn("tax_or_reg_id", hits)
        self.assertIn("url", hits)
        self.assertEqual(qualify.scan_pii(["Clean header row", "100"]), {})

    def test_box_validation_and_overlap(self):
        stats = qualify.analyze_boxes(
            [
                [10, 10, 50, 50],
                [12, 12, 52, 52],  # high overlap with box 0
                [60, 60, 90, 90],  # disjoint
                [80, 80, 120, 90],  # out of bounds
            ],
            100,
            100,
        )
        self.assertEqual(stats["total_boxes"], 4)
        self.assertEqual(stats["valid_boxes"], 3)
        self.assertEqual(stats["invalid_boxes"], 1)
        self.assertEqual(stats["overlap_pairs_iou_gt_05"], 1)

    def test_near_duplicate_clustering(self):
        a = qualify.compute_hashes_from_bytes(_make_png(stripe=True))
        b = qualify.compute_hashes_from_bytes(_make_png(stripe=True, size=(120, 120)))
        c = qualify.compute_hashes_from_bytes(_make_png(color=(10, 200, 10)))
        records = [
            {"id": "a", "source": "sroie", **a},
            {"id": "b", "source": "sroie", **b},
            {"id": "c", "source": "mmdoc", **c},
        ]
        pairs, cmap = qualify.cluster_near_duplicates(records, threshold=6)
        self.assertEqual(len(pairs), 1)
        self.assertEqual(cmap["a"], cmap["b"])
        self.assertNotEqual(cmap["a"], cmap["c"])

    def test_sroie_evidence_matching_modes(self):
        regions = [
            {"text": "ACME SDN BHD", "bbox": [10, 10, 100, 20]},
            {"text": "NO. 1, JALAN MAJU,", "bbox": [10, 25, 120, 35]},
            {"text": "50000 KUALA LUMPUR", "bbox": [10, 38, 120, 48]},
            {"text": "Date: 12 Mar 2018", "bbox": [10, 55, 100, 65]},
            {"text": "RM 45.00", "bbox": [80, 80, 120, 90]},
            {"text": "DUP", "bbox": [10, 90, 30, 100]},
            {"text": "DUP", "bbox": [40, 90, 60, 100]},
        ]
        m_exact = qualify.match_sroie_entity("company", "ACME SDN BHD", regions)
        self.assertEqual(m_exact["match_type"], "exact_single")
        self.assertFalse(m_exact["verified"])

        m_norm = qualify.match_sroie_entity("company", "acme  sdn bhd", regions)
        self.assertEqual(m_norm["match_type"], "normalized_single")
        self.assertFalse(m_norm["verified"])

        m_multi = qualify.match_sroie_entity(
            "address", "NO. 1, JALAN MAJU, 50000 KUALA LUMPUR", regions
        )
        self.assertEqual(m_multi["match_type"], "exact_multi")
        self.assertEqual(m_multi["matched_region_indices"], [1, 2])
        self.assertEqual(m_multi["union_bbox"], [10, 25, 120, 48])

        m_date = qualify.match_sroie_entity("date", "12/03/2018", regions)
        self.assertEqual(m_date["match_type"], "date_normalized")
        self.assertEqual(m_date["matched_region_indices"], [3])

        m_cur = qualify.match_sroie_entity("total", "45.0", regions)
        self.assertEqual(m_cur["match_type"], "currency_normalized")
        self.assertEqual(m_cur["matched_region_indices"], [4])

        m_amb = qualify.match_sroie_entity("company", "DUP", regions)
        self.assertEqual(m_amb["match_type"], "ambiguous")

        m_unm = qualify.match_sroie_entity("total", "999.99", regions)
        self.assertEqual(m_unm["match_type"], "unmatched")
        self.assertIsNone(m_unm["union_bbox"])

    def test_mmdoc_bbox_conversion(self):
        conv = qualify.convert_mmdoc_bbox_1000_to_px([100, 200, 500, 800], 800, 1000)
        self.assertTrue(conv["valid_1000"])
        self.assertTrue(conv["valid_px"])
        self.assertFalse(conv["clamped"])
        self.assertEqual(conv["bbox_1000"], [100, 200, 500, 800])
        self.assertEqual(conv["bbox_px"], [80, 200, 400, 800])
        self.assertEqual(conv["roundtrip_max_err_1000"], 0)

        bad = qualify.convert_mmdoc_bbox_1000_to_px([500, 500, 500, 600], 800, 1000)
        self.assertFalse(bad["valid_1000"])
        self.assertFalse(bad["valid_px"])


if __name__ == "__main__":
    unittest.main()
