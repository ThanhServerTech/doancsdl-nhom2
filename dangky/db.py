"""Cầu nối gọi Stored Procedure của CSDL. TV4 viết thêm hàm cho các SP khác theo đúng mẫu này.

Mẫu: mọi SP nghiệp vụ trả kết quả qua 2 tham số OUT (p_KetQua, p_ThongBao).
Ứng dụng KHÔNG tự kiểm tra quy tắc nghiệp vụ - chỉ chuyển dữ liệu và hiển thị thông báo của CSDL.
"""
from dataclasses import dataclass

from django.db import DatabaseError, connection


@dataclass
class KetQua:
    thanh_cong: bool
    thong_bao: str


def goi_sp(ten_sp, *tham_so):
    """Gọi `CALL ten_sp(<tham_so>, @kq, @tb)` rồi đọc 2 biến OUT."""
    dau_cham = ", ".join(["%s"] * len(tham_so))
    sep = ", " if tham_so else ""
    try:
        with connection.cursor() as cur:
            cur.execute(f"CALL {ten_sp}({dau_cham}{sep}@kq, @tb)", tham_so)
            cur.execute("SELECT @kq, @tb")
            kq, tb = cur.fetchone()
    except DatabaseError as exc:
        # Lỗi xảy ra TRƯỚC khi SP chạy (vd điền chữ vào ô số, ngày sai, chuỗi quá dài): MySQL từ chối ép kiểu
        # tham số. Hiện thông báo thay vì để trang báo lỗi 500.
        msg = exc.args[1] if len(exc.args) > 1 else str(exc)
        return KetQua(thanh_cong=False, thong_bao=f"Dữ liệu nhập không hợp lệ: {msg}")
    return KetQua(thanh_cong=(kq == 1), thong_bao=tb or "")


def dang_ky_hoc_phan(ma_sv, ma_lop):
    return goi_sp("sp_DangKyHocPhan", ma_sv, ma_lop)


def huy_dang_ky(ma_sv, ma_lop):
    return goi_sp("sp_HuyDangKy", ma_sv, ma_lop)


def _goi_sp_khong_out(ten_sp, *tham_so):
    dau_cham = ", ".join(["%s"] * len(tham_so))
    try:
        with connection.cursor() as cur:
            cur.execute(f"CALL {ten_sp}({dau_cham})", tham_so)
        return KetQua(thanh_cong=True, thong_bao="OK")
    except DatabaseError as exc:
        msg = exc.args[1] if len(exc.args) > 1 else str(exc)
        return KetQua(thanh_cong=False, thong_bao=str(msg))


def them_sinh_vien(ma_sv, ho_ten, ngay_sinh, gioi_tinh, email, nam_nhap_hoc, ma_khoa):
    return goi_sp(
        "sp_ThemSinhVien", ma_sv, ho_ten, ngay_sinh, gioi_tinh, email, nam_nhap_hoc, ma_khoa
    )


def sua_sinh_vien(ma_sv, ho_ten, ngay_sinh, gioi_tinh, email, nam_nhap_hoc, ma_khoa):
    return goi_sp(
        "sp_SuaSinhVien", ma_sv, ho_ten, ngay_sinh, gioi_tinh, email, nam_nhap_hoc, ma_khoa
    )


def xoa_sinh_vien(ma_sv):
    return goi_sp("sp_XoaSinhVien", ma_sv)


def nhap_diem(ma_sv, ma_lop, diem_qua_trinh, diem_thi):
    return goi_sp("sp_NhapDiem", ma_sv, ma_lop, diem_qua_trinh, diem_thi)


def doc_view(ten_view, where_sql="", params=()):
    sql = f"SELECT * FROM {ten_view}"
    if where_sql:
        sql += f" WHERE {where_sql}"
    with connection.cursor() as cur:
        cur.execute(sql, params)
        cols = [col[0] for col in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]


def them_mon_hoc(ma_mon, ten_mon, so_tin_chi, ty_le_qua_trinh, ma_khoa):
    return goi_sp(
        "sp_ThemMonHoc", ma_mon, ten_mon, so_tin_chi, ty_le_qua_trinh, ma_khoa
    )


def sua_mon_hoc(ma_mon, ten_mon, so_tin_chi, ty_le_qua_trinh, ma_khoa):
    return goi_sp(
        "sp_SuaMonHoc", ma_mon, ten_mon, so_tin_chi, ty_le_qua_trinh, ma_khoa
    )


def xoa_mon_hoc(ma_mon):
    return goi_sp("sp_XoaMonHoc", ma_mon)


def them_lop_hoc_phan(ma_lop, ma_mon, ma_hk, ma_gv, nhom, si_so_toi_da):
    return goi_sp(
        "sp_ThemLopHocPhan", ma_lop, ma_mon, ma_hk, ma_gv, nhom, si_so_toi_da
    )


def sua_lop_hoc_phan(ma_lop, ma_mon, ma_hk, ma_gv, nhom, si_so_toi_da):
    return goi_sp(
        "sp_SuaLopHocPhan", ma_lop, ma_mon, ma_hk, ma_gv, nhom, si_so_toi_da
    )


def xoa_lop_hoc_phan(ma_lop):
    return goi_sp("sp_XoaLopHocPhan", ma_lop)


def them_lich_hoc(ma_lop, ma_phong, thu, tiet_bat_dau, so_tiet):
    return goi_sp(
        "sp_ThemLichHoc", ma_lop, ma_phong, thu, tiet_bat_dau, so_tiet
    )


def sua_lich_hoc(ma_lich, ma_lop, ma_phong, thu, tiet_bat_dau, so_tiet):
    return goi_sp(
        "sp_SuaLichHoc", ma_lich, ma_lop, ma_phong, thu, tiet_bat_dau, so_tiet
    )


def xoa_lich_hoc(ma_lich):
    return goi_sp("sp_XoaLichHoc", ma_lich)