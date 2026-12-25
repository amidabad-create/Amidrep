"""صورتحساب بانکی دهیاری: بارگذاری اکسل، ویرایش ردیف‌ها، سرفصل‌گذاری و مغایرت‌گیری با اسناد مالی (FN).

هر رکورد BS: {'id', 'account', 'date', 'time', 'desc', 'amount', 'credit', 'debit', 'category',
'match_id' (شناسه سند مالی تطبیق‌شده), 'status' (تطبیق شده / مغایرت), 'note', 'created', 'by'}
مبالغ ریال و اعداد به شکل متن فارسی ذخیره می‌شوند تا در فایل‌های Excel هم قابل استفاده باشند.
"""
from . import jalali as J
from .dbmodel import find
from .ids import new_id
from .textutil import en, fa, norm_key

STATUSES = ('تطبیق شده', 'مغایرت', 'ثبت شده')


def _digits(v):
    t = en(str(v if v is not None else '')).strip()
    t = t.replace(',', '').replace('٬', '').replace('،', '').replace(' ', '')
    neg = t.startswith('-') or t.startswith('(') and t.endswith(')')
    t = ''.join(c for c in t if c.isdigit() or c == '.')
    try:
        n = float(t) if t and t != '.' else 0.0
    except ValueError:
        return 0.0
    return -n if neg else n


def amount_txt(n):
    """مبلغ ریال به شکل خوانا با جداکننده."""
    try:
        n = float(n)
        return fa('{:,.0f}'.format(n).replace(',', '٬')) if n == int(n) else fa('{:,.2f}'.format(n))
    except (ValueError, TypeError):
        return fa(0)


def norm_date(v):
    """تاریخ جلالی به شکل ۱۴۰۴/۰۸/۰۵؛ فرمت‌های 14040805، 1404-08-05، 1404/8/5 پذیرفته می‌شود."""
    t = en(str(v if v is not None else '')).strip()
    t = t.replace('-', '/').replace('.', '/')
    d = ''.join(c for c in t if c.isdigit())
    if len(d) == 8:
        y, m, day = int(d[:4]), int(d[4:6]), int(d[6:8])
    elif '/' in t:
        parts = [p for p in t.split('/') if p]
        if len(parts) == 3:
            y, m, day = int(parts[0]), int(parts[1]), int(parts[2])
        else:
            return str(v).strip()
    else:
        return str(v).strip()
    if not (1200 <= y <= 1700 and 1 <= m <= 12 and 1 <= day <= 31):
        return str(v).strip()
    return '%04d/%02d/%02d' % (y, m, day)


def norm_time(v):
    t = en(str(v if v is not None else '')).strip().replace('.', ':').replace('/', ':')
    d = ''.join(c for c in t if c.isdigit())
    if len(d) >= 4:
        d = d[:4]
        return '%02d:%02d' % (int(d[:2]) % 24, int(d[2:4]) % 60)
    if ':' in t and len(t.split(':')) >= 2:
        parts = t.split(':')
        return '%02d:%02d' % (int(parts[0]) % 24, int(parts[1]) % 60)
    return ''


def norm_row(r):
    return {'date': norm_date(r.get('date')), 'time': norm_time(r.get('time')),
            'desc': str(r.get('desc') or '').strip(), 'amount': _digits(r.get('amount')),
            'credit': _digits(r.get('credit')), 'debit': _digits(r.get('debit')),
            'category': str(r.get('category') or '').strip(), 'ref': str(r.get('ref') or '').strip(),
            'balance': _digits(r.get('balance')), 'account': str(r.get('account') or '').strip()}


def from_matrix(matrix, account=''):
    """ماتریس جدول اکسل/CSV را به رکوردهای BS تبدیل می‌کند؛ (رکوردها، پیام‌ها)."""
    from ..services.xlsx_import import header_map
    rows = [r for r in matrix if any(str(x).strip() for x in r)]
    if not rows:
        return [], ['فایل خالی است.']
    heads, idx, start = rows[0], header_map(rows[0]), 1
    # اگر ردیف اول عنوان ستون نیست (مثلاً اولین سلول تاریخ است)، بدون سربرگ فرض می‌کنیم
    if not idx:
        idx = {'date': 0, 'time': 1, 'desc': 2, 'credit': 3, 'debit': 4}
        # ترتیب درخواستی کاربر: تاریخ، زمان، شرح، مبلغ، بستانکار، بدهکار
        if len(rows[0]) >= 6:
            idx = {'date': 0, 'time': 1, 'desc': 2, 'amount': 3, 'credit': 4, 'debit': 5}
            start = 0
        heads = ['تاریخ', 'زمان', 'شرح', 'مبلغ', 'بستانکار', 'بدهکار'][:len(rows[0])]
    if 'date' not in idx and 'credit' not in idx and 'debit' not in idx:
        return [], ['ستون تاریخ یا بستانکار/بدهکار در سربرگ فایل پیدا نشد. '
                    'عنوان ستون‌ها باید شامل «تاریخ»، «شرح»، «بستانکار» یا «بدهکار» باشد.']
    out, msgs = [], []
    for n, r in enumerate(rows[start:], start=start + 1):
        raw = {k: (r[i] if i < len(r) else '') for k, i in idx.items()}
        rec = norm_row(dict(raw, account=account))
        if not (rec['credit'] or rec['debit'] or rec['amount']) and not rec['desc']:
            continue  # ردیف خالی یا جمع کل
        if rec['date'] and not rec['credit'] and not rec['debit'] and not rec['amount']:
            continue  # خط سربرگ تکراری در وسط فایل
        out.append(rec)
    return out, msgs


def make(account='', date='', time='', desc='', amount='', credit='', debit='', category='', note='', match_id='', ref=''):
    return {'id': new_id(), 'account': str(account or ''), 'date': norm_date(date), 'time': norm_time(time),
            'desc': str(desc or ''), 'amount': _digits(amount), 'credit': _digits(credit), 'debit': _digits(debit),
            'category': str(category or ''), 'note': str(note or ''), 'match_id': str(match_id or ''),
            'ref': str(ref or ''), 'status': 'تطبیق شده' if match_id else 'ثبت شده', 'created': J.today(), 'by': ''}


def net(rec):
    """اثر خالص رکورد (+ بستانکار / − بدهکار)."""
    c, d = float(rec.get('credit') or 0), float(rec.get('debit') or 0)
    if c or d:
        return c - d
    return float(rec.get('amount') or 0)


def totals(rows):
    rows = rows or []
    credit = sum(float(r.get('credit') or 0) for r in rows)
    debit = sum(float(r.get('debit') or 0) for r in rows)
    matched = sum(1 for r in rows if r.get('status') == 'تطبیق شده')
    return {'credit': credit, 'debit': debit, 'net': credit - debit,
            'count': len(rows), 'matched': matched, 'unmatched': len(rows) - matched}


def _fn_amount(x):
    try:
        return float(en(str(x.get('amount') or '')).replace(',', '').replace('٬', ''))
    except (ValueError, TypeError):
        return 0.0


def _fn_date(x):
    d = en(str(x.get('date') or ''))[:10]
    y, m, dd = (d.split('/') + ['0', '0'])[:3]
    try:
        return (int(y), int(m), int(dd))
    except ValueError:
        return (0, 0, 0)


def _bs_date(rec):
    d = en(str(rec.get('date') or ''))[:10]
    y, m, dd = (d.split('/') + ['0', '0'])[:3]
    try:
        return (int(y), int(m), int(dd))
    except ValueError:
        return (0, 0, 0)


def _days(a, b):
    """اختلاف تقریبی دو تاریخ جلالی به روز (برای پنجره‌ی تطبیق)."""
    days_a = a[0] * 372 + a[1] * 31 + a[2]
    days_b = b[0] * 372 + b[1] * 31 + b[2]
    return abs(days_a - days_b)


def auto_match(db, rows, window=3):
    """تطبیق خودکار ردیف‌های مغایرت با اسناد مالی بر اساس مبلغ (+ فاصله‌ی تاریخ) و **جهت تراکنش**
    (اصلاح FN-2): واریز (بستانکار) فقط با سند درآمد و برداشت (بدهکار) فقط با سند هزینه تطبیق می‌شود.
    ردیف‌های تطبیق‌یافته را برمی‌گرداند."""
    from .schemas import FN_KINDS
    fn = db.get('FN') or []
    used = {str(x.get('match_id')) for x in rows if x.get('match_id')}
    n = 0
    for rec in rows:
        if rec.get('status') == 'تطبیق شده' or rec.get('match_id'):
            continue
        amt = net(rec)
        if not amt:
            continue
        want = FN_KINDS[0] if amt > 0 else FN_KINDS[1]     # درآمد برای واریز، هزینه برای برداشت
        cands = []
        d = _bs_date(rec)
        for x in fn:
            if str(x.get('id')) in used:
                continue
            if str(x.get('kind') or '') != want:           # اصلاح FN-2: کنترل جهت
                continue
            xa = _fn_amount(x)
            if abs(xa - abs(amt)) > 1:
                continue
            gap = _days(d, _fn_date(x))
            if gap <= window:
                cands.append((gap, x))
        if cands:
            cands.sort(key=lambda t: t[0])
            best = cands[0][1]
            rec['match_id'], rec['status'] = str(best.get('id')), 'تطبیق شده'
            used.add(str(best.get('id')))
            n += 1
    return n


def match_with(db, rec, fn_id, force=False):
    """تطبیق دستی؛ اگر جهت تراکنش با سند نخواند خطا می‌دهد (اصلاح FN-2)؛ force=True برای نادیده گرفتن."""
    from .schemas import FN_KINDS
    x = find(db.get('FN') or [], fn_id)
    if not x:
        raise ValueError('سند مالی انتخاب‌شده پیدا نشد.')
    amt = net(rec)
    kind = str(x.get('kind') or '')
    if not force and amt:
        want = FN_KINDS[0] if amt > 0 else FN_KINDS[1]
        if kind != want:
            raise ValueError('جهت تراکنش با سند نمی‌خواند: %s برای این ردیف باید «%s» باشد '
                             '(ردیف با جهت معکوس را نمی‌توان به این سند بست).'
                             % ('واریز' if amt > 0 else 'برداشت', want))
    rec['match_id'], rec['status'] = str(fn_id), 'تطبیق شده'


def unmatch(rec):
    rec['match_id'], rec['status'] = '', 'ثبت شده'


def convert_to_fn(db, rec, user, cfg=None):
    """ردیف مغایرت را به یک سند مالی (FN) تبدیل می‌کند و تطبیق می‌زند (جهت تراکنش رعایت می‌شود — FN-2)."""
    from . import records as RC
    from .schemas import SCHEMAS, FN_KINDS
    amt = net(rec)
    if amt == 0:
        raise ValueError('مبلغ ردیف صفر است؛ امکان تبدیل نیست.')
    kind = FN_KINDS[0] if amt > 0 else FN_KINDS[1]  # درآمد / هزینه
    r = RC.new_record(db, SCHEMAS['FN'], user, numbered=True)
    r.update(date=rec.get('date') or J.today(), kind=kind,
             category=(rec.get('category') or ''), party='', amount=str(int(abs(amt))),
             doc_no=str(rec.get('ref') or ''), method='حواله / واریز', desc=rec.get('desc') or '')
    RC.upsert(db, SCHEMAS['FN'], r)
    match_with(db, rec, r['id'])
    return r
