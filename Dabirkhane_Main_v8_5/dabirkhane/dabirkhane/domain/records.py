"""منطق عمومی رکوردهای ماژول‌ها: ساخت، اعتبارسنجی، جستجو، محاسبات و هشدارها (بدون وابستگی به رابط)."""
from . import jalali as J
from .dbmodel import find, tomb
from .ids import new_id
from . import payroll as PAYROLL
from . import todo as TODO
from .schemas import (CP_FINAL, CT_FINAL, PJ_FINAL, SCHEMAS, TD_FINAL, WF_FINAL)
from .textutil import en, fa, fmt, norm_key, num


# ----------------------------------------------------------------------------- شماره‌گذاری
def next_seq(db, key, prefix):
    """شماره‌ی بعدی مثل «ش-۱۴۰۵/۳»؛ شمارنده هر سال از نو شروع می‌شود."""
    seq = db.setdefault('cfg', {}).setdefault('seq', {})
    year = int(J.today()[:4])
    c = seq.setdefault(key, {'yr': year, 'n': 0})
    if c.get('yr') != year:
        c['yr'], c['n'] = year, 0
    c['n'] += 1
    return '%s%d/%d' % (prefix, year, c['n'])


# ----------------------------------------------------------------------------- نمایش لینک‌ها
def items(db, key):
    return db.get(key) or []


def full_name(r):
    return r.get('fullName') or ' '.join(x for x in (r.get('name'), r.get('family')) if x).strip()


def link_title(db, key, id_):
    """عنوان قابل‌نمایش رکورد مرتبط؛ اگر حذف شده باشد «(حذف‌شده)»."""
    if id_ in (None, '', 0, '0'):
        return ''
    r = find(items(db, key), id_)
    if r is None:
        return '(حذف‌شده)'
    return display_label(db, key, r)


def display_label(db, key, r):
    """عنوان نمایشی مستقیم از خود رکورد (بدون جستجوی خطی) — برای ساختن سریع فهرست‌های بزرگ."""
    if key == 'H':
        return full_name(r) or 'بدون نام'
    if key == 'S':
        return 'جلسه %s — %s' % (fa(r.get('no') or '؟'), fa(r.get('date') or ''))
    if key == 'P':
        v = r.get('vals') or {}
        return '%s – %s' % (v.get('شماره پروانه') or 'پرونده', v.get('نام مالک') or '')
    if key in SCHEMAS:
        return record_title(db, SCHEMAS[key], r)
    return str(r.get('id'))


def resident_label(r):
    """نمایش فرد در فهرست‌های انتخاب: نام و نام خانوادگی – فرزند پدر – کد ملی (تا افراد هم‌نام جدا شوند)."""
    parts = [full_name(r) or 'بدون نام']
    if str(r.get('father') or '').strip():
        parts.append('فرزند ' + str(r['father']).strip())
    if str(r.get('nid') or '').strip():
        parts.append('کد ملی ' + str(r['nid']).strip())
    return ' – '.join(parts)


def link_label(db, key, id_):
    """عنوان برای فهرست‌های انتخاب (نه برای متن نامه/فرم): اهالی با نام پدر و کد ملی نمایش داده می‌شوند."""
    if key == 'H':
        r = find(items(db, 'H'), id_)
        if r is not None:
            return resident_label(r)
    return link_title(db, key, id_)


def owner_names(db, prop):
    return '، '.join(n for n in (link_title(db, 'H', o.get('resident')) for o in prop.get('owners') or []) if n and n != '(حذف‌شده)')


def record_title(db, schema, r):
    k = schema.key
    if k == 'PR':
        owners = owner_names(db, r)
        where = ' '.join(x for x in (r.get('neighborhood'), r.get('street'), r.get('alley'), ('پلاک ' + r['plak']) if r.get('plak') else '') if x)
        return ' | '.join(x for x in (r.get('code'), owners, where) if x) or 'ملک بدون مشخصات'
    if k == 'A':
        return ' '.join(x for x in (r.get('name'), ('(%s)' % r['code']) if r.get('code') else '') if x)
    if k == 'OR':
        return r.get('name') or 'بدون نام'
    if k == 'PS':
        return ' '.join(x for x in (r.get('name'), r.get('family')) if x) or 'بدون نام'
    if k == 'PY':
        return ' | '.join(x for x in (r.get('no'), link_title(db, 'PS', r.get('person')), fa(r.get('month') or '')) if x)
    if k == 'FN':
        return '%s %s %s' % (r.get('no') or '', r.get('kind') or '', fmt(num(r.get('amount'))) if r.get('amount') else '')
    for key in ('title', 'subject', 'name'):
        if r.get(key):
            return ' '.join(x for x in (r.get('no'), r[key]) if x)
    return r.get('no') or str(r.get('id'))


def cell_text(db, schema, f, r):
    v = r.get(f.key)
    if f.kind == 'link':
        return link_title(db, f.link, v) or '—'
    if f.kind == 'money':
        return fmt(num(v)) if str(v or '').strip() else '—'
    if f.kind == 'pct':
        return fa(str(v)) + '٪' if str(v or '').strip() else '—'
    if f.kind == 'bool':
        return 'بله' if str(v) in ('1', 'True', 'true') else 'خیر'
    if f.kind == 'date':
        return fa(v) if v else '—'
    if f.key in ('code', 'no', 'plak', 'reg_plak', 'postal', 'phone', 'area', 'built_area'):
        return fa(v) if v not in (None, '') else '—'
    return str(v) if v not in (None, '') else '—'


# ----------------------------------------------------------------------------- ساخت و ذخیره
def new_record(db, schema, user=None, numbered=True):
    r = {'id': new_id(), 'atts': [], 'created': J.today(), 'by': (user or {}).get('name', '')}
    for f in schema.fields:
        r[f.key] = f.default
    for s in schema.subs:
        r[s.key] = []
    if schema.number and numbered:
        assign_number(db, schema, r)
    if schema.field('date') and not r.get('date'):
        r['date'] = J.today()
    return r


def number_key(schema):
    """کلید فیلد شماره‌ی خودکار: اولین فیلد با کلید «no» یا «code» (هر جای فرم)."""
    f = next((f for f in schema.fields if f.key in ('no', 'code')), None)
    return f.key if f else 'no'


def assign_number(db, schema, r):
    """شماره‌ی خودکار را فقط وقتی می‌دهد که رکورد واقعاً ذخیره می‌شود (تا شماره‌ی هدررفته نداشته باشیم)
    و اگر کاربر دیگری همان شماره را گرفته بود، شماره‌ی تازه می‌دهد."""
    if not schema.number:
        return r
    k = number_key(schema)
    taken = {str(x.get(k)) for x in items(db, schema.key) if str(x.get('id')) != str(r.get('id'))}
    if not r.get(k) or str(r[k]) in taken:
        r[k] = next_seq(db, *schema.number)
        while r[k] in taken:
            r[k] = next_seq(db, *schema.number)
    return r


def new_sub_row(sub):
    row = {'id': new_id()}
    for f in sub.fields:
        row[f.key] = f.default
    return row


def validate(db, schema, r):
    """فهرست خطاهای قطعی؛ خالی یعنی ذخیره مجاز است."""
    errs = []
    for f in schema.fields:
        v = r.get(f.key)
        if f.required and not str(v if v is not None else '').strip():
            errs.append('«%s» را وارد کنید.' % f.label)
        if f.kind == 'date' and str(v or '').strip() and not J.parse(v):
            errs.append('تاریخ «%s» معتبر نیست (قالب درست: ۱۴۰۵/۰۲/۱۰).' % f.label)
        if f.kind == 'time' and str(v or '').strip() and not J.norm_time(v):
            errs.append('ساعت «%s» معتبر نیست (قالب درست: ۱۴:۳۰).' % f.label)
        if f.kind in ('money', 'int', 'pct') and str(v or '').strip():
            t = en(str(v)).replace(',', '').replace('٬', '').strip()
            try:
                x = float(t)
            except ValueError:
                errs.append('«%s» باید عدد باشد.' % f.label)
                continue
            if x < 0 and f.key != 'delta':
                errs.append('«%s» نمی‌تواند منفی باشد.' % f.label)
            if f.kind == 'pct' and x > 100:
                errs.append('«%s» نمی‌تواند بیشتر از ۱۰۰ باشد.' % f.label)
    for s in schema.subs:
        for i, row in enumerate(r.get(s.key) or [], 1):
            for f in s.fields:
                v = row.get(f.key)
                if f.required and not str(v or '').strip():
                    errs.append('در جدول «%s» ردیف %s، «%s» خالی است.' % (s.label, fa(i), f.label))
                if f.kind == 'date' and str(v or '').strip() and not J.parse(v):
                    errs.append('در جدول «%s» ردیف %s تاریخ معتبر نیست.' % (s.label, fa(i)))
                if f.kind == 'pct' and str(v or '').strip():
                    try:
                        if not 0 <= float(en(str(v))) <= 100:
                            errs.append('در جدول «%s» ردیف %s درصد باید بین ۰ تا ۱۰۰ باشد.' % (s.label, fa(i)))
                    except ValueError:
                        errs.append('در جدول «%s» ردیف %s درصد عددی نیست.' % (s.label, fa(i)))
    if schema.key == 'PS':
        # اصلاح SE-3: اعتبارسنجی checksum کد ملی پرسنل
        from .textutil import nid_state
        _st = nid_state(r.get('nid'))
        if _st == 'short':
            errs.append('کد ملی باید ۱۰ رقم باشد.')
        elif _st == 'sum':
            errs.append('کد ملی با الگوریتم کنترل نمی‌خواند؛ رقم آخر را بررسی کنید.')
    if schema.key == 'PY':
        m = en(str(r.get('month') or '')).strip()
        parts = m.split('/')
        if not (len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit() and 1200 <= int(parts[0]) <= 1700 and 1 <= int(parts[1]) <= 12):
            errs.append('ماه حقوق را به شکل ۱۴۰۵/۰۸ وارد کنید.')
        else:
            r['month'] = '%04d/%02d' % (int(parts[0]), int(parts[1]))
        for x in db.get('PY') or []:
            if str(x.get('id')) != str(r.get('id')) and str(x.get('person')) == str(r.get('person')) and en(str(x.get('month') or '')) == r.get('month'):
                errs.append('برای این فرد در این ماه قبلاً فیش حقوق ثبت شده است.')
                break
    if schema.key == 'CT':
        a, b = J.norm(r.get('start')), J.norm(r.get('end'))
        if a and b and a > b:
            errs.append('تاریخ پایان قرارداد نباید قبل از تاریخ شروع باشد.')
    if schema.key == 'PJ':
        a, b = J.norm(r.get('start')), J.norm(r.get('end_plan'))
        if a and b and a > b:
            errs.append('پایان طبق برنامه نباید قبل از تاریخ شروع باشد.')
    if schema.key == 'FN' and r.get('category'):
        # ماده ۹ اصلاحات ۸٫۰: سرفصل سند مالی از درخت بودجه انتخاب می‌شود؛ نوع کد از خود درخت کنترل می‌شود
        from . import budget as BG
        bk = BG.kind_of_label(db, r['category'])
        if bk:
            if r.get('kind') == 'درآمد' and bk != BG.INCOME:
                errs.append('برای درآمد، سرفصل درآمدی انتخاب کنید.')
            if r.get('kind') == 'هزینه' and bk != BG.EXPENSE:
                errs.append('برای هزینه، سرفصل هزینه‌ای انتخاب کنید.')
        else:
            if r.get('kind') == 'درآمد' and r['category'] not in _income_cats():
                errs.append('برای درآمد، سرفصل درآمدی انتخاب کنید.')
            if r.get('kind') == 'هزینه' and r['category'] in _income_cats():
                errs.append('برای هزینه، سرفصل هزینه‌ای انتخاب کنید.')
    if schema.key == 'DL':
        # بخش ۱–۷ سند الزامات: با فعال‌شدن «نیاز به پیگیری بعدی»، ورود تاریخ و ساعت پیگیری الزامی است
        if str(r.get('follow') or '') in ('1', 'True', 'true'):
            if not str(r.get('follow_date') or '').strip():
                errs.append('«تاریخ پیگیری» را وارد کنید (نیاز به پیگیری بعدی فعال است).')
            if not str(r.get('follow_time') or '').strip():
                errs.append('«ساعت پیگیری» را وارد کنید (نیاز به پیگیری بعدی فعال است).')
    if schema.key == 'PT':
        # بخش ۱۸–۶ سند الزامات: جلوگیری از ثبت تکراری طرف حساب (هم‌نام + هم فروشگاه)
        from .textutil import norm_key as _nk
        key = (_nk(r.get('name')), _nk(r.get('shop')))
        if key[0]:
            for x in db.get('PT') or []:
                if str(x.get('id')) == str(r.get('id') or ''):
                    continue
                if (_nk(x.get('name')), _nk(x.get('shop'))) == key:
                    errs.append('طرف حساب «%s» با همین نام و فروشگاه قبلاً ثبت شده است؛ از فهرست همان مورد استفاده کنید.' % (x.get('name') or ''))
                    break
    return errs


def _income_cats():
    from .schemas import INCOME_CATS
    return INCOME_CATS


def upsert(db, schema, r):
    for f in schema.fields:
        if f.kind == 'time' and r.get(f.key):
            r[f.key] = J.norm_time(r[f.key]) or r[f.key]
    if schema.key == 'PY':
        PAYROLL.apply(db, r)
    if schema.key == 'SV':
        # اصلاح FN-3: خدمت پرداخت‌شده به سند مالی تبدیل می‌شود (پل پرداخت)
        try:
            from . import postings as PT
            PT.sync_service(db, r, user=r.get('by') or '')
        except Exception:  # noqa: BLE001
            pass
    lst = db.setdefault(schema.key, [])
    for i, x in enumerate(lst):
        if str(x.get('id')) == str(r['id']):
            lst[i] = r
            return r
    lst.append(r)
    return r


def delete(db, schema, id_, by=''):
    """حذف = انتقال به «حذف شده‌ها» (سطل بازیافت)؛ حذف قطعی فقط از سطل انجام می‌شود."""
    from . import recycle as RB
    r = find(items(db, schema.key), id_)
    if r is not None:
        RB.move(db, schema.key, r, record_title(db, schema, r), by)
    lst = db.get(schema.key) or []
    db[schema.key] = [x for x in lst if str(x.get('id')) != str(id_)]
    tomb(db, id_)


def is_final(schema, r):
    st = r.get('status')
    return st in {'PJ': PJ_FINAL, 'CP': CP_FINAL, 'CT': CT_FINAL, 'WF': WF_FINAL, 'TD': TD_FINAL}.get(schema.key, ())


# ----------------------------------------------------------------------------- جستجو
def haystack(db, schema, r, link_maps=None):
    parts = [str(r.get(k) or '') for k in schema.search]
    for f in schema.fields:
        if f.kind == 'link' and r.get(f.key):
            v = str(r.get(f.key))
            if link_maps is not None:
                parts.append((link_maps.get(f.key) or {}).get(v) or link_title(db, f.link, r.get(f.key)))
            else:
                parts.append(link_title(db, f.link, r.get(f.key)))
    if schema.key == 'PR':
        parts.append(owner_names(db, r))
        for o in r.get('owners') or []:
            h = find(items(db, 'H'), o.get('resident'))
            if h:
                parts.append(str(h.get('nid') or ''))
    return norm_key(' '.join(parts))


def search(db, schema, text='', status=''):
    q = norm_key(text)
    out = []
    # نقشه‌ی عناوین پیوندها یک بار برای کل جستجو ساخته می‌شود (به‌جای جستجوی خطی برای هر ردیف)
    link_maps = {}
    for f in schema.fields:
        if f.kind == 'link':
            link_maps[f.key] = {str(r.get('id')): display_label(db, f.link, r) for r in items(db, f.link)}
    for r in items(db, schema.key):
        if status and schema.status and r.get(schema.status) != status:
            continue
        if q and q not in haystack(db, schema, r, link_maps):
            continue
        out.append(r)
    key = schema.sort_date
    if schema.key == 'TD':      # برنامه‌های باز بالا و به ترتیب نزدیک‌ترین تاریخ
        out.sort(key=lambda r: (r.get('status') != TODO.OPEN, J.norm(r.get(key)), str(r.get('time') or '')))
    else:
        out.sort(key=lambda r: (J.norm(r.get(key)) if key else '', r.get('id') or 0), reverse=True)
    return out


# ----------------------------------------------------------------------------- محاسبات هر ماژول
def _sum(rows, key):
    return sum(num(x.get(key)) for x in rows or [])


def project_stats(r):
    last = None
    for p in sorted(r.get('progress') or [], key=lambda x: (J.norm(x.get('date')), x.get('id') or 0)):
        last = p
    physical = num(last.get('physical')) if last else 0.0
    amount = num(r.get('amount'))
    paid = _sum(r.get('statements'), 'paid')
    return {'funding': _sum(r.get('funding'), 'amount'), 'received': _sum(r.get('funding'), 'received'),
            'statements': _sum(r.get('statements'), 'amount'), 'paid': paid, 'physical': physical,
            'financial': (paid / amount * 100.0) if amount else 0.0, 'amount': amount, 'credit': num(r.get('credit'))}


def contract_stats(r, today=None):
    today = today or J.today()
    ams = sorted(r.get('amendments') or [], key=lambda x: (J.norm(x.get('date')), x.get('id') or 0))
    end = J.norm(r.get('end'))
    for a in ams:
        if J.norm(a.get('new_end')):
            end = J.norm(a['new_end'])
    if not end and J.norm(r.get('start')) and num(r.get('duration')):
        end = J.add_months(J.norm(r['start']), int(num(r['duration'])))
    left = J.days_between(today, end) if end else None
    return {'amount': num(r.get('amount')) + _sum(ams, 'delta'), 'end': end, 'days_left': left}


def contract_alert(r, today=None):
    """'expired' | 'expiring' | ''"""
    if r.get('status') != 'فعال':
        return ''
    st = contract_stats(r, today)
    if st['days_left'] is None:
        return ''
    if st['days_left'] < 0:
        return 'expired'
    if st['days_left'] <= int(num(r.get('alert_days')) or 30):
        return 'expiring'
    return ''


def overdue(schema, r, today=None):
    today = today or J.today()
    if is_final(schema, r):
        return False
    key = {'CP': 'due', 'WF': 'due', 'PJ': 'end_plan'}.get(schema.key)
    d = J.norm(r.get(key)) if key else ''
    return bool(d and d < today)


def asset_next_service(r):
    rows = sorted(r.get('maint') or [], key=lambda x: (J.norm(x.get('date')), x.get('id') or 0))
    if rows and J.norm(rows[-1].get('next_due')):
        return J.norm(rows[-1]['next_due'])
    interval = int(num(r.get('service_days')))
    if interval:
        base = J.norm(rows[-1].get('date')) if rows else J.norm(r.get('purchase_date'))
        return J.add_days(base, interval) if base else ''
    return ''


def flag(schema, r, today=None):
    """برچسب هشدار یک ردیف در فهرست (مثل «معوق»، «منقضی»)؛ خالی یعنی هشداری نیست."""
    today = today or J.today()
    k = schema.key
    if k in ('CP', 'WF', 'PJ') and overdue(schema, r, today):
        return 'معوق'
    if k == 'CT':
        return {'expired': 'منقضی', 'expiring': 'نزدیک پایان'}.get(contract_alert(r, today), '')
    if k == 'TD':
        return 'منقضی' if r.get('status') == TODO.EXPIRED else ''
    if k == 'A':
        n = asset_next_service(r)
        return 'سرویس معوق' if n and n < today and r.get('tech_status') != 'از رده خارج' else ''
    return ''


def summary_lines(db, schema, r, today=None):
    """خطوط محاسبه‌شده‌ی فقط‌خواندنی که زیر فرم نشان داده می‌شود."""
    k, out = schema.key, []
    if k == 'PJ':
        s = project_stats(r)
        out += ['جمع منابع تأمین اعتبار: %s ریال (دریافت‌شده: %s)' % (fmt(s['funding']), fmt(s['received'])),
                'جمع صورت‌وضعیت‌ها: %s ریال · پرداخت‌شده: %s ریال' % (fmt(s['statements']), fmt(s['paid'])),
                'پیشرفت فیزیکی: %s٪ · پیشرفت مالی (پرداخت به مبلغ قرارداد): %s٪' % (fa(round(s['physical'], 1)), fa(round(s['financial'], 1)))]
        if s['amount'] and s['funding'] and s['funding'] < s['amount']:
            out.append('هشدار: جمع منابع تأمین‌شده از مبلغ پروژه کمتر است.')
        if s['amount'] and s['paid'] > s['amount']:
            out.append('هشدار: پرداختی‌ها از مبلغ قرارداد بیشتر شده است.')
        if overdue(schema, r, today):
            out.append('هشدار: زمان پایان طبق برنامه گذشته و پروژه بسته نشده است.')
    elif k == 'CT':
        s = contract_stats(r, today)
        out.append('مبلغ پس از الحاقیه‌ها: %s ریال' % fmt(s['amount']))
        if s['end']:
            out.append('پایان مؤثر: %s%s' % (fa(s['end']), (' (%s روز مانده)' % fa(s['days_left'])) if s['days_left'] is not None and s['days_left'] >= 0 else ' (گذشته)' if s['days_left'] is not None else ''))
        late = [o for o in r.get('obligations') or [] if o.get('status') != 'انجام شد' and J.norm(o.get('due')) and J.norm(o['due']) < (today or J.today())]
        if late:
            out.append('تعهدات معوق: %s مورد' % fa(len(late)))
    elif k == 'CU':
        out.append('تعداد مشارکت‌کنندگان: %s · جمع هزینه‌ها: %s ریال' % (fa(len(r.get('participants') or [])), fmt(_sum(r.get('expenses'), 'amount'))))
    elif k == 'A':
        n = asset_next_service(r)
        if n:
            out.append('سررسید بعدی سرویس: %s%s' % (fa(n), ' (گذشته)' if n < (today or J.today()) else ''))
        out.append('جمع هزینه‌های تعمیر و سرویس: %s ریال' % fmt(_sum(r.get('maint'), 'cost')))
    elif k == 'PY':
        per = find(db.get('PS') or [], r.get('person'))
        if per:
            # با مقادیر سالانه‌ی همان ماه (رفع اشتباه محاسبه در پنجره‌ی فیش حقوقی)
            pp = PAYROLL.params(db)
            c = PAYROLL.calc(per, r, pp,
                             PAYROLL.annual_params(db, PAYROLL.en(str(r.get('month') or ''))[:4] or None))
            out += ['روزهای کارکرد: %s · روز قابل پرداخت: %s · حقوق پایه: %s · مزایا: %s · اضافه‌کاری: %s · تشویقی: %s' %
                    (fa(c.get('work_days') or 0), fa(c['paid_days']), fmt(c['base_pay']), fmt(c['allowances']), fmt(c['overtime']), fmt(c['rewards'])),
                    'جمع حقوق و مزایا: %s ریال (دستورالعمل ۱۴۰۵ — جمع دقیق ردیف‌های فیش)' % fmt(c['gross']),
                    'کسورات: بیمه %s · مالیات %s · جریمه‌ها %s (تأخیر %s، غیبت %s، دستی %s) · وام %s · سایر %s' % tuple(fmt(c[x]) for x in ('insurance', 'tax', 'penalties', 'late_penalty', 'absence_penalty', 'manual_penalties', 'loan', 'other_deduction')),
                    'خالص پرداختی: %s ریال' % fmt(c['net'])]
            cap = c.get('overtime_cap')
            if str(per.get('work_type') or '') == PAYROLL.WORK_TYPES[1]:
                out.append('پاره‌وقت: طبق ماده ۱۵ دستورالعمل اضافه‌کاری ندارد؛ کارکرد ماهانه طبق جدول ماده ۱۷ (۱۷ تا ۲۷ روز).')
            elif cap:
                out.append('سقف اضافه‌کاری این فرد در ماه (ماده ۱۰): %s ساعت%s.' %
                           (fa(cap), ' — ساعات بیشتر پرداخت نمی‌شود' if c.get('overtime_hours_paid', 0) >= cap else ''))
            if c.get('overtime_hours_paid', 0) and c.get('overtime_hours_paid') >= cap and num(r.get('overtime_hours')) > cap:
                out.append('هشدار: ساعت اضافه‌کاری ثبت‌شده از سقف ماده ۱۰ بیشتر بود و تا سقف محاسبه شد.')
            for w in PAYROLL.staff_bonus_check(db, per, PAYROLL.en(str(r.get('month') or ''))[:4]):
                out.append('هشدار: ' + w)
            if c['net'] <= 0:
                out.append('هشدار: خالص پرداختی صفر یا منفی است؛ کسورات را بررسی کنید.')
    elif k == 'PR':
        out.append('مالکان: %s' % (owner_names(db, r) or '—'))
    elif k in ('CP', 'WF') and overdue(schema, r, today):
        out.append('هشدار: مهلت رسیدگی گذشته است.')
    return out


# ----------------------------------------------------------------------------- هشدارهای داشبورد
def alerts(db, today=None):
    today = today or J.today()
    out = []

    def add(level, text, tab, id_=None):
        out.append({'level': level, 'text': text, 'tab': tab, 'id': id_})

    for loan in db.get('AM') or []:
        if not loan.get('returned') and J.norm(loan.get('due_date')) and J.norm(loan['due_date']) < today:
            a = find(db.get('A'), loan.get('asset_id'))
            add('danger', 'امانت معوق: %s نزد %s (موعد %s)' % (a.get('name') if a else '؟', loan.get('receiver'), fa(loan.get('due_date'))), 'assets')
    for c in db.get('CT') or []:
        al = contract_alert(c, today)
        if al:
            st = contract_stats(c, today)
            add('danger' if al == 'expired' else 'warn',
                ('قرارداد منقضی‌شده: ' if al == 'expired' else 'قرارداد نزدیک به پایان: ') + record_title(db, SCHEMAS['CT'], c) +
                ('' if al == 'expired' else ' (%s روز مانده)' % fa(st['days_left'])), 'contracts', c['id'])
        for o in c.get('obligations') or []:
            if o.get('status') != 'انجام شد' and J.norm(o.get('due')) and J.norm(o['due']) < today and c.get('status') == 'فعال':
                add('warn', 'تعهد معوق در قرارداد %s: %s' % (c.get('no'), str(o.get('text') or '')[:40]), 'contracts', c['id'])
    for k, tab in (('CP', 'complaints'), ('WF', 'referrals'), ('PJ', 'projects')):
        for r in db.get(k) or []:
            if overdue(SCHEMAS[k], r, today):
                add('warn', {'CP': 'مهلت رسیدگی گذشته: ', 'WF': 'ارجاع معوق: ', 'PJ': 'پروژه با تأخیر: '}[k] + record_title(db, SCHEMAS[k], r), tab, r['id'])
    seen = set()
    for r, left in TODO.reminders(db, today):
        seen.add(r['id'])
        when = 'امروز' if left == 0 else ('فردا' if left == 1 else '%s روز دیگر' % fa(left))
        add('info', 'برنامه (%s): %s%s' % (when, r.get('title') or '', (' – ساعت ' + fa(r['time'])) if r.get('time') else ''), 'todo', r['id'])
    for r in TODO.view(db, today)['expired']:
        add('warn', 'برنامه‌ی منقضی‌شده (انجام نشد): %s – %s' % (fa(r.get('date')), r.get('title') or ''), 'todo', r['id'])
    # سررسید مطالبات دهیاری (اقساط عوارض و ...): یک روز قبل و همان روز + هر روز تا پرداخت‌شده شدن
    for p in db.get('P') or []:
        for pay in p.get('pays') or []:
            st = str(pay.get('status') or 'در انتظار پرداخت')
            if st == 'برگشتی':
                # چک برگشتی: هشدار دائم تا اصلاح وضعیت (اصلاح FN-6)
                title = '%s (%s)' % (p.get('vals', {}).get('شماره پروانه') or 'پرونده', p.get('vals', {}).get('نام مالک') or '')
                add('danger', 'چک برگشتی در پرونده %s — %s ریال (سررسید %s)'
                    % (title, fmt(num(pay.get('amount'))) if pay.get('amount') else '—', fa(pay.get('due') or '—')), 'permit', p['id'])
                continue
            if st != 'در انتظار پرداخت':
                continue
            d = J.norm(pay.get('due') or pay.get('date'))
            if not d:
                continue
            left = J.days_between(today, d)
            if left is None or left > 1:
                continue
            title = '%s (%s)' % (p.get('vals', {}).get('شماره پروانه') or 'پرونده', p.get('vals', {}).get('نام مالک') or '')
            when = 'فردا سررسید' if left == 1 else 'امروز سررسید' if left == 0 else 'گذشته از سررسید'
            amt = fmt(num(pay.get('amount'))) if pay.get('amount') else ''
            add('danger' if left < 0 else 'warn',
                'قسط عوارض %s — %s%s' % (title, when, (' · %s ریال' % amt) if amt else ''), 'permit', p['id'])
    for a in db.get('A') or []:
        n = asset_next_service(a)
        if n and n < today and a.get('tech_status') != 'از رده خارج':
            add('warn', 'سررسید سرویس گذشته: ' + record_title(db, SCHEMAS['A'], a), 'assets', a['id'])
    # مهلت استعلام‌های بدون پاسخ پرونده‌های پروانه (اصلاح PM-12)
    try:
        from . import permit as PM
        for al in PM.inquiry_alerts(db, today):
            add(al['level'], al['text'], al['tab'], al.get('id'))
    except Exception:  # noqa: BLE001
        pass
    return out


def counts(db):
    """شمارنده‌های سریع داشبورد."""
    from .jalali import today as _today
    def open_n(k):
        return sum(1 for r in db.get(k) or [] if not is_final(SCHEMAS[k], r))
    td = _today()
    return {'residents': len(db.get('H') or []), 'properties': len(db.get('PR') or []),
            'permits': len(db.get('P') or []), 'letters': len(db.get('L') or []),
            'open_complaints': open_n('CP'), 'open_projects': open_n('PJ'), 'open_referrals': open_n('WF'), 'open_todos': open_n('TD'),
            'active_contracts': sum(1 for r in db.get('CT') or [] if r.get('status') == 'فعال'),
            'assets': len(db.get('A') or []), 'outstanding_loans': sum(1 for x in db.get('AM') or [] if not x.get('returned')),
            'households': len(db.get('HH') or []), 'personnel': sum(1 for x in db.get('PS') or [] if str(x.get('active', '1')) not in ('0', '')),
            'daily_actions': len(db.get('DL') or []), 'plans': len([x for x in db.get('PL') or [] if x.get('status') != 'حذف شده']),
            # اقدامات ثبت‌شده امروز — برای نشان «اقدام نشده» داشبورد و نوار کنار (ماده ۱۱ نسخه ۷٫۷)
            'daily_today': sum(1 for x in db.get('DL') or [] if str(x.get('date') or '') == td)}
