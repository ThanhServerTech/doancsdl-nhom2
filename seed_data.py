"""TV3 - Tạo dữ liệu mẫu mở rộng cho đồ án đăng ký học phần.

Chạy sau khi đã dựng CSDL đầy đủ (bao gồm trigger):
    python scripts/build_db.py --reset
    python scripts/seed_data.py

THỨ TỰ CHẠY (quan trọng): build -> test -> seed.
Test của TV1/TV3 xóa đăng ký + điểm học kỳ 2026-1, nên chạy test SAU khi seed sẽ làm mất dữ liệu seed.
Muốn có dữ liệu để demo thì chạy seed_data.py SAU CÙNG (hoặc chạy lại nó sau khi test).
Seed cũng tạo vài tài khoản đăng nhập demo trong TAIKHOAN (xem README, mục "Tài khoản demo").

Script có thể chạy lại: chỉ xóa các dòng do script tạo (mã có tiền tố QTV3),
không xóa dữ liệu mẫu gốc của nhóm. random.seed cố định để kết quả tái lập.
Đăng ký được tạo qua sp_DangKyHocPhan để mọi quy tắc nghiệp vụ/trigger được áp dụng.
"""
from __future__ import annotations

import random
import sys
from datetime import date, timedelta
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from config.env import db_config  # noqa: E402

SEED = 2026

# Tài khoản demo cho TAIKHOAN. Mật khẩu CHỈ để demo/đồ án, được ghi công khai trong README.
# Không dùng mật khẩu thật của ai vào đây.
DEMO_PASSWORD = "Demo@2026"
DEMO_PREFIX = "demo_"


def call_register(cur, ma_sv: str, ma_lop: str) -> bool:
    cur.execute("CALL sp_DangKyHocPhan(%s, %s, @kq, @tb)", (ma_sv, ma_lop))
    cur.execute("SELECT @kq, @tb")
    result = cur.fetchone()
    return bool(result and result[0] == 1)


def hash_password(raw: str) -> str:
    """Băm mật khẩu bằng chính hàm của Django (cùng định dạng mà check_password của ứng dụng đọc được)."""
    from django.conf import settings

    if not settings.configured:
        settings.configure()  # make_password chỉ cần cấu hình mặc định, không cần chạy cả dự án Django
    from django.contrib.auth.hashers import make_password

    return make_password(raw)


def seed_demo_accounts(cur, sv_chua_dang_ky, sinh_vien_co_diem, giang_vien, password: str = DEMO_PASSWORD,
                       prefix: str = DEMO_PREFIX):
    """Tạo lại các tài khoản demo (xóa cũ theo tiền tố rồi thêm mới) và trả về danh sách (user, vai trò).

    - <prefix>admin : ADMIN (không gắn SV/GV)
    - <prefix>gv1/gv2 : GIANGVIEN, gắn 2 giảng viên đầu của danh sách `giang_vien` (seed chọn 2 GV dạy nhiều lớp nhất)
    - <prefix>sv1 : SINHVIEN gắn `sv_chua_dang_ky` (chưa đăng ký môn nào -> demo đăng ký từ đầu)
    - <prefix>sv2/sv3 : SINHVIEN gắn 2 sinh viên đầu của `sinh_vien_co_diem` (đã có đăng ký + điểm: demo bảng điểm, GPA)
    Dùng người do seed tạo (mã QTV3...) chứ không dùng SV001/GV01...: các test của nhóm đã dùng những mã đó cho TAIKHOAN
    (UNIQUE(MaSV)/UNIQUE(MaGV) sẽ làm test_taikhoan lỗi nếu seed chiếm trước).
    Mỗi tài khoản băm riêng (salt khác nhau). Quy tắc vai trò <-> MaSV/MaGV do trigger trg_KiemTraTaiKhoan_* kiểm tra.
    """
    cur.execute("DELETE FROM TAIKHOAN WHERE TenDangNhap LIKE %s", (prefix.replace("_", "\\_") + "%",))
    sv2, sv3 = sinh_vien_co_diem[:2]
    gv1, gv2 = giang_vien[:2]
    accounts = [
        (prefix + "admin", "ADMIN", None, None),
        (prefix + "gv1", "GIANGVIEN", None, gv1),
        (prefix + "gv2", "GIANGVIEN", None, gv2),
        (prefix + "sv1", "SINHVIEN", sv_chua_dang_ky, None),
        (prefix + "sv2", "SINHVIEN", sv2, None),
        (prefix + "sv3", "SINHVIEN", sv3, None),
    ]
    for ten, vai_tro, ma_sv, ma_gv in accounts:
        cur.execute(
            "INSERT INTO TAIKHOAN(TenDangNhap,MatKhauHash,VaiTro,MaSV,MaGV) VALUES(%s,%s,%s,%s,%s)",
            (ten, hash_password(password), vai_tro, ma_sv, ma_gv),
        )
    return [(a[0], a[1]) for a in accounts]


def clear_previous(cur):
    """Dọn đúng dữ liệu do script sinh, theo thứ tự khóa ngoại."""
    cur.execute("DELETE FROM TAIKHOAN WHERE TenDangNhap LIKE 'demo\\_%'")  # trước SINHVIEN vì có khóa ngoại tới SINHVIEN
    cur.execute("DELETE d FROM DIEM d JOIN DANGKY k ON k.MaSV=d.MaSV AND k.MaLop=d.MaLop WHERE k.MaSV LIKE 'QTV3SV%'")
    cur.execute("DELETE FROM DANGKY WHERE MaSV LIKE 'QTV3SV%'")
    cur.execute("DELETE FROM LICHHOC WHERE MaLop LIKE 'QTV3%'")
    cur.execute("DELETE FROM LOPHOCPHAN WHERE MaLop LIKE 'QTV3%'")
    cur.execute("DELETE FROM MONTIENQUYET WHERE MaMon LIKE 'QTV3%' OR MaMonTQ LIKE 'QTV3%'")
    cur.execute("DELETE FROM MONHOC WHERE MaMon LIKE 'QTV3%'")
    cur.execute("DELETE FROM SINHVIEN WHERE MaSV LIKE 'QTV3SV%'")
    cur.execute("DELETE FROM GIANGVIEN WHERE MaGV LIKE 'QTV3GV%'")
    cur.execute("DELETE FROM PHONGHOC WHERE MaPhong LIKE 'QTV3PH%'")
    cur.execute("DELETE FROM KHOA WHERE MaKhoa LIKE 'QTV3K%'")


def main():
    rng = random.Random(SEED)
    cfg = db_config()
    conn = pymysql.connect(**cfg, charset="utf8mb4", autocommit=False)
    original_credit_limit = None
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT MaHK FROM HOCKY WHERE MaHK='2026-1'")
            if not cur.fetchone():
                raise RuntimeError("Không tìm thấy học kỳ 2026-1 trong dữ liệu nền.")
            clear_previous(cur)

            # Thêm 3 khoa, tổng cộng 5 khoa cùng 2 khoa mẫu CNTT/KT.
            cur.executemany("INSERT INTO KHOA(MaKhoa,TenKhoa) VALUES(%s,%s)", [
                ("QTV3K1", "Khoa Điện - Điện tử"),
                ("QTV3K2", "Khoa Cơ khí"),
                ("QTV3K3", "Khoa Công trình"),
            ])
            departments = ["CNTT", "KT", "QTV3K1", "QTV3K2", "QTV3K3"]

            # 17 giảng viên mới + 3 giảng viên mẫu = 20.
            teachers = [(f"QTV3GV{i:02d}", f"Giảng viên mẫu {i:02d}", f"qtv3.gv{i:02d}@example.edu.vn", departments[(i-1) % 5]) for i in range(1, 18)]
            cur.executemany("INSERT INTO GIANGVIEN(MaGV,HoTen,Email,MaKhoa) VALUES(%s,%s,%s,%s)", teachers)

            # 7 phòng mới + 3 phòng mẫu = 10.
            cur.executemany("INSERT INTO PHONGHOC(MaPhong,SucChua) VALUES(%s,%s)", [(f"QTV3PH{i:02d}", 45) for i in range(1, 8)])

            # 34 môn mới + 6 môn mẫu = 40.
            subjects = []
            for i in range(1, 35):
                subjects.append((f"QTV3M{i:03d}", f"Môn học thực hành {i:02d}", rng.randint(2, 4), 0.40, departments[(i-1) % 5]))
            cur.executemany("INSERT INTO MONHOC(MaMon,TenMon,SoTinChi,TyLeQuaTrinh,MaKhoa) VALUES(%s,%s,%s,%s,%s)", subjects)

            # Gài dữ liệu tiên quyết: một số môn nâng cao yêu cầu môn cơ sở.
            # SV seed chưa có lịch sử điểm nên các lượt đăng ký những môn này sẽ bị SP từ chối.
            prerequisites = [
                ("QTV3M006", "QTV3M001"), ("QTV3M012", "QTV3M007"),
                ("QTV3M018", "QTV3M013"), ("QTV3M024", "QTV3M019"),
                ("QTV3M030", "QTV3M025"),
            ]
            cur.executemany("INSERT INTO MONTIENQUYET(MaMon,MaMonTQ) VALUES(%s,%s)", prerequisites)

            # 195 sinh viên mới + 5 mẫu = 200.
            students = []
            first_names = ["An", "Bình", "Chi", "Dũng", "Hà", "Huy", "Lan", "Minh", "Ngọc", "Phúc", "Quân", "Trang"]
            last_names = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Vũ", "Đặng", "Bùi"]
            for i in range(1, 196):
                ma = f"QTV3SV{i:04d}"
                name = f"{rng.choice(last_names)} {rng.choice(first_names)} Sinh viên {i:03d}"
                birthday = date(2003, 1, 1) + timedelta(days=rng.randint(0, 1500))
                gender = rng.choice(["Nam", "Nữ"])
                email = f"{ma.lower()}@example.edu.vn"
                year = rng.choice([2022, 2023, 2024, 2025])
                dept = departments[(i-1) % 5]
                students.append((ma, name, birthday.isoformat(), gender, email, year, dept))
            cur.executemany("INSERT INTO SINHVIEN(MaSV,HoTen,NgaySinh,GioiTinh,Email,NamNhapHoc,MaKhoa) VALUES(%s,%s,%s,%s,%s,%s,%s)", students)

            # 52 lớp mới + 8 lớp học kỳ 2026-1 có sẵn = 60.
            # Chọn slot không trùng CẢ phòng lẫn giảng viên trong cùng ngày/tiết.
            generated_rooms = [f"QTV3PH{i:02d}" for i in range(1, 8)]
            candidates = [(day, period, room) for day in range(2, 8)
                          for period in (1, 4, 7, 10) for room in generated_rooms]
            rng.shuffle(candidates)
            teacher_slots = set()
            room_slots = set()
            allocated = []
            for i in range(1, 53):
                teacher = teachers[(i - 1) % len(teachers)][0]
                chosen = None
                for day, period, room in candidates:
                    if (teacher, day, period) in teacher_slots:
                        continue
                    if (room, day, period) in room_slots:
                        continue
                    chosen = (day, period, room)
                    teacher_slots.add((teacher, day, period))
                    room_slots.add((room, day, period))
                    break
                if chosen is None:
                    raise RuntimeError("Không tìm được lịch không trùng phòng/giảng viên cho lớp seed.")
                allocated.append((teacher, *chosen))

            class_rows, schedule_rows = [], []
            course_codes = [row[0] for row in subjects]
            for i in range(1, 53):
                course_index = (i - 1) % len(course_codes)
                course = course_codes[course_index]
                group = 1 + ((i - 1) // len(course_codes))
                ma_lop = f"{course}.2026-1.{group:02d}"
                teacher, day, period, room = allocated[i - 1]
                class_rows.append((ma_lop, course, "2026-1", teacher, group, 40, 0))
                schedule_rows.append((ma_lop, room, day, period, 2))
            cur.executemany("INSERT INTO LOPHOCPHAN(MaLop,MaMon,MaHK,MaGV,Nhom,SiSoToiDa,SiSoHienTai) VALUES(%s,%s,%s,%s,%s,%s,%s)", class_rows)
            cur.executemany("INSERT INTO LICHHOC(MaLop,MaPhong,Thu,TietBatDau,SoTiet) VALUES(%s,%s,%s,%s,%s)", schedule_rows)
            conn.commit()

            # Tăng TẠM giới hạn tín chỉ để seed được nhiều lượt đăng ký; giá trị gốc được trả lại ở cuối
            # (khối finally) để script không làm đổi cấu hình học kỳ của cả nhóm.
            cur.execute("SELECT TinChiToiDa FROM HOCKY WHERE MaHK='2026-1'")
            original_credit_limit = cur.fetchone()[0]
            cur.execute("UPDATE HOCKY SET TinChiToiDa=24 WHERE MaHK='2026-1'")
            conn.commit()

            # Mỗi SV thử các lớp theo thứ tự ngẫu nhiên đến khi chạm trần tín chỉ.
            # SP sẽ tự từ chối trùng lịch, vượt tín chỉ, trùng môn, hết chỗ hoặc thiếu tiên quyết.
            # Sinh viên seed CUỐI CÙNG được giữ lại KHÔNG đăng ký môn nào, để demo_sv1 đăng ký từ đầu
            # (các SV seed khác đã chạm trần tín chỉ nên không đăng ký thêm được).
            cur.execute("SELECT MAX(MaSV) FROM SINHVIEN WHERE MaSV LIKE 'QTV3SV%%'")
            sv_chua_dang_ky = cur.fetchone()[0]
            cur.execute("SELECT MaSV FROM SINHVIEN WHERE MaSV LIKE 'QTV3SV%%' AND MaSV <> %s ORDER BY MaSV", (sv_chua_dang_ky,))
            student_ids = [r[0] for r in cur.fetchall()]
            cur.execute("SELECT MaLop FROM LOPHOCPHAN WHERE MaHK='2026-1' ORDER BY MaLop")
            class_ids = [r[0] for r in cur.fetchall()]
            accepted = attempted = 0
            for ma_sv in student_ids:
                choices = class_ids[:]
                rng.shuffle(choices)
                for ma_lop in choices:
                    # Dừng khi đã chạm trần 24 tín chỉ; nếu không, thử lớp tiếp theo.
                    cur.execute("SELECT fn_TongTinChi(%s, '2026-1')", (ma_sv,))
                    if cur.fetchone()[0] >= 24:
                        break
                    attempted += 1
                    if call_register(cur, ma_sv, ma_lop):
                        accepted += 1
            conn.commit()

            # Nhập điểm cho một phần các lượt đăng ký vừa tạo. DiemTongKet do trigger tự tính
            # (không truyền vào). Khoảng 1/10 dòng chưa có điểm thi -> DiemTongKet = NULL.
            cur.execute("SELECT MaSV, MaLop FROM DANGKY WHERE MaSV LIKE 'QTV3SV%' ORDER BY MaSV, MaLop")
            registrations = cur.fetchall()
            grade_count = min(400, len(registrations))
            grade_rows = []
            for ma_sv, ma_lop in sorted(rng.sample(registrations, grade_count)):
                process = round(min(10.0, max(0.0, rng.gauss(7.0, 1.5))), 1)
                exam = None if rng.random() < 0.10 else round(min(10.0, max(0.0, rng.gauss(6.5, 1.8))), 1)
                grade_rows.append((ma_sv, ma_lop, process, exam))
            cur.executemany("INSERT INTO DIEM(MaSV,MaLop,DiemQuaTrinh,DiemThi) VALUES(%s,%s,%s,%s)", grade_rows)
            conn.commit()

            # Tài khoản đăng nhập demo cho TV4 (chọn 2 SV có điểm để demo bảng điểm).
            cur.execute("SELECT DISTINCT MaSV FROM DIEM WHERE MaSV LIKE 'QTV3SV%' ORDER BY MaSV LIMIT 2")
            sv_co_diem = [r[0] for r in cur.fetchall()]
            cur.execute("SELECT MaGV FROM LOPHOCPHAN WHERE MaLop LIKE 'QTV3%' GROUP BY MaGV ORDER BY COUNT(*) DESC, MaGV LIMIT 2")
            giang_vien = [r[0] for r in cur.fetchall()]
            accounts = seed_demo_accounts(cur, sv_chua_dang_ky, sv_co_diem, giang_vien)
            conn.commit()
            print("Tạo dữ liệu TV3 hoàn tất.")
            print(f"  Khoa: 5 | Sinh viên: {len(student_ids)+5} | Giảng viên: {len(teachers)+3}")
            print(f"  Môn học: {len(subjects)+6} | Lớp học phần: {len(class_rows)+8}")
            print(f"  Lượt đăng ký thử: {attempted} | Thành công: {accepted}")
            print(f"  Dòng điểm đã nhập: {len(grade_rows)} (DiemTongKet do trigger tính)")
            print(f"  Tài khoản demo: {', '.join(u for u, _ in accounts)} (mật khẩu: xem README)")
            print(f"  TinChiToiDa học kỳ 2026-1 sẽ được trả về {original_credit_limit} khi script kết thúc (seed chỉ nâng tạm lên 24).")
            print("Lưu ý: số lượt đăng ký thành công phụ thuộc các quy tắc SP/trigger hiện có.")
    except Exception:
        conn.rollback()
        raise
    finally:
        # Trả TinChiToiDa về giá trị gốc dù script thành công hay lỗi.
        if original_credit_limit is not None:
            with conn.cursor() as cur:
                cur.execute("UPDATE HOCKY SET TinChiToiDa=%s WHERE MaHK='2026-1'", (original_credit_limit,))
            conn.commit()
        conn.close()


if __name__ == "__main__":
    main()
