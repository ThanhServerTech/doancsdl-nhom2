"""Test các function TV3 dựa trên dữ liệu mẫu 02_seed_min.sql."""
import sys
import unittest
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config.env import db_config  # noqa: E402


class TestFunctionsTV3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = pymysql.connect(**db_config(), charset="utf8mb4", autocommit=True)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def scalar(self, sql, args):
        with self.conn.cursor() as cur:
            cur.execute(sql, args)
            return cur.fetchone()[0]

    def test_fn_da_dat_mon_sinh_vien_da_dat(self):
        self.assertEqual(self.scalar("SELECT fn_DaDatMon(%s,%s)", ("SV001", "INT101")), 1)

    def test_fn_da_dat_mon_sinh_vien_chua_dat(self):
        self.assertEqual(self.scalar("SELECT fn_DaDatMon(%s,%s)", ("SV002", "INT101")), 0)

    def test_fn_da_qua_mon_tien_quyet(self):
        self.assertEqual(self.scalar("SELECT fn_DaQuaMonTienQuyet(%s,%s)", ("SV001", "INT201")), 1)
        self.assertEqual(self.scalar("SELECT fn_DaQuaMonTienQuyet(%s,%s)", ("SV002", "INT201")), 0)

    def test_fn_mon_khong_co_tien_quyet(self):
        self.assertEqual(self.scalar("SELECT fn_DaQuaMonTienQuyet(%s,%s)", ("SV002", "INT101")), 1)

    def test_fn_tong_tin_chi_khi_chua_dang_ky(self):
        # Dữ liệu seed tối thiểu không đăng ký SV001 ở học kỳ 2026-1.
        self.assertEqual(self.scalar("SELECT fn_TongTinChi(%s,%s)", ("SV001", "2026-1")), 0)

    def test_fn_trung_lich(self):
        # Hai lớp mẫu học cùng thứ và có khoảng tiết giao nhau.
        self.assertEqual(self.scalar("SELECT fn_TrungLich(%s,%s)",
                                     ("INT201.2026-1.01", "INT202.2026-1.02")), 1)

    def test_fn_khong_trung_lich(self):
        self.assertEqual(self.scalar("SELECT fn_TrungLich(%s,%s)",
                                     ("INT101.2026-1.01", "ECO101.2026-1.01")), 0)


    def test_function_tra_0_cho_ma_khong_ton_tai(self):
        self.assertEqual(self.scalar("SELECT fn_DaDatMon(%s,%s)", ("SV999", "MON999")), 0)
        self.assertEqual(self.scalar("SELECT fn_TongTinChi(%s,%s)", ("SV999", "2026-1")), 0)
        self.assertEqual(self.scalar("SELECT fn_TrungLich(%s,%s)", ("LOP999", "LOP998")), 0)

    def test_mon_khong_co_tien_quyet_duoc_coi_la_dat_dieu_kien(self):
        self.assertEqual(self.scalar("SELECT fn_DaQuaMonTienQuyet(%s,%s)", ("SV003", "INT101")), 1)


    def test_fn_tong_tin_chi_tinh_tong_khi_co_dang_ky(self):
        with self.conn.cursor() as cur:
            cur.execute("INSERT INTO DANGKY(MaSV,MaLop) VALUES('SV003','ECO102.2026-1.01')")
            try:
                self.assertEqual(self.scalar("SELECT fn_TongTinChi(%s,%s)", ("SV003", "2026-1")), 3)
            finally:
                cur.execute("DELETE FROM DANGKY WHERE MaSV='SV003' AND MaLop='ECO102.2026-1.01'")


if __name__ == "__main__":
    unittest.main()
