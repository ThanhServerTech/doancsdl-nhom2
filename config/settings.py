"""Cấu hình Django cho đồ án CSDL - Hệ thống đăng ký học phần (DT04)."""
import os
from pathlib import Path

import pymysql

from .env import db_config, load_env

# Dùng PyMySQL thay cho mysqlclient: cài được trên mọi máy (Windows không cần trình biên dịch C).
# Django yêu cầu mysqlclient >= 1.4.3 nên phải "giả" số phiên bản.
pymysql.version_info = (2, 2, 1, "final", 0)
pymysql.install_as_MySQLdb()

load_env()
BASE_DIR = Path(__file__).resolve().parent.parent

# Phiên đăng nhập là cookie ký bằng khóa này: khi triển khai thật phải đặt DJANGO_SECRET_KEY trong .env.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "doi-khoa-nay-khi-trien-khai-that")   # mặc định chỉ để demo cục bộ
DEBUG = True
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "dangky",
]

MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]

ROOT_URLCONF = "config.urls"

# Django KHÔNG tạo bảng: lưu phiên đăng nhập trong cookie có chữ ký thay vì bảng django_session.
SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.messages.context_processors.messages",
    ]},
}]

_db = db_config()
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": _db["database"],
        "USER": _db["user"],
        "PASSWORD": _db["password"],
        "HOST": _db["host"],
        "PORT": str(_db["port"]),
        "OPTIONS": {"charset": "utf8mb4"},
        "TEST": {"MIRROR": "default"},
    }
}

LANGUAGE_CODE = "vi"
TIME_ZONE = "Asia/Ho_Chi_Minh"
USE_TZ = False          # cột DATETIME trong CSDL là giờ địa phương, không có múi giờ
DEFAULT_AUTO_FIELD = "django.db.models.AutoField"
STATIC_URL = "static/"
