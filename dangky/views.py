"""Luồng mẫu hoàn chỉnh: giao diện -> view -> Stored Procedure -> thông báo.

KHUNG MẪU của TV1. Còn thiếu (đã giao):
  - TV4: đăng nhập thật bằng bảng TAIKHOAN (hiện chọn mã SV bằng ô nhập để demo), CRUD danh mục,
         trang nhập điểm cho giảng viên, gọi các SP của TV3.
  - TV5: giao diện đẹp hơn, trang thời khóa biểu / bảng điểm / thống kê (đọc từ VIEW của TV5).
"""
from django.contrib import messages
from django.db import connection
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from . import db
from .models import Dangky, Lophocphan


def _hoc_ky_dang_mo():
    """Mã học kỳ đang trong thời gian đăng ký (lấy học kỳ mới nhất nếu có nhiều)."""
    with connection.cursor() as cur:
        cur.execute("SELECT MaHK FROM HOCKY WHERE NOW() BETWEEN NgayBatDauDK AND NgayKetThucDK "
                    "ORDER BY NgayBatDauDK DESC LIMIT 1")
        row = cur.fetchone()
    return row[0] if row else None


def trang_dang_ky(request):
    ma_sv = request.GET.get("ma_sv", "").strip()
    ma_hk = _hoc_ky_dang_mo()
    cac_lop = (Lophocphan.objects.filter(mahk=ma_hk).select_related("mamon", "magv").order_by("malop")
               if ma_hk else [])
    da_dang_ky = []
    if ma_sv and ma_hk:
        da_dang_ky = list(Dangky.objects.filter(masv=ma_sv, malop__mahk=ma_hk)
                          .values_list("malop_id", flat=True))
    return render(request, "dangky/trang_dang_ky.html", {
        "ma_sv": ma_sv, "ma_hk": ma_hk, "cac_lop": cac_lop, "da_dang_ky": set(da_dang_ky),
    })


def _xu_ly(request, ham_sp):
    ma_sv = request.POST.get("ma_sv", "").strip()
    ma_lop = request.POST.get("ma_lop", "").strip()
    kq = ham_sp(ma_sv, ma_lop)
    (messages.success if kq.thanh_cong else messages.error)(request, kq.thong_bao)
    return redirect(f"/?ma_sv={ma_sv}")


@require_POST
def dang_ky(request):
    return _xu_ly(request, db.dang_ky_hoc_phan)


@require_POST
def huy(request):
    return _xu_ly(request, db.huy_dang_ky)
@require_POST
def sinh_vien_them(request):
    kq = db.them_sinh_vien(
        request.POST.get("ma_sv", "").strip(),
        request.POST.get("ho_ten", "").strip(),
        request.POST.get("ngay_sinh", "").strip() or None,
        request.POST.get("gioi_tinh", "").strip() or None,
        request.POST.get("email", "").strip() or None,
        request.POST.get("nam_nhap_hoc", "").strip() or None,
        request.POST.get("ma_khoa", "").strip() or None,
    )
    (messages.success if kq.thanh_cong else messages.error)(request, kq.thong_bao)
    return redirect("trang_dang_ky")


@require_POST
def sinh_vien_sua(request):
    kq = db.sua_sinh_vien(
        request.POST.get("ma_sv", "").strip(),
        request.POST.get("ho_ten", "").strip(),
        request.POST.get("ngay_sinh", "").strip() or None,
        request.POST.get("gioi_tinh", "").strip() or None,
        request.POST.get("email", "").strip() or None,
        request.POST.get("nam_nhap_hoc", "").strip() or None,
        request.POST.get("ma_khoa", "").strip() or None,
    )
    (messages.success if kq.thanh_cong else messages.error)(request, kq.thong_bao)
    return redirect("trang_dang_ky")


@require_POST
def sinh_vien_xoa(request):
    ma_sv = request.POST.get("ma_sv", "").strip()
    kq = db.xoa_sinh_vien(ma_sv)
    (messages.success if kq.thanh_cong else messages.error)(request, kq.thong_bao)
    return redirect("trang_dang_ky")