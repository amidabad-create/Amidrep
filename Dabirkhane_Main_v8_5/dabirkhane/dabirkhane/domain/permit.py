"""پرونده‌ی پروانه ساخت: فرم‌ها، طبقات، محاسبه عوارض و ساخت خروجی Word."""
import re
import time

from .blocks import P, PS, flat, header, signature
from .dbmodel import find, next_no, tomb
from .ids import new_id
from .jalali import add_year, today
from .residents import find_resident, from_values, upsert
from .seeds import REQ, ROLES
from .textutil import en, fa, fmt, fnum, jn, js_round, norm_key, num, words
from .variables import tvars

FN = ['زیرزمین / پیلوت', 'همکف', 'نیم‌طبقه', 'طبقه اول', 'طبقه دوم', 'طبقه سوم و بالاتر']
FU = ['مسکونی', 'تجاری', 'اداری', 'پارکینگ', 'انباری', 'راه‌پله', 'صنعتی', 'آموزشی/گردشگری', 'کشاورزی/دامداری']
DEP = {'مرحله وضعیت موجود': ['وضعیت موجود ملک', 'در مرحله'], 'تعداد اصله درخت': ['وضعیت درختکاری', 'زمین مشجر'],
       'تعداد درخت مجاز قطع': ['وضعیت درختکاری', 'زمین مشجر'], 'شماره فیش عوارض قطع درخت': ['وضعیت درختکاری', 'زمین مشجر'],
       'نوع کاربری سایر': ['نوع کاربری', 'سایر'], 'نوع سازه سایر': ['نوع سازه', 'سایر'],
       'نوع سقف سایر': ['نوع سقف', 'سایر'], 'مصالح نما سایر': ['مصالح نما', 'سایر']}
HID0 = ['عکس کروکی']
DER = {'شماره درخواست': 'شماره ثبت', 'تاریخ درخواست': 'تاریخ'}
LAW = ['نام وکیل', 'نام پدر وکیل', 'شناسنامه وکیل', 'صدور وکیل', 'شماره وکالت']
FUSE = {'مسکونی': ['مسکونی', 'مسکونی'], 'تجاری': ['تجاری', 'تجاری'], 'اداری': ['اداری', 'اداری'],
        'آموزشی/گردشگری': ['مسکونی', 'آموزشی/گردشگری'], 'کشاورزی/دامداری': ['مسکونی', 'کشاورزی/دامداری'],
        'صنعتی': ['مسکونی', 'صنعتی']}
AREA_PAIRS = [('مساحت مجاز ساخت', 'مساحت مجاز ساخت'), ('مساحت مجاز', 'مساحت مجاز ساخت'),
              ('مساحت اشغال زمین', 'مساحت اشغال زمین'), ('سطح مجاز اشغال', 'مساحت اشغال زمین')]

# فیلدهای سند رسمی مالکیت (ماده ۱۷-د): با تیک «ملک سند رسمی دارد» نمایش داده می‌شوند
DEED_FIELDS = ('پلاک ثبتی', 'بخش ثبتی', 'قطعه', 'اصلی', 'فرعی', 'حوزه', 'شماره گواهی مالکیت',
               'تاریخ گواهی مالکیت', 'شماره برگه گواهی مالکیت')
# شماره/تاریخ‌هایی که خودکار از شماره و تاریخ نامه وارده همان پرونده می‌آیند و دوباره پرسیده نمی‌شوند (ماده ۱۷-l)
AUTO_ALIASED = ('شماره برگه تعهد نظارت',)
# شماره و تاریخ گزارش‌های ۱ تا ۴ در فرم ۱۳: خودکار از فرم‌های ۹ تا ۱۲ (ماده ۱۷-m)
REPORT_FIELDS = ('شماره گزارش ۱', 'تاریخ گزارش ۱', 'شماره گزارش ۲', 'تاریخ گزارش ۲',
                 'شماره گزارش ۳', 'تاریخ گزارش ۳', 'شماره گزارش ۴', 'تاریخ گزارش ۴')
# فیلدهای پروانه که باید زیر فرم پروانه ساختمان پرسیده شوند، نه زیر فرم ۷ (ماده ۱۷-h)
PERMIT_OWNED = ('شماره پروانه', 'تاریخ صدور پروانه', 'مدت اعتبار', 'تاریخ اتمام عملیات ساختمانی')
# نقش مهندسی → ترتیب فرم مخصوص خودش (ماده ۱۷-h): معمار زیر فرم ۵، محاسب زیر فرم ۶، ناظر زیر فرم ۷
ROLE_FORM_ORDER = {'معمار': 5, 'محاسب': 6, 'ناظر': 7}
VIOLATION_OPTIONS = ['بدون مجوز', 'رعایت ضوابط', 'پروانه ساختمانی', 'رعایت نقشه‌های مصوب',
                     'رعایت اصول فنی', 'رعایت عدم ایجاد اضافه بنا']

# ترتیب مراحل پرونده: فرم ۱ تا ۷ ← پروانه ← اصلاحات ← تمدید ← عدم خلاف ← فرم ۸ تا ۱۶ ← پایان ساخت
_LEGACY_ORDER = [(r'استعلام', 1), (r'تقاضای صدور پروانه', 2), (r'گواهی مالکیت', 3), (r'دستور تهیه نقشه', 4),
                 (r'تعهد معماری', 5), (r'تعهد محاسبات|تعهد سازه', 6), (r'تعهد نظارت', 7), (r'شروع به کار', 8),
                 (r'مرحله اول', 9), (r'مرحله دوم', 10), (r'مرحله سوم', 11), (r'مرحله چهارم', 12),
                 (r'گزارش پیشرفت', 13), (r'اخطاریه', 14), (r'مراجع انتظامی', 15), (r'ماده ۹۹|ماده 99|تخلف', 16)]


# ------------------------------------------------------------------ فرم‌ها
def _lhead_id(db, cfg):
    """سربرگ Word فرم‌های پروانه — از پیش‌فرض بخش نمونه‌ها (با سازگاری کلید قدیمی lhd)."""
    try:
        from .templates import default_tpl
        return default_tpl(db, 'lhead')
    except Exception:
        return cfg.get('lhd') or 0


def pk(db, k):
    k = str(k)
    return find(db['tpl'], k[1:]) if k[:1] == 't' else find(db['dt'], k[1:])


def form_vars(db, k):
    t = pk(db, k)
    if not t:
        return []
    return tvars(t) if str(k)[:1] == 't' else list(t.get('vars') or [])


def order_name(n):
    x = en(str(n or ''))
    if re.search(r'پایان ساخت|پایان کار', x):
        return 17
    if 'عدم خلاف' in x:
        return 7.5
    if 'تمدید' in x:
        return 7.4 if 'دوم' in x else 7.3
    if 'اصلاحات' in x:
        return 7.2
    m = re.match(r'^\s*فرم\s*([0-9]+)', x)
    if m:
        return int(m.group(1))
    if re.match(r'^\s*پروانه ساختمان', x):
        return 7.1
    for pat, o in _LEGACY_ORDER:
        if re.search(pat, x):
            return o
    return 50


def form_choices(db):
    """[(کلید، عنوان نمایشی)] به ترتیب مراحل پرونده — بدون پسوند «متنی» (ماده ۱۷-ا)؛
    قالب‌های Word سفارشی برای تفکیک با پسوند «(Word)» مشخص می‌شوند."""
    items = [('t%s' % t['id'], t['n'], t['n']) for t in db['tpl'] if t.get('cat') == 'permit']
    items += [('d%s' % t['id'], t['n'] + ' (Word)', t['n']) for t in db['dt'] if t.get('cat') == 'permit']
    items.sort(key=lambda x: (order_name(x[2]), x[2]))
    return [(a, b) for a, b, _ in items]


def auto_values(cfg):
    return {'روستا': cfg.get('village'), 'دهستان': cfg.get('dehestan'), 'بخش': cfg.get('bakhsh'),
            'بخش ثبتی': cfg.get('bakhshSabti'), 'شهرستان': cfg.get('shahrestan'), 'استان': cfg.get('province') or 'زنجان',
            'بخشداری': cfg.get('bakhshdari'), 'نام دهیار': cfg.get('name'), 'نام بخشدار': cfg.get('bakhshdar')}


def is_hidden(v, cfg):
    a = auto_values(cfg)
    return v in DER or (a.get(v) is not None and a.get(v) != '')


def dep_hide(p, v):
    d = DEP.get(v)
    return bool(d) and p['vals'].get(d[0]) != d[1]


def field_list(p, db):
    """نام فیلدهایی که باید در پرونده پر شوند (pList).
    اگر «ملک سند رسمی دارد» تیک نخورده باشد، فیلدهای سند (پلاک ثبتی، قطعه، اصلی و فرعی و ...)
    نه در فرم‌ها پرسیده می‌شوند و نه در اعتبارسنجی لازم‌اند (ماده ۱۷-د)."""
    cfg, vals = db['cfg'], p['vals']
    has_deed = str(vals.get('__سند رسمی') or '').strip() == '1'
    o = []
    for k in p['tids']:
        for v in form_vars(db, k):
            if v not in o and (vals.get('__وکیل') == '1' or v not in LAW) and not is_hidden(v, cfg) and v not in HID0 \
                    and (has_deed or v not in DEED_FIELDS):
                o.append(v)
    ai = o.index('نشانی ملک') if 'نشانی ملک' in o else -1
    if ai > -1:
        o.pop(ai)
    if ai > -1 or 'خیابان' in o:
        for x in ['خیابان', 'کوچه', 'پلاک ساختمانی', 'کد پستی']:
            if x not in o:
                o.append(x)
    for c in ['نوع کاربری', 'نوع سازه', 'نوع سقف', 'مصالح نما']:
        x = c + ' سایر'
        if c in o and x not in o:
            o.insert(o.index(c) + 1, x)
    o = [v for v in o if not dep_hide(p, v)]
    for k, (parent, _) in DEP.items():
        if k in o and parent in o and o.index(k) != o.index(parent) + 1:
            o.remove(k)
            o.insert(o.index(parent) + 1, k)
    for k in ['مدت اعتبار', 'تاریخ اتمام عملیات ساختمانی']:
        if k not in o:
            o.append(k)
    if 'تاریخ اتمام عملیات ساختمانی' in o and 'تاریخ پایان عملیات' in o:
        o.remove('تاریخ پایان عملیات')
    return o


def all_form_vars(db):
    pool = []
    for k, _ in form_choices(db):
        for v in form_vars(db, k):
            if v not in pool:
                pool.append(v)
    return pool


def has_token(p, db, token):
    return any((pk(db, k) or {}).get('txt', '') and token in pk(db, k)['txt'] for k in p['tids'])


def editor_hide(p, v, db=None):
    """فیلدهایی که در «ویرایشگر» پرسیده نمی‌شوند (در خروجی خودکار پر می‌شوند):
    * شماره/تاریخ تعهدنامه و برگه تعهد نظارت: از شماره و تاریخ نامه وارده پرونده (ماده ۱۷-l)
    * شماره/تاریخ گزارش‌های ۱ تا ۴ در فرم ۱۳: از فرم‌های ۹ تا ۱۲ (ماده ۱۷-m)
    * شماره/تاریخ اخطاریه وقتی فرم ۱۵ در پرونده است: صدور خودکار نامه صادره (ماده ۱۷-o)"""
    if v in AUTO_ALIASED or v in REPORT_FIELDS:
        return True
    if v in ('شماره اخطاریه', 'تاریخ اخطاریه'):
        return _has_violation_notice(p, db)   # فرم ۱۴/۱۵ در پرونده است → صدور خودکار نامه صادره
    return False


def _has_violation_notice(p, db=None):
    """آیا فرم ۱۴ (اخطاریه به مالک) یا فرم ۱۵ (گزارش تخلف به مراجع انتظامی) در پرونده است؟
    هر دو با یک اخطاریه‌ی صادره کار می‌کنند (ماده ۹ و ۱۱ اصلاحات ۷٫۸)."""
    if db is not None:
        for k in p.get('tids') or []:
            t = pk(db, str(k)) or {}
            if t.get('n') and order_name(t['n']) in (14, 15):
                return True
        return False
    for t in p.get('_tpl_names') or []:
        if order_name(t) in (14, 15):
            return True
    return False


def form_overrides(p, key):
    """شماره و تاریخ نامه وارده اختصاصی هر فرم (ماده ۱۷-h): p['fm'][key] = {'شماره ثبت':..., 'تاریخ':...}.
    فقط مقادیر پرشده بازنویسی می‌شوند؛ در غیر این صورت شماره/تاریخ عمومی پرونده استفاده می‌شود."""
    fm = (p.get('fm') or {}).get(str(key)) or {}
    return {k: v for k, v in fm.items() if str(v or '').strip()}


# ------------------------------------------------------------------ طبقات
def fl_norm(p, g):
    f = p.setdefault(g, {})
    for i in range(len(FN)):
        r = f.get(str(i))
        if not r:
            continue
        if 'rows' not in r:
            r['rows'] = [{'use': r.get('use') or '', 'area': r.get('area') or '', 'units': r.get('units') or ''}] \
                if (r.get('area') or r.get('use') or r.get('units')) else []
            for k in ('area', 'use', 'units'):
                r.pop(k, None)


def floor_row(p, g, i):
    fl_norm(p, g)
    r = p[g].setdefault(str(i), {'rows': []})
    r.setdefault('rows', [])
    return r


def floors_agg(p, g):
    fl_norm(p, g)
    f = p[g]
    uses, rows, ta, tu, th, nf = [], [], 0, 0, 0, 0
    for i, n in enumerate(FN):
        r = f.get(str(i)) or {'rows': []}
        c, a, u = {}, 0, 0
        for x in r.get('rows') or []:
            ar, un = num(x.get('area')), num(x.get('units'))
            if not x.get('use') and not ar and not un:
                continue
            k = x.get('use') or 'سایر'
            c.setdefault(k, {'area': 0, 'units': 0})
            c[k]['area'] += ar
            c[k]['units'] += un
            a += ar
            u += un
            if k not in uses:
                uses.append(k)
        h = num(r.get('h'))
        if a or u or h:
            rows.append({'n': n, 'i': i, 'h': h, 'c': c, 'a': a, 'u': u})
            ta += a
            tu += u
            th += h
            if a and i in (1, 3, 4, 5):
                nf += 1
    uses.sort(key=lambda x: FU.index(x) if x in FU else -1)
    return {'uses': uses, 'rows': rows, 'ta': ta, 'tu': tu, 'th': th, 'nf': nf}


def floors_total(p, g='fl'):
    return floors_agg(p, g)['ta']


def _g(x):
    return '%g' % x


def floors_markup(p, g, kind):
    """جدول طبقات به زبان فرم‌های پروانه (floorsMk)."""
    A = floors_agg(p, g)
    cols = A['uses']
    hh = kind != 'c'
    rs = A['rows'] or [{'n': n, 'i': i, 'h': 0, 'c': {}, 'a': 0, 'u': 0} for i, n in enumerate(FN[:4])]
    R = '[' + ','.join(_g(x) for x in [1.5] + ([0.8] if hh else []) + [1.1] * len(cols) + [1, 0.8]) + ']'
    hdr = '@G' + R + ' طبقه' + (' | ارتفاع (متر)' if hh else '') + ''.join(' | ' + c + ' (مساحت / واحد)' for c in cols) + ' | جمع مساحت | جمع واحد'

    def cell(x):
        return fnum(x['area']) + (' / ' + fnum(x['units']) if x['units'] else '')

    body = []
    for r in rs:
        body.append('@g' + R + ' ' + r['n'] + (' | ' + fnum(r['h']) if hh else '') +
                    ''.join(' | ' + (cell(r['c'][c]) if r['c'].get(c) else '') for c in cols) +
                    ' | ' + fnum(r['a']) + ' | ' + fnum(r['u']))
    tc = {}
    for r in rs:
        for c in cols:
            x = r['c'].get(c)
            if x:
                t = tc.setdefault(c, {'a': 0, 'u': 0})
                t['a'] += x['area']
                t['u'] += x['units']
    total = '@g' + R + ' جمع' + (' | ' + fnum(A['th']) if hh else '') + ''.join(
        ' | ' + (fnum(tc[c]['a']) + (' / ' + fnum(tc[c]['u']) if tc[c]['u'] else '') if c in tc else '') for c in cols) + \
        ' | ' + fnum(A['ta']) + ' | ' + fnum(A['tu'])
    tl = '@r[1,1,1,1] تعداد طبقات: ' + fa(A['nf']) + ' | تعداد واحدها: ' + fnum(A['tu']) + \
        (' | ارتفاع کل: ' + fnum(A['th']) + ' متر' if hh else ' | ') + ' | مساحت کل: ' + fnum(A['ta']) + ' مترمربع'
    return hdr + '\n' + '\n'.join(body) + '\n' + total + '\n' + tl


def floors_summary(p, g):
    """خلاصه‌ی یک‌خطی طبقات برای نمایش در فرم پروانه (ماده ۱۷-ای):
    «زیرزمین ۱ واحد مسکونی ۶۰ متر – طبقه اول ۲ واحد مسکونی و راه‌پله ۱۲۰ متر ...»"""
    A = floors_agg(p, g)
    parts = []
    for r in A['rows']:
        uses = []
        for u in A['uses']:
            x = r['c'].get(u)
            if not x:
                continue
            bits = []
            if x['units']:
                bits.append('%s واحد' % fnum(x['units']))
            bits.append(u)
            if x['area']:
                bits.append('%s متر' % fnum(x['area']))
            uses.append(' '.join(bits))
        if uses:
            parts.append('%s %s' % (r['n'], ' و '.join(uses)))
    return ' – '.join(parts) if parts else ''


def violation_text(p):
    """متن «شرح تخلف» از گزینه‌های انتخاب‌شده در پنجره پرونده (ماده ۱۷-ن)."""
    sel = [str(x) for x in (p.get('violations') or []) if str(x).strip()]
    if not sel:
        return ''
    return ' و '.join('بدون مجوز' if x == 'بدون مجوز' else 'بدون ' + x for x in sel)


# ------------------------------------------------------------------ ابعاد از مختصات کروکی (ماده ۲ اصلاحات ۷٫۸)
def sides_from_corners(p):
    """طول شمال/جنوب/شرق/غرب و مساحت زمین از مختصات چهار گوشه (کروکی فرم ۱ محاسبه می‌شود).
    خروجی: dict با کلیدهای «طول شمال»، «طول جنوب»، «طول شرق»، «طول غرب»، «مساحت زمین» یا None.
    شمال = ضلعی که وسطِ آن بیشترین Y (بالاترین نقطه نقشه) را دارد؛ شرق = بیشترین X و همین‌طور."""
    import math
    vals = p.get('vals') or {}
    pts = []
    for i in (1, 2, 3, 4):
        xv, yv = vals.get('X نقطه %s' % fa(i)), vals.get('Y نقطه %s' % fa(i))
        if not (str(xv or '').strip() and str(yv or '').strip()):
            continue
        pts.append((num(xv), num(yv)))
    if len(pts) != 4:
        return None
    cx = sum(q[0] for q in pts) / 4.0
    cy = sum(q[1] for q in pts) / 4.0
    pts = sorted(pts, key=lambda q: math.atan2(q[1] - cy, q[0] - cx))   # ترتیب دورِ زمین
    edges = []
    for i in range(4):
        a, b = pts[i], pts[(i + 1) % 4]
        edges.append({'len': math.hypot(b[0] - a[0], b[1] - a[1]),
                      'mx': (a[0] + b[0]) / 2.0, 'my': (a[1] + b[1]) / 2.0})
    area = 0.0
    for i in range(4):
        a, b = pts[i], pts[(i + 1) % 4]
        area += a[0] * b[1] - b[0] * a[1]
    return {'طول شمال': max(edges, key=lambda e: e['my'])['len'],
            'طول جنوب': min(edges, key=lambda e: e['my'])['len'],
            'طول شرق': max(edges, key=lambda e: e['mx'])['len'],
            'طول غرب': min(edges, key=lambda e: e['mx'])['len'],
            'مساحت زمین': abs(area) / 2.0}


# ------------------------------------------------------------------ شماره و تاریخ خودکار فرم‌ها (ماده ۱۱ اصلاحات ۷٫۸)
def stamp_forms(p, db):
    """قاعده کلی ماده ۱۱: برای تمامی فرم‌های پروانه — به‌جز فرم ۲ که نامه وارده است — به‌محض تیک‌دار
    شدن فرم، شماره و تاریخ نامه صادره اختصاص می‌یابد و کنار نام فرم به‌صورت متن غیرقابل تغییر
    نمایش داده می‌شود (در خود فرم هم درج می‌شود).
    * فرم ۲: شماره و تاریخ نامه وارده از خود پرونده (شماره ثبت).
    * فرم ۹ تا ۱۲: شماره صادره اختصاصی؛ در خروجی فرم ۱۳ به‌عنوان شماره/تاریخ گزارش‌ها می‌نشیند.
    * فرم ۱۴ (اخطاریه به مالک): نامه صادره واقعی در دفتر نامه‌ها ثبت و شماره اخطاریه می‌شود.
    * فرم ۱۵: اگر اخطاریه‌ای صادر نشده باشد، هم‌زمان نامه صادره ساخته می‌شود (ماده ۱۷-o).
    تعداد فرم‌های تازه‌شماره‌شده را برمی‌گرداند."""
    n = 0
    v = p.setdefault('vals', {})
    for k in list(p.get('tids') or []):
        t = pk(db, str(k)) or {}
        if not t:
            continue
        o = order_name(t.get('n') or '')
        fm = p.setdefault('fm', {}).setdefault(str(k), {})
        if o == 7.1:                       # پروانه ساختمان: شماره/تاریخ خودش را دارد
            continue
        if o == 2:                         # نامه وارده: شماره ثبت پرونده
            if not str(fm.get('شماره ثبت') or '').strip():
                fm['شماره ثبت'] = fa(v.get('شماره ثبت') or '')
                fm['تاریخ'] = fa(v.get('تاریخ') or '')
                n += 1
            continue
        if not str(fm.get('شماره صادره') or '').strip():
            no = next_no(db, 'pf')
            db['cfg']['cn']['pf'] = int(db['cfg']['cn'].get('pf') or 0) + 1
            fm['شماره صادره'] = fa(no)
            fm['تاریخ صادره'] = fa(today())
            n += 1
        if o in (14, 15):
            assign_violation_letter(db, p)
    return n


def stamp_label(p, key):
    """متن غیرقابل تغییر کنار نام فرم: «شماره صادره ۱۰۰ — ۱۴۰۵/۰۳/۰۱» یا برای فرم ۲ نامه وارده."""
    fm = (p.get('fm') or {}).get(str(key)) or {}
    if str(fm.get('شماره صادره') or '').strip():
        return 'شماره صادره %s — %s' % (fm.get('شماره صادره'), fm.get('تاریخ صادره') or '')
    if str(fm.get('شماره ثبت') or '').strip():
        return 'نامه وارده %s — %s' % (fm.get('شماره ثبت'), fm.get('تاریخ') or '')
    return ''


def auto_property(p, db):
    """ماده ۳ اصلاحات ۷٫۸: وقتی پروانه ساختمان صادر شد، مشخصات ملک در بانک املاک ثبت می‌شود
    (فقط اگر پرونده به ملکی متصل نباشد؛ ملکِ متصل قبلی دست‌نخورده می‌ماند). شناسه ملک یا None."""
    v = p.get('vals') or {}
    if not str(v.get('شماره پروانه') or '').strip() or p.get('property_id'):
        return None
    from . import properties as PRP
    try:
        prop, created = PRP.from_permit(p, db)
        return prop['id'] if created else None
    except Exception:
        return None


# ------------------------------------------------------------------ محاسبات خودکار
def derive(p):
    v = p['vals']
    d, m = {}, dict(v)
    A = floors_agg(p, 'fl')

    def n(k):
        return num(m.get(k))

    if A['ta']:
        d['زیربنا'] = fnum(A['ta'])
    if A['nf']:
        d['تعداد طبقات'] = fa(A['nf'])
    if not m.get('مساحت موجود زمین') and m.get('مساحت زمین'):
        m['مساحت موجود زمین'] = m['مساحت زمین']
    if not m.get('مساحت پس از اصلاحی') and m.get('مساحت موجود زمین'):
        m['مساحت پس از اصلاحی'] = m['مساحت موجود زمین']
    land = n('مساحت موجود زمین') or n('مساحت زمین') or n('مساحت پس از اصلاحی')
    if land and n('درصد تراکم مجاز'):
        d['مساحت مجاز ساخت'] = fnum(land * n('درصد تراکم مجاز') / 100)
        d['مساحت مجاز'] = d['مساحت مجاز ساخت']
    if land and n('درصد اشغال مجاز'):
        d['مساحت اشغال زمین'] = fnum(land * n('درصد اشغال مجاز') / 100)
        d['سطح مجاز اشغال'] = d['مساحت اشغال زمین']
    if not v.get('مساحت موجود زمین') and m.get('مساحت موجود زمین'):
        d['مساحت موجود زمین'] = fa(m['مساحت موجود زمین'])
    if not v.get('مساحت پس از اصلاحی') and m.get('مساحت پس از اصلاحی'):
        d['مساحت پس از اصلاحی'] = fa(m['مساحت پس از اصلاحی'])
    return d


def renewal_recalc(p):
    """با ثبت «تاریخ تمدید N»، شروع تمدید همان تاریخ و پایان مهلت یک سال بعد محاسبه می‌شود
    (تا وقتی کاربر آن را دستی تغییر نداده باشد)."""
    v, auto, changed = p['vals'], p.setdefault('_autoRen', {}), []

    def put(k, val):
        cur = v.get(k)
        if val and (not cur or cur == auto.get(k)):
            if cur != val:
                v[k] = val
                changed.append(k)
            auto[k] = val

    for n in (1, 2):
        d = str(v.get('تاریخ تمدید %d' % n) or '').strip()
        if not d:
            continue
        put('تاریخ شروع تمدید %d' % n, d)
        start = str(v.get('تاریخ شروع تمدید %d' % n) or '')
        end = add_year(start)
        put('تاریخ اتمام تمدید %d' % n, fa(end) if end else '')
        if not v.get('مدت تمدید %d' % n):
            v['مدت تمدید %d' % n] = 'یک سال'
    return changed


def recalc(p):
    """مقادیر محاسبه‌شده را در vals می‌نویسد؛ کلیدهای تغییرکرده را برمی‌گرداند."""
    d = derive(p)
    auto = p.setdefault('_autoCalc', {})
    changed = renewal_recalc(p)
    for k, source in AREA_PAIRS:
        old, cur = auto.get(k), p['vals'].get(k)
        if d.get(source) and (not cur or cur == old):
            p['vals'][k] = d[source]
            changed.append(k)
        if d.get(source):
            auto[k] = d[source]
    return changed


def set_end_date(p, db):
    allv = []
    for k in p['tids']:
        for v in form_vars(db, k):
            if v not in allv:
                allv.append(v)
    vals = p['vals']
    issue_key = 'تاریخ صدور پروانه' if 'تاریخ صدور پروانه' in allv else 'تاریخ'
    issue = en(vals.get(issue_key) or today())
    end_key, old = 'تاریخ اتمام عملیات ساختمانی', p.get('_autoEnd')
    if not vals.get('مدت اعتبار'):
        vals['مدت اعتبار'] = 'یک سال'
    if not vals.get(end_key) or vals.get(end_key) == old:
        vals[end_key] = add_year(issue)
        p['_autoEnd'] = vals[end_key]
    p['_autoIssue'] = issue
    vals['تاریخ پایان عملیات'] = vals[end_key]
    vals['تاریخ پایان عملیات ساختمانی'] = vals[end_key]


def address_from(V):
    parts = ['روستای ' + (V.get('روستا') or ''), V.get('خیابان') and 'خیابان ' + V['خیابان'],
             V.get('کوچه') and 'کوچه ' + V['کوچه'], V.get('پلاک ساختمانی') and 'پلاک ' + V['پلاک ساختمانی']]
    return '، '.join(x for x in parts if x)


# ------------------------------------------------------------------ عوارض
def fee_calc(p, db, width, tariff=None):
    """محاسبه عوارض؛ tariff برای بازمحاسبه با تعرفه‌ی تاریخی خود پرونده (اصلاح PM-10).
    اصلاح PM-9: ضریب عرض معبر هرگز منفی نمی‌شود؛ تا تعیین تکلیف مصوبه، ضریب به‌صورت پیش‌فرض صفر است
    (کلید «lock_width_pct» در تنظیمات عوارض)."""
    f = dict(db['cfg']['fee'])
    if tariff:
        for k, v in tariff.items():
            if k in ('year', 'red', 'pr', 'unit', 'basis', 'min', 'max', 'B', 'cls') and v is not None:
                f[k] = v
    fl_norm(p, 'fl')
    rows, tot = [], 0
    for i, n in enumerate(FN):
        for r in (p['fl'].get(str(i)) or {}).get('rows') or []:
            a = num(r.get('area'))
            if not r.get('use') or not a:
                continue
            k = FUSE.get(r['use'], ['مسکونی', 'مسکونی'])
            b = f['B'][k[1]][f['cls'][i]]
            pe = f['pr'][k[0]] * f['red'] / 100
            # ماده ۸ اصلاحات ۷٫۹: ضریب B درصدی است (۱۰۰ = پایه) و باید تقسیم بر ۱۰۰ شود؛
            # بدون این تقسیم، عوارض حدود صد برابر مقدار صحیح محاسبه می‌شد.
            amt = js_round((b / 100.0) * a * pe)
            rows.append({'fl': n, 'use': r['use'], 'area': jn(a), 'b': b, 'pe': pe, 'amt': amt})
            tot += amt
    w = num(width)
    ww = min(max(w, f['min']), f['max'])
    # اصلاح PM-9: کف صفر + قفل پیش‌فرض تا تعیین تکلیف مصوبه‌ی ضریب عرض معبر
    if bool(f.get('lock_width_pct', True)):
        pct = 0
    else:
        pct = max(0, min((ww - 12) * 2, 16))
    eff = js_round(tot * pct / 100)
    snap = {k: f[k] for k in ('year', 'red', 'pr', 'unit', 'basis', 'min', 'max')}
    snap.update({'B': {k: list(v) for k, v in (f.get('B') or {}).items()},
                 'cls': list(f['cls']) if isinstance(f.get('cls'), list) else dict(f.get('cls') or {})})
    # ماده ۸ اصلاحات ۸٫۰: نسخه‌ی محاسبه ثبت می‌شود تا عوارضِ قدیمیِ قبل از اصلاح ضریب B (درصدی شدن)
    # هنگام باز شدن پرونده خودکار از نو محاسبه شود و عدد صدبرابری قدیمی دیده نشود.
    return {'date': today(), 'w': jn(w), 'ww': jn(ww), 'pct': jn(pct), 'rows': rows, 'total': tot, 'eff': eff,
            'pay': tot + eff, 'snap': snap, 'fee_ver': FEE_VER, 'locked': bool(f.get('lock_width_pct', True))}


FEE_VER = 2   # ۱: تفسیر قدیمی ضریب B (عدد پایه)؛ ۲: ضریب B درصدی است (۱۰۰ = پایه)


def ensure_fee_current(p, db, width=''):
    """اگر عوارض ذخیره‌شده‌ی پرونده با نسخه‌ی قدیمی فرمول محاسبه شده باشد، فقط برای رفع همان خطای مقیاس
    بازمحاسبه می‌شود — و با تعرفه‌ی تاریخیِ ذخیره‌شده در خود پرونده (snap)، نه تعرفه‌ی امروز (اصلاح PM-10).
    True = بازمحاسبه شد."""
    fee = p.get('fee') or {}
    if not fee or int(fee.get('fee_ver') or 1) >= FEE_VER:
        return False
    try:
        if not floors_total(p, 'fl'):
            return False
        w = str(width or '').strip() or str(fee.get('w') or '')
        if not num(w):
            return False
        tariff = fee.get('snap') or None
        if not (tariff or {}).get('B'):
            # اسنپ قدیمی بدون جدول ضریب‌ها؛ بازمحاسبه با تعرفه‌ی فعلی (مثل رفتار قبل) و ثبت در لاگ
            from . import log as LOG
            LOG.event(db, 'warn', 'بازمحاسبه عوارض پرونده با تعرفه فعلی (اسنپ تاریخی کامل نبود)', where='permit.ensure_fee_current')
        p['fee'] = fee_calc(p, db, w, tariff=tariff)
        return True
    except Exception as e:  # noqa: BLE001
        from . import log as LOG
        LOG.except_(db, 'permit.ensure_fee_current', e)
        return False


def fee_doc_spec(db, p):
    F, V, S = p['fee'], p['vals'], p['fee']['snap']
    u, ta = S['unit'], 0
    L = ['@sz 22', '@c بسمه تعالی', '@t تعرفه عوارض و بهای خدمات بخش مرکزی شهرستان ابهر — سال ' + fa(S['year'])]
    L += ['@smallcenter[22] ' + line for line in str(S.get('basis') or '').split('\n') if line]
    pr = S['pr']
    L += ['@owner نام مالک: ' + (V.get('نام مالک') or '') + '|تاریخ محاسبه: ' + fa(F['date']),
          '@h فرمول محاسبه', '@B عوارض هر ردیف = ضریب B (درصد) × مساحت اعیان × قیمت مؤثر',
          '@r قیمت مؤثر = قیمت منطقه‌ای × ضریب کاهش هیئت وزیران (' + fa(S['red']) + '٪)',
          '@r قیمت مؤثر: مسکونی ' + fmt(pr['مسکونی'] * S['red'] / 100) + ' | تجاری ' + fmt(pr['تجاری'] * S['red'] / 100) +
          ' | اداری ' + fmt(pr['اداری'] * S['red'] / 100),
          '@h جدول محاسبه',
          '@G[0.8,1.3,1.4,1.1,0.8,1.2,1.7] ردیف | طبقه | کاربری | مساحت (مترمربع) | ضریب B | قیمت مؤثر | عوارض (' + u + ')']
    for i, r in enumerate(F['rows']):
        ta += r['area']
        L.append('@g ' + fa(i + 1) + ' | ' + r['fl'] + ' | ' + r['use'] + ' | ' + fnum(r['area']) + ' | ' + fa(r['b']) +
                 ' | ' + fmt(r['pe']) + ' | ' + fmt(r['amt']))
    L += ['@g جمع | | | ' + fnum(ta) + ' | | | ' + fmt(F['total']), '@h نتیجه محاسبه', '@G[2.2,1.4] شرح | مبلغ (' + u + ')',
          '@g جمع عوارض اعیان | ' + fmt(F['total']),
          '@g عرض معبر (متر) | ' + fnum(F['w']) + (' (محاسبه با ' + fa(F['ww']) + ')' if F['w'] != F['ww'] else ''),
          '@g درصد اثر عرض معبر | ' + fa(F['pct']) + '٪', '@g اثر عرض معبر | ' + fmt(F['eff']),
          '@B عوارض قابل پرداخت: ' + fmt(F['pay']) + ' ' + u, '@r مبلغ به حروف: ' + words(F['pay']) + ' ' + u,
          '@s تنظیم‌کننده // ........ | مسئول فنی دهیاری | دهیار // ' + (db['cfg'].get('name') or '')]
    name = 'برگه-عوارض-%s.docx' % re.sub(r'[\\/:*?"<>|]', '-', V.get('نام مالک') or 'پرونده')
    return name, {'docs': [{'name': 'fee.docx', 'form': {'txt': '\n'.join(L), 'lhid': -1, 'map': {}}}]}


# ------------------------------------------------------------------ مهندسین
def apply_engineer_fields(p, db):
    """مشخصات مهندس انتخاب‌شده در هر نقش را داخل vals می‌ریزد.
    نسخه ۸٫۵ (بازخورد ۶): بانک مهندسین مرجع است — این تابع هر بار پیش از نمایش/ذخیره/چاپ صدا زده
    می‌شود تا مشخصات از بانک بازخوانی شوند، نه از عکسِ قدیمی داخل پرونده."""
    for role, eid in (p.get('eng') or {}).items():
        e, k = find(db['E'], eid), ROLES.get(role)
        if e and k:
            for key, field in zip(k, ('n', 'f', 'g', 'fl', 'lic')):
                p['vals'][key] = e.get(field, '')


def choose_engineer(p, db, role, eid):
    e, k = find(db['E'], eid) if eid else None, ROLES[role]
    p.setdefault('eng', {})[role] = int(eid) if eid else ''
    for key, field in zip(k, ('n', 'f', 'g', 'fl', 'lic')):
        p['vals'][key] = e.get(field, '') if e else ''


def sync_engineers(p, db):
    """مهندسین پرونده را با بانک مهندسین هماهنگ می‌کند — نسخه ۸٫۵ (بازخورد ۶):
    بانک مهندسین مرجع است؛ مقدارهای بانک بازنویسی نمی‌شوند و فقط فیلدهای خالی بانک از
    مشخصات پرونده پر می‌شوند. اگر مهندس در بانک نبود، از مشخصات پرونده در بانک ساخته می‌شود."""
    p.setdefault('eng', {})
    for role, k in ROLES.items():
        name = str(p['vals'].get(k[0]) or '').strip()
        lic = str(p['vals'].get(k[4]) or '').strip()
        if not name and not lic:
            continue
        e = None
        eid = (p.get('eng') or {}).get(role)
        if eid:
            e = find(db['E'], eid)
        if e is None and lic:
            e = next((x for x in db['E'] if x.get('lic') and norm_key(x['lic']) == norm_key(lic)), None)
        if e is None and name:
            e = next((x for x in db['E'] if norm_key(x.get('n')) == norm_key(name)), None)
        if e is None:
            e = {'id': new_id(), 'n': name, 'f': str(p['vals'].get(k[1]) or ''), 'g': str(p['vals'].get(k[2]) or ''),
                 'fl': str(p['vals'].get(k[3]) or ''), 'lic': lic, 'roles': []}
            db['E'].append(e)
        else:
            # بازخورد ۶: بانک مرجع است — فقط فیلدهای خالی بانک از مشخصات پرونده پر می‌شوند
            e['n'] = e.get('n') or name
            e['f'] = e.get('f') or str(p['vals'].get(k[1]) or '')
            e['g'] = e.get('g') or str(p['vals'].get(k[2]) or '')
            e['fl'] = e.get('fl') or str(p['vals'].get(k[3]) or '')
            e['lic'] = e.get('lic') or lic
        e.setdefault('roles', [])
        if role not in e['roles']:
            e['roles'].append(role)
        p['eng'][role] = e['id']


# ------------------------------------------------------------------ ساخت و ذخیره
def new_permit(db):
    a = {'pr': fa(next_no(db, 'pr')), 'in': fa(next_no(db, 'in'))}
    d = fa(today())
    return {'id': 0, 'title': '', 'tids': [], 'eng': {}, 'auto': a,
            'vals': {'تاریخ': d, 'تاریخ صدور پروانه': d, 'شماره پروانه': a['pr'], 'شماره ثبت': a['in'],
                     'مدت اعتبار': 'یک سال', 'مدت تمدید 1': 'یک سال', 'مدت تمدید 2': 'یک سال'}}


def _auto_numbers(p, db):
    v, c, a = p['vals'], db['cfg'], p.get('auto') or {}
    if v.get('شماره پروانه') == a.get('pr'):
        v['شماره پروانه'] = fa(next_no(db, 'pr'))
        c['cn']['pr'] += 1
    if v.get('شماره ثبت') == a.get('in'):
        v['شماره ثبت'] = fa(next_no(db, 'in'))
        n = en(v['شماره ثبت'])
        c['cn']['in'] += 1
        db['L'].append({'id': new_id(), 't': 'in', 'date': en(v.get('تاریخ') or today()), 'no': n,
                        'who': v.get('نام مالک') or '',
                        'sub': 'تقاضای صدور پروانه ساخت' + (' - ' + p['title'] if p.get('title') else ''),
                        'body': '', 'att': '', 'lh': c.get('lh', '1'), 'dt': '', 'vals': {}})
    p.pop('auto', None)
    # صدور خودکار اخطاریه/نامه صادره هنگام ثبت فرم ۱۵ (ماده ۱۷-o)
    assign_violation_letter(db, p)


def assign_violation_letter(db, p):
    """اگر فرم ۱۵ (گزارش تخلف به مراجع انتظامی) در پرونده باشد و شماره اخطاریه خالی،
    یک نامه صادره با شماره و تاریخ امروز به‌طور خودکار ثبت و به شماره/تاریخ اخطاریه اختصاص می‌یابد."""
    if not _has_violation_notice(p, db):
        return
    v, c = p['vals'], db['cfg']
    if str(v.get('شماره اخطاریه') or '').strip():
        return
    no = next_no(db, 'out')
    c['cn']['out'] += 1
    v['شماره اخطاریه'] = fa(no)
    v['تاریخ اخطاریه'] = fa(today())
    db['L'].append({'id': new_id(), 't': 'out', 'date': en(today()), 'no': en(no),
                    'who': v.get('نام مالک') or '',
                    'sub': 'اخطاریه تخلف ساخت‌وساز مالک: ' + (v.get('نام مالک') or ''),
                    'body': 'اخطاریه تخلف ساخت‌وساز برای پرونده پروانه شماره %s' % (v.get('شماره پروانه') or ''),
                    'att': '', 'lh': c.get('lh', '1'), 'dt': '', 'vals': {}})


def assign_end_work(db, p):
    """با تیک «صدور گواهی پایان کار» شماره و تاریخ گواهی پایان ساخت خودکار اختصاص می‌یابد (ماده ۱۷-p)."""
    if str(p['vals'].get('__پایان کار') or '').strip() != '1':
        return []
    v, c = p['vals'], db['cfg']
    changed = []
    if not str(v.get('شماره گواهی پایان ساخت') or '').strip():
        no = next_no(db, 'pc')
        c['cn']['pc'] = int(c['cn'].get('pc') or 0) + 1
        v['شماره گواهی پایان ساخت'] = fa(no)
        changed.append('شماره گواهی پایان ساخت')
    if not str(v.get('تاریخ گواهی پایان ساخت') or '').strip():
        v['تاریخ گواهی پایان ساخت'] = fa(today())
        changed.append('تاریخ گواهی پایان ساخت')
    return changed


def save_permit(repo, p, update_resident=None):
    """پرونده را ذخیره می‌کند (جدید یا ویرایش). پرونده‌ی ذخیره‌شده را برمی‌گرداند.
    اصلاح PM-3: همه‌ی اثرهای جانبی ذخیره لاگ می‌شوند و آمارشان در p['_save_info'] می‌آید.
    اصلاح PM-6: به‌روزرسانی اهالی فقط با تأیید کاربر انجام می‌شود:
      update_resident=None → فقط وقتی کد ملی پرونده با ساکن موجود یکی باشد (تطبیق مطمئن)؛
      update_resident=True → به‌روزرسانی با تطبیق نامی هم (بعد از تأیید کاربر در رابط)؛
      update_resident=False → به‌روزرسانی نشود."""
    from . import geos as GEO
    from . import log as LOG
    db = repo.pull()
    info = {'geo': 0, 'stamped': 0, 'property': '', 'resident': ''}
    apply_engineer_fields(p, db)
    sync_engineers(p, db)
    set_end_date(p, db)
    assign_end_work(db, p)
    v = p['vals']
    # بانک خیابان‌ها/کوچه‌ها/پلاک‌ها: هر مقدار تازه‌ی فرم پروانه به بانک اضافه می‌شود (ماده ۱۸ نسخه ۷٫۷)
    try:
        info['geo'] = GEO.capture(db, v, owner=v.get('نام مالک') or v.get('نام متقاضی') or '', owner_nid=v.get('کد ملی') or '',
                                  hh=v.get('شماره خانوار') or '')
    except Exception as e:  # noqa: BLE001
        LOG.except_(db, 'permit.save.geo_capture', e)
    # شماره و تاریخ خودکار همه‌ی فرم‌های تیک‌دار (ماده ۱۱ اصلاحات ۷٫۸)
    try:
        info['stamped'] = stamp_forms(p, db)
    except Exception as e:  # noqa: BLE001
        LOG.except_(db, 'permit.save.stamp_forms', e)
    # صدور پروانه → ثبت ملک در بانک املاک (ماده ۳ اصلاحات ۷٫۸)
    try:
        prop_id = auto_property(p, db)
        if prop_id:
            info['property'] = str(prop_id)
    except Exception as e:  # noqa: BLE001
        LOG.except_(db, 'permit.save.auto_property', e)
    rr = None
    nid = v.get('کد ملی')
    if nid:
        rr = find_resident(db, nid)                      # تطبیق مطمئن: کد ملی
    if rr is None and update_resident is True:
        rr = find_resident(db, v.get('نام مالک') or v.get('نام متقاضی'))
    if not p.get('id'):
        p['id'] = new_id()
        p['by'] = repo.user['name']
        _auto_numbers(p, db)
        db['P'].append(p)
    else:
        db['P'] = [p if str(x['id']) == str(p['id']) else x for x in db['P']]
    if rr and update_resident is not False:
        _, created = upsert(db, from_values(v))
        info['resident'] = 'ثبت شد' if created else 'به‌روز شد'
        LOG.event(db, 'info', 'به‌روزرسانی اهالی پرونده %s: %s' % (v.get('شماره پروانه') or '', info['resident']), where='permit.save')
    p['_save_info'] = info
    # اصلاح FN-3: اقساط پرداخت‌شده به سند مالی تبدیل می‌شوند (پل پرداخت؛ هر قسط یک‌بار)
    try:
        from . import postings as PT
        info['posted'] = PT.sync_permit_pays(db, p, repo.user.get('name', ''))
    except Exception as e:  # noqa: BLE001
        LOG.except_(db, 'permit.save.postings', e)
    repo.save()
    return p


def duplicate_warnings(db, p):
    """پرونده‌های تکراری احتمالی (اصلاح PM-11): تطبیق کد ملی مالک + نشانی/پلاک، یا شماره پروانهٔ تکراری.
    خروجی: فهرست متن هشدار برای تأیید کاربر پیش از ذخیره."""
    out = []
    v = p.get('vals') or {}
    nid = en(str(v.get('کد ملی') or '')).strip()
    addr = norm_key(' '.join(z for z in (v.get('نشانی محل ساخت') or v.get('آدرس محل ساخت') or '',
                                         v.get('خیابان') or '', v.get('کوچه') or '', v.get('پلاک ساختمانی') or '') if z))
    for x in db.get('P') or []:
        if p.get('id') and str(x.get('id')) == str(p.get('id')):
            continue
        xv = x.get('vals') or {}
        xnid = en(str(xv.get('کد ملی') or xv.get('شماره ملی') or '')).strip()
        xaddr = norm_key(' '.join(z for z in (xv.get('نشانی محل ساخت') or xv.get('آدرس محل ساخت') or '',
                                              xv.get('خیابان') or '', xv.get('کوچه') or '', xv.get('پلاک ساختمانی') or '') if z))
        same_no = v.get('شماره پروانه') and xv.get('شماره پروانه') and str(v['شماره پروانه']) == str(xv['شماره پروانه'])
        same_owner_addr = nid and xnid and nid == xnid and addr and xaddr and addr == xaddr
        if same_no:
            out.append('شماره پروانه «%s» قبلاً در پرونده دیگری ثبت شده است.' % fa(xv['شماره پروانه']))
        elif same_owner_addr:
            out.append('پرونده‌ای با همان مالک (کد ملی %s) و همان نشانی/پلاک قبلاً ثبت شده است (%s).'
                       % (fa(nid), xv.get('شماره پروانه') or 'بدون شماره پروانه'))
    return out


# ------------------------------------------------------------------ استعلام‌ها و یادآورها (اصلاح PM-12)
def inquiry_add(db, p, org='', sent='', due='', note=''):
    """ثبت یک استعلام (مرجع، تاریخ ارسال، مهلت پاسخ) روی پرونده."""
    p.setdefault('inquiries', []).append({'id': new_id(), 'org': str(org or '').strip(), 'sent': en(str(sent or '')),
                                          'due': en(str(due or '')), 'answered': '', 'note': str(note or ''),
                                          'created': today()})
    return p['inquiries'][-1]


def inquiry_set(db, p, iid, answered='', due='', org='', sent='', note=''):
    """به‌روزرسانی استعلام؛ پر کردن «answered» یعنی پاسخ رسیده و یادآور قطع می‌شود."""
    for q in p.get('inquiries') or []:
        if str(q.get('id')) == str(iid):
            if answered is not None:
                q['answered'] = en(str(answered or ''))
            if due is not None:
                q['due'] = en(str(due or ''))
            if org:
                q['org'] = str(org).strip()
            if sent is not None:
                q['sent'] = en(str(sent or ''))
            if note is not None:
                q['note'] = str(note or '')
            return q
    return None


def inquiry_alerts(db, today=None):
    """استعلام‌های بدون پاسخ که مهلتشان رسیده/نزدیک است (یک روز قبل، همان روز و هر روز بعد) — اصلاح PM-12."""
    from . import jalali as JJ
    td = JJ.norm(today) if today else today_f()
    out = []
    for p in db.get('P') or []:
        v = p.get('vals') or {}
        for q in p.get('inquiries') or []:
            if str(q.get('answered') or '').strip():
                continue
            d = JJ.norm(q.get('due'))
            if not d or not td:
                continue
            left = JJ.days_between(td, d)
            if left is None or left > 1:
                continue
            out.append({'level': 'danger' if left < 0 else 'warn', 'tab': 'permit', 'id': p.get('id'),
                        'text': 'مهلت استعلام %s در پرونده «%s» %s' % (q.get('org') or 'مرجع',
                                                                        v.get('شماره پروانه') or p.get('title') or '—',
                                                                        'گذشته است' if left < 0 else ('فرداست' if left == 1 else 'امروز است'))})
    return out


def today_f():
    from .jalali import today as _t
    return _t()


def delete_permit(repo, id_):
    """حذف پرونده = انتقال به «حذف شده‌ها» (سطل بازیافت)؛ حذف قطعی فقط از سطل (نسخه ۷٫۵)."""
    from . import recycle as RB
    p = find(repo.db.get('P'), id_)
    if p is not None:
        v = p.get('vals') or {}
        RB.move(repo.db, 'P', p, ' '.join(x for x in (v.get('شماره پروانه') or '', v.get('نام مالک') or '') if x),
                repo.user.get('name', ''))
    tomb(repo.db, id_)
    repo.db['P'] = [p for p in repo.db['P'] if str(p['id']) != str(id_)]
    repo.save()


def pays_totals(p):
    """جمع عوارض قابل پرداخت، پرداخت‌شده و باقی‌مانده‌ی پرونده از جدول اقساط."""
    pays = p.get('pays') or []
    total = num(p.get('fee', {}).get('pay')) if p.get('fee') else 0.0
    if not total:
        total = sum(num(x.get('amount')) for x in pays)
    paid = sum(num(x.get('amount')) for x in pays if str(x.get('status') or '') == 'پرداخت‌شده')
    return {'total': total, 'paid': paid, 'remaining': max(0.0, total - paid) if total else 0.0}


def missing_required(p, db, keys=None):
    """فیلدهای ضروری خالی؛ اگر keys داده شود فقط برای همان فرم‌ها."""
    if keys is None:
        names = field_list(p, db)
    else:
        allowed = set(field_list(p, db))
        names = [v for k in keys for v in form_vars(db, k) if v in allowed]
    seen, out = set(), []
    for v in names:
        if v in REQ and v not in seen and str(p['vals'].get(v) or '').strip() == '':
            seen.add(v)
            out.append(v)
    return out


# ------------------------------------------------------------------ خروجی Word
def build_values(p, db):
    """مقادیر نهایی برای پر کردن فرم‌ها (V در pExp)."""
    cfg, vals = db['cfg'], p['vals']
    apply_engineer_fields(p, db)
    set_end_date(p, db)
    V = {k: (vals[k] if k[:2] == '__' else fa(vals[k])) for k in vals}
    V['تاریخ پایان عملیات'] = V.get('تاریخ اتمام عملیات ساختمانی') or V.get('تاریخ پایان عملیات') or ''
    V['تاریخ پایان عملیات ساختمانی'] = V.get('تاریخ اتمام عملیات ساختمانی') or ''
    V['مساحت مجاز'] = V.get('مساحت مجاز ساخت') or V.get('مساحت مجاز') or ''
    V['سطح مجاز اشغال'] = V.get('مساحت اشغال زمین') or V.get('سطح مجاز اشغال') or ''
    for k, x in auto_values(cfg).items():
        if x:
            V[k] = x
    for k, src in DER.items():
        if not V.get(k):
            V[k] = V.get(src) or ''
    # شماره و تاریخ تعهدنامه / برگه تعهد نظارت: اولویت با شماره صادره اختصاصی فرم ۵/۶/۷ (ماده ۱۱ اصلاحات ۷٫۸)
    def _ov(o):
        kk = next((str(x) for x in p['tids'] if pk(db, x) and order_name(pk(db, x)['n']) == o), '')
        return form_overrides(p, kk) if kk else {}

    _ov5, _ov6, _ov7 = _ov(5), _ov(6), _ov(7)
    for k in ('شماره برگه تعهد نظارت', 'شماره تعهدنامه'):
        if not V.get(k):
            ov = _ov7 if k == 'شماره برگه تعهد نظارت' else (_ov5 or _ov6)
            V[k] = ov.get('شماره صادره') or ov.get('شماره ثبت') or V.get('شماره ثبت') or ''
    if not V.get('تاریخ تعهدنامه'):
        V['تاریخ تعهدنامه'] = (_ov5 or _ov6).get('تاریخ صادره') or (_ov7.get('تاریخ صادره') if _ov7.get('تاریخ صادره') else V.get('تاریخ')) or ''
    # شماره و تاریخ گزارش‌های ۱ تا ۴ (فرم ۱۳) از فرم‌های ۹ تا ۱۲ (ماده ۱۷-m)
    stage_keys = [str(k) for k in p['tids'] if pk(db, k) and order_name(pk(db, k)['n']) in (9, 10, 11, 12)]
    for i in (1, 2, 3, 4):
        no_k, dt_k = 'شماره گزارش %s' % fa(i), 'تاریخ گزارش %s' % fa(i)   # رقم فارسی مثل خود قالب
        if V.get(no_k) or V.get(dt_k):
            continue
        if i - 1 < len(stage_keys):
            ov = form_overrides(p, stage_keys[i - 1])
            if not V.get(no_k):
                # شماره صادره اختصاصی فرم ۹ تا ۱۲ (ماده ۱۱ اصلاحات ۷٫۸)؛ جایگزین قدیمی: شماره وارده
                V[no_k] = ov.get('شماره صادره') or ov.get('شماره ثبت') or V.get('شماره ثبت') or ''
            if not V.get(dt_k):
                V[dt_k] = ov.get('تاریخ صادره') or ov.get('تاریخ') or V.get('تاریخ') or ''
    # خط شماره/تاریخ اخطاریه برای فرم ۱۴ (ماده ۹ اصلاحات ۷٫۸)
    if not V.get('خط اخطاریه'):
        if V.get('شماره اخطاریه'):
            V['خط اخطاریه'] = 'شماره اخطاریه %s — مورخ %s' % (V['شماره اخطاریه'], V.get('تاریخ اخطاریه') or '')
        else:
            V['خط اخطاریه'] = 'شماره ثبت %s — مورخ %s' % (V.get('شماره ثبت') or '', V.get('تاریخ') or '')
    # شرح تخلف از گزینه‌های پنجره پرونده (فرم ۱۴ و ۱۵ — ماده ۱۷-ن)
    if not V.get('شرح تخلف'):
        V['شرح تخلف'] = violation_text(p)
    if not V.get('نشانی ملک'):
        V['نشانی ملک'] = address_from(V)
    for k, x in derive(p).items():
        if not V.get(k):
            V[k] = x
    for x in ('شمال', 'شرق', 'جنوب', 'غرب'):
        if not V.get('ابعاد موجود ' + x):
            V['ابعاد موجود ' + x] = V.get('ابعاد سند ' + x) or ''
        if not V.get('ابعاد باقیمانده ' + x):
            V['ابعاد باقیمانده ' + x] = V['ابعاد موجود ' + x]
    for a in ('X', 'Y'):
        if V.get(a + ' مرکز زمین'):
            continue
        s = n = 0
        for i in (1, 2, 3, 4):
            x = num(vals.get('%s نقطه %s' % (a, fa(i))))
            if x:
                s += x
                n += 1
        if n == 4:
            V[a + ' مرکز زمین'] = fnum(s / 4)
    # مختصات تقریبی فرم استعلام از چهار نقطه انتخاب‌شده روی تصویر، در صورت کالیبراسیون، محاسبه می‌شوند.
    approx = (p.get('map') or {}).get('approx') or []
    cfg_map = cfg
    affine = cfg_map.get('map_affine') or {}
    map_record = p.get('map') or {}
    same_map_base = bool(cfg_map.get('map_image_id')) and str(map_record.get('base_image_id') or '') == str(cfg_map.get('map_image_id'))
    if len(approx) == 4 and same_map_base and affine and 'x' in affine and 'y' in affine:
        try:
            from .mapgeo import apply_affine, transform_xy
            for i, (px, py) in enumerate(approx, 1):
                mx = apply_affine(affine, px, py, 'x')
                my = apply_affine(affine, px, py, 'y')
                fx, fy = transform_xy(mx, my, cfg_map.get('map_crs'), cfg_map.get('foundation_crs'))
                V['X تقریبی نقطه %s' % fa(i)] = fa(fnum(fx))
                V['Y تقریبی نقطه %s' % fa(i)] = fa(fnum(fy))
        except Exception:
            pass
    # سازگاری با پرونده‌های قدیمی: اگر مختصات در فرم ثبت نشده ولی از نسخه قبلی در map ذخیره شده‌اند،
    # مقادیر قدیمی فقط برای خروجی خوانده می‌شوند. در پرونده‌های جدید منبع اصلی همان فیلدهای X/Y است.
    legacy_exact = (p.get('map') or {}).get('exact') or []
    if len(legacy_exact) == 5:
        for i, point in enumerate(legacy_exact[:4], 1):
            x = point.get('x', point.get('lon'))
            y = point.get('y', point.get('lat'))
            if not V.get('X نقطه %s' % fa(i)):
                V['X نقطه %s' % fa(i)] = fa(fnum(x))
            if not V.get('Y نقطه %s' % fa(i)):
                V['Y نقطه %s' % fa(i)] = fa(fnum(y))
        fifth = legacy_exact[4]
        if not V.get('X نقطه موقعیت ملک'):
            V['X نقطه موقعیت ملک'] = fa(fnum(fifth.get('x', fifth.get('lon'))))
        if not V.get('Y نقطه موقعیت ملک'):
            V['Y نقطه موقعیت ملک'] = fa(fnum(fifth.get('y', fifth.get('lat'))))
        if not V.get('X مرکز زمین'):
            V['X مرکز زمین'] = V.get('X نقطه موقعیت ملک', '')
        if not V.get('Y مرکز زمین'):
            V['Y مرکز زمین'] = V.get('Y نقطه موقعیت ملک', '')
    # مختصات X/Y پاسخ بنیاد فقط از فیلدهای پرونده خوانده می‌شوند؛ پنجره نقشه ورود مجدد ندارد.
    V['__درخت'] = '1' if vals.get('وضعیت درختکاری') == 'زمین مشجر' else ''
    V['عکس کروکی'] = str(p.get('croq') or 0)
    V['سیستم مختصات'] = fa(str((db.get('cfg') or {}).get('map_crs') or '').strip())
    # ملاحظات ساختاریافته استعلام‌ها، در صورت وجود متغیر متناظر در قالب Word
    inquiry_lines = []
    for item in p.get('inquiries') or []:
        if item.get('status') == 'دریافت شده':
            parts = []
            if item.get('number'):
                parts.append('شماره ' + fa(item['number']))
            if item.get('date'):
                parts.append('مورخه ' + fa(item['date']))
            authority = str(item.get('authority') or '').strip()
            if parts or authority:
                inquiry_lines.append('بر اساس نامه ' + ' '.join(parts) + (' ' if parts else '') + authority)
        elif item.get('status'):
            inquiry_lines.append('وضعیت استعلام ' + str(item.get('authority') or item.get('kind') or '') + ': ' + item['status'])
    extra_notes = str(p.get('notes') or '').strip()
    V['ملاحظات'] = '\n'.join(inquiry_lines + ([extra_notes] if extra_notes else []))
    V['استعلام‌ها'] = '\n'.join(inquiry_lines)
    return V


def coords_dsl(V):
    """بلوک DSL «مختصات گوشه‌های ملک» برای فرم استعلام؛ فقط نقاط دارای مقدار."""
    def has(k):
        return str(V.get(k) or '').strip() not in ('', '۰', '0')
    rows = []
    pts = [i for i in (1, 2, 3, 4) if has('X نقطه %s' % fa(i)) or has('Y نقطه %s' % fa(i))]
    if not pts and not (has('X نقطه موقعیت ملک') or has('X مرکز زمین')):
        return ''
    out = ['@h مختصات گوشه‌های ملک (Utm؛ سیستم مختصات: {{سیستم مختصات}}):',
           '@G[1,1.1,1.1]', '@g گوشه | X | Y']
    for i in pts:
        out.append('@g نقطه %s | {{X نقطه %s}} | {{Y نقطه %s}}' % (fa(i), fa(i), fa(i)))
    if has('X نقطه موقعیت ملک'):
        out.append('@r نقطه موقعیت ملک: X {{X نقطه موقعیت ملک}} | Y {{Y نقطه موقعیت ملک}}')
    if has('X مرکز زمین'):
        out.append('@r مرکز زمین: X {{X مرکز زمین}} | Y {{Y مرکز زمین}}')
    return '\n'.join(out)


def export_spec(p, db, only=None):
    """(نام فایل خروجی، spec برای make_docs) فرم‌های انتخاب‌شده (یا فقط کلید only)."""
    cfg = db['cfg']
    V = build_values(p, db)
    lh, sig = cfg.get('lh', '1'), signature(cfg)
    ds = []
    ordered = sorted([str(k) for k in p['tids'] if pk(db, k) and (only is None or str(k) == str(only))], key=lambda k: (order_name(pk(db, k)['n']), pk(db, k)['n']))
    for i, k in enumerate(ordered):
        t = pk(db, k)
        nm = '%d-%s.docx' % (i + 1, t['n'])
        # فرم استعلام از کروکی تقریبی و پیش‌نویس پروانه از کروکی مختصات‌دار استفاده می‌کند.
        form_values = dict(V)
        is_inquiry = order_name(t['n']) <= 1 or 'استعلام' in t['n']
        form_values['عکس کروکی'] = str((p.get('croq1') if is_inquiry else p.get('croq')) or 0)
        form_values['عکس کروکی تقریبی'] = str(p.get('croq1') or 0)
        # شماره و تاریخ خودکار این فرم (ماده ۱۱ اصلاحات ۷٫۸): صادره یا وارده + جایگزین شماره ثبت
        _st = stamp_label(p, k)
        form_values['خط شماره فرم'] = _st or ('شماره ثبت %s — مورخ %s' % (V.get('شماره ثبت') or '', V.get('تاریخ') or ''))
        # شماره و تاریخ نامه وارده اختصاصی هر فرم (ماده ۱۷-h) — فقط مقادیر پرشده
        form_values.update(form_overrides(p, k))
        if k[0] == 't':
            raw = t['txt'].replace('@floorsc', floors_markup(p, 'fl', 'c')).replace('@floors2', floors_markup(p, 'fl2', 'p')) \
                .replace('@floors', floors_markup(p, 'fl', 'p'))
            from .variables import fill
            tx = fill(raw, form_values, blank=True, bold=True)
            tx = re.sub(r'\n{3,}', '\n\n', tx)
            tx = re.sub(r'@(sketch|sf)\[([^\]]*)\]', lambda m: '@%s[' % m.group(1) + re.sub('[\u0001\u0002]', '', m.group(2)) + ']', tx)
            # فرم‌هایی که مارکر تصویری نقشه دارند باید از رندرکننده فرم استفاده کنند؛
            # مسیر ساده build_docx فقط متن می‌ساخت و @sf/@sketch را به تصویر Word تبدیل نمی‌کرد.
            has_map_image = bool(re.search(r'@(sf|sketch)\[', tx))
            # نسخه ۷٫۷ (ماده ۱۷-ز): همه‌ی فرم‌های سربرگ‌دار داخل سربرگ دهیاری رندر می‌شوند —
            # قبلاً فرم‌های ۴ تا ۷ و ... خارج از سربرگ و با سربرگ متنی ساخته می‌شدند و جا نمی‌گرفتند.
            if t.get('lh'):
                fm = t['n'].split(':')
                txt = tx if t.get('plain') else '@f ' + fm[0] + '\n@t ' + ':'.join(fm[1:]).strip() + '\n' + tx
                form = {'txt': txt, 'lhid': -1 if t.get('plain') else (_lhead_id(db, cfg) or 0),
                        'map': {'شماره': V.get('شماره ثبت', ''), 'تاریخ': V.get('تاریخ', ''),
                                'پیوست': V.get('پیوست') or 'ندارد'}}
                if t.get('fz'):
                    form['fz'] = t['fz']
                paper = t.get('paper') or ('A5' if 'تمدید' in t['n'] else None)
                if paper and t.get('plain'):
                    form.update(paper=paper, margin=t.get('margin') or 12, size=t.get('size') or 11)
                ds.append({'name': nm, 'form': form})
            else:
                blocks = flat(header(cfg, lh), P(t['n'], {'b': 1, 'z': 32, 'j': 'center', 'af': 240}),
                              PS(tx, {'j': 'both'}),
                              None if t.get('nosig') else P(sig, {'b': 1, 'j': 'right', 'bf': 600}))
                ds.append({'name': nm, 'lh': lh, 'blocks': blocks})
        else:
            ds.append({'name': nm, 'tid': t['id'], 'map': form_values})
    n2 = re.sub(r'[\\/:*?"<>|]', '-', p.get('title') or 'پرونده')
    fname = '%s-%s' % (n2, ds[0]['name']) if len(ds) == 1 else 'پروانه-%s.zip' % n2
    if only is not None and ds:
        fname = ds[0]['name']
    return fname, {'docs': ds}


# ------------------------------------------------------------------ خروجی PDF کامل و نسخه‌ی فشرده‌ی چاپی
def form_dsl(p, db, key, compact=False):
    """(عنوان، متن DSL نهایی، شناسه‌ی کروکی) برای یک فرم متنی؛ قالب‌های Word سفارشی فقط خروجی Word دارند."""
    from . import permit_outputs as PO
    t = pk(db, key)
    if not t:
        raise ValueError('فرم پیدا نشد.')
    if str(key)[0] != 't':
        raise ValueError('این فرم یک قالب Word سفارشی است و فقط خروجی Word دارد.')
    apply_engineer_fields(p, db)
    V = build_values(p, db)
    is_inquiry = order_name(t['n']) <= 1 or 'استعلام' in t['n']
    croq = (p.get('croq1') if is_inquiry else p.get('croq')) or 0
    fv = dict(V)
    fv['عکس کروکی'] = str(croq)
    fv['عکس کروکی تقریبی'] = str(p.get('croq1') or 0)
    # شماره و تاریخ خودکار همین فرم (ماده ۱۱ اصلاحات ۷٫۸)
    _st = stamp_label(p, key)
    fv['خط شماره فرم'] = _st or ('شماره ثبت %s — مورخ %s' % (V.get('شماره ثبت') or '', V.get('تاریخ') or ''))
    # شماره و تاریخ نامه وارده اختصاصی همین فرم (ماده ۱۷-h)
    fv.update(form_overrides(p, key))
    raw = t['txt'].replace('@floorsc', floors_markup(p, 'fl', 'c')).replace('@floors2', floors_markup(p, 'fl2', 'p')) \
        .replace('@floors', floors_markup(p, 'fl', 'p'))
    text = PO.compact_text(raw, fv, has_croquis=bool(croq)) if compact else PO.full_text(raw, fv)
    text = re.sub(r'@(sketch|sf)\[([^\]]*)\]', lambda m: '@%s[' % m.group(1) + re.sub('[\u0001\u0002]', '', m.group(2)) + ']', text)
    if not t.get('plain'):
        fm = t['n'].split(':', 1)
        head = '@f ' + fm[0] + '\n' + ('@t ' + fm[1].strip() + '\n' if len(fm) > 1 and fm[1].strip() else '')
        text = head + text
    return t['n'], text, int(croq or 0)


def archive_name(p, title, version):
    n = re.sub(r'[\\/:*?"<>|]', '-', str(p.get('title') or (p.get('vals') or {}).get('نام مالک') or 'پرونده'))
    t = re.sub(r'[\\/:*?"<>|]', '-', str(title))[:60]
    return '%s-%s-v%d.pdf' % (n, t, version)


def next_version(p, form_title):
    return 1 + max([a.get('version', 0) for a in p.get('archive') or [] if a.get('form') == form_title] or [0])


def add_archive_version(p, att, form_title, by, date):
    """هر PDF کامل یک «نسخه‌ی» تازه است و هرگز نسخه‌ی قبلی را بازنویسی نمی‌کند."""
    arch = p.setdefault('archive', [])
    version = next_version(p, form_title)
    entry = {'id': att['id'], 'name': att['name'], 'size': att.get('size', 0), 'form': form_title, 'version': version,
             'date': date, 'by': by}
    arch.append(entry)
    return entry
