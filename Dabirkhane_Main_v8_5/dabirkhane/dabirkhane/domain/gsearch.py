"""جستجوی سراسری در همه‌ی بخش‌ها."""
from . import jalali as J
from .records import cell_text, full_name, haystack, link_title, record_title
from .schemas import SCHEMAS
from .textutil import norm_key

TABS = {'H': 'residents', 'P': 'permit', 'L': 'letters', 'S': 'council', 'R': 'council',
        **{k: s.tab for k, s in SCHEMAS.items()}}
KIND_LABEL = {'H': 'اهالی', 'P': 'پرونده پروانه', 'L': 'نامه', 'S': 'جلسه شورا', 'R': 'درخواست شورا',
              'PR': 'ملک', 'FN': 'سند مالی', 'PJ': 'پروژه', 'CP': 'درخواست / شکایت', 'CT': 'قرارداد',
              'OR': 'دستگاه', 'CU': 'برنامه فرهنگی', 'A': 'اموال', 'WF': 'ارجاع', 'TD': 'برنامه',
              'PS': 'پرسنل', 'PY': 'فیش حقوقی', 'HH': 'خانوار', 'MF': 'مفاصاحساب', 'PL': 'برنامه سال آتی',
              'DL': 'اقدام روزانه', 'SV': 'خدمات', 'AT': 'حضور و غیاب',
              'CF': 'عضو هسته بحران', 'FI': 'گزارش حادثه'}
LIMIT_PER_KIND = 8


def _contains(q, *parts):
    return q in norm_key(' '.join(str(p or '') for p in parts))


def search(db, text, allowed=None, limit=LIMIT_PER_KIND):
    """[(کلید فهرست، برچسب نوع، عنوان، توضیح، تب، شناسه)]؛ allowed(tab) برای رعایت نقش کاربر."""
    q = norm_key(text)
    if len(q) < 2:
        return []
    out = []

    def add(key, title, sub, rid):
        tab = TABS[key]
        if allowed is None or allowed(tab):
            out.append((key, KIND_LABEL[key], title, sub, tab, rid))

    n = 0
    for r in db.get('H') or []:
        if _contains(q, full_name(r), r.get('nid'), r.get('mobile'), r.get('household_no'), r.get('father'), r.get('address')):
            add('H', full_name(r) or 'بدون نام', 'کد ملی ' + str(r.get('nid') or '—') + (' · خانوار ' + str(r['household_no']) if r.get('household_no') else ''), r['id'])
            n += 1
            if n >= limit:
                break
    n = 0
    for p in db.get('P') or []:
        v = p.get('vals') or {}
        if _contains(q, *[v.get(k) for k in ('شماره پروانه', 'نام مالک', 'کد ملی', 'پلاک ثبتی', 'پلاک ساختمانی', 'نشانی ملک')]):
            add('P', ' '.join(x for x in (v.get('شماره پروانه'), v.get('نام مالک')) if x) or 'پرونده', v.get('نشانی ملک') or v.get('نوع پروانه') or '', p['id'])
            n += 1
            if n >= limit:
                break
    n = 0
    for r in db.get('L') or []:
        if _contains(q, r.get('no'), r.get('subject'), r.get('sub'), r.get('to'), r.get('who'), r.get('text'), r.get('txt')):
            add('L', ' '.join(str(x) for x in (r.get('no'), r.get('subject') or r.get('sub') or r.get('to') or '') if x), r.get('date') or '', r['id'])
            n += 1
            if n >= limit:
                break
    n = 0
    for r in db.get('S') or []:
        if _contains(q, r.get('no'), r.get('place'), r.get('ag'), r.get('res'), r.get('disc')):
            add('S', 'جلسه شماره %s' % r.get('no'), r.get('date') or '', r['id'])
            n += 1
            if n >= limit:
                break
    for key, schema in SCHEMAS.items():
        n = 0
        for r in db.get(key) or []:
            if q in haystack(db, schema, r):
                sub = ' · '.join(x for x in (cell_text(db, schema, f, r) for f in schema.columns()[1:3]) if x and x != '—')
                add(key, record_title(db, schema, r), sub, r['id'])
                n += 1
                if n >= limit:
                    break
    return out
