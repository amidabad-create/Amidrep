"""سطل بازیافت (حذف شده‌ها): حذف هر آیتم ابتدا به «حذف شده‌ها» منتقل می‌شود و فقط از همین بخش
با تأیید دهیار برای همیشه پاک می‌شود (همراه با پیوست‌ها).

هر رکورد سطل: {'id', 'key' (فهرست اصلی مثل H/PS/PY...), 'ref' (شناسه رکورد), 'label' (نام بخش),
'title' (عنوان قابل نمایش), 'date', 'time', 'by', 'data' (کل رکورد اصلی برای بازگرداندن)}.
"""
from . import jalali as J
from .ids import new_id

BIN = 'BIN'

# نام فارسی هر فهرست داده برای نمایش در سطل
LIST_LABELS = {'L': 'نامه', 'S': 'جلسه شورا', 'P': 'پرونده پروانه', 'R': 'درخواست شورا', 'E': 'مهندس',
               'H': 'ساکن (بانک اهالی)', 'T': 'گردش تنخواه', 'A': 'مال / تأسیسات', 'AM': 'امانت',
               'PR': 'ملک', 'FN': 'سند مالی', 'PJ': 'پروژه', 'CP': 'درخواست / شکایت', 'CT': 'قرارداد',
               'OR': 'دستگاه / سازمان', 'CU': 'برنامه فرهنگی', 'WF': 'ارجاع', 'TD': 'برنامه و یادآور',
               'PS': 'پرسنل', 'PY': 'فیش حقوق', 'BS': 'ردیف صورتحساب بانک', 'HH': 'خانوار',
               'DL': 'اقدام روزانه', 'PL': 'برنامه سال آتی', 'MF': 'مفاصاحساب'}


def items(db):
    return list(reversed(db.get(BIN) or []))


def move(db, list_key, record, title='', by=''):
    """رکورد را به سطل منتقل می‌کند (قبل از حذف از فهرست اصلی). شناسه‌ی سطل را برمی‌گرداند."""
    import datetime
    db.setdefault(BIN, []).append({'id': new_id(), 'key': str(list_key), 'ref': record.get('id'),
                                   'label': LIST_LABELS.get(str(list_key), str(list_key)),
                                   'title': str(title or ''), 'date': J.today(),
                                   'time': datetime.datetime.now().strftime('%H:%M'), 'by': by or '',
                                   'data': record})
    return record.get('id')


def find(db, bin_id):
    return next((x for x in db.get(BIN) or [] if str(x.get('id')) == str(bin_id)), None)


def restore(db, bin_id):
    """بازگرداندن رکورد به فهرست اصلی. (درست/پیام خطا) برمی‌گرداند."""
    from .dbmodel import find as db_find
    b = find(db, bin_id)
    if not b:
        return False, 'این مورد دیگر در سطل نیست.'
    key = str(b.get('key'))
    if not isinstance(db.get(key), list):
        db[key] = []
    data = b.get('data') or {}
    if db_find(db.get(key), data.get('id')) is not None:
        return False, 'رکوردی با همین شناسه در بخش اصلی وجود دارد؛ امکان بازگرداندن نیست.'
    db[key].append(data)
    db[BIN] = [x for x in db[BIN] if str(x.get('id')) != str(bin_id)]
    return True, 'به بخش اصلی بازگردانده شد.'


def purge(db, bin_id):
    """حذف قطعی از سطل؛ شناسه‌ی پیوست‌ها برای پاک کردن فایل‌ها برمی‌گردد."""
    b = find(db, bin_id)
    if not b:
        return [], False
    atts = (b.get('data') or {}).get('atts') or []
    db[BIN] = [x for x in db[BIN] if str(x.get('id')) != str(bin_id)]
    return [a.get('id') for a in atts if a.get('id')], True


def clear_all(db):
    """تخلیه‌ی کامل سطل (با تأیید دهیار)؛ شناسه‌ی همه‌ی پیوست‌ها را برمی‌گرداند."""
    out = []
    for b in db.get(BIN) or []:
        for a in (b.get('data') or {}).get('atts') or []:
            if a.get('id'):
                out.append(a['id'])
    db[BIN] = []
    return out


def move_schema(db, schema, record, title, by=''):
    """منتقل‌کردن رکورد یک ماژول طرح‌واره‌ای به سطل با عنوان استاندارد آن."""
    return move(db, schema.key, record, title, by)


def move_resident(db, resident, by=''):
    from .residents import full_name
    return move(db, 'H', resident, full_name(resident) or 'بدون نام', by)
