"""شناسه‌ی یکتا برای رکوردها و ترمیم شناسه‌های تکراری.

ریشه‌ی خطای «بازشدن فرد اشتباه در بانک اهالی» شناسه‌های تکراری بود: شناسه‌ها از زمان (میلی‌ثانیه)
به‌همراه یک عدد تصادفی ساخته می‌شدند و هنگام ورود گروهی از Excel چند ردیف شناسه‌ی یکسان می‌گرفتند.
جست‌وجو بر اساس شناسه همیشه «اولین» رکورد را برمی‌گرداند؛ پس فرد دیگری باز می‌شد.
"""
import threading
import time

_lock = threading.Lock()
_last = 0


def new_id():
    """شناسه‌ی صعودی و یکتا در همین برنامه (هم‌اندازه‌ی شناسه‌های قدیمی: میلی‌ثانیه)."""
    global _last
    with _lock:
        n = int(time.time() * 1000)
        if n <= _last:
            n = _last + 1
        _last = n
        return n


def reserve(items):
    """مطمئن می‌شود شناسه‌های بعدی از بزرگ‌ترین شناسه‌ی موجود بزرگ‌تر باشند."""
    global _last
    top = 0
    for x in items or []:
        try:
            top = max(top, int(x.get('id')))
        except (TypeError, ValueError):
            pass
    with _lock:
        _last = max(_last, top)


def dedupe_ids(items):
    """رکوردهایی را که شناسه‌شان خالی یا تکراری است شناسه‌ی تازه می‌دهد (اولین رکورد حفظ می‌شود).
    تعداد رکوردهای اصلاح‌شده را برمی‌گرداند."""
    reserve(items)
    seen, fixed = set(), 0
    for x in items or []:
        key = str(x.get('id')) if x.get('id') not in (None, '') else None
        if key is None or key in seen:
            x['id'] = new_id()
            key = str(x['id'])
            fixed += 1
        seen.add(key)
    return fixed
