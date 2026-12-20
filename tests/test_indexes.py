"""Kiểm thử index (TV2): index cần có thì có, và không có index thừa trên DB thật `dkhp`.

Không kiểm tra "EXPLAIN dùng index nào" ở đây vì dữ liệu mẫu nhỏ: bộ tối ưu hóa sẽ chọn quét cả bảng.
Việc đo trước/sau trên dữ liệu lớn do scripts/bench_index.py làm.
"""
import sys
import unittest
from collections import defaultdict
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config.env import db_config  # noqa: E402

CAN_CO = {                                   # tên index -> (bảng, các cột theo thứ tự)
    "idx_sinhvien_hoten": ("SINHVIEN", ("HoTen",)),
    "idx_diem_malop": ("DIEM", ("MaLop",)),
    "idx_dangky_ngay": ("DANGKY", ("NgayDangKy",)),
}


class TestIndexes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cfg = db_config()
        cls.db = cfg["database"]
        cls.conn = pymysql.connect(**cfg, charset="utf8mb4", autocommit=True)
        cur = cls.conn.cursor()
        cur.execute("""SELECT TABLE_NAME, INDEX_NAME, NON_UNIQUE, SEQ_IN_INDEX, COLUMN_NAME
                         FROM information_schema.STATISTICS
                        WHERE TABLE_SCHEMA = %s ORDER BY TABLE_NAME, INDEX_NAME, SEQ_IN_INDEX""", (cls.db,))
        cls.chi_muc = defaultdict(lambda: {"cot": [], "khong_duy_nhat": True})
        for bang, ten, non_unique, _seq, cot in cur.fetchall():
            # MySQL trên Windows lưu tên bảng chữ thường (lower_case_table_names=1), Linux giữ nguyên:
            # chuẩn hóa về chữ hoa để test chạy được trên cả hai.
            d = cls.chi_muc[(bang.upper(), ten)]
            d["cot"].append(cot)
            d["khong_duy_nhat"] = bool(non_unique)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_cac_index_can_thiet_ton_tai_dung_cot(self):
        for ten, (bang, cot) in CAN_CO.items():
            self.assertIn((bang, ten), self.chi_muc, f"thiếu index {ten} trên {bang}")
            self.assertEqual(tuple(self.chi_muc[(bang, ten)]["cot"]), cot, ten)

    def test_it_nhat_3_index_ten_idx(self):
        self.assertGreaterEqual(sum(1 for (_b, t) in self.chi_muc if t.startswith("idx_")), 3)

    def test_khong_co_index_thua(self):
        """Index không duy nhất mà các cột là phần ĐẦU của một index khác cùng bảng thì thừa
        (index kia đã phục vụ được mọi truy vấn của nó) và chỉ tốn chi phí ghi."""
        theo_bang = defaultdict(list)
        for (bang, ten), d in self.chi_muc.items():
            theo_bang[bang].append((ten, tuple(d["cot"]), d["khong_duy_nhat"]))
        thua = []
        for bang, ds in theo_bang.items():
            for ten, cot, khong_duy_nhat in ds:
                if not khong_duy_nhat:
                    continue
                for ten2, cot2, _ in ds:
                    if ten2 != ten and len(cot2) >= len(cot) and cot2[:len(cot)] == cot \
                            and not (len(cot2) == len(cot) and ten2 > ten):   # hai index trùng hệt: chỉ báo một lần
                        thua.append(f"{bang}.{ten}{cot} thừa vì đã có {ten2}{cot2}")
        self.assertEqual(thua, [], "\n".join(thua))


if __name__ == "__main__":
    unittest.main(verbosity=2)
