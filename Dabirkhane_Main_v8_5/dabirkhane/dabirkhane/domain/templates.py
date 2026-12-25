# -*- coding: utf-8 -*-
"""مدیریت مرکزی قالب‌های Word و پیش‌فرض هر فرم — نسخه ۸٫۲ (بازخورد ۱۱).

قبلاً برای هر فرم یک متغیر در «تنظیمات» وجود داشت (قالب نامه‌ها، صورتجلسه، فیش، سربرگ پروانه)؛
حالا همه‌ی قالب‌ها در بخش «نمونه‌ها» مدیریت می‌شوند: چند قالب برای هر فرم قابل بارگذاری است و
یک قالب پیش‌فرض انتخاب می‌شود. کلیدهای قدیمی تنظیمات (dtd، dtm، dts، lhd) به‌عنوان پیش‌فرض اولیه
پذیرفته می‌شوند تا تنظیمات کاربران فعلی از بین نرود.
"""
from .dbmodel import find

CATS = [('letter', 'نامه'), ('permit', 'پروانه ساخت'), ('minutes', 'صورتجلسه شورا'), ('slip', 'فیش حقوقی'),
        ('lhead', 'سربرگ فرم‌های پروانه'), ('leave', 'فرم مرخصی'), ('mission', 'فرم ماموریت'),
        ('incident', 'گزارش حادثه'), ('crisis_team', 'فهرست هسته بحران')]
CAT_LABEL = dict(CATS)
# کلیدهای قدیمی تنظیمات که قبلاً پیش‌فرض هر دسته را نگه می‌داشتند
LEGACY_KEY = {'letter': 'dtd', 'minutes': 'dtm', 'slip': 'dts', 'lhead': 'lhd'}
INTERNAL = '-'           # انتخاب صریح «قالب داخلی برنامه» (بدون قالب Word)


def _find_tpl(db, tid):
    return find(db.get('dt') or [], tid)


def default_tpl(db, cat):
    """شناسه قالب Word پیش‌فرض این دسته یا '' (یعنی قالب داخلی برنامه به کار می‌رود)."""
    cfg = db.get('cfg') or {}
    d = cfg.get('tpl_default') or {}
    tid = str(d.get(cat) or '')
    if tid == INTERNAL:
        return ''
    if tid and _find_tpl(db, tid):
        return tid
    lk = str(cfg.get(LEGACY_KEY.get(cat, '') or '') or '')
    if lk and str(lk) not in ('', 'none', '0') and _find_tpl(db, lk):
        return lk
    cands = [t for t in db.get('dt') or [] if t.get('cat') == cat]
    return str(cands[0]['id']) if cands else ''


def set_default(db, cat, tid):
    """تعیین قالب پیش‌فرض یک دسته؛ '' = خودکار (اولین قالب دسته)، '-' = قالب داخلی برنامه."""
    cfg = db.setdefault('cfg', {})
    d = cfg.setdefault('tpl_default', {})
    d[cat] = str(tid or '')
    return d[cat]


def default_label(db, cat):
    """عنوان نمایشی پیش‌فرض فعلی برای فهرست‌ها و دکمه‌ها."""
    tid = default_tpl(db, cat)
    for t in db.get('dt') or []:
        if str(t.get('id')) == str(tid):
            return str(t.get('n') or '')
    return 'قالب داخلی برنامه'
