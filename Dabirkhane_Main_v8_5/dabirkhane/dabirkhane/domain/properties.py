"""بانک املاک: اتصال به پرونده‌ی پروانه، سوابق ملک و کروکی."""
from . import jalali as J
from .dbmodel import find
from .ids import new_id
from .records import full_name, link_title, owner_names, record_title, next_seq
from .residents import to_values
from .schemas import PROPERTIES
from .textutil import en, fa

# کلید فیلد ملک ← نام فیلد در پرونده‌ی پروانه
PERMIT_MAP = {'plak': 'پلاک ساختمانی', 'reg_plak': 'پلاک ثبتی', 'postal': 'کد پستی', 'street': 'خیابان', 'alley': 'کوچه',
              'area': 'مساحت زمین', 'address': 'نشانی ملک',
              'x1': 'X نقطه ۱', 'y1': 'Y نقطه ۱', 'x2': 'X نقطه ۲', 'y2': 'Y نقطه ۲', 'x3': 'X نقطه ۳', 'y3': 'Y نقطه ۳',
              'x4': 'X نقطه ۴', 'y4': 'Y نقطه ۴', 'xp': 'X نقطه موقعیت ملک', 'yp': 'Y نقطه موقعیت ملک'}


def apply_to_permit(p, db, prop, with_owner=True):
    """مشخصات ملک (و مالک اول) را در فیلدهای پرونده می‌نویسد؛ فقط فیلدهای دارای مقدار را عوض می‌کند."""
    vals = p.setdefault('vals', {})
    for k, name in PERMIT_MAP.items():
        v = str(prop.get(k) or '').strip()
        if v:
            vals[name] = fa(v) if k in ('area', 'plak', 'postal') else v
    if with_owner and prop.get('owners'):
        h = find(db.get('H'), prop['owners'][0].get('resident'))
        if h:
            for k, v in to_values(h).items():
                if v and k in ('نام مالک', 'نام پدر', 'کد ملی', 'تاریخ تولد', 'شماره همراه'):
                    vals[k] = v
                elif v and k in ('کد پستی', 'نشانی') and not vals.get(k):
                    vals[k] = v
    p['property_id'] = prop['id']
    return p


def from_permit(p, db):
    """از پرونده‌ی پروانه یک ملک می‌سازد یا ملک متصل را به‌روز می‌کند. (ملک، ساخته‌شد) را برمی‌گرداند."""
    vals = p.get('vals') or {}
    prop = find(db.get('PR'), p.get('property_id')) if p.get('property_id') else None
    created = prop is None
    if created:
        prop = {'id': new_id(), 'atts': [], 'owners': [], 'created': J.today(),
                'code': next_seq(db, *PROPERTIES.number)}
        for f in PROPERTIES.fields:
            prop.setdefault(f.key, f.default)
        db.setdefault('PR', []).append(prop)
    for k, name in PERMIT_MAP.items():
        v = str(vals.get(name) or '').strip()
        if v:
            prop[k] = en(v) if k in ('area', 'plak', 'postal', 'reg_plak') else v
    nid = en(str(vals.get('کد ملی') or '')).strip()
    owner = next((h for h in db.get('H') or [] if nid and en(str(h.get('nid') or '')) == nid), None)
    if owner and not any(str(o.get('resident')) == str(owner['id']) for o in prop['owners']):
        prop['owners'].append({'id': new_id(), 'resident': owner['id'], 'share': '', 'note': ''})
    p['property_id'] = prop['id']
    return prop, created


def history(db, pid):
    """سوابق یک ملک: [(نوع، عنوان، تاریخ، تب، شناسه)] از پرونده‌ها، شکایات، قراردادها و کروکی‌ها."""
    out = []
    for p in db.get('P') or []:
        if str(p.get('property_id')) == str(pid):
            v = p.get('vals') or {}
            out.append(('پرونده پروانه', ' '.join(x for x in (v.get('شماره پروانه'), v.get('نام مالک'), v.get('نوع پروانه')) if x) or 'پرونده',
                        v.get('تاریخ صدور پروانه') or '', 'permit', p.get('id')))
            if p.get('croq') or p.get('croq1'):
                out.append(('کروکی', 'کروکی ثبت‌شده در پرونده', '', 'permit', p.get('id')))
    for key, label, tab in (('CP', 'درخواست / شکایت', 'complaints'), ('CT', 'قرارداد', 'contracts')):
        from .schemas import SCHEMAS
        for r in db.get(key) or []:
            if str(r.get('property')) == str(pid):
                out.append((label, record_title(db, SCHEMAS[key], r), r.get('date') or '', tab, r.get('id')))
    for r in db.get('L') or []:
        if str(r.get('propertyId')) == str(pid):
            out.append(('نامه', str(r.get('no') or '') + ' ' + str(r.get('subject') or ''), r.get('date') or '', 'letters', r.get('id')))
    return sorted(out, key=lambda x: J.norm(x[2]), reverse=True)


def coords_complete(prop):
    return all(str(prop.get(k) or '').strip() for k in ('x1', 'y1', 'x2', 'y2', 'x3', 'y3', 'x4', 'y4', 'xp', 'yp'))
