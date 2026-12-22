# Đo hiệu quả index bằng EXPLAIN (TV2)

*File này do `python scripts/bench_index.py` tự sinh ngày 23/12/2026 02:41. Hãy chạy lại trên máy bạn và dùng số liệu của bạn trong báo cáo.*

## Máy đo
- máy chủ CSDL MySQL Community Server - GPL 8.0.46 (biên dịch cho Win64); hệ điều hành Windows-11-10.0.26200-SP0; 12 luồng CPU; Python 3.12.5

## Dữ liệu thử
Database tạm `dkhp_bench` (chỉ có bảng, không trigger), nạp trong 54 giây:

| Bảng | Số dòng |
|---|---|
| SINHVIEN | 100,000 |
| LOPHOCPHAN | 3,000 |
| LICHHOC | 6,000 |
| DANGKY | 500,000 |
| DIEM | 299,985 |

InnoDB tự tạo index cho khóa ngoại và khóa duy nhất, nên chỉ những truy vấn **chưa có index phù hợp** mới đáng đo. Thời gian là trung vị của 7 lần chạy (bỏ lần đầu nạp cache).

## Index đã áp dụng (`database/08_indexes.sql`)
```sql
CREATE INDEX idx_sinhvien_hoten ON SINHVIEN (HoTen)
CREATE INDEX idx_diem_malop     ON DIEM     (MaLop)
CREATE INDEX idx_dangky_ngay    ON DANGKY   (NgayDangKy)
```

## Kết quả theo từng truy vấn

| # | Truy vấn | Index | rows (EXPLAIN) trước → sau | thời gian trước → sau | nhanh hơn |
|---|---|---|---|---|---|
| Q1 | Tìm sinh viên theo tên (tiền tố) | `idx_sinhvien_hoten` | 99,857 → 9 | 58.84 ms → 0.66 ms | ×89.1 |
| Q2 | Bảng điểm của một lớp | `idx_diem_malop` | 277,420 → 131 | 239.81 ms → 2.14 ms | ×112.0 |
| Q3 | Thống kê đăng ký theo ngày trong 1 tuần | `idx_dangky_ngay` | 527,988 → 62,074 | 364.18 ms → 59.48 ms | ×6.1 |
| Q4 | Kiểm tra trùng phòng (truy vấn trong sp_KiemTraLichHoc) | (thử, không giữ) | 49 → 49 | 1.18 ms → 0.95 ms | — (không đổi index) |
| Q5 | Các lớp của một giảng viên trong một học kỳ | (thử, không giữ) | 4 → 4 | 0.58 ms → 0.44 ms | — (không đổi index) |
| Q6 | Lớp của một môn trong một học kỳ (đối chứng: đã có index sẵn) | (không tạo thêm) | 1 → 1 | 0.65 ms → 0.37 ms | — (không đổi index) |

Q4, Q5 và Q6 không có index mới trong `08_indexes.sql`, nên hai cột trước/sau chỉ khác nhau do nhiễu đo. Q4 và Q5 được thử riêng ở mục "Index đã thử nhưng không giữ"; Q6 là đối chứng cho thấy truy vấn đã dùng index sẵn có.

### Q1. Tìm sinh viên theo tên (tiền tố)
```sql
SELECT MaSV, HoTen FROM SINHVIEN WHERE HoTen LIKE 'Hoàng Gia Yến%'
```
**Trước khi tạo index** (58.84 ms)

| bảng | type | key | rows | Extra |
|---|---|---|---|---|
| SINHVIEN | ALL | (không) | 99857 | Using where |

**Sau khi tạo index** (0.66 ms)

| bảng | type | key | rows | Extra |
|---|---|---|---|---|
| SINHVIEN | range | idx_sinhvien_hoten | 9 | Using where; Using index |

### Q2. Bảng điểm của một lớp
```sql
SELECT MaSV, DiemQuaTrinh, DiemThi, DiemTongKet FROM DIEM WHERE MaLop = 'M054.2025-1.01'
```
**Trước khi tạo index** (239.81 ms)

| bảng | type | key | rows | Extra |
|---|---|---|---|---|
| DIEM | ALL | (không) | 277420 | Using where |

**Sau khi tạo index** (2.14 ms)

| bảng | type | key | rows | Extra |
|---|---|---|---|---|
| DIEM | ref | idx_diem_malop | 131 |  |

### Q3. Thống kê đăng ký theo ngày trong 1 tuần
```sql
SELECT DATE(NgayDangKy) AS ngay, COUNT(*) AS so_dk FROM DANGKY WHERE NgayDangKy >= '2025-08-04 00:00:00' AND NgayDangKy < '2025-08-11 00:00:00' GROUP BY DATE(NgayDangKy)
```
**Trước khi tạo index** (364.18 ms)

| bảng | type | key | rows | Extra |
|---|---|---|---|---|
| DANGKY | ALL | (không) | 527988 | Using where; Using temporary |

**Sau khi tạo index** (59.48 ms)

| bảng | type | key | rows | Extra |
|---|---|---|---|---|
| DANGKY | range | idx_dangky_ngay | 62074 | Using where; Using index; Using temporary |

### Q4. Kiểm tra trùng phòng (truy vấn trong sp_KiemTraLichHoc)
```sql
SELECT lh.MaLop FROM LICHHOC lh JOIN LOPHOCPHAN l ON l.MaLop = lh.MaLop WHERE lh.MaPhong = 'P050' AND l.MaHK = '2025-1' AND lh.Thu = 3 AND 2 < lh.TietBatDau + lh.SoTiet AND lh.TietBatDau < 2 + 3
```
**Trước khi tạo index** (1.18 ms)

| bảng | type | key | rows | Extra |
|---|---|---|---|---|
| lh | ref | fk_lichhoc_phong | 48 | Using where |
| l | eq_ref | PRIMARY | 1 | Using where |

**Sau khi tạo index** (0.95 ms)

| bảng | type | key | rows | Extra |
|---|---|---|---|---|
| lh | ref | fk_lichhoc_phong | 48 | Using where |
| l | eq_ref | PRIMARY | 1 | Using where |

### Q5. Các lớp của một giảng viên trong một học kỳ
```sql
SELECT MaLop, MaMon FROM LOPHOCPHAN WHERE MaGV = 'GV0123' AND MaHK = '2025-1'
```
**Trước khi tạo index** (0.58 ms)

| bảng | type | key | rows | Extra |
|---|---|---|---|---|
| LOPHOCPHAN | ref | fk_lhp_gv | 4 | Using where |

**Sau khi tạo index** (0.44 ms)

| bảng | type | key | rows | Extra |
|---|---|---|---|---|
| LOPHOCPHAN | ref | fk_lhp_gv | 4 | Using where |

### Q6. Lớp của một môn trong một học kỳ (đối chứng: đã có index sẵn)
```sql
SELECT MaLop, Nhom FROM LOPHOCPHAN WHERE MaMon = 'M050' AND MaHK = '2025-1'
```
**Trước khi tạo index** (0.65 ms)

| bảng | type | key | rows | Extra |
|---|---|---|---|---|
| LOPHOCPHAN | ref | uq_lhp_mon_hk_nhom | 1 | Using index |

**Sau khi tạo index** (0.37 ms)

| bảng | type | key | rows | Extra |
|---|---|---|---|---|
| LOPHOCPHAN | ref | uq_lhp_mon_hk_nhom | 1 | Using index |

## Index đã thử nhưng không giữ

| Index | Truy vấn | rows trước → sau | thời gian trước → sau |
|---|---|---|---|
| `idx_lichhoc_phong_thu` ON LICHHOC (MaPhong, Thu) | Q4: Kiểm tra trùng phòng (truy vấn trong sp_KiemTraLichHoc) | 49 → 10 | 0.758 ms → 0.355 ms |
| `idx_lhp_gv_hk` ON LOPHOCPHAN (MaGV, MaHK) | Q5: Các lớp của một giảng viên trong một học kỳ | 4 → 1 | 0.335 ms → 0.234 ms |

Số dòng EXPLAIN phải duyệt có giảm, nhưng mỗi phòng/giảng viên chỉ có vài chục dòng nên thời gian thực gần như không đổi: index chỉ làm tốn thêm chi phí ghi. Cân nhắc lại khi bảng LICHHOC/LOPHOCPHAN lớn hơn hàng trăm lần. Lưu ý: tạo index có cột đầu trùng cột khóa ngoại sẽ khiến InnoDB tự xóa index khóa ngoại tự sinh (vd `fk_lichhoc_phong`), vì index mới đã đủ để ràng buộc khóa ngoại.

## Chi phí ghi (đánh đổi của index)
Chèn thêm 30,000 dòng DANGKY + 30,000 dòng DIEM (rồi ROLLBACK): **3.35 s** khi chưa có index → **3.96 s** sau khi tạo index (×1.18; trung vị 4 lần, chịu nhiễu của bộ nhớ đệm). Mỗi index thêm làm INSERT/UPDATE/DELETE phải cập nhật thêm một cây B+, nên chỉ tạo index cho truy vấn thực sự chạy nhiều.

