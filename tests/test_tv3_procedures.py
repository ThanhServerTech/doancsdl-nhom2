"""Test khói các SP CRUD TV3. Dữ liệu có tiền tố QTV3T để không đụng dữ liệu nhóm."""
import sys
import threading
import unittest
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config.env import db_config  # noqa: E402


def call(conn, name, *args):
    marks = ",".join(["%s"] * len(args))
    with conn.cursor() as cur:
        cur.execute(f"CALL {name}({marks},@kq,@tb)", args)
        cur.execute("SELECT @kq,@tb")
        return cur.fetchone()


class TestCRUDTV3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.conn = pymysql.connect(**db_config(), charset="utf8mb4", autocommit=True)

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def setUp(self):
        with self.conn.cursor() as cur:
            cur.execute("DELETE FROM DIEM WHERE MaLop LIKE 'QTV3T%'")
            cur.execute("DELETE FROM DANGKY WHERE MaLop LIKE 'QTV3T%'")
            cur.execute("DELETE FROM LICHHOC WHERE MaLop LIKE 'QTV3T%'")
            cur.execute("DELETE FROM LOPHOCPHAN WHERE MaLop LIKE 'QTV3T%'")
            cur.execute("DELETE FROM MONHOC WHERE MaMon LIKE 'QTV3T%'")
            cur.execute("DELETE FROM PHONGHOC WHERE MaPhong IN ('QTV3T01','QTV3T02')")
            cur.execute("DELETE FROM GIANGVIEN WHERE MaGV IN ('QTV3TG01','QTV3TG02')")
            cur.execute("DELETE FROM KHOA WHERE MaKhoa='QTV3TK'")
            cur.execute("INSERT INTO KHOA VALUES('QTV3TK','Khoa test TV3')")
            cur.execute("INSERT INTO GIANGVIEN VALUES('QTV3TG01','Giảng viên test','qgvtest@example.edu.vn','QTV3TK')")
            cur.execute("INSERT INTO GIANGVIEN VALUES('QTV3TG02','Giảng viên test 2','qgvtest2@example.edu.vn','QTV3TK')")
            cur.execute("INSERT INTO PHONGHOC VALUES('QTV3T01',50)")
            cur.execute("INSERT INTO PHONGHOC VALUES('QTV3T02',50)")
            cur.execute("INSERT INTO MONHOC VALUES('QTV3T01','Môn test',3,0.40,'QTV3TK')")

    def tearDown(self):
        with self.conn.cursor() as cur:
            cur.execute("DELETE FROM DIEM WHERE MaLop LIKE 'QTV3T%'")
            cur.execute("DELETE FROM DANGKY WHERE MaLop LIKE 'QTV3T%'")
            cur.execute("DELETE FROM LICHHOC WHERE MaLop LIKE 'QTV3T%'")
            cur.execute("DELETE FROM LOPHOCPHAN WHERE MaLop LIKE 'QTV3T%'")
            cur.execute("DELETE FROM MONHOC WHERE MaMon LIKE 'QTV3T%'")
            cur.execute("DELETE FROM PHONGHOC WHERE MaPhong IN ('QTV3T01','QTV3T02')")
            cur.execute("DELETE FROM GIANGVIEN WHERE MaGV IN ('QTV3TG01','QTV3TG02')")
            cur.execute("DELETE FROM KHOA WHERE MaKhoa='QTV3TK'")

    def test_crud_mon_hoc(self):
        self.assertEqual(call(self.conn,"sp_ThemMonHoc","QTV3T02","Môn mới",3,0.4,"QTV3TK")[0],1)
        self.assertEqual(call(self.conn,"sp_SuaMonHoc","QTV3T02","Môn đã sửa",4,0.5,"QTV3TK")[0],1)
        self.assertEqual(call(self.conn,"sp_XoaMonHoc","QTV3T02")[0],1)

    def test_them_mon_hoc_chan_tin_chi_sai(self):
        kq,tb=call(self.conn,"sp_ThemMonHoc","QTV3T03","Môn sai",0,0.4,"QTV3TK")
        self.assertEqual(kq,0)
        self.assertIn("Số tín chỉ",tb)

    def test_crud_lop_hoc_phan_va_lich_hoc(self):
        self.assertEqual(call(self.conn,"sp_ThemLopHocPhan","QTV3T.LOP01","QTV3T01","2026-1","QTV3TG01",1,30)[0],1)
        self.assertEqual(call(self.conn,"sp_ThemLichHoc","QTV3T.LOP01","QTV3T01",8,1,2)[0],1)
        with self.conn.cursor() as cur:
            cur.execute("SELECT MaLich FROM LICHHOC WHERE MaLop='QTV3T.LOP01'")
            ma_lich=cur.fetchone()[0]
        self.assertEqual(call(self.conn,"sp_SuaLichHoc",ma_lich,"QTV3T.LOP01","QTV3T01",8,4,2)[0],1)
        self.assertEqual(call(self.conn,"sp_XoaLichHoc",ma_lich)[0],1)
        self.assertEqual(call(self.conn,"sp_SuaLopHocPhan","QTV3T.LOP01","QTV3T01","2026-1","QTV3TG01",1,35)[0],1)
        self.assertEqual(call(self.conn,"sp_XoaLopHocPhan","QTV3T.LOP01")[0],1)

    def test_khong_giam_si_so_duoi_hien_tai(self):
        self.assertEqual(call(self.conn,"sp_ThemLopHocPhan","QTV3T.LOP02","QTV3T01","2026-1","QTV3TG01",1,3)[0],1)
        with self.conn.cursor() as cur:
            cur.execute("UPDATE LOPHOCPHAN SET SiSoHienTai=2 WHERE MaLop='QTV3T.LOP02'")
        kq,tb=call(self.conn,"sp_SuaLopHocPhan","QTV3T.LOP02","QTV3T01","2026-1","QTV3TG01",1,1)
        self.assertEqual(kq,0)
        self.assertIn("nhỏ hơn sĩ số hiện tại",tb)


    def test_xoa_mon_hoc_bi_chan_khi_con_lop(self):
        self.assertEqual(call(self.conn,"sp_ThemLopHocPhan","QTV3T.LOP03","QTV3T01","2026-1","QTV3TG01",1,30)[0],1)
        kq,tb=call(self.conn,"sp_XoaMonHoc","QTV3T01")
        self.assertEqual(kq,0)
        self.assertIn("đã mở lớp học phần",tb)

    def test_xoa_lop_hoc_phan_bi_chan_khi_co_sinh_vien(self):
        self.assertEqual(call(self.conn,"sp_ThemLopHocPhan","QTV3T.LOP04","QTV3T01","2026-1","QTV3TG01",1,30)[0],1)
        with self.conn.cursor() as cur:
            cur.execute("INSERT INTO DANGKY(MaSV,MaLop) VALUES('SV001','QTV3T.LOP04')")
        kq,tb=call(self.conn,"sp_XoaLopHocPhan","QTV3T.LOP04")
        self.assertEqual(kq,0)
        self.assertIn("đã có sinh viên đăng ký",tb)

    def test_them_lich_hoc_chan_trung_phong(self):
        self.assertEqual(call(self.conn,"sp_ThemLopHocPhan","QTV3T.LOP05","QTV3T01","2026-1","QTV3TG01",1,30)[0],1)
        self.assertEqual(call(self.conn,"sp_ThemLopHocPhan","QTV3T.LOP06","QTV3T01","2026-1","QTV3TG02",2,30)[0],1)
        self.assertEqual(call(self.conn,"sp_ThemLichHoc","QTV3T.LOP05","QTV3T01",8,1,2)[0],1)
        kq,tb=call(self.conn,"sp_ThemLichHoc","QTV3T.LOP06","QTV3T01",8,2,2)
        self.assertEqual(kq,0)
        self.assertIn("Phòng đã có lịch",tb)

    def test_them_lich_hoc_chan_trung_giang_vien(self):
        self.assertEqual(call(self.conn,"sp_ThemLopHocPhan","QTV3T.LOP07","QTV3T01","2026-1","QTV3TG01",1,30)[0],1)
        self.assertEqual(call(self.conn,"sp_ThemLopHocPhan","QTV3T.LOP08","QTV3T01","2026-1","QTV3TG01",2,30)[0],1)
        self.assertEqual(call(self.conn,"sp_ThemLichHoc","QTV3T.LOP07","QTV3T01",8,1,2)[0],1)
        kq,tb=call(self.conn,"sp_ThemLichHoc","QTV3T.LOP08","QTV3T02",8,1,2)
        self.assertEqual(kq,0)
        self.assertIn("Giảng viên đã có lịch",tb)

    # ---- Giới hạn khi sửa lớp học phần đã có sinh viên đăng ký ----------------
    def tao_lop(self, ma_lop, ma_gv="QTV3TG01", nhom=1, si_so=30):
        self.assertEqual(call(self.conn, "sp_ThemLopHocPhan", ma_lop, "QTV3T01", "2026-1", ma_gv, nhom, si_so)[0], 1)

    def lay_lich(self, ma_lop):
        with self.conn.cursor() as cur:
            cur.execute("SELECT MaLich FROM LICHHOC WHERE MaLop=%s", (ma_lop,))
            return cur.fetchone()[0]

    def test_sua_lop_chan_doi_mon_va_hoc_ky_khi_co_dang_ky(self):
        self.assertEqual(call(self.conn, "sp_ThemMonHoc", "QTV3T02", "Môn khác", 3, 0.4, "QTV3TK")[0], 1)
        self.tao_lop("QTV3T.LOP10")
        with self.conn.cursor() as cur:
            cur.execute("INSERT INTO DANGKY(MaSV,MaLop) VALUES('SV001','QTV3T.LOP10')")
        kq, tb = call(self.conn, "sp_SuaLopHocPhan", "QTV3T.LOP10", "QTV3T02", "2026-1", "QTV3TG01", 1, 30)
        self.assertEqual(kq, 0)
        self.assertIn("đã có sinh viên đăng ký", tb)
        kq, tb = call(self.conn, "sp_SuaLopHocPhan", "QTV3T.LOP10", "QTV3T01", "2026-2", "QTV3TG01", 1, 30)
        self.assertEqual(kq, 0)
        self.assertIn("đã có sinh viên đăng ký", tb)
        with self.conn.cursor() as cur:
            cur.execute("SELECT MaMon, MaHK FROM LOPHOCPHAN WHERE MaLop='QTV3T.LOP10'")
            self.assertEqual(cur.fetchone(), ("QTV3T01", "2026-1"))

    def test_sua_lop_van_doi_duoc_giang_vien_va_si_so_khi_co_dang_ky(self):
        self.tao_lop("QTV3T.LOP11")
        with self.conn.cursor() as cur:
            cur.execute("INSERT INTO DANGKY(MaSV,MaLop) VALUES('SV001','QTV3T.LOP11')")
        self.assertEqual(call(self.conn, "sp_SuaLopHocPhan", "QTV3T.LOP11", "QTV3T01", "2026-1", "QTV3TG02", 1, 40)[0], 1)

    def test_sua_lop_doi_mon_duoc_khi_chua_co_dang_ky(self):
        self.assertEqual(call(self.conn, "sp_ThemMonHoc", "QTV3T02", "Môn khác", 3, 0.4, "QTV3TK")[0], 1)
        self.tao_lop("QTV3T.LOP12")
        self.assertEqual(call(self.conn, "sp_SuaLopHocPhan", "QTV3T.LOP12", "QTV3T02", "2026-2", "QTV3TG01", 1, 30)[0], 1)
        with self.conn.cursor() as cur:
            cur.execute("SELECT MaMon, MaHK FROM LOPHOCPHAN WHERE MaLop='QTV3T.LOP12'")
            self.assertEqual(cur.fetchone(), ("QTV3T02", "2026-2"))

    # ---- Chặn trùng khi đổi giảng viên / đổi phòng -----------------------------
    def test_sua_lop_chan_trung_lich_khi_doi_giang_vien(self):
        self.tao_lop("QTV3T.LOP13", "QTV3TG01", 1)
        self.tao_lop("QTV3T.LOP14", "QTV3TG02", 2)
        self.assertEqual(call(self.conn, "sp_ThemLichHoc", "QTV3T.LOP13", "QTV3T01", 8, 1, 2)[0], 1)
        self.assertEqual(call(self.conn, "sp_ThemLichHoc", "QTV3T.LOP14", "QTV3T02", 8, 1, 2)[0], 1)
        kq, tb = call(self.conn, "sp_SuaLopHocPhan", "QTV3T.LOP14", "QTV3T01", "2026-1", "QTV3TG01", 2, 30)
        self.assertEqual(kq, 0)
        self.assertIn("trùng lịch", tb)
        with self.conn.cursor() as cur:
            cur.execute("SELECT MaGV FROM LOPHOCPHAN WHERE MaLop='QTV3T.LOP14'")
            self.assertEqual(cur.fetchone()[0], "QTV3TG02")

    def test_sua_lich_chan_trung_khi_doi_phong(self):
        self.tao_lop("QTV3T.LOP15", "QTV3TG01", 1)
        self.tao_lop("QTV3T.LOP16", "QTV3TG02", 2)
        self.assertEqual(call(self.conn, "sp_ThemLichHoc", "QTV3T.LOP15", "QTV3T01", 8, 1, 2)[0], 1)
        self.assertEqual(call(self.conn, "sp_ThemLichHoc", "QTV3T.LOP16", "QTV3T02", 8, 1, 2)[0], 1)
        ma = self.lay_lich("QTV3T.LOP16")
        kq, tb = call(self.conn, "sp_SuaLichHoc", ma, "QTV3T.LOP16", "QTV3T01", 8, 1, 2)
        self.assertEqual(kq, 0)
        self.assertIn("Phòng đã có lịch", tb)
        with self.conn.cursor() as cur:
            cur.execute("SELECT MaPhong FROM LICHHOC WHERE MaLich=%s", (ma,))
            self.assertEqual(cur.fetchone()[0], "QTV3T02")

    def test_sua_lich_chan_trung_giang_vien_khi_doi_phong(self):
        # Hai lớp cùng giảng viên: lớp 18 chuyển sang phòng T02 thứ 8 tiết 1-2 (phòng trống) nhưng GV bận ở lớp 17.
        self.tao_lop("QTV3T.LOP17", "QTV3TG01", 1)
        self.tao_lop("QTV3T.LOP18", "QTV3TG01", 2)
        self.assertEqual(call(self.conn, "sp_ThemLichHoc", "QTV3T.LOP17", "QTV3T01", 8, 1, 2)[0], 1)
        self.assertEqual(call(self.conn, "sp_ThemLichHoc", "QTV3T.LOP18", "QTV3T02", 7, 1, 2)[0], 1)
        ma = self.lay_lich("QTV3T.LOP18")
        kq, tb = call(self.conn, "sp_SuaLichHoc", ma, "QTV3T.LOP18", "QTV3T02", 8, 1, 2)
        self.assertEqual(kq, 0)
        self.assertIn("Giảng viên đã có lịch", tb)

    # ---- Đồng thời: không deadlock, không xếp trùng ---------------------------
    def chay_song_song(self, viec):
        """viec: list[(ten_sp, *tham_so)] - mỗi việc một kết nối + một luồng, xuất phát cùng lúc.
        Trả list kết quả (kq, thong_bao) hoặc ('LOI', chuoi_loi) nếu SP ném lỗi (vd deadlock 1213)."""
        ket_qua = [None] * len(viec)
        barrier = threading.Barrier(len(viec))

        def worker(i, v):
            conn = pymysql.connect(**db_config(), charset="utf8mb4", autocommit=True)
            try:
                barrier.wait()
                try:
                    ket_qua[i] = call(conn, *v)
                except pymysql.MySQLError as e:
                    ket_qua[i] = ("LOI", str(e))
            finally:
                conn.close()

        ths = [threading.Thread(target=worker, args=(i, v)) for i, v in enumerate(viec)]
        [t.start() for t in ths]
        [t.join() for t in ths]
        return ket_qua

    def test_them_va_sua_lich_cung_lop_khong_deadlock(self):
        self.tao_lop("QTV3T.LOP20")
        for _ in range(120):
            with self.conn.cursor() as cur:
                cur.execute("DELETE FROM LICHHOC WHERE MaLop='QTV3T.LOP20'")
            self.assertEqual(call(self.conn, "sp_ThemLichHoc", "QTV3T.LOP20", "QTV3T01", 4, 1, 2)[0], 1)
            ma = self.lay_lich("QTV3T.LOP20")
            kq = self.chay_song_song([
                ("sp_ThemLichHoc", "QTV3T.LOP20", "QTV3T02", 5, 1, 2),
                ("sp_SuaLichHoc", ma, "QTV3T.LOP20", "QTV3T02", 6, 1, 2),
            ])
            self.assertEqual([k[0] for k in kq], [1, 1], kq)

    def test_hai_lop_xep_cung_phong_cung_gio_chi_mot_thanh_cong(self):
        self.tao_lop("QTV3T.LOP21", "QTV3TG01", 1)
        self.tao_lop("QTV3T.LOP22", "QTV3TG02", 2)
        for _ in range(60):
            with self.conn.cursor() as cur:
                cur.execute("DELETE FROM LICHHOC WHERE MaLop IN ('QTV3T.LOP21','QTV3T.LOP22')")
            kq = self.chay_song_song([
                ("sp_ThemLichHoc", "QTV3T.LOP21", "QTV3T01", 3, 1, 3),
                ("sp_ThemLichHoc", "QTV3T.LOP22", "QTV3T01", 3, 2, 3),
            ])
            self.assertEqual(sorted(k[0] for k in kq), [0, 1], kq)
            self.assertTrue(all("Phòng đã có lịch" in k[1] for k in kq if k[0] == 0), kq)


    def test_xu_ly_ma_khong_ton_tai_tra_out_parameter(self):
        kq,tb=call(self.conn,"sp_SuaMonHoc","QTV3T999","Tên",3,0.4,"QTV3TK")
        self.assertEqual(kq,0)
        self.assertIn("Môn học không tồn tại",tb)
        kq,tb=call(self.conn,"sp_XoaLichHoc",999999)
        self.assertEqual(kq,0)
        self.assertIn("Lịch học không tồn tại",tb)



if __name__ == "__main__":
    unittest.main()
