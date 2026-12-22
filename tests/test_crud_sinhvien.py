"""Kiểm thử 3 SP mẫu sp_ThemSinhVien / sp_SuaSinhVien / sp_XoaSinhVien (TV1).

Đây cũng là MẪU TEST cho TV3 khi viết SP của MonHoc, LopHocPhan, LichHoc:
  - mỗi SP: 1 ca thành công + 1 ca cho MỖI quy tắc bị chặn;
  - ca thất bại phải kiểm tra thêm "dữ liệu không đổi" (ROLLBACK đúng);
  - dữ liệu thử có tiền tố TEST/test_ và được dọn trong setUp + tearDown (theo thứ tự khóa ngoại).

Chạy (sau khi `python scripts/build_db.py --reset`):
    python -m unittest tests.test_crud_sinhvien -v      # hoặc: python -m unittest discover -s tests -v
"""
import sys
import threading
import unittest
from datetime import date, timedelta
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config.env import db_config  # noqa: E402


def connect():
    return pymysql.connect(**db_config(), charset="utf8mb4", autocommit=True)


def call(conn, sp, *tham_so):
    """Gọi SP có 2 tham số OUT ở cuối, trả về (ket_qua, thong_bao)."""
    dau_cham = ", ".join(["%s"] * len(tham_so))
    with conn.cursor() as cur:
        cur.execute(f"CALL {sp}({dau_cham}, @kq, @tb)", tham_so)
        cur.execute("SELECT @kq, @tb")
        return cur.fetchone()


class SinhVienCase(unittest.TestCase):
    MA = "TEST001"

    def setUp(self):
        self.conn = connect()
        self.cur = self.conn.cursor()
        self.don_dep()

    def tearDown(self):
        self.don_dep()
        self.conn.close()

    def don_dep(self):
        """Xóa dữ liệu thử theo thứ tự khóa ngoại: DIEM -> DANGKY -> TAIKHOAN -> SINHVIEN."""
        self.cur.execute("DELETE FROM DIEM WHERE MaSV LIKE 'TEST%'")
        self.cur.execute("DELETE FROM DANGKY WHERE MaSV LIKE 'TEST%'")   # trigger tự giảm sĩ số
        self.cur.execute("DELETE FROM TAIKHOAN WHERE TenDangNhap LIKE 'test\\_%' OR MaSV LIKE 'TEST%'")
        self.cur.execute("DELETE FROM SINHVIEN WHERE MaSV LIKE 'TEST%'")

    # ---- tiện ích ---------------------------------------------------------
    def them(self, ma=None, ho_ten="Sinh Viên Thử", ngay_sinh=None, gioi_tinh="Nam",
             email=None, nam=2025, khoa="CNTT"):
        return call(self.conn, "sp_ThemSinhVien", ma or self.MA, ho_ten, ngay_sinh, gioi_tinh,
                    email, nam, khoa)

    def sua(self, ma=None, ho_ten="Sinh Viên Thử", ngay_sinh=None, gioi_tinh="Nam",
            email=None, nam=2025, khoa="CNTT"):
        return call(self.conn, "sp_SuaSinhVien", ma or self.MA, ho_ten, ngay_sinh, gioi_tinh,
                    email, nam, khoa)

    def xoa(self, ma=None):
        return call(self.conn, "sp_XoaSinhVien", ma or self.MA)

    def dong(self, ma=None):
        """Dòng SINHVIEN (HoTen, GioiTinh, Email, MaKhoa) hoặc None nếu không có."""
        self.cur.execute("SELECT HoTen, GioiTinh, Email, MaKhoa FROM SINHVIEN WHERE MaSV=%s",
                         (ma or self.MA,))
        return self.cur.fetchone()

    def assert_bi_chan(self, kq_tb, mau_thong_bao):
        kq, tb = kq_tb
        self.assertEqual(kq, 0, f"Lẽ ra phải bị chặn, nhưng thành công: {tb}")
        self.assertIn(mau_thong_bao, tb)


class TestThemSinhVien(SinhVienCase):
    def test_them_thanh_cong(self):
        self.assertEqual(self.them(), (1, "Thêm sinh viên thành công"))
        self.assertEqual(self.dong(), ("Sinh Viên Thử", "Nam", None, "CNTT"))

    def test_cat_khoang_trang_va_chuoi_rong_thanh_null(self):
        self.assertEqual(self.them(ma="  TEST001 ", ho_ten="  Nguyễn Văn A ", email="  ",
                                   gioi_tinh=" "), (1, "Thêm sinh viên thành công"))
        self.assertEqual(self.dong(), ("Nguyễn Văn A", None, None, "CNTT"))

    def test_gioi_tinh_hop_le(self):
        for i, gt in enumerate(("Nam", "Nữ", None)):
            with self.subTest(gioi_tinh=gt):
                self.assertEqual(self.them(ma=f"TEST10{i}", gioi_tinh=gt)[0], 1)

    def test_gioi_tinh_sai_hoa_thuong_hoac_dau(self):
        # CHECK của bảng (collation không phân biệt hoa/dấu) cho 'nam', 'Nu' lọt qua; SP phải chặn.
        for gt in ("nam", "NAM", "Nu", "nữ", "abc"):
            with self.subTest(gioi_tinh=gt):
                self.assert_bi_chan(self.them(gioi_tinh=gt), "Giới tính chỉ nhận đúng")
                self.assertIsNone(self.dong())

    def test_ma_hoac_ho_ten_rong(self):
        self.assert_bi_chan(self.them(ma="   "), "Mã sinh viên không được để trống")
        self.assert_bi_chan(self.them(ho_ten=""), "Họ tên không được để trống")
        self.assertIsNone(self.dong())

    def test_ngay_sinh_tuong_lai(self):
        self.assert_bi_chan(self.them(ngay_sinh=date.today() + timedelta(days=1)),
                            "Ngày sinh không được ở tương lai")
        self.assertEqual(self.them(ngay_sinh=date.today())[0], 1)      # hôm nay thì được

    def test_khoa_khong_ton_tai(self):
        self.assert_bi_chan(self.them(khoa="XXX"), "Khoa không tồn tại")
        self.assertIsNone(self.dong())

    def test_trung_ma(self):
        self.assertEqual(self.them()[0], 1)
        self.assert_bi_chan(self.them(ho_ten="Người Khác"), "Mã sinh viên đã tồn tại")
        self.assertEqual(self.dong()[0], "Sinh Viên Thử")               # dòng cũ nguyên vẹn

    def test_trung_email_khong_phan_biet_hoa_thuong(self):
        self.assertEqual(self.them(email="test001@example.edu.vn")[0], 1)
        self.assert_bi_chan(self.them(ma="TEST002", email="TEST001@Example.edu.vn"),
                            "Email đã được sinh viên khác sử dụng")
        self.assertIsNone(self.dong("TEST002"))


class TestSuaSinhVien(SinhVienCase):
    def test_sua_thanh_cong(self):
        self.them(email="a@example.edu.vn")
        kq_tb = self.sua(ho_ten="Tên Mới", gioi_tinh="Nữ", email="b@example.edu.vn", khoa="KT")
        self.assertEqual(kq_tb, (1, "Cập nhật sinh viên thành công"))
        self.assertEqual(self.dong(), ("Tên Mới", "Nữ", "b@example.edu.vn", "KT"))

    def test_giu_nguyen_email_cua_chinh_minh(self):
        self.them(email="a@example.edu.vn")
        self.assertEqual(self.sua(ho_ten="Đổi Tên", email="a@example.edu.vn")[0], 1)

    def test_email_trung_nguoi_khac(self):
        self.them(email="a@example.edu.vn")
        self.them(ma="TEST002", email="b@example.edu.vn")
        self.assert_bi_chan(self.sua(email="b@example.edu.vn"), "Email đã được sinh viên khác sử dụng")
        self.assertEqual(self.dong()[2], "a@example.edu.vn")

    def test_khong_ton_tai(self):
        self.assert_bi_chan(self.sua(ma="TEST999"), "Sinh viên không tồn tại")

    def test_khoa_khong_ton_tai_va_du_lieu_khong_doi(self):
        self.them()
        self.assert_bi_chan(self.sua(ho_ten="Không Được Lưu", khoa="XXX"), "Khoa không tồn tại")
        self.assertEqual(self.dong(), ("Sinh Viên Thử", "Nam", None, "CNTT"))

    def test_gioi_tinh_sai(self):
        self.them()
        self.assert_bi_chan(self.sua(gioi_tinh="Nu"), "Giới tính chỉ nhận đúng")
        self.assertEqual(self.dong()[1], "Nam")

    def test_ho_ten_rong(self):
        self.them()
        self.assert_bi_chan(self.sua(ho_ten="  "), "Họ tên không được để trống")


class TestXoaSinhVien(SinhVienCase):
    def test_xoa_thanh_cong(self):
        self.them()
        self.assertEqual(self.xoa(), (1, "Xóa sinh viên thành công"))
        self.assertIsNone(self.dong())

    def test_khong_ton_tai(self):
        self.assert_bi_chan(self.xoa("TEST999"), "Sinh viên không tồn tại")

    def test_khong_xoa_khi_da_co_dang_ky(self):
        # SV001 có đăng ký INT101.2025-2.01 trong dữ liệu mẫu
        self.assert_bi_chan(self.xoa("SV001"), "đã có đăng ký học phần")
        self.cur.execute("SELECT COUNT(*) FROM SINHVIEN WHERE MaSV='SV001'")
        self.assertEqual(self.cur.fetchone()[0], 1)

    def test_khong_xoa_khi_con_tai_khoan(self):
        self.them()
        self.cur.execute("INSERT INTO TAIKHOAN (TenDangNhap, MatKhauHash, VaiTro, MaSV) "
                         "VALUES ('test_xoa_sv', 'hash', 'SINHVIEN', %s)", (self.MA,))
        self.assert_bi_chan(self.xoa(), "còn tài khoản đăng nhập")
        self.assertIsNotNone(self.dong())
        self.cur.execute("DELETE FROM TAIKHOAN WHERE TenDangNhap = 'test_xoa_sv'")
        self.assertEqual(self.xoa()[0], 1)                  # hết tài khoản thì xóa được


class TestXoaVaDangKyCungLuc(SinhVienCase):
    """sp_XoaSinhVien và sp_DangKyHocPhan khóa SINHVIEN trước => chỉ có 2 kết cục hợp lệ."""

    def test_xoa_va_dang_ky_xep_hang(self):
        lop = "ECO101.2026-1.01"
        for lan in range(10):
            self.don_dep()
            self.cur.execute("DELETE FROM DIEM WHERE MaLop = %s", (lop,))     # điểm seed (FK tới DANGKY) phải xóa trước
            self.cur.execute("DELETE FROM DANGKY WHERE MaLop = %s", (lop,))
            self.assertEqual(self.them()[0], 1)

            kq = {}
            barrier = threading.Barrier(2)

            def lam(ten, sp, *tham_so):
                conn = connect()
                try:
                    barrier.wait()
                    kq[ten] = call(conn, sp, *tham_so)
                finally:
                    conn.close()

            ths = [threading.Thread(target=lam, args=("dk", "sp_DangKyHocPhan", self.MA, lop)),
                   threading.Thread(target=lam, args=("xoa", "sp_XoaSinhVien", self.MA))]
            [t.start() for t in ths]
            [t.join() for t in ths]

            dk, xoa = kq["dk"], kq["xoa"]
            dang_ky_truoc = dk[0] == 1 and xoa[0] == 0 and "đã có đăng ký" in xoa[1]
            xoa_truoc = xoa[0] == 1 and dk[0] == 0 and "Sinh viên không tồn tại" in dk[1]
            self.assertTrue(dang_ky_truoc or xoa_truoc, f"lần {lan}: kết cục lạ: {kq}")
            self.assertEqual(self.dong() is not None, dang_ky_truoc, f"lần {lan}: {kq}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
