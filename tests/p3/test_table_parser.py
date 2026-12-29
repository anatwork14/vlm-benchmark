"""Synthetic tables only; no dataset content."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "p3"))
from table_parser import parse_table  # noqa: E402


def r(text, x1, y, x2=None):
    return {"text": text, "bbox": [x1, y, x2 if x2 is not None else x1 + 10 * len(text), y + 20]}


def rv(text, right, y):
    """Right-aligned cell, 10 px per character."""
    return r(text, right - 10 * len(text), y, right)


def facts(regions):
    return {(" > ".join(f["row_path"]), " > ".join(f["col_path"])): f["value"]
            for f in parse_table(regions)["facts"]}


def two_tier():
    out = [r("Tại ngày 31/03/2024", 560, 0), r("Tại ngày 01/01/2024", 960, 0)]
    for right in (600, 800, 1000, 1200):
        out.append(rv("Giá gốc" if right in (600, 1000) else "Giá trị còn lại", right, 30))
    out.append(r("Công ty Một", 0, 80))
    out += [rv(v, x, 80) for v, x in zip(("111.000", "222.000", "333.000", "444.000"), (600, 800, 1000, 1200))]
    return out


def test_parent_period_is_part_of_each_column():
    got = facts(two_tier())
    assert got[("Công ty Một", "Tại ngày 31/03/2024 > Giá gốc")] == "111.000"
    assert got[("Công ty Một", "Tại ngày 01/01/2024 > Giá trị còn lại")] == "444.000"


def test_row_groups_disambiguate_repeated_labels():
    out = [rv("Cuối kỳ", 600, 0), rv("Đầu năm", 800, 0),
           r("Các khoản phải thu", 0, 60), r("Công ty liên doanh", 0, 90), rv("1.000", 600, 90), rv("2.000", 800, 90),
           r("Các khoản phải trả", 0, 150), r("Công ty liên doanh", 0, 180), rv("3.000", 600, 180), rv("4.000", 800, 180)]
    got = facts(out)
    assert got[("Các khoản phải thu > Công ty liên doanh", "Cuối kỳ")] == "1.000"
    assert got[("Các khoản phải trả > Công ty liên doanh", "Cuối kỳ")] == "3.000"


def test_identical_column_names_are_dropped():
    out = [rv("Tỷ lệ", 600, 0), rv("Tỷ lệ", 800, 0),
           r("Công ty Một", 0, 60), rv("51,00", 600, 60), rv("49,00", 800, 60)]
    assert facts(out) == {}


def test_wrapped_label_is_one_row():
    out = [rv("Năm nay", 600, 0),
           r("Phải thu về cho vay", 0, 60), r("ngắn hạn", 0, 82), rv("5.000", 600, 82)]
    assert facts(out) == {("Phải thu về cho vay ngắn hạn", "Năm nay"): "5.000"}


def test_dates_are_headers_not_amounts():
    out = [rv("31.03.2024", 600, 0), rv("01.01.2024", 800, 0),
           r("Khoản khác", 0, 60), rv("5.000", 600, 60), rv("6.000", 800, 60)]
    assert facts(out)[("Khoản khác", "01.01.2024")] == "6.000"


def test_leading_zero_number_is_dropped():
    out = [rv("Năm nay", 600, 0), r("Khoản khác", 0, 60), rv("036.282.719", 600, 60)]
    assert facts(out) == {}


def test_number_narrower_than_its_text_is_dropped():
    out = [rv("Năm nay", 600, 0)]
    for i, v in enumerate(("1.000.000", "22.000.000", "333.000.000", "4.000.000")):
        out += [r(f"Khoản mục {'abcd'[i]}", 0, 60 + 30 * i), rv(v, 600, 60 + 30 * i)]
    # box fits "8.574.945" but the text has one digit more
    out += [r("Khoản sai", 0, 200), r("18.574.945", 510, 200, 600)]
    got = facts(out)
    assert ("Khoản sai", "Năm nay") not in got
    assert got[("Khoản mục a", "Năm nay")] == "1.000.000"


def test_code_column_is_not_a_value():
    out = [rv("Mã số", 400, 0), rv("Năm nay", 600, 0),
           r("Doanh thu", 0, 60), rv("01", 400, 60), rv("7.000", 600, 60)]
    assert facts(out) == {("Doanh thu", "Năm nay"): "7.000"}


def test_several_text_columns_fail_closed():
    out = [r("Bên liên quan", 0, 0), r("Quan hệ", 250, 0), rv("Năm nay", 600, 0),
           r("Công ty Một", 0, 60), r("Công ty con", 250, 60), rv("7.000", 600, 60)]
    assert facts(out) == {}
