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


def tam_go_tai_khoan(ma_sv=(), ma_gv=()):
    """Gỡ tạm các TAIKHOAN đang gắn với những MaSV/MaGV này (mỗi SV/GV chỉ được có 1 tài khoản, UNIQUE).

    Trả về các dòng đã gỡ để trả lại bằng khoi_phuc_tai_khoan(): nhờ vậy test chạy được cả khi DB đã seed
    và không làm mất tài khoản demo do scripts/seed_data.py tạo.
    """
    da_go = []
    for cot, gia_tri in (("MaSV", ma_sv), ("MaGV", ma_gv)):
        for v in gia_tri:
            da_go += list(sql(f"SELECT TenDangNhap, MatKhauHash, VaiTro, MaSV, MaGV FROM TAIKHOAN WHERE {cot} = %s", (v,)))
            sql(f"DELETE FROM TAIKHOAN WHERE {cot} = %s", (v,))
    return da_go


def khoi_phuc_tai_khoan(da_go):
    for r in da_go:
        sql("INSERT INTO TAIKHOAN (TenDangNhap, MatKhauHash, VaiTro, MaSV, MaGV) VALUES (%s, %s, %s, %s, %s)", r)


class TestGiaoDien(unittest.TestCase):
    def setUp(self):
        # lấy một dòng điểm có sẵn: (sinh viên, lớp, giảng viên của lớp đó)
        self.ma_sv, self.ma_lop, self.ma_gv, self.qt, self.thi = sql(
            "SELECT d.MaSV, d.MaLop, l.MaGV, d.DiemQuaTrinh, d.DiemThi FROM DIEM d "
            "JOIN LOPHOCPHAN l ON l.MaLop = d.MaLop ORDER BY d.MaSV, d.MaLop LIMIT 1")[0]
        self.gv_khac = sql("SELECT MaGV FROM GIANGVIEN WHERE MaGV <> %s LIMIT 1", (self.ma_gv,))[0][0]
        self.sv_khac = sql("SELECT MaSV FROM SINHVIEN WHERE MaSV <> %s ORDER BY MaSV LIMIT 1", (self.ma_sv,))[0][0]
        sql("DELETE FROM TAIKHOAN WHERE TenDangNhap LIKE 'testgd\\_%%'")
        da_go = tam_go_tai_khoan(ma_sv=[self.ma_sv], ma_gv=[self.ma_gv, self.gv_khac])
        # addCleanup chạy cả khi setUp lỡ lỗi giữa chừng nên không để lại dữ liệu rác
        self.addCleanup(khoi_phuc_tai_khoan, da_go)
        self.addCleanup(sql, "DELETE FROM TAIKHOAN WHERE TenDangNhap LIKE 'testgd\\_%%'")
        h = make_password(MAT_KHAU)
        sql("INSERT INTO TAIKHOAN (TenDangNhap, MatKhauHash, VaiTro, MaSV) VALUES ('testgd_sv', %s, 'SINHVIEN', %s)", (h, self.ma_sv))
        sql("INSERT INTO TAIKHOAN (TenDangNhap, MatKhauHash, VaiTro, MaGV) VALUES ('testgd_gv', %s, 'GIANGVIEN', %s)", (h, self.ma_gv))
        sql("INSERT INTO TAIKHOAN (TenDangNhap, MatKhauHash, VaiTro, MaGV) VALUES ('testgd_gv2', %s, 'GIANGVIEN', %s)", (h, self.gv_khac))
        sql("INSERT INTO TAIKHOAN (TenDangNhap, MatKhauHash, VaiTro) VALUES ('testgd_admin', %s, 'ADMIN')", (h,))

    def tearDown(self):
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

    def test_nhap_diem_gia_tri_khong_phai_so_khong_gay_loi_500(self):
        c = self.dang_nhap("testgd_gv")
        r = c.post("/nhap-diem/luu/", {"ma_lop": self.ma_lop, "ma_sv": self.ma_sv, "diem_qt": "abc", "diem_thi": "5"}, **H)
        self.assertEqual(r.status_code, 302)
        self.assertIn("Dữ liệu nhập không hợp lệ", c.get(r["Location"], **H).content.decode())

    def test_giang_vien_khong_nhap_duoc_lop_cua_nguoi_khac(self):
        c = self.dang_nhap("testgd_gv2")
        r = c.post("/nhap-diem/luu/", {"ma_lop": self.ma_lop, "ma_sv": self.ma_sv, "diem_qt": "1", "diem_thi": "1"}, **H)
        self.assertEqual(r.status_code, 302)
        qt, thi = sql("SELECT DiemQuaTrinh, DiemThi FROM DIEM WHERE MaSV=%s AND MaLop=%s", (self.ma_sv, self.ma_lop))[0]
        self.assertEqual((qt, thi), (self.qt, self.thi))  # điểm không đổi

    def test_dang_nhap_khong_chuyen_sang_trang_la(self):
        for dich, mong_doi in [("https://evil.example.com/", "/"), ("//evil.example.com", "/"), ("/thong-ke/", "/thong-ke/")]:
            r = Client().post("/dang-nhap/?next=" + dich, {"ten": "testgd_admin", "mat_khau": MAT_KHAU}, **H)
            self.assertEqual(r.status_code, 302)
            self.assertEqual(r["Location"], mong_doi, dich)

    def test_dang_xuat(self):
        c = self.dang_nhap("testgd_admin")
        c.get("/dang-xuat/", **H)
        self.assertEqual(c.get("/thong-ke/", **H).status_code, 302)

    def test_trang_dang_ky_cu_van_chay(self):
        r = Client().get("/", **H)
        self.assertEqual(r.status_code, 200)
        self.assertIn("Đăng nhập", r.content.decode())


class TestQuanTriDanhMuc(unittest.TestCase):
    """Trang quản trị danh mục (chỉ ADMIN): thêm / sửa / xóa qua SP, thông báo lấy từ CSDL."""

    def setUp(self):
        sql("DELETE FROM TAIKHOAN WHERE TenDangNhap LIKE 'testqt\\_%%'")
        sql("DELETE FROM MONHOC WHERE MaMon = 'QTTEST1'")
        sv = sql("SELECT MaSV FROM SINHVIEN ORDER BY MaSV LIMIT 1")[0][0]
        da_go = tam_go_tai_khoan(ma_sv=[sv])
        self.addCleanup(khoi_phuc_tai_khoan, da_go)
        self.addCleanup(sql, "DELETE FROM MONHOC WHERE MaMon = 'QTTEST1'")
        self.addCleanup(sql, "DELETE FROM TAIKHOAN WHERE TenDangNhap LIKE 'testqt\\_%%'")
        h = make_password(MAT_KHAU)
        sql("INSERT INTO TAIKHOAN (TenDangNhap, MatKhauHash, VaiTro) VALUES ('testqt_admin', %s, 'ADMIN')", (h,))
        sql("INSERT INTO TAIKHOAN (TenDangNhap, MatKhauHash, VaiTro, MaSV) VALUES ('testqt_sv', %s, 'SINHVIEN', %s)", (h, sv))
        self.khoa = sql("SELECT MaKhoa FROM KHOA LIMIT 1")[0][0]

    def dang_nhap(self, ten):
        c = Client()
        c.post("/dang-nhap/", {"ten": ten, "mat_khau": MAT_KHAU}, **H)
        return c

    def thong_bao(self, c, r):
        return c.get(r["Location"], **H).content.decode()

    def test_cac_trang_danh_muc_mo_duoc(self):
        c = self.dang_nhap("testqt_admin")
        for loai in ["sinh-vien", "mon-hoc", "lop-hoc-phan", "lich-hoc"]:
            r = c.get(f"/quan-tri/{loai}/", **H)
            self.assertEqual(r.status_code, 200, loai)
        self.assertEqual(c.get("/quan-tri/mon-hoc/", {"q": "INT"}, **H).status_code, 200)

    def test_them_sua_xoa_mon_hoc(self):
        c = self.dang_nhap("testqt_admin")
        du_lieu = {"hanh_dong": "them", "MaMon": "QTTEST1", "TenMon": "Môn thử", "SoTinChi": "3",
                   "TyLeQuaTrinh": "0.4", "MaKhoa": self.khoa}
        r = c.post("/quan-tri/mon-hoc/luu/", du_lieu, **H)
        self.assertIn("Thêm môn học thành công", self.thong_bao(c, r))
        r = c.post("/quan-tri/mon-hoc/luu/", du_lieu, **H)  # trùng mã -> CSDL từ chối
        self.assertNotIn("thành công", self.thong_bao(c, r))
        r = c.post("/quan-tri/mon-hoc/luu/", dict(du_lieu, hanh_dong="sua", TenMon="Tên mới"), **H)
        self.assertIn("thành công", self.thong_bao(c, r))
        self.assertEqual(sql("SELECT TenMon FROM MONHOC WHERE MaMon = 'QTTEST1'")[0][0], "Tên mới")
        r = c.post("/quan-tri/mon-hoc/luu/", {"hanh_dong": "xoa", "MaMon": "QTTEST1"}, **H)
        self.assertIn("thành công", self.thong_bao(c, r))
        self.assertEqual(sql("SELECT COUNT(*) FROM MONHOC WHERE MaMon = 'QTTEST1'")[0][0], 0)

    def test_khong_xoa_duoc_mon_con_lop(self):
        c = self.dang_nhap("testqt_admin")
        ma_mon = sql("SELECT MaMon FROM LOPHOCPHAN LIMIT 1")[0][0]
        r = c.post("/quan-tri/mon-hoc/luu/", {"hanh_dong": "xoa", "MaMon": ma_mon}, **H)
        self.thong_bao(c, r)
        self.assertEqual(sql("SELECT COUNT(*) FROM MONHOC WHERE MaMon = %s", (ma_mon,))[0][0], 1)

    def test_sinh_vien_khong_vao_duoc_quan_tri(self):
        c = self.dang_nhap("testqt_sv")
        self.assertEqual(c.get("/quan-tri/mon-hoc/", **H).status_code, 302)
        r = c.post("/quan-tri/mon-hoc/luu/", {"hanh_dong": "them", "MaMon": "QTTEST1", "TenMon": "x",
                                              "SoTinChi": "3", "TyLeQuaTrinh": "0.4", "MaKhoa": self.khoa}, **H)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(sql("SELECT COUNT(*) FROM MONHOC WHERE MaMon = 'QTTEST1'")[0][0], 0)

    def test_gia_tri_sai_kieu_khong_gay_loi_500(self):
        c = self.dang_nhap("testqt_admin")
        for loai, du_lieu in [
            ("mon-hoc", {"hanh_dong": "them", "MaMon": "QTTEST1", "TenMon": "x", "SoTinChi": "abc",
                         "TyLeQuaTrinh": "0.4", "MaKhoa": self.khoa}),
            ("sinh-vien", {"hanh_dong": "them", "MaSV": "QTTEST1", "HoTen": "x", "NgaySinh": "khong-phai-ngay",
                           "GioiTinh": "Nam", "Email": "a@b.vn", "NamNhapHoc": "2025", "MaKhoa": self.khoa}),
            ("lich-hoc", {"hanh_dong": "them", "MaLop": "x", "MaPhong": "x", "Thu": "abc",
                          "TietBatDau": "1", "SoTiet": "2"}),
        ]:
            r = c.post(f"/quan-tri/{loai}/luu/", du_lieu, **H)
            self.assertEqual(r.status_code, 302, loai)
            self.assertNotIn("thành công", self.thong_bao(c, r), loai)

    def test_loai_khong_ton_tai(self):
        c = self.dang_nhap("testqt_admin")
        self.assertEqual(c.get("/quan-tri/khong-co/", **H).status_code, 302)


if __name__ == "__main__":
    unittest.main()
