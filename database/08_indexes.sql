-- =====================================================================
-- 08_indexes.sql                                  Người phụ trách: TV2
-- Index tăng tốc truy vấn + cách đo bằng EXPLAIN trước/sau (demo bước 9).
--
-- !! InnoDB TỰ TẠO index cho mọi cột khóa ngoại. Vì vậy:
--    - DANGKY(MaSV): đã có, vì là cột đầu của khóa chính (MaSV, MaLop).
--    - DANGKY(MaLop): đã có (InnoDB tự tạo cho FK fk_dangky_lop) -> tạo thêm là thừa.
--    Muốn có demo "trước/sau" thuyết phục, chọn truy vấn mà index CHƯA có sẵn, ví dụ:
--      * LOPHOCPHAN(MaHK, MaMon)  - chỉ có index đơn MaHK và MaMon, chưa có index ghép.
--      * LICHHOC(MaPhong, Thu)    - chỉ có index đơn MaPhong.
--      * SINHVIEN(HoTen)          - tìm theo tên (LIKE 'Nguyễn%') chưa có index.
--      * DANGKY(NgayDangKy)       - báo cáo đăng ký theo ngày.
--    Dùng SHOW INDEX FROM <bảng>; để xem index hiện có.
--
-- CÁCH LÀM:
--   1. Chọn 2-3 truy vấn thật của hệ thống (danh sách lớp còn chỗ theo học kỳ, kiểm tra
--      trùng phòng...). Nạp nhiều dữ liệu mẫu trước (scripts/seed_data.py của TV3), vài nghìn dòng
--      trở lên, nếu không EXPLAIN sẽ không thấy khác biệt.
--   2. Chạy EXPLAIN (hoặc EXPLAIN ANALYZE trên MySQL 8) -> chụp lại cột type, key, rows, "Extra".
--   3. CREATE INDEX bên dưới -> chạy lại EXPLAIN -> so sánh. Ghi vào docs/ để đưa vào báo cáo.
-- =====================================================================
USE dkhp;

-- =====================================================================
-- THỰC HIỆN (TV2). Số liệu đo (EXPLAIN + thời gian) nằm trong docs/EXPLAIN_INDEX.md,
-- do `python scripts/bench_index.py` tự sinh trên DB tạm dkhp_bench (không đụng DB thật).
--
-- GIỮ 3 index, vì mỗi cái biến "quét cả bảng" (type=ALL) thành "tra theo khoảng" (type=range/ref):
--   Q1  Tìm sinh viên theo tên (LIKE 'Nguyễn Văn%')  -> SINHVIEN(HoTen).
--       Chỉ hiệu quả với tiền tố; LIKE '%tên' (có % ở đầu) vẫn quét cả bảng.
--   Q2  Bảng điểm của một lớp (WHERE MaLop = ?)       -> DIEM(MaLop).
--       Khóa chính của DIEM là (MaSV, MaLop) nên tìm theo MaLop KHÔNG dùng được khóa chính.
--   Q3  Thống kê đăng ký theo ngày (khoảng ngày)       -> DANGKY(NgayDangKy).
--
-- KHÔNG TẠO (đã đo, không đáng): LICHHOC(MaPhong, Thu) và LOPHOCPHAN(MaGV, MaHK) - số dòng duyệt giảm nhưng
--   thời gian gần như không đổi vì mỗi phòng/giảng viên chỉ có vài chục dòng; tạo chỉ tốn chi phí ghi.
-- KHÔNG TẠO: LOPHOCPHAN(MaHK, MaMon) mà gợi ý ban đầu nêu - thừa, vì uq_lhp_mon_hk_nhom (MaMon, MaHK, Nhom)
--   đã phục vụ truy vấn theo cả hai cột (Q6 trong báo cáo đo).
-- Mỗi index thêm làm INSERT/UPDATE/DELETE chậm đi một chút nên chỉ tạo khi truy vấn thật sự cần.
-- =====================================================================
CREATE INDEX idx_sinhvien_hoten ON SINHVIEN (HoTen);
CREATE INDEX idx_diem_malop     ON DIEM     (MaLop);
CREATE INDEX idx_dangky_ngay    ON DANGKY   (NgayDangKy);
