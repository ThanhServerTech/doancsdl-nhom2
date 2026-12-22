"""Kiểm thử phân quyền 09_roles_permissions.sql (TV2).

Nguyên tắc cần chứng minh: role KHÔNG có quyền trên bảng, chỉ có EXECUTE (và SELECT trên view khi TV5 xong).
  - SELECT/INSERT/DROP thẳng vào bảng bị từ chối: ERROR 1142
  - Gọi SP/hàm chưa được cấp quyền bị từ chối:   ERROR 1370
  - Gọi SP đã được cấp quyền thì chạy được (SP chạy với quyền của người tạo).
Tài khoản demo đăng nhập KHÔNG chỉ định database, rồi SET ROLE (xem chú thích trong file 09).
"""
import re
import sys
import unittest
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config.env import db_config  # noqa: E402

MAT_KHAU_DEMO = "Demo@dkhp2026"
ROLES = ("role_sinhvien", "role_giangvien", "role_admin")
LOP = "INT101.2026-1.01"
SV = "SV003"                       # chưa học môn nào, đăng ký INT101 không vướng quy tắc nào
SV_TEST = "TESTROLE"


def root():
    return pymysql.connect(**db_config(), charset="utf8mb4", autocommit=True)


def dang_nhap(tai_khoan, role=None):
    cfg = db_config()
    conn = pymysql.connect(host=cfg["host"], port=cfg["port"], user=tai_khoan, password=MAT_KHAU_DEMO,
                           charset="utf8mb4", autocommit=True)
    if role:
        conn.cursor().execute(f"SET ROLE {role}")
    return conn


class TestRoles(unittest.TestCase):
    def setUp(self):
        self.root = root()
        self.rc = self.root.cursor()
        self.don()
        self.conns = []

    def tearDown(self):
        for c in self.conns:
            c.close()
        self.don()
        self.root.close()

    def don(self):
        self.rc.execute("DELETE FROM DIEM WHERE MaSV = %s", (SV,))
        self.rc.execute("DELETE FROM DANGKY WHERE MaSV = %s AND MaLop LIKE '%%.2026-1.%%'", (SV,))
        self.rc.execute("DELETE FROM SINHVIEN WHERE MaSV = %s", (SV_TEST,))

    def mo(self, tai_khoan, role=None):
        c = dang_nhap(tai_khoan, role)
        self.conns.append(c)
        return c.cursor()

    def bi_chan(self, cur, sql, ma_loi):
        with self.assertRaises(pymysql.MySQLError) as ctx:
            cur.execute(sql)
        self.assertEqual(ctx.exception.args[0], ma_loi, ctx.exception.args)

    def goi(self, cur, sql):
        cur.execute(sql)
        cur.execute("SELECT @kq, @tb")
        return cur.fetchone()

    # ---- Cấu trúc role ------------------------------------------------------
    def test_ba_role_ton_tai(self):
        for r in ROLES:
            self.rc.execute(f"SHOW GRANTS FOR {r}")           # role không tồn tại -> lỗi

    def test_role_chi_co_execute_khong_co_quyen_tren_bang(self):
        hop_le = re.compile(r"^GRANT (USAGE ON \*\.\*|EXECUTE ON (PROCEDURE|FUNCTION) `dkhp`\.|SELECT ON `dkhp`\.`vw_)")
        for r in ROLES:
            self.rc.execute(f"SHOW GRANTS FOR {r}")
            for (dong,) in self.rc.fetchall():
                if dong.startswith("GRANT") and " TO " in dong:       # bỏ qua dòng giới thiệu cú pháp
                    self.assertRegex(dong, hop_le, f"{r}: quyền không được phép: {dong}")
                self.assertNotIn("GRANT OPTION", dong, f"{r}: không được có WITH GRANT OPTION")
                self.assertNotIn("ALL PRIVILEGES", dong, r)

    # ---- role_sinhvien ------------------------------------------------------
    def test_sinhvien_khong_doc_ghi_thang_vao_bang(self):
        cur = self.mo("demo_sv", "role_sinhvien")
        for bang in ("SINHVIEN", "DIEM", "DANGKY", "TAIKHOAN", "LOPHOCPHAN"):
            self.bi_chan(cur, f"SELECT * FROM dkhp.{bang}", 1142)
        self.bi_chan(cur, "INSERT INTO dkhp.DANGKY (MaSV, MaLop) VALUES ('SV003', 'INT101.2026-1.01')", 1142)
        self.bi_chan(cur, "UPDATE dkhp.DIEM SET DiemThi = 10", 1142)
        self.bi_chan(cur, "DELETE FROM dkhp.DANGKY", 1142)
        self.bi_chan(cur, "DROP TABLE dkhp.DANGKY", 1142)

    def test_sinhvien_dang_ky_va_huy_qua_sp_duoc(self):
        cur = self.mo("demo_sv", "role_sinhvien")
        kq, tb = self.goi(cur, f"CALL dkhp.sp_DangKyHocPhan('{SV}', '{LOP}', @kq, @tb)")
        self.assertEqual(kq, 1, tb)
        self.rc.execute("SELECT COUNT(*) FROM DANGKY WHERE MaSV = %s AND MaLop = %s", (SV, LOP))
        self.assertEqual(self.rc.fetchone()[0], 1)
        kq, tb = self.goi(cur, f"CALL dkhp.sp_HuyDangKy('{SV}', '{LOP}', @kq, @tb)")
        self.assertEqual(kq, 1, tb)

    def test_sinhvien_van_bi_cac_quy_tac_nghiep_vu_chan(self):
        # Có quyền gọi SP không có nghĩa là bỏ qua quy tắc: lớp không tồn tại vẫn bị từ chối
        cur = self.mo("demo_sv", "role_sinhvien")
        kq, _ = self.goi(cur, f"CALL dkhp.sp_DangKyHocPhan('{SV}', 'KHONG.TON.TAI', @kq, @tb)")
        self.assertEqual(kq, 0)

    def test_sinhvien_khong_goi_duoc_sp_quan_tri_va_ham(self):
        cur = self.mo("demo_sv", "role_sinhvien")
        self.bi_chan(cur, "CALL dkhp.sp_XoaSinhVien('SV003', @kq, @tb)", 1370)
        self.bi_chan(cur, "CALL dkhp.sp_ThemSinhVien('X','X','2005-01-01','Nam','x@x.vn',2025,'CNTT',@kq,@tb)", 1370)
        self.bi_chan(cur, "SELECT dkhp.fn_TinhGPA('SV001')", 1370)

    def test_chua_set_role_thi_khong_lam_duoc_gi(self):
        cur = self.mo("demo_sv")                                  # đăng nhập nhưng chưa SET ROLE
        self.bi_chan(cur, f"CALL dkhp.sp_DangKyHocPhan('{SV}', '{LOP}', @kq, @tb)", 1370)

    # ---- role_admin ---------------------------------------------------------
    def test_admin_them_sua_xoa_sinh_vien_qua_sp(self):
        cur = self.mo("demo_admin", "role_admin")
        kq, tb = self.goi(cur, f"CALL dkhp.sp_ThemSinhVien('{SV_TEST}','Test Role','2005-01-01','Nam',"
                               f"'testrole@example.edu.vn',2025,'CNTT',@kq,@tb)")
        self.assertEqual(kq, 1, tb)
        kq, tb = self.goi(cur, f"CALL dkhp.sp_XoaSinhVien('{SV_TEST}', @kq, @tb)")
        self.assertEqual(kq, 1, tb)

    def test_admin_goi_duoc_ham_gpa(self):
        cur = self.mo("demo_admin", "role_admin")
        cur.execute("SELECT dkhp.fn_TinhGPA('SV001')")
        self.assertIsNotNone(cur.fetchone()[0])

    def test_admin_cung_khong_doc_ghi_thang_vao_bang(self):
        cur = self.mo("demo_admin", "role_admin")
        self.bi_chan(cur, "SELECT * FROM dkhp.SINHVIEN", 1142)
        self.bi_chan(cur, "DELETE FROM dkhp.SINHVIEN", 1142)
        self.bi_chan(cur, "DROP TABLE dkhp.DIEM", 1142)

    def test_admin_khong_dang_ky_ho_sinh_vien(self):
        cur = self.mo("demo_admin", "role_admin")
        self.bi_chan(cur, f"CALL dkhp.sp_DangKyHocPhan('{SV}', '{LOP}', @kq, @tb)", 1370)

    # ---- role_giangvien -----------------------------------------------------
    def test_giangvien_khong_co_quyen_tren_bang_va_sp_cua_nguoi_khac(self):
        cur = self.mo("demo_gv", "role_giangvien")
        self.bi_chan(cur, "SELECT * FROM dkhp.DIEM", 1142)
        self.bi_chan(cur, "UPDATE dkhp.DIEM SET DiemThi = 10", 1142)
        self.bi_chan(cur, f"CALL dkhp.sp_DangKyHocPhan('{SV}', '{LOP}', @kq, @tb)", 1370)
        self.bi_chan(cur, "CALL dkhp.sp_XoaSinhVien('SV003', @kq, @tb)", 1370)

    def test_giangvien_nhap_diem_qua_sp_duoc(self):
        self.rc.execute("CALL sp_DangKyHocPhan(%s, %s, @kq, @tb)", (SV, LOP))          # root đăng ký hộ để có chỗ nhập điểm
        cur = self.mo("demo_gv", "role_giangvien")
        kq, tb = self.goi(cur, f"CALL dkhp.sp_NhapDiem('{SV}', '{LOP}', 7, 8, @kq, @tb)")
        self.assertEqual(kq, 1, tb)
        self.rc.execute("SELECT DiemTongKet FROM DIEM WHERE MaSV = %s AND MaLop = %s", (SV, LOP))
        self.assertEqual(float(self.rc.fetchone()[0]), 7.6)

    def test_giangvien_nhap_diem_van_bi_cac_quy_tac_chan(self):
        cur = self.mo("demo_gv", "role_giangvien")                                      # SV003 chưa đăng ký lớp này
        kq, tb = self.goi(cur, f"CALL dkhp.sp_NhapDiem('{SV}', '{LOP}', 7, 8, @kq, @tb)")
        self.assertEqual(kq, 0)
        self.assertIn("chưa đăng ký", tb)
        kq, tb = self.goi(cur, f"CALL dkhp.sp_NhapDiem('{SV}', '{LOP}', 11, 8, @kq, @tb)")
        self.assertEqual(kq, 0)

    def test_sinhvien_va_admin_khong_tu_nhap_diem(self):
        for tai_khoan, role in (("demo_sv", "role_sinhvien"), ("demo_admin", "role_admin")):
            with self.subTest(role=role):
                cur = self.mo(tai_khoan, role)
                self.bi_chan(cur, f"CALL dkhp.sp_NhapDiem('{SV}', '{LOP}', 10, 10, @kq, @tb)", 1370)

    # ---- Mật khẩu / tài khoản ----------------------------------------------
    def test_sai_mat_khau_bi_tu_choi(self):
        cfg = db_config()
        with self.assertRaises(pymysql.MySQLError) as ctx:
            pymysql.connect(host=cfg["host"], port=cfg["port"], user="demo_sv", password="sai-mat-khau")
        self.assertEqual(ctx.exception.args[0], 1045)

    def test_ca_hai_host_deu_dang_nhap_duoc(self):
        for host in ("127.0.0.1", "localhost"):
            cfg = db_config()
            try:
                c = pymysql.connect(host=host, port=cfg["port"], user="demo_sv", password=MAT_KHAU_DEMO)
            except pymysql.MySQLError as e:
                if host == "localhost" and e.args[0] == 2003:
                    continue                                       # máy không nghe qua tên 'localhost' (vd IPv6): bỏ qua
                raise
            c.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
