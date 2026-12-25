"""گزارش مالی جامع. هزینه‌های تنخواه فقط یک‌بار شمرده می‌شوند.

قاعده‌ی جلوگیری از دوباره‌شماری:
  * «شارژ تنخواه» در حسابداری اصلی یک انتقال داخلی است (از حساب اصلی به تنخواه) و نه هزینه.
  * هزینه‌ی واقعی همان ردیف‌های «هزینه» در صفحه‌ی تنخواه‌گردان است و در گزارش اصلی به‌عنوان
    «هزینه‌ی تنخواه» می‌آید. اگر کاربر همان هزینه را در امور مالی هم ثبت کند، در جمع نمی‌آید؛
    فقط اگر شارژ ثبت‌شده با شارژهای تنخواه نخواند هشدار داده می‌شود.

یکدست‌سازی واحد پول (اصلاح FN-1):
  * داده‌های تنخواه (T) در نسخه‌های قبل به «تومان» ثبت می‌شدند؛ همه‌ی گزارش‌ها به «ریال» است.
  * cfg['cashbox_unit'] واحد ثبت تنخواه است (پیش‌فرض برای داده‌ی قدیمی: «تومان»).
  * collect() مبلغ تنخواه را قبل از جمع با نرخ ×۱۰ به ریال می‌آورد؛ تابع cashbox_to_rial(db)
    داده‌ها را یک‌بار برای همیشه به ریال تبدیل می‌کند (با پشتیبان خودکار).
سال مالی (اصلاح FN-9): اگر cfg['fiscal_year'] تنظیم شده باشد، جمع‌های کل («همه‌ی دوره»)
  فقط همان سال مالی را می‌شمارند.
"""
from . import jalali as J
from .schemas import EXPENSE_CATS, INCOME_CATS
from .textutil import num

CASHBOX_CAT = 'هزینه‌های تنخواه'


def cashbox_unit(db):
    """واحد ثبت تنخواه: «تومان» (داده‌ی قدیمی) یا «ریال» — گزارش‌ها همیشه ریال می‌دهند."""
    u = str((db.get('cfg') or {}).get('cashbox_unit') or 'تومان').strip()
    return 'ریال' if u == 'ریال' else 'تومان'


def cashbox_to_rial(db):
    """تبدیل یک‌باره‌ی همه‌ی گردش‌های تنخواه از تومان به ریال (×۱۰) و ثبت واحد جدید.
    تعداد ردیف‌های تبدیل‌شده. با پشتیبان خودکار روزانه‌ی store بی‌خطر است."""
    if cashbox_unit(db) == 'ریال':
        return 0
    n = 0
    for t in db.get('T') or []:
        try:
            t['amount'] = str(int(float(t.get('amount') or 0) * 10))
            n += 1
        except (TypeError, ValueError):
            continue
    db.setdefault('cfg', {})['cashbox_unit'] = 'ریال'
    return n


def _to_rial(amount, db):
    return float(amount or 0) * 10.0 if cashbox_unit(db) == 'تومان' else float(amount or 0)


def in_range(d, start='', end=''):
    d = J.norm(d)
    if not d:
        return not (start or end)
    return (not start or d >= J.norm(start)) and (not end or d <= J.norm(end))


def fiscal_year(db):
    """سال مالی بسته‌شده/ناظر (اصلاح FN-9)؛ خالی = بدون فیلتر (همه‌ی دوره)."""
    return str((db.get('cfg') or {}).get('fiscal_year') or '').strip()


def collect(db, start='', end=''):
    """ردیف‌های یکنواخت: dict(date, kind in/out, category, amount, source, ref).
    مبالغ تنخواه همیشه به ریال نرمال می‌شوند (اصلاح FN-1). بدون بازهٔ صریح، سال مالی
    تنظیم‌شده (cfg.fiscal_year) ملاک است (اصلاح FN-9)."""
    if not (start or end):
        fy = fiscal_year(db)
        if fy:
            start, end = '%s/01/01' % fy, '%s/12/31' % fy
    rows = []
    for r in db.get('FN') or []:
        if not in_range(r.get('date'), start, end):
            continue
        k = r.get('kind')
        if k == 'درآمد':
            rows.append(dict(date=J.norm(r.get('date')), kind='in', category=r.get('category') or 'سایر درآمدها', amount=num(r.get('amount')), source='امور مالی', ref=r))
        elif k == 'هزینه':
            rows.append(dict(date=J.norm(r.get('date')), kind='out', category=r.get('category') or 'سایر هزینه‌ها', amount=num(r.get('amount')), source='امور مالی', ref=r))
    for t in db.get('T') or []:      # فقط هزینه‌های تنخواه (شارژ و برگشت، انتقال داخلی‌اند)
        if t.get('kind') == 'expense' and in_range(t.get('date'), start, end):
            rows.append(dict(date=J.norm(t.get('date')), kind='out', category=CASHBOX_CAT,
                             amount=_to_rial(t.get('amount'), db), source='تنخواه', ref=t))
    return rows


def totals(db, start='', end=''):
    rows = collect(db, start, end)
    inc = sum(x['amount'] for x in rows if x['kind'] == 'in')
    out = sum(x['amount'] for x in rows if x['kind'] == 'out')
    return {'income': inc, 'expense': out, 'net': inc - out, 'cashbox_expense': sum(x['amount'] for x in rows if x['source'] == 'تنخواه')}


def by_category(db, start='', end=''):
    """[(سرفصل، درآمد، هزینه)] به ترتیب سرفصل‌ها."""
    acc = {}
    for x in collect(db, start, end):
        a = acc.setdefault(x['category'], [0.0, 0.0])
        a[0 if x['kind'] == 'in' else 1] += x['amount']
    order = INCOME_CATS + EXPENSE_CATS + [CASHBOX_CAT]
    keys = sorted(acc, key=lambda k: (order.index(k) if k in order else len(order), k))
    return [(k, acc[k][0], acc[k][1]) for k in keys]


def by_month(db, year):
    """[(ماه ۱..۱۲، درآمد، هزینه)] برای یک سال شمسی."""
    start, end = J.year_range(year)
    months = {m: [0.0, 0.0] for m in range(1, 13)}
    for x in collect(db, start, end):
        m = int(x['date'].split('/')[1]) if x['date'] else 0
        if m in months:
            months[m][0 if x['kind'] == 'in' else 1] += x['amount']
    return [(m, v[0], v[1]) for m, v in months.items()]


def transfer_mismatch(db, start='', end=''):
    """اختلاف شارژهای ثبت‌شده در امور مالی با شارژهای صفحه‌ی تنخواه؛ برای هشدار دوباره‌شماری/جاافتادگی."""
    fin = sum(num(r.get('amount')) for r in db.get('FN') or []
              if r.get('kind') == 'شارژ تنخواه (انتقال داخلی)' and in_range(r.get('date'), start, end))
    box = sum(float(t.get('amount') or 0) for t in db.get('T') or [] if t.get('kind') == 'fund' and in_range(t.get('date'), start, end))
    return fin, box, fin - box


def by_project(db):
    """[(عنوان پروژه، جمع هزینه‌های مالی ثبت‌شده برای آن)]"""
    from .records import record_title
    from .dbmodel import find
    from .schemas import PROJECTS
    acc = {}
    for r in db.get('FN') or []:
        if r.get('kind') == 'هزینه' and r.get('project'):
            acc[r['project']] = acc.get(r['project'], 0.0) + num(r.get('amount'))
    out = []
    for pid, v in acc.items():
        p = find(db.get('PJ'), pid)
        out.append((record_title(db, PROJECTS, p) if p else '(حذف‌شده)', v))
    return sorted(out, key=lambda x: -x[1])
