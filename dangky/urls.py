from django.urls import path

from . import views

urlpatterns = [
    path("", views.trang_dang_ky, name="trang_dang_ky"),
    path("dang-ky/", views.dang_ky, name="dang_ky"),
    path("huy/", views.huy, name="huy"),
]
