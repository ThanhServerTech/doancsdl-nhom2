from django.urls import path

from . import views

urlpatterns = [
    path("", views.trang_dang_ky, name="trang_dang_ky"),
    path("dang-ky/", views.dang_ky, name="dang_ky"),
    path("huy/", views.huy, name="huy"),
    path("sinh-vien/them/", views.sinh_vien_them, name="sinh_vien_them"),
    path("sinh-vien/sua/", views.sinh_vien_sua, name="sinh_vien_sua"),
    path("sinh-vien/xoa/", views.sinh_vien_xoa, name="sinh_vien_xoa"),
]