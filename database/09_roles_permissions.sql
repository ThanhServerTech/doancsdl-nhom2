-- =====================================================================
-- 09_roles_permissions.sql                        Người phụ trách: TV2
-- Phân quyền theo vai trò bằng ROLE của MySQL 8. Nguyên tắc của đề cương:
--   cấp quyền CHỈ trên View và Stored Procedure cần thiết, KHÔNG cấp thẳng lên bảng.
--
-- Ba role (tên cố định để check_progress.py nhận ra): role_sinhvien, role_giangvien, role_admin
--
-- Gợi ý cấp quyền:
--   role_sinhvien : EXECUTE sp_DangKyHocPhan, sp_HuyDangKy; SELECT vw_ThoiKhoaBieuSV, vw_LopConCho,
--                   vw_BangDiemSV.   -> thêm lọc theo sinh viên đăng nhập (xem ghi chú dưới).
--   role_giangvien: EXECUTE sp_NhapDiem; SELECT trên view danh sách lớp mình dạy (TV5/TV2 tạo thêm).
--   role_admin    : EXECUTE sp_Them*/Sua*/Xoa*, sp_ThongKeSiSo, sp_XepHangGPA; SELECT mọi view.
--
-- VẤN ĐỀ PHẢI GIẢI QUYẾT: "sinh viên không được xem dữ liệu sinh viên khác".
--   Role MySQL không biết "ai là sinh viên nào". Hai hướng:
--   (a) Ứng dụng luôn truyền MaSV của người đăng nhập vào SP/WHERE (đơn giản, nhưng tin ứng dụng).
--   (b) View lọc theo biến phiên: WHERE MaSV = @MaSV_DangNhap, hoặc theo USER() nếu mỗi sinh
--       viên có 1 tài khoản MySQL (không thực tế với 200 sinh viên).
--   Chọn (a) làm chính và dùng demo bước 7 bằng 3 tài khoản MySQL mẫu (1 sinh viên, 1 giảng viên,
--   1 admin) thử SELECT thẳng vào bảng -> bị từ chối (ERROR 1142), còn gọi SP thì được.
--
-- KHUÔN MẪU:
-- CREATE ROLE IF NOT EXISTS role_sinhvien, role_giangvien, role_admin;
-- GRANT EXECUTE ON PROCEDURE dkhp.sp_DangKyHocPhan TO role_sinhvien;
-- GRANT SELECT ON dkhp.vw_LopConCho TO role_sinhvien;
-- CREATE USER IF NOT EXISTS 'demo_sv'@'localhost' IDENTIFIED BY 'doi_mat_khau_demo';
-- GRANT role_sinhvien TO 'demo_sv'@'localhost';
-- SET DEFAULT ROLE role_sinhvien TO 'demo_sv'@'localhost';
--
-- Sao lưu/phục hồi (mysqldump): xem database/backup_restore/README.md
-- =====================================================================
USE dkhp;

-- =====================================================================
-- THỰC HIỆN (TV2)
--
-- NGUYÊN TẮC: role KHÔNG có quyền nào trên bảng. Chỉ có
--   - EXECUTE trên stored procedure cần thiết,
--   - SELECT trên view (khi TV5 làm xong, xem mục "CHỜ" bên dưới).
-- Các SP/trigger chạy với quyền của người tạo (SQL SECURITY DEFINER mặc định), nên người dùng
-- không cần quyền trên bảng mà vẫn đăng ký được -> SELECT thẳng vào bảng bị từ chối (ERROR 1142),
-- còn CALL SP được phép. Gọi SP chưa được cấp quyền -> ERROR 1370.
--
-- GIỚI HẠN ĐÃ BIẾT (đưa vào báo cáo): role MySQL không biết "ai là sinh viên nào" nên SP nhận MaSV do
--   ứng dụng truyền vào (hướng (a) ở trên). Một tài khoản có role_sinhvien gọi thẳng vào MySQL vẫn có thể
--   truyền MaSV của người khác; việc tin MaSV là trách nhiệm của tầng ứng dụng (Django gắn MaSV theo
--   TAIKHOAN đã đăng nhập).
--
-- ĐĂNG NHẬP: đừng chỉ định sẵn database lúc kết nối (vd  mysql -u demo_sv -p dkhp  sẽ bị từ chối vì role
--   chưa được kích hoạt ở bước bắt tay). Hãy kết nối KHÔNG chỉ định database, chạy SET ROLE, rồi dùng
--   tên đầy đủ dkhp.tên_đối_tượng hoặc USE dkhp;
-- KÍCH HOẠT ROLE: sau khi đăng nhập bằng tài khoản demo phải chạy  SET ROLE role_sinhvien;  (hoặc
--   role_giangvien / role_admin). Lệnh này chạy được trên cả MySQL 8 và MariaDB. Muốn tự kích hoạt khi
--   đăng nhập thì chạy MỘT LẦN (cú pháp khác nhau nên không đặt trong file này):
--     MySQL 8 : SET DEFAULT ROLE role_sinhvien TO 'demo_sv'@'localhost';
--     MariaDB : SET DEFAULT ROLE role_sinhvien FOR 'demo_sv'@'localhost';
-- =====================================================================

-- ---- 1) Ba role ------------------------------------------------------------
-- Role và user nằm NGOÀI database (DROP DATABASE không xóa) và GRANT chỉ cộng thêm quyền, nên mỗi lần
-- build phải xóa rồi tạo lại: nếu không, quyền cũ (đã bị bỏ khỏi file) vẫn còn mãi trên máy.
DROP ROLE IF EXISTS role_sinhvien, role_giangvien, role_admin;
CREATE ROLE role_sinhvien, role_giangvien, role_admin;

-- ---- 2) role_sinhvien: đăng ký / hủy đăng ký -------------------------------
GRANT EXECUTE ON PROCEDURE dkhp.sp_DangKyHocPhan TO role_sinhvien;
GRANT EXECUTE ON PROCEDURE dkhp.sp_HuyDangKy     TO role_sinhvien;
-- CHỜ TV5 (07_views_reports.sql): bỏ comment khi các view đã tạo, nếu không build_db sẽ báo lỗi.
-- GRANT SELECT ON dkhp.vw_ThoiKhoaBieuSV TO role_sinhvien;
-- GRANT SELECT ON dkhp.vw_LopConCho      TO role_sinhvien;
-- GRANT SELECT ON dkhp.vw_BangDiemSV     TO role_sinhvien;

-- ---- 3) role_giangvien: nhập điểm, xem lớp mình dạy ------------------------
-- sp_NhapDiem do TV2 viết (05_procedures_crud.sql). Chú thích phải ở dòng riêng: build_db.py tách câu lệnh theo dấu ';' cuối dòng.
GRANT EXECUTE ON PROCEDURE dkhp.sp_NhapDiem TO role_giangvien;
-- CHỜ TV5 (view danh sách lớp của giảng viên): chưa có view nào để cấp.
-- GRANT SELECT  ON dkhp.vw_LopCuaGiangVien   TO role_giangvien;     -- tên view do TV5 chốt

-- ---- 4) role_admin: quản trị dữ liệu và thống kê ---------------------------
GRANT EXECUTE ON PROCEDURE dkhp.sp_ThemSinhVien TO role_admin;
GRANT EXECUTE ON PROCEDURE dkhp.sp_SuaSinhVien  TO role_admin;
GRANT EXECUTE ON PROCEDURE dkhp.sp_XoaSinhVien  TO role_admin;
GRANT EXECUTE ON FUNCTION  dkhp.fn_TinhGPA      TO role_admin;
-- CHỜ TV3/TV5: SP Them/Sua/Xoa của MonHoc, LopHocPhan, LichHoc, sp_ThongKeSiSo, sp_XepHangGPA và mọi view.
-- GRANT EXECUTE ON PROCEDURE dkhp.sp_ThongKeSiSo TO role_admin;
-- GRANT EXECUTE ON PROCEDURE dkhp.sp_XepHangGPA  TO role_admin;
-- GRANT SELECT ON dkhp.vw_ThoiKhoaBieuSV TO role_admin;
-- GRANT SELECT ON dkhp.vw_LopConCho      TO role_admin;
-- GRANT SELECT ON dkhp.vw_BangDiemSV     TO role_admin;

-- ---- 5) Ba tài khoản demo (CHỈ để thử trên máy cá nhân, không dùng mật khẩu này ở nơi khác) -----
-- Mỗi tài khoản tạo cho 'localhost' (kết nối qua socket/tên máy) và '127.0.0.1' (kết nối TCP như script
-- của nhóm), vì MySQL coi hai host này là hai tài khoản khác nhau tùy cấu hình.
-- CHÚ Ý: trong CREATE USER a, b IDENTIFIED BY 'mk' mật khẩu chỉ gắn cho tài khoản CUỐI; phải ghi
-- IDENTIFIED BY cho TỪNG tài khoản.
DROP USER IF EXISTS 'demo_sv'@'localhost',    'demo_sv'@'127.0.0.1',
                    'demo_gv'@'localhost',    'demo_gv'@'127.0.0.1',
                    'demo_admin'@'localhost', 'demo_admin'@'127.0.0.1';

CREATE USER 'demo_sv'@'localhost'    IDENTIFIED BY 'Demo@dkhp2026',
            'demo_sv'@'127.0.0.1'    IDENTIFIED BY 'Demo@dkhp2026';
CREATE USER 'demo_gv'@'localhost'    IDENTIFIED BY 'Demo@dkhp2026',
            'demo_gv'@'127.0.0.1'    IDENTIFIED BY 'Demo@dkhp2026';
CREATE USER 'demo_admin'@'localhost' IDENTIFIED BY 'Demo@dkhp2026',
            'demo_admin'@'127.0.0.1' IDENTIFIED BY 'Demo@dkhp2026';

GRANT role_sinhvien  TO 'demo_sv'@'localhost',    'demo_sv'@'127.0.0.1';
GRANT role_giangvien TO 'demo_gv'@'localhost',    'demo_gv'@'127.0.0.1';
GRANT role_admin     TO 'demo_admin'@'localhost', 'demo_admin'@'127.0.0.1';
