"""تعرفه خدمات دهیاری (ماده ۲۱): حفاری، حمل نخاله، کارکرد ماشین‌آلات و ...

تعرفه‌ها در تنظیمات ← تعرفه خدمات تعریف می‌شوند و در بخش «خدمات و کارکرد ماشین‌آلات»
هنگام ثبت خدمت جدید، بها و واحد از تعرفه انتخاب‌شده خودکار می‌آید.
"""
from .ids import new_id
from .textutil import en, num

DEFAULTS = [
    ('حفاری و خاک‌برداری', 'مترمکعب'),
    ('حمل نخاله و مصالح', 'سرویس'),
    ('کارکرد بیل مکانیکی', 'ساعت'),
    ('کارکرد لودر', 'ساعت'),
    ('کارکرد کامیون / تریلی', 'ساعت'),
    ('آبیاری و آب‌رسانی فضای سبز', 'مترمربع'),
    ('جمع‌آوری و حمل زباله و نخاله', 'سرویس'),
    ('سرویس و نگهداری روشنایی', 'مورد'),
    ('اجاره تجهیزات و ماشین‌آلات', 'روز'),
    ('سایر خدمات', 'سرویس'),
]


def items(db):
    out = (db.get('cfg') or {}).get('tariffs') or []
    if not out and isinstance(db.get('cfg'), dict):
        # ماده ۱۲ اصلاحات ۷٫۹: تنظیمات نسخه‌های قبلی، تعرفه‌ها را در cfg['cfg'] می‌نوشت؛
        # همین باعث «ذخیره نشدن تعرفه‌ها» می‌شد. در اولین خواندن به جای درست منتقل می‌شود.
        nested = ((db['cfg'].get('cfg') or {}).get('tariffs') or [])
        if nested:
            db.setdefault('cfg', {})['tariffs'] = nested
            db['cfg'].pop('cfg', None)
            out = nested
    return out if isinstance(out, list) else []


def save(db, rows):
    clean = []
    for r in rows or []:
        name = str(r.get('name') or '').strip()
        if not name:
            continue
        clean.append({'id': r.get('id') or new_id(), 'name': name, 'unit': str(r.get('unit') or '').strip(),
                      'price': num(r.get('price'))})
    db.setdefault('cfg', {})['tariffs'] = clean


def ensure_defaults(db):
    """اگر تعرفه‌ای تعریف نشده باشد، فهرست نمونه ساخته می‌شود. True یعنی db تغییر کرد."""
    if items(db):
        return False
    save(db, [{'name': n, 'unit': u, 'price': 0} for n, u in DEFAULTS])
    return True


def names(db):
    return [x.get('name') for x in items(db) if x.get('name')]


def get(db, name):
    t = str(name or '').strip()
    return next((x for x in items(db) if x.get('name') == t), None)


def price_of(db, name):
    x = get(db, name)
    return num(x.get('price')) if x else 0.0


def unit_of(db, name):
    x = get(db, name)
    return (x.get('unit') if x else '') or ''
