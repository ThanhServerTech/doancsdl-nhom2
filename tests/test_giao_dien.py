"""Kiểm thử giao diện web: đăng nhập bằng TAIKHOAN, phân quyền theo vai trò, các trang đọc view, nhập điểm."""
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.contrib.auth.hashers import make_password  # noqa: E402
from django.db import connection  # noqa: E402
from django.test import Client  # noqa: E402

MAT_KHAU = "mk-thu-nghiem"
H = {"HTTP_HOST": "localhost"}


def sql(cau, tham_so=None):
    with connection.cursor() as cur:
        cur.execute(cau, tham_so)
        return cur.fetchall() if cur.description else None


class TestGiaoDien(unittest.TestCase):
    def setUp(self):
        # lấy một dòng điểm có sẵn: (sinh viên, lớp, giảng viên của lớp đó)
        self.ma_sv, self.ma_lop, self.ma_gv, self.qt, self.thi = sql(
            "SELECT d.MaSV, d.MaLop, l.MaGV, d.DiemQuaTrinh, d.DiemThi FROM DIEM d "
            "JOIN LOPHOCPHAN l ON l.MaLop = d.MaLop ORDER BY d.MaSV, d.MaLop LIMIT 1")[0]
        self.gv_khac = sql("SELECT MaGV FROM GIANGVIEN WHERE MaGV <> %s LIMIT 1", (self.ma_gv,))[0][0]
        self.sv_khac = sql("SELECT MaSV FROM SINHVIEN WHERE MaSV <> %s ORDER BY MaSV LIMIT 1", (self.ma_sv,))[0][0]
        sql("DELETE FROM TAIKHOAN WHERE TenDangNhap LIKE 'testgd\\_%%'")
        h = make_password(MAT_KHAU)
        sql("INSERT INTO TAIKHOAN (TenDangNhap, MatKhauHash, VaiTro, MaSV) VALUES ('testgd_sv', %s, 'SINHVIEN', %s)", (h, self.ma_sv))
        sql("INSERT INTO TAIKHOAN (TenDangNhap, MatKhauHash, VaiTro, MaGV) VALUES ('testgd_gv', %s, 'GIANGVIEN', %s)", (h, self.ma_gv))
        sql("INSERT INTO TAIKHOAN (TenDangNhap, MatKhauHash, VaiTro, MaGV) VALUES ('testgd_gv2', %s, 'GIANGVIEN', %s)", (h, self.gv_khac))
        sql("INSERT INTO TAIKHOAN (TenDangNhap, MatKhauHash, VaiTro) VALUES ('testgd_admin', %s, 'ADMIN')", (h,))

    def tearDown(self):
        sql("DELETE FROM TAIKHOAN WHERE TenDangNhap LIKE 'testgd\\_%%'")
        # trả điểm về như cũ nếu test có sửa
        sql("UPDATE DIEM SET DiemQuaTrinh = %s, DiemThi = %s WHERE MaSV = %s AND MaLop = %s",
            (self.qt, self.thi, self.ma_sv, self.ma_lop))

    def dang_nhap(self, ten):
        c = Client()
        r = c.post("/dang-nhap/", {"ten": ten, "mat_khau": MAT_KHAU}, **H)
        self.assertEqual(r.status_code, 302)
        return c

    def test_chua_dang_nhap_bi_chuyen_ve_trang_dang_nhap(self):
        for url in ["/thoi-khoa-bieu/", "/bang-diem/", "/lop-con-cho/", "/thong-ke/", "/xep-hang/", "/nhap-diem/"]:
            r = Client().get(url, **H)
            self.assertEqual(r.status_code, 302, url)
            self.assertIn("/dang-nhap/", r["Location"], url)

    def test_sai_mat_khau(self):
        c = Client()
        r = c.post("/dang-nhap/", {"ten": "testgd_sv", "mat_khau": "sai"}, **H)
        self.assertEqual(r.status_code, 200)
        self.assertIn("Sai tên đăng nhập hoặc mật khẩu", r.content.decode())
        r = c.post("/dang-nhap/", {"ten": "khong_co", "mat_khau": MAT_KHAU}, **H)
        self.assertEqual(r.status_code, 200)

    def test_sinh_vien_chi_xem_duoc_cua_minh(self):
        c = self.dang_nhap("testgd_sv")
        for url in ["/thoi-khoa-bieu/", "/bang-diem/", "/lop-con-cho/"]:
            self.assertEqual(c.get(url, **H).status_code, 200, url)
        # cố tình xin mã sinh viên khác: vẫn ra dữ liệu của chính mình
        html = c.get("/bang-diem/", {"ma_sv": self.sv_khac}, **H).content.decode()
        self.assertIn(self.ma_sv, html)
        self.assertNotIn(f"Bảng điểm {self.sv_khac}", html)

    def test_sinh_vien_khong_vao_duoc_trang_giang_vien(self):
        c = self.dang_nhap("testgd_sv")
        for url in ["/thong-ke/", "/xep-hang/", "/nhap-diem/"]:
            r = c.get(url, **H)
            self.assertEqual(r.status_code, 302, url)
            self.assertNotIn("/dang-nhap/", r["Location"], url)

    def test_admin_xem_thong_ke_va_xep_hang(self):
        c = self.dang_nhap("testgd_admin")
        self.assertEqual(c.get("/thong-ke/", **H).status_code, 200)
        r = c.get("/thong-ke/", {"ma_hk": "2026-1"}, **H)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(c.get("/xep-hang/", **H).status_code, 200)
        html = c.get("/bang-diem/", {"ma_sv": self.ma_sv}, **H).content.decode()
        self.assertIn(f"Bảng điểm {self.ma_sv}", html)

    def test_giang_vien_nhap_diem_cho_lop_cua_minh(self):
        c = self.dang_nhap("testgd_gv")
        html = c.get("/nhap-diem/", {"ma_lop": self.ma_lop}, **H).content.decode()
        self.assertIn(self.ma_sv, html)
        r = c.post("/nhap-diem/luu/", {"ma_lop": self.ma_lop, "ma_sv": self.ma_sv, "diem_qt": "9", "diem_thi": "6"}, **H)
        self.assertEqual(r.status_code, 302)
        qt, thi, tk = sql("SELECT DiemQuaTrinh, DiemThi, DiemTongKet FROM DIEM WHERE MaSV=%s AND MaLop=%s",
                          (self.ma_sv, self.ma_lop))[0]
        self.assertEqual((float(qt), float(thi)), (9.0, 6.0))
        self.assertIsNotNone(tk)  # trigger đã tự tính tổng kết

    def test_nhap_diem_sai_hien_thong_bao_cua_csdl(self):
        c = self.dang_nhap("testgd_gv")
        r = c.post("/nhap-diem/luu/", {"ma_lop": self.ma_lop, "ma_sv": self.ma_sv, "diem_qt": "11", "diem_thi": "5"}, **H)
        html = c.get(r["Location"], **H).content.decode()
        self.assertIn("0 đến 10", html)

    def test_giang_vien_khong_nhap_duoc_lop_cua_nguoi_khac(self):
        c = self.dang_nhap("testgd_gv2")
        r = c.post("/nhap-diem/luu/", {"ma_lop": self.ma_lop, "ma_sv": self.ma_sv, "diem_qt": "1", "diem_thi": "1"}, **H)
        self.assertEqual(r.status_code, 302)
        qt, thi = sql("SELECT DiemQuaTrinh, DiemThi FROM DIEM WHERE MaSV=%s AND MaLop=%s", (self.ma_sv, self.ma_lop))[0]
        self.assertEqual((qt, thi), (self.qt, self.thi))  # điểm không đổi

    def test_dang_xuat(self):
        c = self.dang_nhap("testgd_admin")
        c.get("/dang-xuat/", **H)
        self.assertEqual(c.get("/thong-ke/", **H).status_code, 302)

    def test_trang_dang_ky_cu_van_chay(self):
        r = Client().get("/", **H)
        self.assertEqual(r.status_code, 200)
        self.assertIn("Đăng nhập", r.content.decode())


if __name__ == "__main__":
    unittest.main()
