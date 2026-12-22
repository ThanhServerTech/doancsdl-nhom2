USE dkhp;

-- 1. Thời khóa biểu sinh viên (mỗi dòng = 1 buổi học)
DROP VIEW IF EXISTS vw_ThoiKhoaBieuSV;
CREATE VIEW vw_ThoiKhoaBieuSV AS
SELECT
    dk.MaSV,
    sv.HoTen,
    lhp.MaHK,
    lhp.MaLop,
    mh.TenMon,
    gv.HoTen AS TenGV,
    lh.Thu,
    lh.TietBatDau,
    lh.SoTiet,
    lh.MaPhong
FROM DANGKY dk
JOIN SINHVIEN sv ON sv.MaSV = dk.MaSV
JOIN LOPHOCPHAN lhp ON lhp.MaLop = dk.MaLop
JOIN MONHOC mh ON mh.MaMon = lhp.MaMon
JOIN GIANGVIEN gv ON gv.MaGV = lhp.MaGV
LEFT JOIN LICHHOC lh ON lh.MaLop = lhp.MaLop;

-- 2. Lớp học phần còn chỗ
DROP VIEW IF EXISTS vw_LopConCho;
CREATE VIEW vw_LopConCho AS
SELECT
    lhp.MaLop,
    lhp.MaHK,
    lhp.MaMon,
    mh.TenMon,
    mh.SoTinChi,
    gv.HoTen AS TenGV,
    lhp.SiSoToiDa,
    lhp.SiSoHienTai,
    (lhp.SiSoToiDa - lhp.SiSoHienTai) AS ConLai
FROM LOPHOCPHAN lhp
JOIN MONHOC mh ON mh.MaMon = lhp.MaMon
JOIN GIANGVIEN gv ON gv.MaGV = lhp.MaGV
WHERE (lhp.SiSoToiDa - lhp.SiSoHienTai) > 0;

-- 3. Bảng điểm sinh viên
DROP VIEW IF EXISTS vw_BangDiemSV;
CREATE VIEW vw_BangDiemSV AS
SELECT
    dk.MaSV,
    sv.HoTen,
    lhp.MaHK,
    mh.MaMon,
    mh.TenMon,
    mh.SoTinChi,
    d.DiemQuaTrinh,
    d.DiemThi,
    d.DiemTongKet,
    fn_TinhGPA(dk.MaSV) AS GPA
FROM DANGKY dk
JOIN SINHVIEN sv ON sv.MaSV = dk.MaSV
JOIN LOPHOCPHAN lhp ON lhp.MaLop = dk.MaLop
JOIN MONHOC mh ON mh.MaMon = lhp.MaMon
LEFT JOIN DIEM d ON d.MaSV = dk.MaSV AND d.MaLop = dk.MaLop;

-- 4. Thống kê sĩ số theo học kỳ (60 lớp + 5 khoa + 1 tổng = 66 dòng khi đủ dữ liệu)
DROP PROCEDURE IF EXISTS sp_ThongKeSiSo;
DELIMITER $$
CREATE PROCEDURE sp_ThongKeSiSo(IN p_MaHK VARCHAR(10))
BEGIN
    SELECT
        COALESCE(kh.MaKhoa, 'TONG_CONG') AS MaKhoa,
        lhp.MaLop,
        IF(COUNT(DISTINCT lhp.MaLop) = 1, MAX(mh.TenMon), NULL) AS TenMon,
        SUM(lhp.SiSoHienTai) AS SiSoHienTai,
        SUM(lhp.SiSoToiDa) AS SiSoToiDa,
        ROUND(
            CASE
                WHEN SUM(lhp.SiSoToiDa) = 0 THEN 0
                ELSE (SUM(lhp.SiSoHienTai) * 100.0) / SUM(lhp.SiSoToiDa)
            END,
            2
        ) AS TyLeLapDay
    FROM LOPHOCPHAN lhp
    JOIN MONHOC mh ON mh.MaMon = lhp.MaMon
    JOIN GIANGVIEN gv ON gv.MaGV = lhp.MaGV
    JOIN KHOA kh ON kh.MaKhoa = gv.MaKhoa
    WHERE (p_MaHK IS NULL OR lhp.MaHK = p_MaHK)
    GROUP BY kh.MaKhoa, lhp.MaLop WITH ROLLUP;
END$$
DELIMITER ;

-- 5. Xếp hạng GPA (toàn trường nếu p_MaKhoa IS NULL)
DROP PROCEDURE IF EXISTS sp_XepHangGPA;
DELIMITER $$
CREATE PROCEDURE sp_XepHangGPA(IN p_MaKhoa VARCHAR(10))
BEGIN
    SELECT
        sv.MaSV,
        sv.HoTen,
        sv.MaKhoa,
        fn_TinhGPA(sv.MaSV) AS GPA,
        RANK() OVER (ORDER BY fn_TinhGPA(sv.MaSV) DESC) AS XepHang
    FROM SINHVIEN sv
    WHERE (p_MaKhoa IS NULL OR sv.MaKhoa = p_MaKhoa)
    ORDER BY XepHang, MaSV;
END$$
DELIMITER ;