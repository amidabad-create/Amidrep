# -*- coding: utf-8 -*-
"""لوگوی دهیاری (ماده ۱۵ اصلاحات ۸٫۰): بارگذاری یک‌بار در تنظیمات و استفاده در همه‌جا —
هدر وب، هدر برنامه‌ی دسکتاپ، سربرگ خروجی‌های HTML و مارکر «لوگو» در فرم‌ها و قالب‌های Word.

* تصویر با سرویس فایل‌ها ذخیره می‌شود (cfg['logo_iid']).
* مارکر «لوگو»:
  - در قالب‌های Word: {{لوگو}} — هنگام پر کردن قالب، پاراگراف مارکر به تصویر لوگو تبدیل می‌شود.
  - در متن DSL فرم‌ها: @logo یا @logo[ارتفاع به سانتی‌متر] — هنگام ساخت Word به کادر تصویر تبدیل می‌شود.
  - در HTML: داده‌شودی تصویر (logo_data_uri).
"""
import base64
import os


def logo_iid(db):
    c = (db.get('cfg') or {}).get('logo_iid') if isinstance((db or {}).get('cfg'), dict) else ''
    return str(c or '').strip()


def set_logo(db, iid):
    db.setdefault('cfg', {})['logo_iid'] = str(iid or '').strip()


def logo_path(db):
    """مسیر فایل لوگوی بارگذاری‌شده؛ '' اگر ثبت نشده باشد."""
    iid = logo_iid(db)
    if not iid:
        return ''
    from ..services.files import image_path
    try:
        p = image_path(iid)
        return p if os.path.exists(p) else ''
    except (ValueError, OSError):
        return ''


def logo_bytes(db):
    p = logo_path(db)
    if not p:
        return None
    try:
        with open(p, 'rb') as f:
            return f.read()
    except OSError:
        return None


def logo_data_uri(db, fallback_svg_name=''):
    """داده‌شودی لوگو برای HTML؛ اگر لوگو ثبت نشده باشد '' (تماس‌گیرنده جایگزین می‌گذارد)."""
    data = logo_bytes(db)
    if not data:
        return ''
    return 'data:image/jpeg;base64,' + base64.b64encode(data).decode('ascii')


def header_uri(db, org_name=''):
    """تصویر سربرگ HTML: لوگوی بارگذاری‌شده، وگرنه آرم رسمی پیش‌فرض (emblem_uri)."""
    uri = logo_data_uri(db)
    if uri:
        return uri
    from .fish_tpl import emblem_uri
    return emblem_uri(org_name or '')


def sketch_line(db, height_cm=7.0, width_cm=10.6):
    """خط @sketch معادل لوگو برای موتور DSL فرم‌ها؛ '' اگر لوگو ثبت نشده."""
    iid = logo_iid(db)
    if not iid:
        return ''
    return '@sketch[%s,%d,%s]' % (iid, int(height_cm * 567), width_cm)
