-- =====================================================================
-- 03_functions.sql
-- Người phụ trách: TV3 (fn_TongTinChi, fn_DaQuaMonTienQuyet, fn_TrungLich, fn_DaDatMon)
--                  TV1 (fn_TinhGPA, fn_QuyDoiDiem4 - việc này đã chuyển từ TV5 sang TV1)
-- TV1 đã viết BẢN MẪU cho các hàm của TV3 để sp_DangKyHocPhan chạy được ngay.
-- TV3: đọc, hiểu, test lại và hoàn thiện/mở rộng - đây là phần bạn phải tự giải thích khi bảo vệ.
-- Lưu ý: khai báo READS SQL DATA (nếu không, MySQL bật binary log sẽ báo lỗi 1418).
-- =====================================================================
USE dkhp;

DROP FUNCTION IF EXISTS fn_DaDatMon;
DROP FUNCTION IF EXISTS fn_DaQuaMonTienQuyet;
DROP FUNCTION IF EXISTS fn_TongTinChi;
DROP FUNCTION IF EXISTS fn_TrungLich;
DROP FUNCTION IF EXISTS fn_TinhGPA;
DROP FUNCTION IF EXISTS fn_QuyDoiDiem4;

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

-- ---------------------------------------------------------------------
-- GPA (TV1). Hai quy ước dưới đây là QUYẾT ĐỊNH CỦA NHÓM, phải ghi vào báo cáo:
--   (1) Thang điểm: quy đổi 10 -> 4 theo thang điểm chữ của quy chế đào tạo tín chỉ (bảng ở dưới).
--   (2) Môn học lại: mỗi môn chỉ tính MỘT lần, lấy điểm tổng kết CAO NHẤT trong các lần học.
--       Môn rớt (F = 0.0) vẫn nằm trong mẫu số cho tới khi sinh viên học lại và đạt.
--       Môn chưa có DiemTongKet (chưa nhập đủ điểm) không được tính.
-- ---------------------------------------------------------------------
DELIMITER $$

-- Điểm hệ 10 -> hệ 4.   8.5-10: A 4.0 | 8.0-8.4: B+ 3.5 | 7.0-7.9: B 3.0 | 6.5-6.9: C+ 2.5
--                       5.5-6.4: C 2.0 | 5.0-5.4: D+ 1.5 | 4.0-4.9: D 1.0 | dưới 4.0: F 0.0
-- Mốc ĐẠT là 4.0 (cùng mốc với fn_DaDatMon). Tách thành hàm riêng để fn_TinhGPA và các View
-- bảng điểm cùng dùng một bảng quy đổi duy nhất, và để test được các điểm biên.
CREATE FUNCTION fn_QuyDoiDiem4(p_Diem DECIMAL(4,2))
RETURNS DECIMAL(2,1)
DETERMINISTIC
BEGIN
  RETURN CASE
    WHEN p_Diem IS NULL THEN NULL
    WHEN p_Diem >= 8.5  THEN 4.0
    WHEN p_Diem >= 8.0  THEN 3.5
    WHEN p_Diem >= 7.0  THEN 3.0
    WHEN p_Diem >= 6.5  THEN 2.5
    WHEN p_Diem >= 5.5  THEN 2.0
    WHEN p_Diem >= 5.0  THEN 1.5
    WHEN p_Diem >= 4.0  THEN 1.0
    ELSE 0.0
  END;
END$$

-- GPA thang 4 của một sinh viên = SUM(điểm hệ 4 * số tín chỉ) / SUM(số tín chỉ).
-- Trả NULL nếu sinh viên chưa có môn nào có điểm tổng kết (hoặc mã sinh viên không tồn tại).
-- Truy vấn trong: gom theo MÔN (không theo lớp), lấy MAX(DiemTongKet) => xử lý học lại.
CREATE FUNCTION fn_TinhGPA(p_MaSV VARCHAR(12))
RETURNS DECIMAL(3,2)
READS SQL DATA
BEGIN
  DECLARE v_Gpa DECIMAL(3,2);

  SELECT ROUND(SUM(t.Diem4 * t.SoTinChi) / SUM(t.SoTinChi), 2)
    INTO v_Gpa
    FROM (
          SELECT m.SoTinChi, fn_QuyDoiDiem4(MAX(d.DiemTongKet)) AS Diem4
            FROM DIEM d
            JOIN LOPHOCPHAN l ON l.MaLop = d.MaLop
            JOIN MONHOC m     ON m.MaMon = l.MaMon
           WHERE d.MaSV = p_MaSV
             AND d.DiemTongKet IS NOT NULL
           GROUP BY m.MaMon, m.SoTinChi
         ) t;

  RETURN v_Gpa;
END$$

DELIMITER ;
