from django.urls import path

from . import views, views_giao_dien as gd

urlpatterns = [
    path("", views.trang_dang_ky, name="trang_dang_ky"),
    path("dang-ky/", views.dang_ky, name="dang_ky"),
    path("huy/", views.huy, name="huy"),
    path("sinh-vien/them/", views.sinh_vien_them, name="sinh_vien_them"),
    path("sinh-vien/sua/", views.sinh_vien_sua, name="sinh_vien_sua"),
    path("sinh-vien/xoa/", views.sinh_vien_xoa, name="sinh_vien_xoa"),
    path("dang-nhap/", gd.dang_nhap, name="dang_nhap"),
    path("dang-xuat/", gd.dang_xuat, name="dang_xuat"),
    path("thoi-khoa-bieu/", gd.thoi_khoa_bieu, name="thoi_khoa_bieu"),
    path("lop-con-cho/", gd.lop_con_cho, name="lop_con_cho"),
    path("bang-diem/", gd.bang_diem, name="bang_diem"),
    path("thong-ke/", gd.thong_ke, name="thong_ke"),
    path("xep-hang/", gd.xep_hang, name="xep_hang"),
    path("nhap-diem/", gd.nhap_diem, name="nhap_diem"),
    path("nhap-diem/luu/", gd.nhap_diem_luu, name="nhap_diem_luu"),
    path("quan-tri/<str:loai>/", gd.quan_tri, name="quan_tri"),
    path("quan-tri/<str:loai>/luu/", gd.quan_tri_luu, name="quan_tri_luu"),
]