"""دسته‌بندی فیلدهای فرم پروانه برای نمایش مرتب (ابعاد زمین، مختصات، مساحت‌ها، ...) + چیدمان سطری.

نسخه ۷٫۷ (ماده ۱۷): قواعد «یک سطر» خواسته‌شده‌ی کاربر برای فرم‌های مشخص + عرض باریک برای
فیلد «طول» (سه‌رقم) و کادر مرحله ساخت.
"""
import re

from .variables import COORD_RE, COORD_POINTS, DIR_RE, DIRS

GROUPS = [('ren1', 'تمدید نوبت اول', 'calendar'), ('ren2', 'تمدید نوبت دوم', 'calendar'),
          ('property', 'مشخصات ملک', 'pin'), ('dims', 'ابعاد زمین', 'ruler'), ('coords', 'مختصات زمین', 'compass'),
          ('area', 'مساحت و تراکم', 'layers'), ('building', 'مشخصات ساختمان', 'home'),
          ('fees', 'فیش‌ها و عوارض', 'card'), ('dates', 'تاریخ‌ها و شماره‌ها', 'calendar'),
          ('other', 'سایر اطلاعات', 'list')]
_TITLE = {k: (t, i) for k, t, i in GROUPS}

# سطرهای اجباری: اگر همه‌ی این فیلدها در یک فرم باشند، همه در یک ردیف نمایش داده می‌شوند (ماده ۱۷)
FORCED_ROWS = [
    # فرم ۱/۴: مساحت، تاریخ‌ها و شماره‌ها در یک ردیف؛ پلاک ثبتی بدون ستاره در همان ردیف
    ('مساحت زمین', 'پلاک ثبتی', 'شماره ثبت', 'تاریخ'),
    ('مساحت زمین', 'پلاک ثبتی', 'شماره ثبت'),
    ('مساحت زمین', 'پلاک ثبتی'),
    # فرم ۴: زیربنا، تاریخ و شماره تعهدنامه و تعداد طبقات در یک سطر
    ('زیربنا', 'شماره تعهدنامه', 'تاریخ تعهدنامه', 'تعداد طبقات'),
    # اصلاحات و تغییرات: تاریخ انجام تغییرات، شرح تغییرات و ملاحظات در یک سطر
    ('تاریخ انجام تغییرات', 'شرح تغییرات', 'ملاحظات تغییرات'),
    # گواهی عدم خلاف: تاریخ‌ها، شماره‌ها و ملاحظات در یک سطر
    ('تاریخ گواهی عدم خلاف', 'تاریخ گزارش ناظر عدم خلاف', 'شماره ثبت گزارش ناظر', 'شماره گواهی عدم خلاف', 'ملاحظات عدم خلاف'),
    ('تاریخ گواهی عدم خلاف', 'تاریخ گزارش ناظر عدم خلاف', 'شماره ثبت گزارش ناظر', 'شماره گواهی عدم خلاف'),
    # گواهی پایان ساخت: تاریخ گزارش ناظر، شماره برگ تایید ناظر و ملاحظات در یک سطر
    ('تاریخ گزارش نهایی ناظر', 'شماره برگ تایید ناظر', 'ملاحظات پایان ساخت'),
    # فرم ۸ و ۱۳: تاریخ و شماره نامه وارده کنار هم
    ('تاریخ شروع', 'شماره برگه تعهد نظارت'),
    ('تاریخ پایان عملیات', 'شماره رای'),
]

# فیلدهای با عرض باریک (سه‌رقم یا کم)
NARROW_FIELDS = {'طول شمال': 70, 'طول جنوب': 70, 'طول شرق': 70, 'طول غرب': 70, 'مرحله ساخت': 150}


def classify(n):
    if re.search(r'تمدید\s*[1۱]$', n):
        return 'ren1'
    if re.search(r'تمدید\s*[2۲]$', n):
        return 'ren2'
    if DIR_RE.match(n):
        return 'dims'
    if COORD_RE.match(n):
        return 'coords'
    if re.search('پلاک|نشانی|خیابان|کوچه|کد پستی', n):
        return 'property'
    if re.search('فیش|عوارض|بیمه|پذیره|واریز|بانک|مبلغ', n):
        return 'fees'
    if re.search('تاریخ|مدت|شماره درخواست|شماره ثبت|شماره پروانه|شماره نامه|پیوست', n):
        return 'dates'
    if re.search('مساحت|درصد|تراکم|اشغال|زیربنا|سطح|عرصه|اعیان', n):
        return 'area'
    if re.search('طبقه|واحد|کاربری|سازه|سقف|نما|مصالح|پارکینگ|ساختمان|ارتفاع|صرفه|زلزله|انباری', n):
        return 'building'
    if re.search('پلاک|نشانی|خیابان|کوچه|کد پستی|درخت|وضعیت|مرحله|سند|ثبتی|معبر|گذر|ملک|زمین|بلوک|قطعه|فرعی|اصلی|ناحیه', n):
        return 'property'
    return 'other'


def field_groups(names):
    """[{'key','title','icon','names'}] به ترتیب ثابت دسته‌ها؛ دسته‌های خالی حذف می‌شوند."""
    buckets = {k: [] for k, _, _ in GROUPS}
    for n in names:
        buckets[classify(n)].append(n)
    return [{'key': k, 'title': t, 'icon': i, 'names': buckets[k]} for k, t, i in GROUPS if buckets[k]]


def forced_rows(names):
    """سطرهای اجباری حاضر در این مجموعه فیلد (بزرگ‌ترین تطبیق اول)."""
    present = set(names)
    rows = []
    taken = set()
    for row in sorted(FORCED_ROWS, key=len, reverse=True):
        r = set(row)
        if r <= present and not (r & taken):
            rows.append([n for n in row if n in present])
            taken |= r
    return rows, [n for n in names if n not in taken]


def dims_matrix(names):
    """(سطرها=جهت‌ها، ستون‌ها=نوع ابعاد، نگاشت (جهت، نوع) → نام فیلد)."""
    cols, cell = [], {}
    for n in names:
        m = DIR_RE.match(n)
        if m:
            if m.group(1) not in cols:
                cols.append(m.group(1))
            cell[(m.group(2), m.group(1))] = n
    rows = [d for d in DIRS if any((d, c) in cell for c in cols)]
    return rows, cols, cell


def dims_matrix_transposed(names):
    """ابعاد افقی: سطرها = نوع (طول، حد، ابعاد سند، ابعاد موجود، ...) و ستون‌ها = جهت‌ها (شمال، جنوب، شرق، غرب) —
    یعنی ابعاد زمین همه در یک نگاه در یک ردیف افقی."""
    from .variables import DIR_KEYS
    cols, cell = [], {}
    for n in names:
        m = DIR_RE.match(n)
        if m:
            if m.group(2) not in cols:
                cols.append(m.group(2))
            cell[(m.group(1), m.group(2))] = n
    rows = [t for t in DIR_KEYS if any((t, c) in cell for c in cols)]
    return rows, cols, cell


def coords_matrix(names):
    cell, rows = {}, []
    for n in names:
        m = COORD_RE.match(n)
        if m:
            cell[(m.group(2), m.group(1))] = n
    rows = [p for p in COORD_POINTS if any((p, a) in cell for a in ('X', 'Y'))]
    return rows, ['X', 'Y'], cell
