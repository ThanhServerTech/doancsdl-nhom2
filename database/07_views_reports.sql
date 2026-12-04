-- =====================================================================
-- 07_views_reports.sql                            Người phụ trách: TV5
-- View và thủ tục thống kê. Giao diện (Django) chỉ đọc qua các đối tượng này.
--
-- CÁCH LÀM: bỏ chú thích khuôn mẫu, hoàn thiện, kiểm tra bằng SELECT thử trên dữ liệu mẫu.
-- Tên phải đúng để scripts/check_progress.py nhận ra:
--   VIEW      vw_ThoiKhoaBieuSV   vw_LopConCho   vw_BangDiemSV
--   PROCEDURE sp_ThongKeSiSo      sp_XepHangGPA
-- (fn_TinhGPA nằm ở 03_functions.sql, vw_BangDiemSV và sp_XepHangGPA sẽ gọi nó.)
-- =====================================================================
USE dkhp;

-- ---------------------------------------------------------------------
-- vw_ThoiKhoaBieuSV: mỗi dòng = một buổi học của một sinh viên.
--   Cột đề xuất: MaSV, HoTen, MaHK, MaLop, TenMon, TenGV, Thu, TietBatDau, SoTiet, MaPhong
--   Nguồn: DANGKY -> LOPHOCPHAN -> MONHOC, GIANGVIEN, LICHHOC (+ SINHVIEN)
--   Giao diện lọc: WHERE MaSV = ? AND MaHK = ?  ORDER BY Thu, TietBatDau
-- ---------------------------------------------------------------------
-- DROP VIEW IF EXISTS vw_ThoiKhoaBieuSV;
-- CREATE VIEW vw_ThoiKhoaBieuSV AS
-- SELECT ...;

-- ---------------------------------------------------------------------
-- vw_LopConCho: lớp còn chỗ. Cột đề xuất: MaLop, MaHK, MaMon, TenMon, SoTinChi, TenGV,
--   SiSoToiDa, SiSoHienTai, ConLai (= SiSoToiDa - SiSoHienTai). Điều kiện: ConLai > 0.
--   Giao diện đăng ký của TV4/TV5 dùng view này để liệt kê.
-- ---------------------------------------------------------------------

-- ---------------------------------------------------------------------
-- vw_BangDiemSV: Cột: MaSV, HoTen, MaHK, MaMon, TenMon, SoTinChi, DiemQuaTrinh, DiemThi,
--   DiemTongKet, (điểm chữ/hệ 4 nếu nhóm chốt). GPA theo sinh viên: SELECT fn_TinhGPA(MaSV).
-- ---------------------------------------------------------------------

-- ---------------------------------------------------------------------
-- sp_ThongKeSiSo(IN p_MaHK VARCHAR(10)): trả bảng sĩ số theo lớp (MaLop, TenMon, SiSoHienTai,
--   SiSoToiDa, tỉ lệ lấp đầy %) và theo khoa (SUM). Gợi ý: GROUP BY ... WITH ROLLUP.
--   Thêm "môn đông/ít sinh viên": ORDER BY SiSoHienTai DESC/ASC LIMIT 5.
-- sp_XepHangGPA(IN p_MaKhoa VARCHAR(10)): xếp hạng sinh viên theo GPA bằng hàm cửa sổ:
--   RANK() OVER (ORDER BY gpa DESC)  (MySQL 8 và MariaDB 10.2+ đều có).
--   Nếu p_MaKhoa IS NULL thì xếp toàn trường.
-- ---------------------------------------------------------------------
