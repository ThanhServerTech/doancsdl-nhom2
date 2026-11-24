"""Kiểm thử ràng buộc TAIKHOAN: vai trò phải khớp với MaSV / MaGV (trigger trg_KiemTraTaiKhoan_*).

TV2: bổ sung ca test về băm mật khẩu, phân quyền khi làm xong 09_roles_permissions.sql.
"""
import sys
import unittest
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config.env import db_config  # noqa: E402


class TestTaiKhoan(unittest.TestCase):
    def setUp(self):
        self.conn = pymysql.connect(**db_config(), charset="utf8mb4", autocommit=True)
        self.cur = self.conn.cursor()
        self.cur.execute("DELETE FROM TAIKHOAN WHERE TenDangNhap LIKE 'test\\_%'")

    def tearDown(self):
        self.cur.execute("DELETE FROM TAIKHOAN WHERE TenDangNhap LIKE 'test\\_%'")
        self.conn.close()

    def them(self, ten, vai_tro, ma_sv=None, ma_gv=None):
        self.cur.execute(
            "INSERT INTO TAIKHOAN (TenDangNhap, MatKhauHash, VaiTro, MaSV, MaGV) VALUES (%s,'hash',%s,%s,%s)",
            (ten, vai_tro, ma_sv, ma_gv))

    def test_hop_le(self):
        self.them("test_sv", "SINHVIEN", ma_sv="SV001")
        self.them("test_gv", "GIANGVIEN", ma_gv="GV01")
        self.them("test_admin", "ADMIN")

    def test_sinh_vien_thieu_ma_sv(self):
        with self.assertRaises(pymysql.MySQLError):
            self.them("test_x", "SINHVIEN")

    def test_sinh_vien_co_ca_hai(self):
        with self.assertRaises(pymysql.MySQLError):
            self.them("test_x", "SINHVIEN", ma_sv="SV001", ma_gv="GV01")

    def test_admin_khong_duoc_gan_nguoi(self):
        with self.assertRaises(pymysql.MySQLError):
            self.them("test_x", "ADMIN", ma_sv="SV001")

    def test_vai_tro_khac_ma_gan(self):
        with self.assertRaises(pymysql.MySQLError):
            self.them("test_x", "GIANGVIEN", ma_sv="SV001")

    def test_moi_sinh_vien_chi_mot_tai_khoan(self):
        self.them("test_sv", "SINHVIEN", ma_sv="SV001")
        with self.assertRaises(pymysql.MySQLError):
            self.them("test_sv2", "SINHVIEN", ma_sv="SV001")

    def test_sua_thanh_sai_bi_chan(self):
        self.them("test_sv", "SINHVIEN", ma_sv="SV001")
        with self.assertRaises(pymysql.MySQLError):
            self.cur.execute("UPDATE TAIKHOAN SET VaiTro='ADMIN' WHERE TenDangNhap='test_sv'")


if __name__ == "__main__":
    unittest.main(verbosity=2)
