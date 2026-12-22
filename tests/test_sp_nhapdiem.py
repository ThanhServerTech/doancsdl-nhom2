"""Kiểm thử sp_NhapDiem (TV2, 05_procedures_crud.sql).

SV003 được đăng ký vào INT101.2026-1.01 (tỷ lệ quá trình 0.40) bằng sp_DangKyHocPhan rồi nhập điểm.
ECO101.2026-1.01 là lớp SV003 KHÔNG đăng ký (dùng cho ca "chưa đăng ký"). Mọi dữ liệu được dọn trong setUp/tearDown.
"""
import sys
import threading
import unittest
from decimal import Decimal
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config.env import db_config  # noqa: E402

SV = "SV003"
LOP = "INT101.2026-1.01"
LOP_CHUA_DK = "ECO101.2026-1.01"


def connect():
    return pymysql.connect(**db_config(), charset="utf8mb4", autocommit=True)


def goi(conn, ten, *args):
    """CALL một thủ tục có 2 tham số OUT cuối; trả (p_KetQua, p_ThongBao)."""
    with conn.cursor() as cur:
        cur.execute(f"CALL {ten}({','.join(['%s'] * len(args))},@kq,@tb)", args)
        cur.execute("SELECT @kq, @tb")
        return cur.fetchone()


class TestNhapDiem(unittest.TestCase):
    def setUp(self):
        self.conn = connect()
        self.cur = self.conn.cursor()
        self.don()
        kq, tb = goi(self.conn, "sp_DangKyHocPhan", SV, LOP)
        self.assertEqual(kq, 1, f"đăng ký {SV} vào {LOP} thất bại: {tb}")

    def tearDown(self):
        self.don()
        self.conn.close()

    def don(self):
        self.cur.execute("DELETE FROM DIEM WHERE MaSV = %s", (SV,))
        self.cur.execute("DELETE FROM DANGKY WHERE MaSV = %s AND MaLop LIKE '%%.2026-1.%%'", (SV,))

    def nhap(self, qt, thi, ma_sv=SV, ma_lop=LOP):
        return goi(self.conn, "sp_NhapDiem", ma_sv, ma_lop, qt, thi)

    def diem(self, ma_lop=LOP):
        self.cur.execute("SELECT DiemQuaTrinh, DiemThi, DiemTongKet FROM DIEM WHERE MaSV = %s AND MaLop = %s", (SV, ma_lop))
        return self.cur.fetchone()

    def dem_diem(self):
        self.cur.execute("SELECT COUNT(*) FROM DIEM")
        return self.cur.fetchone()[0]

    # ---- ca đúng ------------------------------------------------------------
    def test_nhap_du_hai_diem_lan_dau(self):
        kq, tb = self.nhap(7, 8)
        self.assertEqual(kq, 1, tb)
        self.assertEqual(self.diem(), (Decimal("7.00"), Decimal("8.00"), Decimal("7.60")))   # 0.4*7 + 0.6*8
        self.assertIn("Nhập điểm thành công", tb)
        self.assertIn("7.60", tb)

    def test_nhap_diem_qua_trinh_truoc_diem_thi_sau(self):
        kq, tb = self.nhap(7, None)
        self.assertEqual(kq, 1, tb)
        self.assertEqual(self.diem(), (Decimal("7.00"), None, None))
        self.assertIn("chưa đủ điểm", tb)
        kq, tb = self.nhap(None, 8)                              # NULL = giữ nguyên điểm quá trình đã nhập
        self.assertEqual(kq, 1, tb)
        self.assertEqual(self.diem(), (Decimal("7.00"), Decimal("8.00"), Decimal("7.60")))
        self.assertIn("Cập nhật điểm thành công", tb)

    def test_nhap_diem_thi_truoc_diem_qua_trinh_sau(self):
        self.assertEqual(self.nhap(None, 8)[0], 1)
        self.assertEqual(self.diem(), (None, Decimal("8.00"), None))
        self.assertEqual(self.nhap(7, None)[0], 1)
        self.assertEqual(self.diem(), (Decimal("7.00"), Decimal("8.00"), Decimal("7.60")))

    def test_sua_diem_da_co_tong_ket_tinh_lai(self):
        self.nhap(7, 8)
        self.assertEqual(self.nhap(10, 10)[0], 1)
        self.assertEqual(self.diem()[2], Decimal("10.00"))
        self.assertEqual(self.nhap(None, 2)[0], 1)               # điểm quá trình 10 giữ nguyên
        self.assertEqual(self.diem(), (Decimal("10.00"), Decimal("2.00"), Decimal("5.20")))   # 4 + 1.2

    def test_diem_bien_0_va_10(self):
        self.assertEqual(self.nhap(0, 0)[0], 1)
        self.assertEqual(self.diem()[2], Decimal("0.00"))
        self.assertEqual(self.nhap(10, 10)[0], 1)
        self.assertEqual(self.diem()[2], Decimal("10.00"))

    def test_cat_khoang_trang_o_ma(self):
        kq, tb = goi(self.conn, "sp_NhapDiem", f"  {SV} ", f" {LOP}  ", 6, 6)
        self.assertEqual(kq, 1, tb)
        self.assertEqual(self.diem()[2], Decimal("6.00"))

    def test_chi_dong_diem_cua_sinh_vien_lop_do_bi_thay_doi(self):
        truoc = self.dem_diem()
        self.nhap(7, 8)
        self.assertEqual(self.dem_diem(), truoc + 1)
        self.cur.execute("SELECT COUNT(*) FROM DIEM WHERE MaSV <> %s", (SV,))
        con_lai = self.cur.fetchone()[0]
        self.nhap(1, 1)
        self.cur.execute("SELECT COUNT(*) FROM DIEM WHERE MaSV <> %s", (SV,))
        self.assertEqual(self.cur.fetchone()[0], con_lai)

    # ---- ca sai -------------------------------------------------------------
    def test_chua_dang_ky_lop_bi_chan(self):
        truoc = self.dem_diem()
        kq, tb = self.nhap(7, 8, ma_lop=LOP_CHUA_DK)
        self.assertEqual(kq, 0)
        self.assertIn("chưa đăng ký lớp này", tb)
        self.assertEqual(self.dem_diem(), truoc)

    def test_sinh_vien_khong_ton_tai(self):
        kq, tb = self.nhap(7, 8, ma_sv="SV_KHONG_CO")
        self.assertEqual(kq, 0)
        self.assertEqual(tb, "Sinh viên không tồn tại")

    def test_lop_khong_ton_tai(self):
        kq, tb = self.nhap(7, 8, ma_lop="KHONG.TON.TAI")
        self.assertEqual(kq, 0)
        self.assertEqual(tb, "Lớp học phần không tồn tại")

    def test_diem_ngoai_khoang_bi_chan_voi_thong_bao_rieng(self):
        truoc = self.dem_diem()
        for qt, thi, mau in [(-1, 5, "Điểm quá trình"), (11, 5, "Điểm quá trình"), (100, 5, "Điểm quá trình"),
                             (5, -0.5, "Điểm thi"), (5, 10.01, "Điểm thi"), (5, 1000, "Điểm thi")]:
            with self.subTest(qt=qt, thi=thi):
                kq, tb = self.nhap(qt, thi)
                self.assertEqual(kq, 0)
                self.assertIn(mau + " phải nằm trong khoảng 0 đến 10", tb)
        self.assertEqual(self.dem_diem(), truoc)

    def test_ca_hai_diem_null_bi_chan(self):
        kq, tb = self.nhap(None, None)
        self.assertEqual(kq, 0)
        self.assertIn("ít nhất một điểm", tb)

    def test_ma_rong_bi_chan(self):
        for ma_sv, ma_lop in [("", LOP), ("   ", LOP), (None, LOP), (SV, ""), (SV, None)]:
            with self.subTest(ma_sv=ma_sv, ma_lop=ma_lop):
                kq, tb = goi(self.conn, "sp_NhapDiem", ma_sv, ma_lop, 5, 5)
                self.assertEqual(kq, 0)
                self.assertIn("không được để trống", tb)

    def test_loi_khong_lam_mat_diem_da_nhap(self):
        self.nhap(7, 8)
        kq, tb = self.nhap(11, None)                              # điểm sai: phải bị từ chối và không đụng điểm cũ
        self.assertEqual(kq, 0)
        self.assertEqual(self.diem(), (Decimal("7.00"), Decimal("8.00"), Decimal("7.60")))

    def test_van_giu_ket_qua_sau_khi_that_bai_roi_thanh_cong(self):
        self.assertEqual(self.nhap(11, 5)[0], 0)
        self.assertIsNone(self.diem())
        self.assertEqual(self.nhap(5, 5)[0], 1)
        self.assertEqual(self.diem()[2], Decimal("5.00"))

    # ---- đồng thời ----------------------------------------------------------
    def chay_song_song(self, viec):
        """viec: list[callable(conn)->kết quả]; mỗi việc một kết nối + một luồng, xuất phát cùng lúc."""
        ket_qua = [None] * len(viec)
        barrier = threading.Barrier(len(viec))

        def worker(i, f):
            conn = connect()
            try:
                barrier.wait()
                ket_qua[i] = f(conn)
            except Exception as e:                                # noqa: BLE001
                ket_qua[i] = ("EXC", str(e))
            finally:
                conn.close()

        ths = [threading.Thread(target=worker, args=(i, f)) for i, f in enumerate(viec)]
        [t.start() for t in ths]
        [t.join() for t in ths]
        return ket_qua

    def test_hai_giang_vien_nhap_cung_luc_ket_qua_khong_bi_tron(self):
        self.nhap(1, 1)                                           # đã có dòng điểm để cùng tranh nhau sửa
        for _ in range(8):
            kq = self.chay_song_song([lambda c: goi(c, "sp_NhapDiem", SV, LOP, 5, 5),
                                      lambda c: goi(c, "sp_NhapDiem", SV, LOP, 9, 9)])
            self.assertEqual([k[0] for k in kq], [1, 1], kq)      # xếp hàng chứ không lỗi
            self.assertIn(self.diem(), [(Decimal("5.00"), Decimal("5.00"), Decimal("5.00")),
                                        (Decimal("9.00"), Decimal("9.00"), Decimal("9.00"))])

    def test_nhap_diem_va_huy_dang_ky_cung_luc_khong_deadlock_va_nhat_quan(self):
        """sp_NhapDiem và sp_HuyDangKy cùng khóa theo thứ tự lớp -> đăng ký -> điểm nên xếp hàng, không deadlock.
        Kết quả luôn nhất quán: hoặc (có điểm + còn đăng ký + hủy bị từ chối) hoặc (mất đăng ký + không điểm + nhập bị từ chối)."""
        da_thay = set()
        for _ in range(60):
            self.don()
            self.assertEqual(goi(self.conn, "sp_DangKyHocPhan", SV, LOP)[0], 1)
            # Dòng DIEM đang rỗng (chưa có điểm nào): sp_HuyDangKy vẫn hủy được và phải XÓA dòng này trước khi xóa
            # DANGKY, đúng đường đi dễ khóa vòng tròn với sp_NhapDiem nếu hai bên khóa ngược thứ tự.
            self.cur.execute("INSERT INTO DIEM (MaSV, MaLop) VALUES (%s, %s)", (SV, LOP))
            kq = self.chay_song_song([lambda c: goi(c, "sp_NhapDiem", SV, LOP, 7, 8),
                                      lambda c: goi(c, "sp_HuyDangKy", SV, LOP)])
            nhap, huy = kq
            for k in kq:
                self.assertNotEqual(k[0], "EXC", kq)
                self.assertNotIn("bận xử lý", str(k[1]), kq)
                self.assertNotIn("Deadlock", str(k[1]), kq)
            self.cur.execute("SELECT COUNT(*) FROM DANGKY WHERE MaSV = %s AND MaLop = %s", (SV, LOP))
            con_dangky = self.cur.fetchone()[0]
            if nhap[0] == 1:
                self.assertEqual(huy[0], 0, kq)
                self.assertEqual(con_dangky, 1)
                self.assertEqual(self.diem(), (Decimal("7.00"), Decimal("8.00"), Decimal("7.60")))
                da_thay.add("nhap_truoc")
            else:
                self.assertEqual(huy[0], 1, kq)
                self.assertEqual(con_dangky, 0)
                self.assertIsNone(self.diem())
                self.assertIn("chưa đăng ký", nhap[1])
                da_thay.add("huy_truoc")
        self.assertTrue(da_thay)


if __name__ == "__main__":
    unittest.main(verbosity=2)
