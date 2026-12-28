"""P2.5 regression test: list-wrapped KIE SKU-price association extraction."""

import unittest

from docfaith.eval_p2_4 import _sku_price_pairs


class P25Tests(unittest.TestCase):
    def test_sku_price_pairs_descends_into_single_element_list_wrapper(self):
        wrapped = [
            {
                "title": "BẢNG GIÁ DỊCH VỤ",
                "line_items": [
                    {"sku": "M1", "price": "75"},
                    {"sku": "M2", "price": "75"},
                ],
            }
        ]
        pairs = _sku_price_pairs(wrapped)
        self.assertEqual(pairs[("M1", "75")], 1)
        self.assertEqual(pairs[("M2", "75")], 1)
        self.assertEqual(sum(pairs.values()), 2)

        standard = {
            "header": {"title": "BẢNG GIÁ DỊCH VỤ"},
            "line_items": [{"sku": "M1", "price": "75"}],
        }
        self.assertEqual(_sku_price_pairs(standard)[("M1", "75")], 1)


if __name__ == "__main__":
    unittest.main()
