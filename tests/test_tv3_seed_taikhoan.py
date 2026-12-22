"""TV3 - Kiểm thử phần tạo tài khoản demo của scripts/seed_data.py.

Dùng tiền tố riêng test_seed_ (không đụng vào tài khoản demo_ mà seed đã tạo cho Long) và dọn sạch sau khi chạy.
"""
import importlib.util
import sys
import unittest
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config.env import db_config  # noqa: E402

PREFIX = "test_seed_"


def load_seed_module():
    spec = importlib.util.spec_from_file_location("seed_data_tv3", ROOT / "scripts" / "seed_data.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestSeedTaiKhoan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.seed = load_seed_module()

    def setUp(self):
        self.conn = pymysql.connect(**db_config(), charset="utf8mb4", autocommit=True)
        self.cur = self.conn.cursor()
        self.cleanup()

    def tearDown(self):
        self.cleanup()
        self.conn.close()

    def cleanup(self):
        self.cur.execute("DELETE FROM TAIKHOAN WHERE TenDangNhap LIKE 'test\\_seed\\_%'")

    def rows(self):
        self.cur.execute(
            "SELECT TenDangNhap, MatKhauHash, VaiTro, MaSV, MaGV FROM TAIKHOAN "
            "WHERE TenDangNhap LIKE 'test\\_seed\\_%' ORDER BY TenDangNhap")
        return self.cur.fetchall()

    def test_hash_la_hash_django_va_khop_mat_khau(self):
        from django.contrib.auth.hashers import check_password
        h = self.seed.hash_password("Demo@2026")
        self.assertTrue(h.startswith("pbkdf2_sha256$"))
        self.assertTrue(check_password("Demo@2026", h))
        self.assertFalse(check_password("sai-mat-khau", h))
        self.assertNotIn("Demo@2026", h)                      # không lưu mật khẩu thô
        self.assertNotEqual(h, self.seed.hash_password("Demo@2026"))   # mỗi lần băm có salt khác

    def test_tao_du_vai_tro_va_khop_quy_tac_trigger(self):
        from django.contrib.auth.hashers import check_password
        ds = self.seed.seed_demo_accounts(self.cur, "SV001", ["SV002", "SV003"], ["GV01", "GV02"], password="Mk@Test1", prefix=PREFIX)
        self.assertEqual(len(ds), 6)
        rows = {r[0]: r for r in self.rows()}
        self.assertEqual(len(rows), 6)
        self.assertEqual(rows[PREFIX + "admin"][2:], ("ADMIN", None, None))
        self.assertEqual(rows[PREFIX + "gv1"][2:], ("GIANGVIEN", None, "GV01"))
        self.assertEqual(rows[PREFIX + "gv2"][2:], ("GIANGVIEN", None, "GV02"))
        self.assertEqual(rows[PREFIX + "sv1"][2:], ("SINHVIEN", "SV001", None))
        self.assertEqual(rows[PREFIX + "sv2"][2:], ("SINHVIEN", "SV002", None))
        self.assertEqual(rows[PREFIX + "sv3"][2:], ("SINHVIEN", "SV003", None))
        for r in rows.values():
            self.assertTrue(check_password("Mk@Test1", r[1]), r[0])
            self.assertNotIn("Mk@Test1", r[1])
        self.assertEqual(len({r[1] for r in rows.values()}), 6)   # 6 bản băm khác nhau

    def test_chay_lai_khong_nhan_doi_tai_khoan(self):
        self.seed.seed_demo_accounts(self.cur, "SV001", ["SV002", "SV003"], ["GV01", "GV02"], prefix=PREFIX)
        self.seed.seed_demo_accounts(self.cur, "SV001", ["SV002", "SV003"], ["GV01", "GV02"], prefix=PREFIX)
        self.assertEqual(len(self.rows()), 6)

    def test_mat_khau_demo_khop_readme(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(self.seed.DEMO_PASSWORD, readme)
        for ten in ("demo_admin", "demo_gv1", "demo_sv1"):
            self.assertIn(ten, readme)


if __name__ == "__main__":
    unittest.main()
