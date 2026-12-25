# -*- coding: utf-8 -*-
"""بخش بحران و آتش‌نشانی — نسخه ۸٫۲ (بازخورد ۱۳):
* ثبت اعضای هسته بحران روستا (CF): فرمانده، اعضا، نقش‌ها، تجهیزات و آمادگی
* ثبت حوادث آتش‌نشانی و سایر حوادث (FI): گزارش هر حادثه با خسارت، تلفات و اقدامات
* فرم و خروجی رسمی با همان موتور DSL فرم‌های پروانه/مرخصی (چاپ، PDF و Word)؛
  قالب Word سفارشی هم از «نمونه‌ها» قابل بارگذاری است.
"""
from . import jalali as J
from .textutil import fa, num

ON, OFF = '☑', '☐'

FIRE_KINDS = ['آتش‌سوزی مسکونی', 'آتش‌سوزی مزرعه/باغ', 'آتش‌سوزی خودرو', 'آتش‌سوزی انبار/تجاری',
              'آتش‌سوزی علفزار/زباله', 'تصادف و عملیات رهاسازی', 'سیل و طغیان آب', 'سایر حوادث']
FIRE_STATUS = ['در حال رسیدگی', 'ختم حادثه', 'ارجاع به دستگاه دیگر']
TEAM_ROLES = ['فرمانده هسته بحران', 'معاون/جانشین', 'رابط امداد و نجات', 'اطلاع‌رسانی و ارتباطات',
              'تأمین و لجستیک', 'امدادگر جوانان/پزشکی', 'عضو']
FIRE_SECTIONS = ['آتش‌نشانی', 'هسته بحران', 'هر دو']


def _cfg(db):
    return db.get('cfg') or {}


def _head(db):
    c = _cfg(db)
    return ['@r دهیاری: ' + fa(c.get('org') or c.get('village') or '') + ' | بخش: ' + fa(c.get('bakhsh') or c.get('dehestan') or '') +
            ' | شهرستان: ' + fa(c.get('shahrestan') or '') + ' | استان: ' + fa(c.get('province') or '')]


def _mark(choices, value):
    out = []
    for c in choices:
        out.append((ON if str(value or '').strip() == c else OFF) + ' ' + c)
    return '   '.join(out)


# --------------------------------------------------------------------- داده
def team(db):
    """اعضای ثبت‌شده‌ی هسته بحران (مرتب بر اساس نقش)."""
    order = {r: i for i, r in enumerate(TEAM_ROLES)}
    rows = [x for x in db.get('CF') or []]
    rows.sort(key=lambda x: (order.get(str(x.get('role') or ''), 99), str(x.get('family') or '')))
    return rows


def firefighters(db):
    """بخش ۱۶ سند الزامات: شناسایی آتش‌نشان‌ها از بانک پرسنل —
    هر پرسنل با سمت «آتش‌نشان» (فعال) از بانک پرسنل فراخوانی می‌شود؛ ثبت مجدد اطلاعات جلوگیری می‌شود."""
    rows = [p for p in db.get('PS') or []
            if str(p.get('position') or '').strip() == 'آتش‌نشان'
            and not str(p.get('end_date') or '').strip()
            and str(p.get('active') or '1') in ('1', 'True', 'true')]
    rows.sort(key=lambda p: str(p.get('family') or ''))
    return rows


def incidents(db, year=''):
    """حوادث ثبت‌شده؛ سال شمسی داده شود فقط همان سال."""
    rows = list(db.get('FI') or [])
    if year:
        y = str(year).strip()
        rows = [x for x in rows if str(x.get('date') or '')[:4] == y]
    return sorted(rows, key=lambda x: str(x.get('date') or ''), reverse=True)


def incident_stats(db, year=''):
    """آمار خلاصه‌ی حوادث: تعداد کل، خسارت ریالی، مصدوم، جان‌باخته."""
    rows = incidents(db, year)
    dmg = 0.0
    injured = dead = 0
    for r in rows:
        try:
            dmg += float(num(r.get('damage')))
        except (TypeError, ValueError):
            pass
        try:
            injured += int(float(num(r.get('injured')) or 0))
        except (TypeError, ValueError):
            pass
        try:
            dead += int(float(num(r.get('deaths')) or 0))
        except (TypeError, ValueError):
            pass
    return {'count': len(rows), 'damage': int(dmg), 'injured': injured, 'deaths': dead}


# --------------------------------------------------------------------- فرم‌ها
def incident_dsl(db, row):
    """فرم گزارش حادثه آتش‌نشانی — همان قالب رسمی فرم‌های دهیاری (سربرگ + جدول مشخصات + امضاها)."""
    r = row or {}
    L = ['@sz 18', '@c بسمه تعالی', '@t گزارش ثبت حادثه آتش‌نشانی / هسته بحران روستا']
    L += _head(db)
    L += ['@r تاریخ وقوع: ' + fa(J.norm(r.get('date')) or '....') + ' | ساعت وقوع: ' + fa(str(r.get('time') or '') or '....') +
          ' | ساعت رسیدن نیرو: ' + fa(str(r.get('arrival_time') or '') or '....'),
          '@r نوع حادثه:   ' + _mark(FIRE_KINDS, r.get('kind')),
          '@r محل حادثه / نشانی: ' + fa(str(r.get('place') or '') or '....'),
          '@r گزارش‌دهنده: ' + fa(str(r.get('reporter') or '') or '....') + ' | تماس: ' + fa(str(r.get('reporter_phone') or '') or '....'),
          '@h مشخصات عملیات',
          '@r تعداد نیروهای اعزامی: ' + fa(str(r.get('units') or '') or '....') + ' نفر | تجهیزات اعزامی: ' + fa(str(r.get('vehicles') or '') or '....'),
          '@r خسارت تقریبی (ریال): ' + fa(num(r.get('damage')) or '....') + ' | تعداد مصدوم: ' + fa(str(r.get('injured') or '') or '0') +
          ' | تعداد جان‌باخته: ' + fa(str(r.get('deaths') or '') or '0'),
          '@r علت احتمالی حادثه: ' + fa(str(r.get('cause') or '') or '....'),
          '@r شرح حادثه و اقدامات انجام‌شده:']
    txt = str(r.get('action') or '').strip() or '....'
    for ln in txt.splitlines() or ['....']:
        L.append('@r ' + fa(ln))
    L += ['@r وضعیت حادثه:   ' + _mark(FIRE_STATUS, r.get('status')) +
          ' | دستگاه مرجع: ' + fa(str(r.get('ref_org') or '') or '....'),
          '@h امضاها',
          '@r دهیار: ...................................... | تاریخ، امضا و مهر دهیاری: ............',
          '@r فرمانده هسته بحران: ...................................... | امضا: ............',
          '@smallcenter[20] این گزارش طبق رویه‌ی ثبت حوادث و آمادگی بحران دهیاری‌ها تکمیل و در سوابق دهیاری نگه‌داری می‌شود؛ '
          'در حوادث مهم، رونق نسخه به بخشداری و آتش‌نشانی شهرستان ارسال گردد.']
    return '\n'.join(L)


def team_dsl(db):
    """فهرست اعضای هسته بحران روستا — برای اطلاع‌رسانی و نصب در ساختمان دهیاری."""
    L = ['@sz 18', '@c بسمه تعالی', '@t فهرست اعضای هسته بحران روستا']
    L += _head(db)
    L += ['@r تاریخ تنظیم: ' + fa(J.today())]
    for i, p in enumerate(team(db), 1):
        L.append('@r %s. نام و نام خانوادگی: %s | نقش: %s | تماس: %s' % (
            fa(i), fa(' '.join(x for x in (p.get('name') or '', p.get('family') or '') if x) or '....'),
            fa(str(p.get('role') or '') or '....'), fa(str(p.get('phone') or '') or '....')))
        org = str(p.get('org_text') or p.get('org') or '')
        if org:
            L.append('@r    سازمان/محل خدمت: %s | تخصص: %s' % (fa(org), fa(str(p.get('skill') or '') or '—')))
    if not team(db):
        L.append('@r هنوز عضوی ثبت نشده است.')
    L += ['@smallcenter[20] این فهرست هر سال (یا با هر تغییر) بازنگری و برای اهالی اعلام می‌شود؛ '
          'شماره تماس اضطراری دهیاری و آتش‌نشانی کنار آن نصب گردد.']
    return '\n'.join(L)


def output(db, kind, row, mode='dsl'):
    """mode='dsl' متن، 'docx' spec ذخیره‌ی Word — مثل lm_forms."""
    fn = {'incident': incident_dsl, 'team': team_dsl}.get(kind)
    if fn is None:
        raise ValueError('نوع فرم ناشناخته است.')
    dsl = fn(db, row) if kind == 'incident' else fn(db)
    if mode == 'docx':
        return {'docs': [{'name': 'form.docx', 'form': {'txt': dsl, 'lhid': -1, 'map': {}}}]}
    return dsl

# ------------------------------------------------------------------ قالب Word کاربر (نسخه ۸٫۲ — بازخورد ۱۱)
INCIDENT_MAP_VARS = ['تاریخ وقوع', 'ساعت وقوع', 'نوع حادثه', 'محل حادثه', 'گزارش‌دهنده', 'تعداد نیروها',
                     'خسارت', 'مصدوم', 'جان‌باخته', 'علت', 'شرح اقدامات', 'وضعیت']
TEAM_MAP_VARS = ['ردیف', 'نام و نام خانوادگی', 'نقش', 'تماس', 'سازمان', 'تخصص']


def incident_doc_spec(db, row, tid):
    """پر کردن قالب Word گزارش حادثه (با مارکرهای INCIDENT_MAP_VARS)."""
    r = row or {}
    m = {'تاریخ وقوع': fa(J.norm(r.get('date')) or '....'), 'ساعت وقوع': fa(str(r.get('time') or '') or '....'),
         'نوع حادثه': fa(str(r.get('kind') or '')), 'محل حادثه': fa(str(r.get('place') or '') or '....'),
         'گزارش‌دهنده': fa(str(r.get('reporter') or '') or '....'), 'تعداد نیروها': fa(str(r.get('units') or '') or '....'),
         'خسارت': fa(num(r.get('damage')) or '0'), 'مصدوم': fa(str(r.get('injured') or '0')),
         'جان‌باخته': fa(str(r.get('deaths') or '0')), 'علت': fa(str(r.get('cause') or '') or '....'),
         'شرح اقدامات': fa(str(r.get('action') or '') or '....'), 'وضعیت': fa(str(r.get('status') or ''))}
    return 'گزارش-حادثه-%s.docx' % fa(str(r.get('date') or '').replace('/', '-')), \
        {'docs': [{'name': 'form.docx', 'tid': tid, 'map': m, 'need': ['تاریخ وقوع', 'نوع حادثه']}]}


def team_doc_spec(db, tid):
    """فهرست اعضای هسته بحران با قالب Word؛ هر عضو یک بار رندر می‌شود (سطر تکرارشونده Word هم پشتیبانی می‌شود)."""
    docs = []
    for i, p in enumerate(team(db), 1):
        m = {'ردیف': fa(i),
             'نام و نام خانوادگی': fa(' '.join(x for x in (p.get('name') or '', p.get('family') or '') if x) or '....'),
             'نقش': fa(str(p.get('role') or '') or '....'), 'تماس': fa(str(p.get('phone') or '') or '....'),
             'سازمان': fa(str(p.get('org_text') or p.get('org') or '') or '—'),
             'تخصص': fa(str(p.get('skill') or '') or '—')}
        docs.append({'name': 'عضو-%s.docx' % fa(i), 'tid': tid, 'map': m, 'need': ['نام و نام خانوادگی']})
    return 'فهرست-هسته-بحران.docx', {'docs': docs}
