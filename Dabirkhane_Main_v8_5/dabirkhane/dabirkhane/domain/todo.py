"""برنامه‌ها و یادآورها: انقضای خودکار، تکرار، موکول کردن و نمای داشبورد."""
from . import jalali as J
from .ids import new_id

OPEN = 'در انتظار'
DONE, CANCELED, EXPIRED = 'انجام شد', 'لغو شد', 'منقضی شد'
REPEAT_STEP = {'روزانه': ('d', 1), 'هفتگی': ('d', 7), 'ماهانه': ('m', 1), 'سالانه': ('m', 12)}


def next_date(date, repeat, after=None):
    """تاریخ بعدیِ یک برنامه‌ی تکرارشونده (اگر after داده شود، اولین تاریخ بعد از آن)."""
    step = REPEAT_STEP.get(repeat)
    d = J.norm(date)
    if not step or not d:
        return ''
    for _ in range(4000):
        d = J.add_days(d, step[1]) if step[0] == 'd' else J.add_months(d, step[1])
        if not after or d > J.norm(after):
            return d
    return ''


def _clone_next(db, rec, new_date):
    nxt = {k: v for k, v in rec.items() if k not in ('id', 'done_on', 'expired_on')}
    nxt.update(id=new_id(), date=new_date, status=OPEN, atts=[])
    db.setdefault('TD', []).append(nxt)
    return nxt


def auto_expire(db, today=None):
    """برنامه‌های «در انتظار» که تاریخشان گذشته و اقدامی روی آن‌ها ثبت نشده «منقضی شد» می‌شوند.
    برنامه‌های تکرارشونده، نوبت بعدی خود را (بعد از امروز) می‌سازند. تعداد تغییرها را برمی‌گرداند."""
    today = today or J.today()
    n = 0
    for r in list(db.get('TD') or []):
        d = J.norm(r.get('date'))
        if r.get('status', OPEN) == OPEN and d and d < today:
            r['status'], r['expired_on'] = EXPIRED, today
            n += 1
            if r.get('repeat'):
                nd = next_date(d, r['repeat'], after=today)
                if nd and not any(x.get('title') == r.get('title') and J.norm(x.get('date')) == nd for x in db['TD']):
                    _clone_next(db, r, nd)
    return n


def complete(db, rec, today=None):
    rec['status'], rec['done_on'] = DONE, today or J.today()
    if rec.get('repeat'):
        nd = next_date(rec.get('date'), rec['repeat'], after=today or J.today())
        if nd:
            return _clone_next(db, rec, nd)
    return None


def postpone(rec, days=1, today=None):
    """موکول کردن از «امروز» (یا از تاریخ برنامه اگر در آینده است) و بازگرداندن به حالت «در انتظار»."""
    today = today or J.today()
    base = max(J.norm(rec.get('date')) or today, today)
    rec['date'] = J.add_days(base, int(days))
    rec['status'] = OPEN
    rec.pop('expired_on', None)
    return rec


def cancel(rec):
    rec['status'] = CANCELED


def reopen(rec, today=None):
    rec['status'], rec['date'] = OPEN, J.add_days(today or J.today(), 1)
    rec.pop('expired_on', None)


def _key(r):
    return (J.norm(r.get('date')), str(r.get('time') or ''))


def view(db, today=None, horizon=7):
    """گروه‌بندی برای داشبورد: امروز، پیش‌رو (تا horizon روز) و منقضی‌شده‌های اخیر (۱۴ روز)."""
    today = today or J.today()
    openr = [r for r in db.get('TD') or [] if r.get('status', OPEN) == OPEN]
    out = {'today': sorted([r for r in openr if J.norm(r.get('date')) == today], key=_key), 'soon': [], 'expired': []}
    for r in openr:
        left = J.days_between(today, r.get('date'))
        if left is not None and 0 < left <= horizon:
            out['soon'].append(r)
    out['soon'].sort(key=_key)
    for r in db.get('TD') or []:
        if r.get('status') == EXPIRED:
            ago = J.days_between(r.get('expired_on') or r.get('date'), today)
            if ago is not None and ago <= 14:
                out['expired'].append(r)
    out['expired'].sort(key=_key, reverse=True)
    return out


def reminders(db, today=None):
    """برنامه‌های باز که طبق «یادآوری از چند روز قبل» باید نشان داده شوند: [(رکورد، روز مانده)]"""
    today = today or J.today()
    out = []
    for r in db.get('TD') or []:
        if r.get('status', OPEN) != OPEN:
            continue
        left = J.days_between(today, r.get('date'))
        try:
            lead = int(str(r.get('remind_days') or 0))
        except ValueError:
            lead = 0
        if left is not None and 0 <= left <= max(lead, 0):
            out.append((r, left))
    return sorted(out, key=lambda x: _key(x[0]))
