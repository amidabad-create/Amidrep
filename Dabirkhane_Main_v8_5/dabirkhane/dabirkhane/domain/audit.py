"""سوابق تغییرات و عملیات کاربران.

به‌جای تکرار کد ثبت سابقه در هر صفحه، هنگام ذخیره‌ی db «تفاوت با آخرین وضعیت دیده‌شده» محاسبه می‌شود؛
بنابراین هر افزودن، ویرایش و حذف در همه‌ی بخش‌ها (حتی بخش‌های قدیمی) خودکار ثبت می‌شود.
"""
import hashlib
import json

from . import jalali as J
from .ids import new_id

MAX_ENTRIES = 5000
LABELS = {'L': 'نامه', 'S': 'جلسه شورا', 'P': 'پرونده پروانه', 'R': 'درخواست شورا', 'E': 'مهندس', 'H': 'اهالی',
          'T': 'تنخواه', 'A': 'اموال', 'AM': 'امانت', 'PR': 'ملک', 'FN': 'سند مالی', 'PJ': 'پروژه',
          'CP': 'درخواست / شکایت', 'CT': 'قرارداد', 'OR': 'دستگاه', 'CU': 'برنامه فرهنگی', 'WF': 'ارجاع', 'TD': 'برنامه',
          'PS': 'پرسنل', 'PY': 'فیش حقوق', 'HH': 'خانوار', 'DL': 'اقدام روزانه', 'PL': 'برنامه سال آتی', 'MF': 'مفاصاحساب',
          'CF': 'عضو هسته بحران', 'FI': 'گزارش حادثه', 'PT': 'طرف حساب', 'J': 'سند جاری'}
TRACKED = list(LABELS)
OPS = {'add': 'افزودن', 'edit': 'ویرایش', 'del': 'حذف'}


def _h(x):
    # بهینه‌سازی سرعت (بازخورد ۲ نسخه ۸٫۵): جداکننده‌ی فشرده = رشته‌ی کوچک‌تر = هش سریع‌تر
    return hashlib.md5(json.dumps(x, sort_keys=True, ensure_ascii=False, default=str, separators=(',', ':')).encode('utf-8')).hexdigest()


def snapshot(db):
    """{فهرست: {شناسه: (هش, عنوان, خود رکورد)}} از وضعیت فعلی db.
    نسخه ۸٫۳ (بخش ۱۸–۸ سند الزامات): ارجاع به خود رکورد هم نگه داشته می‌شود (بدون کپی — بدون
    مصرف RAM اضافی) تا در ویرایش، «مقدار قبلی و مقدار جدید» هر فیلد قابل ثبت باشد."""
    out = {}
    for k in TRACKED:
        out[k] = {str(r.get('id')): (_h(r), describe(k, r), r) for r in (db.get(k) or []) if isinstance(r, dict)}
    return out


def describe(key, r):
    if key == 'H':
        return r.get('fullName') or ' '.join(x for x in (r.get('name'), r.get('family')) if x)
    if key == 'P':
        v = r.get('vals') or {}
        return ' '.join(x for x in (v.get('شماره پروانه'), v.get('نام مالک')) if x)
    if key == 'L':
        return ' '.join(str(x) for x in (r.get('no'), r.get('subject') or r.get('sub') or r.get('to')) if x)
    if key == 'T':
        return '%s %s' % (r.get('description') or r.get('kind') or '', r.get('amount') or '')
    if key == 'AM':
        return str(r.get('receiver') or '')
    for f in ('title', 'subject', 'name', 'no', 'n'):
        if r.get(f):
            return ' '.join(x for x in (str(r.get('no') or '') if f != 'no' else '', str(r[f])) if x).strip()
    return str(r.get('id'))


SKIP_KEYS = ('_save_info', '_autoCalc', '_autoEnd', '_residentConfirmed', '_dupConfirmed', '_saved')


def _short(v, n=80):
    s = str(v if v is not None else '')
    s = ' '.join(s.split())
    return s[:n] + ('…' if len(s) > n else '')


def _diff(old, new):
    """تفاوت فیلدی رکورد قدیم و جدید: [(فیلد، قبلی، جدید)] — فقط مقادیر ساده (بدون جداول)."""
    out = []
    for k in sorted(set(list(old or {}) + list(new or []))):
        if k.startswith('_') or k in SKIP_KEYS:
            continue
        o, n = (old or {}).get(k), (new or {}).get(k)
        if isinstance(o, (dict, list)) or isinstance(n, (dict, list)):
            continue            # جداول درون‌رکورد با هش کل رکورد پوشش داده می‌شوند
        if _short(o, 200) != _short(n, 200):
            out.append((k, _short(o), _short(n)))
        if len(out) >= 12:
            break
    return out


def changes(db, shadow):
    """فهرست تغییرات نسبت به shadow؛ خروجی (تغییرات، snapshot جدید) است تا فقط یک پاس کامل روی db
    انجام شود (بهینه‌سازی سرعت — بازخورد ۲ نسخه ۸٫۵) و متدهای بالادستی از snapshot تازه بازاستفاده کنند."""
    if shadow is None:
        return [], None
    now = snapshot(db)
    out = []
    for k in TRACKED:
        old, cur = shadow.get(k, {}), now.get(k, {})
        for i, (h, t, rec) in cur.items():
            if i not in old:
                out.append((k, 'add', i, t, []))
            elif old[i][0] != h:
                out.append((k, 'edit', i, t, _diff(old[i][2], rec)))
        for i, (h, t, rec) in old.items():
            if i not in cur:
                out.append((k, 'del', i, t, []))
    return out, now


def log(db, shadow, user):
    """تغییرات را به db['AU'] می‌افزاید؛ خروجی (تعداد ثبت‌شده، snapshot جدید یا None، کلیدهای فهرستِ تغییرکرده).
    بخش ۱۸–۸ سند الزامات: در ویرایش، مقدار قبلی و مقدار جدید فیلدهای تغییرکرده هم ثبت می‌شود.
    بهینه‌سازی نسخه ۸٫۵: snapshot محاسبه‌شده بازگردانده می‌شود تا save() دوباره کل db را هش نکند و
    فهرست‌های تغییرکرده به Store داده می‌شود تا ذخیره فقط سطرهای واقعاً تغییرکرده را بنویسد."""
    ch, snap = changes(db, shadow)
    if not ch:
        return 0, snap, set()
    dirty = {k for k, _op, _rid, _t, _d in ch}
    au = db.setdefault('AU', [])
    date, who = J.today(), (user or {}).get('name', '')
    import datetime
    t = datetime.datetime.now().strftime('%H:%M')
    for k, op, rid, title, diff in ch:
        e = {'id': new_id(), 'date': date, 'time': t, 'user': who, 'list': k, 'op': op, 'rid': rid, 'title': title}
        if diff:
            e['diff'] = [{'f': f, 'old': o, 'new': n} for f, o, n in diff]
        au.append(e)
    if len(au) > MAX_ENTRIES:
        del au[:len(au) - MAX_ENTRIES]
    return len(ch), snap, dirty


def history_of(db, key, rid):
    return [x for x in (db.get('AU') or []) if x.get('list') == key and str(x.get('rid')) == str(rid)]


def text_of(entry):
    return '%s %s: %s' % (OPS.get(entry.get('op'), entry.get('op')), LABELS.get(entry.get('list'), entry.get('list')), entry.get('title') or '')
