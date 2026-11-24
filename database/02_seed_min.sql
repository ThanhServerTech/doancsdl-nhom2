-- =====================================================================
-- 02_seed_min.sql                                 Người phụ trách: TV1 (bản mẫu) -> TV3 mở rộng
-- Dữ liệu mẫu TỐI THIỂU để chạy thử và để unit test. Dữ liệu lớn (200 SV, 40 môn...) do TV3
-- sinh bằng scripts/seed_data.py.
-- LƯU Ý THỨ TỰ: nạp dữ liệu TRƯỚC khi tạo trigger (06_triggers.sql), vì dữ liệu lịch sử
-- (học kỳ đã đóng đăng ký) sẽ bị trigger chặn. Cuối file có lệnh tính lại SiSoHienTai.
-- =====================================================================
USE dkhp;

INSERT INTO KHOA VALUES ('CNTT', 'Công nghệ thông tin'), ('KT', 'Kinh tế');

-- Học kỳ: 2025-2 đã đóng; 2026-1 đang mở (tính theo ngày chạy script); 2026-2 chưa mở.
INSERT INTO HOCKY (MaHK, NamHoc, HocKySo, NgayBatDauDK, NgayKetThucDK, TinChiToiDa) VALUES
 ('2025-2', '2025-2026', 2, '2026-01-05 08:00:00', '2026-01-20 23:59:00', 9),
 ('2026-1', '2026-2027', 1, NOW() - INTERVAL 7 DAY, NOW() + INTERVAL 30 DAY, 9),   -- 9 tín chỉ để dễ test vượt tín chỉ
 ('2026-2', '2026-2027', 2, NOW() + INTERVAL 90 DAY, NOW() + INTERVAL 120 DAY, 9);

INSERT INTO PHONGHOC VALUES ('A101', 60), ('A102', 40), ('B201', 80);

INSERT INTO GIANGVIEN (MaGV, HoTen, Email, MaKhoa) VALUES
 ('GV01', 'Phạm Văn An',   'an.pv@example.edu.vn',   'CNTT'),
 ('GV02', 'Lê Thị Bình',   'binh.lt@example.edu.vn', 'CNTT'),
 ('GV03', 'Trần Quốc Cường','cuong.tq@example.edu.vn','KT');

INSERT INTO MONHOC (MaMon, TenMon, SoTinChi, TyLeQuaTrinh, MaKhoa) VALUES
 ('INT101', 'Lập trình cơ bản',     3, 0.40, 'CNTT'),
 ('INT201', 'Cấu trúc dữ liệu',     3, 0.40, 'CNTT'),
 ('INT202', 'Cơ sở dữ liệu',        3, 0.40, 'CNTT'),
 ('INT301', 'Đồ án cơ sở dữ liệu',  2, 0.50, 'CNTT'),
 ('ECO101', 'Kinh tế vi mô',        3, 0.30, 'KT'),
 ('ECO102', 'Kinh tế vĩ mô',        3, 0.30, 'KT');

INSERT INTO MONTIENQUYET VALUES
 ('INT201', 'INT101'), ('INT202', 'INT101'), ('INT301', 'INT202');

INSERT INTO SINHVIEN (MaSV, HoTen, NgaySinh, GioiTinh, Email, NamNhapHoc, MaKhoa) VALUES
 ('SV001', 'Nguyễn Minh Anh',  '2005-03-12', 'Nữ',  'sv001@example.edu.vn', 2024, 'CNTT'),
 ('SV002', 'Trần Quang Huy',   '2005-07-01', 'Nam', 'sv002@example.edu.vn', 2024, 'CNTT'),
 ('SV003', 'Lê Thu Hà',        '2006-01-20', 'Nữ',  'sv003@example.edu.vn', 2025, 'CNTT'),
 ('SV004', 'Phạm Đức Long',    '2005-11-05', 'Nam', 'sv004@example.edu.vn', 2024, 'KT'),
 ('SV005', 'Vũ Ngọc Mai',      '2005-09-30', 'Nữ',  'sv005@example.edu.vn', 2024, 'KT');

-- ---- Lịch sử học kỳ 2025-2: lớp INT101 --------------------------------------
-- SV001, SV004, SV005 ĐẠT (>= 4.0); SV002 RỚT (3.0) -> được học lại nhưng chưa đạt tiên quyết.
INSERT INTO LOPHOCPHAN (MaLop, MaMon, MaHK, MaGV, Nhom, SiSoToiDa) VALUES
 ('INT101.2025-2.01', 'INT101', '2025-2', 'GV01', 1, 50);
INSERT INTO LICHHOC (MaLop, MaPhong, Thu, TietBatDau, SoTiet) VALUES
 ('INT101.2025-2.01', 'A101', 2, 1, 3);
INSERT INTO DANGKY (MaSV, MaLop, NgayDangKy) VALUES
 ('SV001', 'INT101.2025-2.01', '2026-01-06 09:00:00'),
 ('SV002', 'INT101.2025-2.01', '2026-01-06 09:05:00'),
 ('SV004', 'INT101.2025-2.01', '2026-01-06 09:10:00'),
 ('SV005', 'INT101.2025-2.01', '2026-01-06 09:15:00');
-- DiemTongKet = TyLe*QT + (1-TyLe)*Thi, với INT101 TyLe = 0.40
INSERT INTO DIEM (MaSV, MaLop, DiemQuaTrinh, DiemThi, DiemTongKet) VALUES
 ('SV001', 'INT101.2025-2.01', 7, 8, 7.60),
 ('SV002', 'INT101.2025-2.01', 3, 3, 3.00),
 ('SV004', 'INT101.2025-2.01', 8, 8, 8.00),
 ('SV005', 'INT101.2025-2.01', 6, 5, 5.40);

-- ---- Các lớp mở trong học kỳ 2026-1 (đang mở đăng ký) -----------------------
INSERT INTO LOPHOCPHAN (MaLop, MaMon, MaHK, MaGV, Nhom, SiSoToiDa) VALUES
 ('INT101.2026-1.01', 'INT101', '2026-1', 'GV01', 1, 40),
 ('INT201.2026-1.01', 'INT201', '2026-1', 'GV01', 1, 40),
 ('INT202.2026-1.01', 'INT202', '2026-1', 'GV02', 1, 2),    -- sĩ số 2: để test "lớp đầy"
 ('INT202.2026-1.02', 'INT202', '2026-1', 'GV02', 2, 40),   -- trùng lịch với INT201.01 (thứ 3, tiết 3)
 ('INT301.2026-1.01', 'INT301', '2026-1', 'GV02', 1, 40),   -- cần đạt INT202
 ('ECO101.2026-1.01', 'ECO101', '2026-1', 'GV03', 1, 60),
 ('ECO101.2026-1.02', 'ECO101', '2026-1', 'GV03', 2, 1),    -- chỉ 1 chỗ: demo đăng ký đồng thời
 ('ECO102.2026-1.01', 'ECO102', '2026-1', 'GV03', 1, 60);

INSERT INTO LICHHOC (MaLop, MaPhong, Thu, TietBatDau, SoTiet) VALUES
 ('INT101.2026-1.01', 'A101', 2, 1, 3),
 ('INT201.2026-1.01', 'A101', 3, 1, 3),
 ('INT202.2026-1.01', 'A102', 4, 1, 3),
 ('INT202.2026-1.02', 'A102', 3, 3, 3),
 ('INT301.2026-1.01', 'A102', 6, 1, 2),
 ('ECO101.2026-1.01', 'B201', 5, 1, 3),
 ('ECO101.2026-1.02', 'B201', 7, 1, 3),
 ('ECO102.2026-1.01', 'B201', 5, 6, 3);

-- Tính lại sĩ số từ DANGKY (cũng là câu lệnh "sửa lỗi" khi sĩ số lệch - quy tắc 8)
UPDATE LOPHOCPHAN l
   SET SiSoHienTai = (SELECT COUNT(*) FROM DANGKY d WHERE d.MaLop = l.MaLop);
