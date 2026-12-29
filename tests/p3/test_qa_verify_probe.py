"""Synthetic regression tests for scripts.p3.qa_verify_probe (no real data)."""

import unittest

from scripts.p3 import qa_verify_probe as P

RANK_TABLE = "Đài,Vị trí cao nhất\nÁnh,5\nBình,1\nCường,12\n"
SCORE_TABLE = "Tên,Điểm\nAn,10\nBình,30\nCường,30\n"
LOOKUP_TABLE = "Thành phố,Đội\nHà Nội,Rồng\nHuế,Tiên\nHà Nội,Ong\n"


class Normalization(unittest.TestCase):
    def test_vietnamese_d_variants_unify(self):
        self.assertEqual(P.fold("Ðại Thế"), P.fold("Đại Thế"))

    def test_numbers(self):
        self.assertEqual(P.parse_number("10,000"), 10000.0)
        self.assertEqual(P.parse_number("1.0"), 1.0)
        self.assertEqual(P.parse_number("2.5"), 2.5)
        self.assertIsNone(P.parse_number("abc"))


class Rules(unittest.TestCase):
    def test_rank_header_means_peak_is_minimum(self):
        # "vị trí cao nhất" = best rank = smallest number, so the answer is B (rank 1).
        out = P.classify("Đài nào có vị trí cao nhất?", "Bình", RANK_TABLE)
        self.assertEqual(out["class"], "EXTREMUM_MATCH")
        self.assertTrue(out["detail"]["rank_inverted"])

    def test_wrong_extremum_disagrees(self):
        out = P.classify("Đài nào có vị trí cao nhất?", "Cường", RANK_TABLE)
        self.assertEqual(out["class"], "EXTREMUM_DISAGREE")

    def test_shared_extremum_is_tie(self):
        out = P.classify("Ai có điểm cao nhất?", "Bình", SCORE_TABLE)
        self.assertEqual(out["class"], "EXTREMUM_TIE")

    def test_sentence_answer_containing_name_matches(self):
        out = P.classify("Đài nào có vị trí cao nhất?", "Bình đạt vị trí cao nhất.", RANK_TABLE)
        self.assertEqual(out["class"], "EXTREMUM_MATCH")

    def test_both_keywords_are_not_deterministic(self):
        out = P.classify("Ai có điểm cao nhất hoặc thấp nhất?", "An", SCORE_TABLE)
        self.assertEqual(out["class"], "NOT_DETERMINISTIC")

    def test_exact_lookup_and_duplicate(self):
        self.assertEqual(P.classify("Đội nào?", "Tiên", LOOKUP_TABLE)["class"], "LOOKUP_EXACT")
        self.assertEqual(P.classify("Thành phố nào?", "Hà Nội", LOOKUP_TABLE)["class"], "LOOKUP_DUPLICATE")

    def test_free_text_falls_through(self):
        out = P.classify("Vì sao?", "Vì nhiều lý do khác nhau.", LOOKUP_TABLE)
        self.assertEqual(out["class"], "NOT_DETERMINISTIC")


if __name__ == "__main__":
    unittest.main()
