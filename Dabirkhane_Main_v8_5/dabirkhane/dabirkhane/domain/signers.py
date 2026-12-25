"""افراد دارای حق امضا (نام، سمت، تصویر امضا و تصویر مهر جدا) و انتخاب پیش‌فرض. بدون Qt."""
from .ids import new_id


def items(db):
    return db.setdefault('cfg', {}).setdefault('signers', [])


def get(db, sid=None):
    """امضاکننده‌ی انتخابی؛ بدون شناسه، پیش‌فرض؛ اگر پیش‌فرضی نبود، اولین؛ وگرنه None."""
    lst = items(db)
    if sid not in (None, '', 0, '0'):
        for s in lst:
            if str(s.get('id')) == str(sid):
                return s
    return next((s for s in lst if s.get('default')), lst[0] if lst else None)


def upsert(db, s):
    s = {'id': s.get('id') or new_id(), 'name': (s.get('name') or '').strip(), 'title': (s.get('title') or '').strip(),
         'sig': s.get('sig') or '', 'stamp': s.get('stamp') or '', 'default': bool(s.get('default'))}
    if not s['name']:
        raise ValueError('نام امضاکننده را وارد کنید.')
    lst = items(db)
    for i, x in enumerate(lst):
        if str(x['id']) == str(s['id']):
            lst[i] = s
            break
    else:
        lst.append(s)
    if s['default'] or not any(x.get('default') for x in lst):
        set_default(db, s['id'])
    return get(db, s['id'])


def set_default(db, sid):
    for x in items(db):
        x['default'] = str(x['id']) == str(sid)


def delete(db, sid):
    """حذف؛ شناسه‌ی تصویرهای امضا/مهر را برای پاک‌کردن فایل برمی‌گرداند."""
    lst = items(db)
    gone = [x for x in lst if str(x['id']) == str(sid)]
    lst[:] = [x for x in lst if str(x['id']) != str(sid)]
    if lst and not any(x.get('default') for x in lst):
        lst[0]['default'] = True
    return [i for g in gone for i in (g.get('sig'), g.get('stamp')) if i]


def label(s):
    return ' – '.join(x for x in (s.get('name'), s.get('title')) if x)
