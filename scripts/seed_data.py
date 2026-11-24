"""TV3: sinh dữ liệu mẫu lớn (chạy lại được, kết quả giống nhau mỗi lần).

Mục tiêu theo đề cương: ~5 khoa, 200 sinh viên, 20 giảng viên, 40 môn, 60 lớp học phần,
vài nghìn bản ghi đăng ký, kèm các ca gài lỗi (trùng lịch, thiếu tiên quyết, lớp đầy).

Gợi ý cách làm:
  1. random.seed(2026) để mỗi lần sinh ra cùng một dữ liệu.
  2. Chạy `python scripts/build_db.py --reset --no-seed` rồi chạy file này (nạp dữ liệu TRƯỚC khi có trigger
     là nhanh nhất; vì build_db tạo trigger ở bước 06 nên nếu muốn nạp trước trigger hãy tách build thành
     2 giai đoạn, hoặc nạp bằng cách gọi sp_DangKyHocPhan để dữ liệu đi qua đúng quy tắc).
  3. Dùng cursor.executemany cho các bảng danh mục; sinh DANGKY bằng cách gọi sp_DangKyHocPhan
     (sinh viên nào bị từ chối thì bỏ qua) để dữ liệu luôn hợp lệ và SiSoHienTai tự đúng.
  4. Dữ liệu lịch sử (học kỳ cũ có DIEM) cần chèn thẳng vào DANGKY/DIEM khi chưa có trigger,
     rồi chạy lại: UPDATE LOPHOCPHAN SET SiSoHienTai = (SELECT COUNT(*) ...).
"""
raise SystemExit("Chưa viết - việc của TV3. Xem docstring ở đầu file.")
