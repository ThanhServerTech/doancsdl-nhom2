"""Kiểm thử phần đọc kết quả EXPLAIN của scripts/bench_index.py (TV2). Không cần database.

Lý do tồn tại: trên một số bản MySQL, EXPLAIN trả tên cột 'ROWS'/'EXTRA' (chữ hoa) thay vì 'rows'/'Extra' như
MariaDB/MySQL 8.0; script cũ đọc theo tên chữ thường nên ra toàn 0 và None trong docs/EXPLAIN_INDEX.md.
"""
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("bench_index", ROOT / "scripts" / "bench_index.py")
bench = importlib.util.module_from_spec(_spec)
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
_spec.loader.exec_module(bench)


class GiaCon:
    """Con trỏ giả: trả về các hàng EXPLAIN với tên cột do test quy định."""
    def __init__(self, hang):
        self.hang = hang

    def execute(self, sql):
        self.sql = sql

    def fetchall(self):
        return self.hang


HANG_CHU_THUONG = {"id": 1, "select_type": "SIMPLE", "table": "SINHVIEN", "type": "range",
                   "key": "idx_sinhvien_hoten", "rows": 9, "Extra": "Using where; Using index"}
HANG_CHU_HOA = {"ID": 1, "SELECT_TYPE": "SIMPLE", "TABLE": "SINHVIEN", "TYPE": "range",
                "KEY": "idx_sinhvien_hoten", "ROWS": 9, "EXTRA": "Using where; Using index"}
HANG_MYSQL8 = {"id": 1, "select_type": "SIMPLE", "table": "SINHVIEN", "partitions": None, "type": "ALL",
               "possible_keys": None, "key": None, "key_len": None, "ref": None, "rows": 99546,
               "filtered": 11.11, "Extra": "Using where"}


class TestDocExplain(unittest.TestCase):
    def test_ten_cot_chu_hoa_van_doc_duoc(self):
        kq = bench.explain(GiaCon([HANG_CHU_HOA]), "SELECT 1")
        self.assertEqual(kq[0]["rows"], 9)
        self.assertEqual(kq[0]["extra"], "Using where; Using index")
        self.assertEqual(kq[0]["key"], "idx_sinhvien_hoten")

    def test_ten_cot_chu_thuong_va_hon_hop_van_doc_duoc(self):
        for hang in (HANG_CHU_THUONG, HANG_MYSQL8):
            kq = bench.explain(GiaCon([hang]), "SELECT 1")
            self.assertEqual(kq[0]["rows"], hang["rows"])
            self.assertEqual(kq[0]["extra"], hang["Extra"])

    def test_dong_bao_cao_khong_con_none_hay_0(self):
        dong = bench.dong_explain(bench.explain(GiaCon([HANG_CHU_HOA]), "SELECT 1"))
        self.assertEqual(dong, ["| SINHVIEN | range | idx_sinhvien_hoten | 9 | Using where; Using index |"])
        self.assertNotIn("None", dong[0])

    def test_khong_co_key_thi_ghi_khong_co_index(self):
        dong = bench.dong_explain(bench.explain(GiaCon([HANG_MYSQL8]), "SELECT 1"))
        self.assertIn("(không)", dong[0])
        self.assertIn("99546", dong[0])

    def test_phat_hien_doc_sai_toan_0(self):
        sai = {"Q1": {"explain": [{"rows": None}, {"rows": 0}]}, "Q2": {"explain": [{}]}}
        dung = {"Q1": {"explain": bench.explain(GiaCon([HANG_CHU_HOA]), "SELECT 1")}}
        self.assertFalse(bench.explain_doc_duoc(sai))
        self.assertTrue(bench.explain_doc_duoc(dung))


if __name__ == "__main__":
    unittest.main(verbosity=2)
