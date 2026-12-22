"""Cầu nối gọi Stored Procedure của CSDL. TV4 viết thêm hàm cho các SP khác theo đúng mẫu này.

Mẫu: mọi SP nghiệp vụ trả kết quả qua 2 tham số OUT (p_KetQua, p_ThongBao).
Ứng dụng KHÔNG tự kiểm tra quy tắc nghiệp vụ - chỉ chuyển dữ liệu và hiển thị thông báo của CSDL.
"""
from dataclasses import dataclass

from django.db import connection


@dataclass
class KetQua:
    thanh_cong: bool
    thong_bao: str


def goi_sp(ten_sp, *tham_so):
    """Gọi `CALL ten_sp(<tham_so>, @kq, @tb)` rồi đọc 2 biến OUT."""
    dau_cham = ", ".join(["%s"] * len(tham_so))
    sep = ", " if tham_so else ""
    with connection.cursor() as cur:
        cur.execute(f"CALL {ten_sp}({dau_cham}{sep}@kq, @tb)", tham_so)
        cur.execute("SELECT @kq, @tb")
        kq, tb = cur.fetchone()
    return KetQua(thanh_cong=(kq == 1), thong_bao=tb or "")


def dang_ky_hoc_phan(ma_sv, ma_lop):
    return goi_sp("sp_DangKyHocPhan", ma_sv, ma_lop)


def huy_dang_ky(ma_sv, ma_lop):
    return goi_sp("sp_HuyDangKy", ma_sv, ma_lop)

# TODO(TV4): sp_ThemSinhVien, sp_NhapDiem... (xem 05_procedures_crud.sql của TV3)
# TODO(TV4/TV5): đọc VIEW (vw_LopConCho, vw_ThoiKhoaBieuSV...) bằng connection.cursor().execute("SELECT ...")
def _goi_sp_khong_out(ten_sp, *tham_so):
    dau_cham = ", ".join(["%s"] * len(tham_so))
    with connection.cursor() as cur:
        cur.execute(f"CALL {ten_sp}({dau_cham})", tham_so)
    return KetQua(thanh_cong=True, thong_bao="OK")


def them_sinh_vien(ma_sv, ho_ten, ngay_sinh, gioi_tinh, email, nam_nhap_hoc):
    return _goi_sp_khong_out(
        "sp_ThemSinhVien", ma_sv, ho_ten, ngay_sinh, gioi_tinh, email, nam_nhap_hoc
    )


def sua_sinh_vien(ma_sv, ho_ten, ngay_sinh, gioi_tinh, email, nam_nhap_hoc):
    return _goi_sp_khong_out(
        "sp_SuaSinhVien", ma_sv, ho_ten, ngay_sinh, gioi_tinh, email, nam_nhap_hoc
    )


def xoa_sinh_vien(ma_sv):
    return goi_sp("sp_XoaSinhVien", ma_sv)


def doc_view(ten_view, where_sql="", params=()):
    sql = f"SELECT * FROM {ten_view}"
    if where_sql:
        sql += f" WHERE {where_sql}"
    with connection.cursor() as cur:
        cur.execute(sql, params)
        cols = [col[0] for col in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]