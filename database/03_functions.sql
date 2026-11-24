-- =====================================================================
-- 03_functions.sql
-- Người phụ trách: TV3 (fn_TongTinChi, fn_DaQuaMonTienQuyet, fn_TrungLich, fn_DaDatMon)
--                  TV5 (fn_TinhGPA)
-- TV1 đã viết BẢN MẪU cho các hàm của TV3 để sp_DangKyHocPhan chạy được ngay.
-- TV3: đọc, hiểu, test lại và hoàn thiện/mở rộng - đây là phần bạn phải tự giải thích khi bảo vệ.
-- Lưu ý: khai báo READS SQL DATA (nếu không, MySQL bật binary log sẽ báo lỗi 1418).
-- =====================================================================
USE dkhp;

DROP FUNCTION IF EXISTS fn_DaDatMon;
DROP FUNCTION IF EXISTS fn_DaQuaMonTienQuyet;
DROP FUNCTION IF EXISTS fn_TongTinChi;
DROP FUNCTION IF EXISTS fn_TrungLich;

DELIMITER $$

-- Hàm phụ: sinh viên đã ĐẠT môn này chưa? (đã có điểm tổng kết >= 4.0 ở bất kỳ lớp nào của môn)
CREATE FUNCTION fn_DaDatMon(p_MaSV VARCHAR(12), p_MaMon VARCHAR(10))
RETURNS TINYINT
READS SQL DATA
BEGIN
  RETURN EXISTS (
    SELECT 1
      FROM DIEM d
      JOIN LOPHOCPHAN l ON l.MaLop = d.MaLop
     WHERE d.MaSV = p_MaSV
       AND l.MaMon = p_MaMon
       AND d.DiemTongKet >= 4.0
  );
END$$

-- 1 nếu sinh viên đã đạt TẤT CẢ môn tiên quyết của p_MaMon (môn không có tiên quyết -> 1)
CREATE FUNCTION fn_DaQuaMonTienQuyet(p_MaSV VARCHAR(12), p_MaMon VARCHAR(10))
RETURNS TINYINT
READS SQL DATA
BEGIN
  RETURN NOT EXISTS (
    SELECT 1
      FROM MONTIENQUYET tq
     WHERE tq.MaMon = p_MaMon
       AND fn_DaDatMon(p_MaSV, tq.MaMonTQ) = 0
  );
END$$

-- Tổng số tín chỉ sinh viên ĐANG đăng ký trong một học kỳ
CREATE FUNCTION fn_TongTinChi(p_MaSV VARCHAR(12), p_MaHK VARCHAR(10))
RETURNS INT
READS SQL DATA
BEGIN
  DECLARE v_tong INT;
  SELECT COALESCE(SUM(m.SoTinChi), 0) INTO v_tong
    FROM DANGKY dk
    JOIN LOPHOCPHAN l ON l.MaLop = dk.MaLop
    JOIN MONHOC m     ON m.MaMon = l.MaMon
   WHERE dk.MaSV = p_MaSV
     AND l.MaHK  = p_MaHK;
  RETURN v_tong;
END$$

-- 1 nếu hai lớp có ít nhất một buổi học cùng thứ và giao nhau về tiết
-- (hai khoảng [a, a+n) và [b, b+m) giao nhau  <=>  a < b+m  AND  b < a+n)
-- Người gọi tự đảm bảo hai lớp cùng học kỳ.
CREATE FUNCTION fn_TrungLich(p_MaLop1 VARCHAR(20), p_MaLop2 VARCHAR(20))
RETURNS TINYINT
READS SQL DATA
BEGIN
  RETURN EXISTS (
    SELECT 1
      FROM LICHHOC a
      JOIN LICHHOC b
        ON a.Thu = b.Thu
       AND a.TietBatDau < b.TietBatDau + b.SoTiet
       AND b.TietBatDau < a.TietBatDau + a.SoTiet
     WHERE a.MaLop = p_MaLop1
       AND b.MaLop = p_MaLop2
  );
END$$

DELIMITER ;

-- ---------------------------------------------------------------------
-- TODO(TV5): fn_TinhGPA(p_MaSV) RETURNS DECIMAL(3,2)   -- GPA thang 4
--   Gợi ý: GPA = SUM(điểm_hệ_4 * SoTinChi) / SUM(SoTinChi) trên các môn đã có DiemTongKet.
--   Quy đổi điểm 10 -> hệ 4 (chốt với nhóm, ví dụ): >=8.5:4.0 | >=7.0:3.0 | >=5.5:2.0 | >=4.0:1.0 | còn lại 0.
--   Dùng CASE; môn rớt (<4.0) vẫn tính vào mẫu số (hoặc không - nhóm phải chốt và ghi vào báo cáo).
--   Khai báo READS SQL DATA. Nhớ DROP FUNCTION IF EXISTS fn_TinhGPA; ở đầu file.
-- ---------------------------------------------------------------------
