# CLAUDE.md – ngữ cảnh dự án cho Claude

Đồ án Cơ sở dữ liệu (ĐH Công nghệ GTVT – UTT), đề tài DT04 **Hệ thống đăng ký học phần**, nhóm 5 người, giảng viên Trần Đức Thắng.
Stack: **MySQL 8 (InnoDB)** + **Python / Django 5.2 (ORM chỉ đọc bảng có sẵn)** + Bootstrap. Giao tiếp với người dùng bằng **tiếng Việt**, ngắn gọn, ưu tiên cách đơn giản.

## Nguyên tắc kiến trúc (không được phá)

1. **Mọi quy tắc nghiệp vụ nằm trong CSDL** (Stored Procedure, Function, Trigger, CHECK). Ứng dụng Django chỉ chuyển dữ liệu và hiển thị thông báo.
2. Django **không tạo/sửa bảng** (`managed = False`, không `migrate`). Ghi dữ liệu nghiệp vụ bằng `CALL sp_...` qua `dangky/db.py`, không dùng `.save()/.create()/.delete()` cho DANGKY, DIEM, LOPHOCPHAN.
3. Thay đổi lược đồ = sửa `database/01_schema.sql` + `docs/ERD.mmd` và phải được TV1 duyệt. Chuẩn 3NF (xem `docs/CHUAN_HOA_3NF.md`); chỉ có 2 cột dẫn xuất có chủ ý: `LOPHOCPHAN.SiSoHienTai`, `DIEM.DiemTongKet`.
4. SP nghiệp vụ trả kết quả bằng 2 tham số OUT `p_KetQua TINYINT`, `p_ThongBao VARCHAR(255)`, có `EXIT HANDLER FOR SQLEXCEPTION` → `ROLLBACK`. Mẫu: `database/04_procedures_core.sql`.
5. Đăng ký đồng thời: khóa dòng SINHVIEN rồi LOPHOCPHAN (`SELECT ... FOR UPDATE`) **trước** mọi SELECT thường. Giữ thứ tự khóa này để không deadlock.
6. Chỉ dùng cú pháp chạy được cả MySQL 8 và MariaDB 10.11 (nhóm test trên MySQL 8; Claude test trên MariaDB). `MESSAGE_TEXT` của SIGNAL ≤ 128 ký tự. MySQL không có trigger đa sự kiện: viết `_Insert`, `_Update`, `_Delete` riêng.

## Cấu trúc

- `database/NN_*.sql`: chạy theo thứ tự số. `02_seed_min.sql` nạp **trước** trigger (dữ liệu lịch sử sẽ bị trigger chặn).
- `dangky/`: app Django (`models.py` ánh xạ bảng, `db.py` gọi SP, `views.py`, `templates/`).
- `scripts/`: `build_db.py` (dựng lại DB), `check_progress.py` (báo cáo tiến độ), `demo_concurrency.py`, `seed_data.py` (TV3, chưa viết).
- `tests/`: unittest chạy trên DB thật. `docs/`: ERD, 3NF, checklist giữa kỳ.

## Phân công (chỉ sửa file của người đang làm việc với bạn)

TV1 Trần Tuấn Thanh (nhóm trưởng): ERD, 3NF, khung code, Git, SP đăng ký/hủy. TV2 Lê Anh Quang: tài khoản, phân quyền, trigger, index, backup/restore, review SQL. TV3 Ngô Anh Quân: function, SP CRUD, dữ liệu mẫu, test. TV4 Nguyễn Văn Long: backend CRUD, ghép nối. TV5 Nguyễn Yến Nhi: view/SP thống kê, giao diện, báo cáo, slide. Bảng sở hữu file chi tiết: `CONTRIBUTING.md` (bổ sung: TV1 giữ thêm fn_TinhGPA/fn_QuyDoiDiem4 và 3 SP mẫu SinhVien).

## Lệnh

```
python scripts/build_db.py --reset          # dựng lại DB từ file SQL (sau mỗi lần sửa SQL / git pull)
python -m unittest discover -s tests -v     # chạy test
python scripts/check_progress.py            # đã làm được bao nhiêu đối tượng CSDL
python manage.py runserver
```

## Khi viết code giúp một thành viên

- Viết xong **phải chạy `build_db.py --reset` và test**, báo kết quả thật; không nói "chắc chạy được".
- Kèm giải thích từng đoạn bằng tiếng Việt dễ hiểu (người dùng phải tự bảo vệ phần này), và thêm test vào `tests/`.
- Thấy quy tắc nghiệp vụ trong `docs`/đề cương mâu thuẫn với code, hãy nêu ra thay vì tự chọn.
- Không đụng file của người khác, không commit `.env`, không đưa mật khẩu vào code.
