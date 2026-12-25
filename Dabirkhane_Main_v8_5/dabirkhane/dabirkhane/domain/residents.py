"""بانک اطلاعات اهالی: جستجو، ساخت، ادغام و ورود از Excel/CSV."""
from .dbmodel import find  # noqa: F401
from .ids import new_id, reserve
from .textutil import en, norm_key

FIELDS = [('nid', 'شماره ملی'), ('name', 'نام'), ('family', 'نام خانوادگی'), ('father', 'نام پدر'),
          ('birth', 'تاریخ تولد'), ('mobile', 'شماره همراه'), ('postal', 'کد پستی'),
          ('household_no', 'شماره خانوار'), ('relation', 'نسبت با سرپرست'), ('gender', 'جنسیت'),
          ('edu', 'تحصیلات')]

EDU_CHOICES = ['زیر دیپلم', 'دیپلم', 'فوق دیپلم', 'لیسانس', 'فوق لیسانس', 'دکتری و بالاتر']


def full_name(r):
    return r.get('fullName') or ' '.join(x for x in (r.get('name'), r.get('family')) if x).strip()


def find_resident(db, value):
    q = norm_key(value)
    if not q:
        return None
    for r in db['H']:
        if norm_key(r.get('nid')) == q or norm_key(full_name(r)) == q:
            return r
    return None


def find_all(db, value):
    """همه‌ی افراد مطابق نام/کد ملی (برای تفکیک افراد دارای تشابه اسمی)."""
    q = norm_key(value)
    if not q:
        return []
    return [r for r in db['H'] if norm_key(r.get('nid')) == q or norm_key(full_name(r)) == q]


def find_by_id(db, id_):
    """ساکن را فقط با شناسه‌ی یکتا پیدا می‌کند."""
    sid = str(id_)
    return next((r for r in db['H'] if str(r.get('id')) == sid), None)


def search(db, text):
    q = norm_key(text)
    out = [r for r in db['H'] if not q or q in norm_key(' '.join(
        str(x or '') for x in (r.get('nid'), full_name(r), r.get('father'), r.get('mobile'), r.get('postal'), r.get('household_no'), r.get('edu'), r.get('address'))))]
    return list(reversed(out))


def make(nid='', name='', family='', father='', birth='', mobile='', postal='', address='', household_no='', relation='', gender='', edu='', id_=None):
    name, family = name.strip(), family.strip()
    return {'id': id_ or new_id(), 'nid': en(nid).strip(), 'name': name, 'family': family,
            'fullName': ' '.join(x for x in (name, family) if x), 'father': father.strip(),
            'birth': en(birth).strip(), 'mobile': en(mobile).strip(), 'postal': en(postal).strip(),
            'household_no': en(household_no).strip(), 'relation': relation.strip(), 'gender': gender.strip(),
            'edu': str(edu or '').strip(), 'address': address.strip()}


def from_values(v):
    """ساخت ساکن از مقادیر فرم پروانه/نامه (residentObjFromPermit)."""
    full = str(v.get('نام مالک') or v.get('نام متقاضی') or '').strip()
    parts = full.split()
    return {'nid': en(v.get('کد ملی') or ''), 'fullName': full, 'name': parts[0] if parts else '',
            'family': ' '.join(parts[1:]), 'father': v.get('نام پدر') or '', 'birth': v.get('تاریخ تولد') or '',
            'mobile': v.get('شماره همراه') or v.get('شماره موبایل') or v.get('تلفن همراه') or '',
            'postal': v.get('کد پستی') or '', 'household_no': v.get('شماره خانوار') or '', 'relation': v.get('نسبت با سرپرست') or '',
            'gender': v.get('جنسیت') or '', 'edu': v.get('تحصیلات') or '', 'address': v.get('نشانی') or v.get('نشانی مالک') or ''}


def to_values(r):
    """کلیدهای فرم که با مشخصات ساکن پر می‌شوند (fillLetterResident / residentToPermit)."""
    fn = full_name(r)
    return {'نام مالک': fn, 'نام متقاضی': fn, 'نام ساکن': fn, 'نام': r.get('name') or '',
            'نام خانوادگی': r.get('family') or '', 'نام پدر': r.get('father') or '', 'کد ملی': r.get('nid') or '',
            'شماره ملی': r.get('nid') or '', 'تاریخ تولد': r.get('birth') or '', 'شماره همراه': r.get('mobile') or '',
            'شماره موبایل': r.get('mobile') or '', 'تلفن همراه': r.get('mobile') or '',
            'کد پستی': r.get('postal') or '', 'شماره خانوار': r.get('household_no') or '', 'نسبت با سرپرست': r.get('relation') or '',
            'جنسیت': r.get('gender') or '', 'عنوان شخص': ('آقای' if r.get('gender') == 'مرد' else 'خانم' if r.get('gender') == 'زن' else ''),
            'نام با عنوان': ((('آقای ' if r.get('gender') == 'مرد' else 'خانم ' if r.get('gender') == 'زن' else '') + fn).strip()),
            'نشانی': r.get('address') or '', 'نشانی مالک': r.get('address') or ''}


def upsert(db, r):
    """اگر ساکن با همین کد ملی/نام هست به‌روزرسانی، وگرنه اضافه می‌کند. (obj, created) برمی‌گرداند."""
    old = None
    if r.get('nid'):
        old = next((x for x in db['H'] if norm_key(x.get('nid')) == norm_key(r['nid'])), None)
    if not old and full_name(r):
        old = next((x for x in db['H'] if norm_key(full_name(x)) == norm_key(full_name(r))), None)
    if old:
        for k, v in r.items():
            if v and k != 'id':
                old[k] = v
        return old, False
    r = dict(r)
    r['id'] = r.get('id') or new_id()
    db['H'].append(r)
    return r, True


def import_rows(db, rows):
    """ورود ردیف‌های خوانده‌شده از Excel. (جدید، به‌روزرسانی) برمی‌گرداند."""
    created = updated = 0
    reserve(db['H'])
    by_nid = {norm_key(a.get('nid')): a for a in db['H'] if norm_key(a.get('nid'))}
    for x in rows:
        key = norm_key(x.get('nid'))
        r = by_nid.get(key) if key else None
        if not r:
            r = {'id': new_id()}
            db['H'].append(r)
            created += 1
            if key:
                by_nid[key] = r
        else:
            updated += 1
        for k in ('nid', 'name', 'family', 'father', 'birth', 'mobile', 'postal', 'household_no', 'relation', 'gender', 'edu', 'address'):
            r[k] = x.get(k) or r.get(k) or ''
        r['fullName'] = ' '.join(a for a in (r['name'], r['family']) if a) or r.get('fullName') or ''
    return created, updated


def delete(db, id_, by=''):
    """حذف ساکن = انتقال به «حذف شده‌ها»؛ حذف قطعی فقط از سطل بازیافت."""
    from . import recycle as RB
    r = find_by_id(db, id_)
    if r is not None:
        RB.move_resident(db, r, by)
    db['H'] = [x for x in db['H'] if str(x.get('id')) != str(id_)]


def duplicate_nid(db, nid, except_id=None):
    if not nid:
        return None
    return next((x for x in db['H'] if str(x.get('id')) != str(except_id) and norm_key(x.get('nid')) == norm_key(nid)), None)
