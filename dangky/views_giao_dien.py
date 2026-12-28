"""Giao diện còn lại: đăng nhập (TAIKHOAN), các trang đọc từ VIEW/SP thống kê, trang nhập điểm.

Nguyên tắc nhóm: trang chỉ chuyển dữ liệu và hiển thị; mọi quy tắc nghiệp vụ do CSDL xử lý.
Phiên đăng nhập lưu trong cookie có chữ ký (SESSION_ENGINE = signed_cookies), Django không tạo bảng.
"""
from functools import wraps

from django.contrib import messages
from django.contrib.auth.hashers import check_password
from django.db import connection
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from . import db


# ---------------------------------------------------------------- đăng nhập
def _lay_tai_khoan(ten):
    with connection.cursor() as cur:
        cur.execute("SELECT TenDangNhap, MatKhauHash, VaiTro, MaSV, MaGV FROM TAIKHOAN WHERE TenDangNhap = %s", (ten,))
        return cur.fetchone()


def dang_nhap(request):
    if request.method == "POST":
        ten = request.POST.get("ten", "").strip()
        mat_khau = request.POST.get("mat_khau", "")
        tk = _lay_tai_khoan(ten)
        if tk and check_password(mat_khau, tk[1]):
            request.session["tk"] = {"ten": tk[0], "vai_tro": tk[2], "ma_sv": tk[3], "ma_gv": tk[4]}
            messages.success(request, f"Xin chào {tk[0]}")
            dich = request.GET.get("next", "")
            # chỉ chuyển tiếp tới trang trong chính website này (tránh "open redirect" sang trang lạ)
            if not url_has_allowed_host_and_scheme(dich, allowed_hosts={request.get_host()}):
                dich = ""
            return redirect(dich or "trang_dang_ky")
        messages.error(request, "Sai tên đăng nhập hoặc mật khẩu")
    return render(request, "dangky/dang_nhap.html")


def dang_xuat(request):
    request.session.flush()
    return redirect("dang_nhap")


def _can_dang_nhap(*vai_tro):
    """Decorator: phải đăng nhập (và đúng vai trò nếu có chỉ định) mới vào được trang."""
    def boc(view):
        @wraps(view)
        def ham(request, *a, **kw):
            tk = request.session.get("tk")
            if not tk:
                return redirect(f"/dang-nhap/?next={request.path}")
            if vai_tro and tk["vai_tro"] not in vai_tro:
                messages.error(request, "Tài khoản của bạn không có quyền vào trang này")
                return redirect("trang_dang_ky")
            return view(request, *a, **kw)
        return ham
    return boc


# ---------------------------------------------------------------- trang đọc dữ liệu
def _hien_bang(request, tieu_de, dong, bo_loc=(), ghi_chu=""):
    cot = list(dong[0].keys()) if dong else []
    return render(request, "dangky/trang_bang.html", {
        "tieu_de": tieu_de, "cot": cot, "dong": [list(d.values()) for d in dong],
        "bo_loc": bo_loc, "ghi_chu": ghi_chu,
    })


def _goi_sp_doc(ten_sp, *tham_so):
    """Gọi SP trả bảng (không có OUT) và đọc kết quả."""
    dau_cham = ", ".join(["%s"] * len(tham_so))
    with connection.cursor() as cur:
        cur.execute(f"CALL {ten_sp}({dau_cham})", tham_so)
        cols = [c[0] for c in cur.description]
        dong = [dict(zip(cols, r)) for r in cur.fetchall()]
        while cur.nextset():
            pass
    return dong


def _ma_sv_can_xem(request):
    """Sinh viên chỉ xem được của mình; giảng viên/admin nhập mã sinh viên ở ô lọc."""
    tk = request.session["tk"]
    if tk["vai_tro"] == "SINHVIEN":
        return tk["ma_sv"], False
    return request.GET.get("ma_sv", "").strip(), True


@_can_dang_nhap()
def thoi_khoa_bieu(request):
    ma_sv, cho_nhap = _ma_sv_can_xem(request)
    dong = db.doc_view("vw_ThoiKhoaBieuSV", "MaSV = %s ORDER BY MaHK, Thu, TietBatDau", (ma_sv,)) if ma_sv else []
    bo_loc = [("ma_sv", "Mã sinh viên", ma_sv)] if cho_nhap else []
    return _hien_bang(request, f"Thời khóa biểu {ma_sv}", dong, bo_loc,
                      "" if ma_sv else "Nhập mã sinh viên rồi bấm Xem.")


@_can_dang_nhap()
def lop_con_cho(request):
    ma_hk = request.GET.get("ma_hk", "").strip()
    if ma_hk:
        dong = db.doc_view("vw_LopConCho", "MaHK = %s ORDER BY MaLop", (ma_hk,))
    else:
        dong = db.doc_view("vw_LopConCho", "1=1 ORDER BY MaHK DESC, MaLop")
    return _hien_bang(request, "Lớp học phần còn chỗ", dong, [("ma_hk", "Học kỳ (để trống = tất cả)", ma_hk)])


@_can_dang_nhap()
def bang_diem(request):
    ma_sv, cho_nhap = _ma_sv_can_xem(request)
    dong = db.doc_view("vw_BangDiemSV", "MaSV = %s ORDER BY MaHK, MaMon", (ma_sv,)) if ma_sv else []
    bo_loc = [("ma_sv", "Mã sinh viên", ma_sv)] if cho_nhap else []
    return _hien_bang(request, f"Bảng điểm {ma_sv}", dong, bo_loc,
                      "" if ma_sv else "Nhập mã sinh viên rồi bấm Xem.")


@_can_dang_nhap("GIANGVIEN", "ADMIN")
def thong_ke(request):
    ma_hk = request.GET.get("ma_hk", "").strip()
    dong = _goi_sp_doc("sp_ThongKeSiSo", ma_hk or None)
    return _hien_bang(request, "Thống kê sĩ số", dong, [("ma_hk", "Học kỳ (để trống = tất cả)", ma_hk)],
                      "Dòng có Mã lớp trống là tổng của khoa; dòng TONG_CONG là tổng toàn trường.")


@_can_dang_nhap("GIANGVIEN", "ADMIN")
def xep_hang(request):
    ma_khoa = request.GET.get("ma_khoa", "").strip()
    dong = _goi_sp_doc("sp_XepHangGPA", ma_khoa or None)
    dong.sort(key=lambda d: (d["XepHang"], d["MaSV"]))
    return _hien_bang(request, "Xếp hạng GPA", dong, [("ma_khoa", "Mã khoa (để trống = toàn trường)", ma_khoa)])


# ---------------------------------------------------------------- nhập điểm
def _cac_lop_duoc_nhap(tk):
    sql = "SELECT lhp.MaLop, mh.TenMon, lhp.MaHK FROM LOPHOCPHAN lhp JOIN MONHOC mh ON mh.MaMon = lhp.MaMon"
    tham_so = ()
    if tk["vai_tro"] == "GIANGVIEN":
        sql += " WHERE lhp.MaGV = %s"
        tham_so = (tk["ma_gv"],)
    with connection.cursor() as cur:
        cur.execute(sql + " ORDER BY lhp.MaHK DESC, lhp.MaLop", tham_so)
        return [{"ma_lop": r[0], "ten_mon": r[1], "ma_hk": r[2]} for r in cur.fetchall()]


@_can_dang_nhap("GIANGVIEN", "ADMIN")
def nhap_diem(request):
    tk = request.session["tk"]
    cac_lop = _cac_lop_duoc_nhap(tk)
    ma_lop = request.GET.get("ma_lop", "").strip()
    sinh_vien = []
    if ma_lop and any(l["ma_lop"] == ma_lop for l in cac_lop):
        with connection.cursor() as cur:
            cur.execute(
                "SELECT dk.MaSV, sv.HoTen, d.DiemQuaTrinh, d.DiemThi, d.DiemTongKet "
                "FROM DANGKY dk JOIN SINHVIEN sv ON sv.MaSV = dk.MaSV "
                "LEFT JOIN DIEM d ON d.MaSV = dk.MaSV AND d.MaLop = dk.MaLop "
                "WHERE dk.MaLop = %s ORDER BY dk.MaSV", (ma_lop,))
            sinh_vien = [{"ma_sv": r[0], "ho_ten": r[1], "qt": r[2], "thi": r[3], "tk": r[4]} for r in cur.fetchall()]
    elif ma_lop:
        messages.error(request, "Bạn không được nhập điểm cho lớp này")
    return render(request, "dangky/nhap_diem.html", {"cac_lop": cac_lop, "ma_lop": ma_lop, "sinh_vien": sinh_vien})


@require_POST
@_can_dang_nhap("GIANGVIEN", "ADMIN")
def nhap_diem_luu(request):
    tk = request.session["tk"]
    ma_lop = request.POST.get("ma_lop", "").strip()
    if not any(l["ma_lop"] == ma_lop for l in _cac_lop_duoc_nhap(tk)):
        messages.error(request, "Bạn không được nhập điểm cho lớp này")
        return redirect("nhap_diem")
    kq = db.goi_sp("sp_NhapDiem", request.POST.get("ma_sv", "").strip(), ma_lop,
                   request.POST.get("diem_qt", "").strip() or None,
                   request.POST.get("diem_thi", "").strip() or None)
    (messages.success if kq.thanh_cong else messages.error)(request, kq.thong_bao)
    return redirect(f"/nhap-diem/?ma_lop={ma_lop}")


# ---------------------------------------------------------------- quản trị danh mục (chỉ ADMIN)
# Thứ tự cột trong "cot" cũng là thứ tự tham số của SP (trừ cột trong "tu_dong" khi THÊM, vd MaLich tự tăng).
DANH_MUC = {
    "sinh-vien": {
        "ten": "Sinh viên", "bang": "SINHVIEN", "khoa": ["MaSV"], "tu_dong": [],
        "cot": [("MaSV", "Mã SV"), ("HoTen", "Họ tên"), ("NgaySinh", "Ngày sinh"), ("GioiTinh", "Giới tính"),
                ("Email", "Email"), ("NamNhapHoc", "Năm nhập học"), ("MaKhoa", "Mã khoa")],
        "sp": ("sp_ThemSinhVien", "sp_SuaSinhVien", "sp_XoaSinhVien"),
    },
    "mon-hoc": {
        "ten": "Môn học", "bang": "MONHOC", "khoa": ["MaMon"], "tu_dong": [],
        "cot": [("MaMon", "Mã môn"), ("TenMon", "Tên môn"), ("SoTinChi", "Số tín chỉ"),
                ("TyLeQuaTrinh", "Tỉ lệ quá trình"), ("MaKhoa", "Mã khoa")],
        "sp": ("sp_ThemMonHoc", "sp_SuaMonHoc", "sp_XoaMonHoc"),
    },
    "lop-hoc-phan": {
        "ten": "Lớp học phần", "bang": "LOPHOCPHAN", "khoa": ["MaLop"], "tu_dong": [],
        "cot": [("MaLop", "Mã lớp"), ("MaMon", "Mã môn"), ("MaHK", "Học kỳ"), ("MaGV", "Mã GV"),
                ("Nhom", "Nhóm"), ("SiSoToiDa", "Sĩ số tối đa")],
        "sp": ("sp_ThemLopHocPhan", "sp_SuaLopHocPhan", "sp_XoaLopHocPhan"),
    },
    "lich-hoc": {
        "ten": "Lịch học", "bang": "LICHHOC", "khoa": ["MaLich"], "tu_dong": ["MaLich"],
        "cot": [("MaLich", "Mã lịch"), ("MaLop", "Mã lớp"), ("MaPhong", "Phòng"), ("Thu", "Thứ (2-8)"),
                ("TietBatDau", "Tiết bắt đầu"), ("SoTiet", "Số tiết")],
        "sp": ("sp_ThemLichHoc", "sp_SuaLichHoc", "sp_XoaLichHoc"),
    },
}


def _gia_tri(request, ten):
    return request.POST.get(ten, "").strip() or None


@_can_dang_nhap("ADMIN")
def quan_tri(request, loai):
    dm = DANH_MUC.get(loai)
    if dm is None:
        return redirect("quan_tri", loai="sinh-vien")
    ten_cot = [c for c, _ in dm["cot"]]
    q = request.GET.get("q", "").strip()
    sql = f"SELECT {', '.join(ten_cot)} FROM {dm['bang']}"
    tham_so = []
    if q:
        sql += f" WHERE {ten_cot[0] if not dm['tu_dong'] else ten_cot[1]} LIKE %s"
        tham_so.append(f"%{q}%")
    sql += f" ORDER BY {', '.join(dm['khoa'])} LIMIT 200"
    with connection.cursor() as cur:
        cur.execute(sql, tham_so)
        dong = [list(zip(ten_cot, r)) for r in cur.fetchall()]
    return render(request, "dangky/quan_tri.html", {
        "loai": loai, "dm": dm, "dong": dong, "q": q,
        "cot": dm["cot"], "tat_ca": [(k, v["ten"]) for k, v in DANH_MUC.items()],
        "cot_them": [(c, n) for c, n in dm["cot"] if c not in dm["tu_dong"]],
    })


@require_POST
@_can_dang_nhap("ADMIN")
def quan_tri_luu(request, loai):
    dm = DANH_MUC.get(loai)
    if dm is None:
        return redirect("quan_tri", loai="sinh-vien")
    hanh_dong = request.POST.get("hanh_dong")
    them, sua, xoa = dm["sp"]
    if hanh_dong == "them":
        kq = db.goi_sp(them, *[_gia_tri(request, c) for c, _ in dm["cot"] if c not in dm["tu_dong"]])
    elif hanh_dong == "sua":
        kq = db.goi_sp(sua, *[_gia_tri(request, c) for c, _ in dm["cot"]])
    elif hanh_dong == "xoa":
        kq = db.goi_sp(xoa, *[_gia_tri(request, c) for c in dm["khoa"]])
    else:
        messages.error(request, "Thao tác không hợp lệ")
        return redirect("quan_tri", loai=loai)
    (messages.success if kq.thanh_cong else messages.error)(request, kq.thong_bao)
    return redirect("quan_tri", loai=loai)
