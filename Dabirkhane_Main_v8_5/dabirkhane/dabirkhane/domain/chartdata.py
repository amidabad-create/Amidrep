"""داده‌ی نمودارها (مشترک بین نسخه‌ی دسکتاپ و وب). فقط تجمیع داده است و هیچ وابستگی به رابط ندارد.

خروجی هر تابع dict با این قرارداد است تا رابط‌ها بتوانند عمومی رسم کنند:
  {'title': عنوان, 'kind': 'bar'|'line'|'donut'|'hbar',
   'labels': [...], 'series': [{'name': نام سری, 'values': [...], 'color': '#hex' (اختیاری)}],
   'center': متن مرکز دونات یا '' , 'total': متن جمع}
"""
from . import finance_report as FR
from . import jalali as J
from . import records as RC
from . import todo as TODO
from .dbmodel import find
from .schemas import (CP_CATS, CP_STATUS, CT_STATUS, CU_STATUS, EXPENSE_CATS, INCOME_CATS, PJ_STATUS, SCHEMAS,
                      TD_STATUS, WF_STATUS)
from .textutil import en, fa, num

# رنگ‌های پیش‌فرض سری‌ها (سازگار با پالت آبی جدید)
C_BLUE, C_ORANGE, C_GREEN, C_PURPLE, C_TEAL, C_RED, C_NAVY, C_GOLD = (
    '#2563eb', '#f59e0b', '#10b981', '#8b5cf6', '#14b8a6', '#ef4444', '#1d4ed8', '#eab308')
PALETTE = [C_BLUE, C_ORANGE, C_GREEN, C_PURPLE, C_TEAL, C_GOLD, C_RED, C_NAVY, '#ec4899', '#0ea5e9']


def _status_counts(rows, statuses, extra_other=True):
    """شمارش رکوردها بر اساس فیلد status؛ وضعیت‌های ناشناخته در «سایر» می‌روند."""
    acc = {s: 0 for s in statuses}
    other = 0
    for r in rows:
        st = (r.get('status') or '').strip()
        if st in acc:
            acc[st] += 1
        elif extra_other and st:
            other += 1
    labels = [s for s in statuses if acc[s]]
    values = [acc[s] for s in labels]
    if other:
        labels.append('سایر')
        values.append(other)
    return labels, values


def _group_sum(rows, key_fn):
    acc = {}
    for r in rows:
        k = key_fn(r)
        if not k:
            continue
        acc[k] = acc.get(k, 0.0) + num(r.get('amount'))
    return [(k, v) for k, v in acc.items() if v]


def kpi(db):
    """کارت‌های آماری داشبورد (ریال/تعداد) مطابق داشبورد تصویری — واحد یکدست ریال (اصلاح FN-1)."""
    year = J.today()[:4]
    month = J.today()[5:7]
    start, end = J.year_range(int(year))
    month_start, month_end = '%s/%s/01' % (year, month), '%s/%s/%s' % (year, month, J.days_in_month(int(year), int(month)))
    t_all = FR.totals(db, '', '')
    t_month = FR.totals(db, month_start, month_end)
    projects = [p for p in db.get('PJ') or [] if (p.get('status') or '') not in PJ_FINAL_()]
    open_cp = [r for r in db.get('CP') or [] if (r.get('status') or '') not in ('انجام شد', 'مختومه / رد')]
    return {'balance': t_all['net'], 'month_income': t_month['income'], 'month_expense': t_month['expense'],
            'year_income': t_all_income(db, year), 'year_expense': t_all_expense(db, year),
            'active_projects': len(projects), 'open_requests': len(open_cp), 'year': year}


def PJ_FINAL_():
    from .schemas import PJ_FINAL
    return PJ_FINAL


def t_all_income(db, year):
    start, end = J.year_range(int(year))
    return FR.totals(db, start, end)['income']


def t_all_expense(db, year):
    start, end = J.year_range(int(year))
    return FR.totals(db, start, end)['expense']


def finance_month(db, year=None):
    """نمودار میله‌ای درآمد/هزینه ماهانه سال شمسی (راست‌به‌چپ: فروردین سمت راست)."""
    year = int(year or J.today()[:4])
    rows = FR.by_month(db, year)
    vals_in = [round(v[1]) for v in rows]
    vals_out = [round(v[2]) for v in rows]
    return {'title': 'نمودار درآمد و هزینه (%s)' % fa(year), 'kind': 'bar', 'unit': 'ریال',
            'labels': list(J.MONTHS), 'series': [{'name': 'درآمد', 'values': vals_in, 'color': C_BLUE},
                                                 {'name': 'هزینه', 'values': vals_out, 'color': C_ORANGE}],
            'center': '', 'total': ''}


def finance_category(db, start='', end=''):
    """دونات ترکیب هزینه‌ها بر اساس سرفصل."""
    cats = [(k, o) for k, i, o in FR.by_category(db, start, end) if o > 0]
    cats.sort(key=lambda x: -x[1])
    labels = [k for k, _ in cats]
    values = [round(v) for _, v in cats]
    total = sum(values)
    center = ''
    if values and total:
        center = fa(round(100 * values[0] / total)) + '٪'
    return {'title': 'ترکیب هزینه‌ها', 'kind': 'donut', 'labels': labels, 'values': values,
            'center': center, 'series': [], 'total': 'جمع هزینه: %s ریال' % fa(f'{total:,}'.replace(',', '٬'))}


def project_status(db):
    labels, values = _status_counts([p for p in db.get('PJ') or [] if p.get('status')], PJ_STATUS)
    prog = [RC.project_stats(p) for p in db.get('PJ') or []]
    avg = round(sum(x['physical'] for x in prog) / len(prog)) if prog else 0
    return {'title': 'وضعیت پروژه‌ها', 'kind': 'donut', 'labels': labels, 'values': values,
            'center': fa(avg) + '٪', 'series': [], 'total': 'پیشرفت فیزیکی کل پروژه‌ها'}


def project_progress(db):
    """نوارهای افقی پیشرفت فیزیکی هر پروژه."""
    rows = []
    for p in (db.get('PJ') or [])[:8]:
        st = RC.project_stats(p)
        rows.append({'label': (p.get('title') or p.get('no') or '—')[:26], 'value': round(st['physical'])})
    return {'title': 'پیشرفت فیزیکی پروژه‌ها', 'kind': 'hbar', 'items': rows}


def complaint_status(db):
    labels, values = _status_counts([r for r in db.get('CP') or [] if r.get('status')], CP_STATUS)
    return {'title': 'وضعیت درخواست‌ها و شکایات', 'kind': 'donut', 'labels': labels, 'values': values, 'center': '', 'series': [],
            'total': 'مجموع: %s مورد' % fa(sum(values))}


def complaint_category(db):
    acc = {}
    for r in db.get('CP') or []:
        k = r.get('category') or 'سایر'
        acc[k] = acc.get(k, 0) + 1
    items = sorted(acc.items(), key=lambda x: -x[1])
    return {'title': 'موضوع درخواست‌ها', 'kind': 'bar', 'unit': 'مورد',
            'labels': [k for k, _ in items], 'series': [{'name': 'تعداد', 'values': [v for _, v in items]}],
            'center': '', 'total': ''}


def letters_month(db, year=None):
    """تعداد نامه‌های صادره/وارداده در ماه‌های سال."""
    year = int(year or J.today()[:4])
    acc = {m: [0, 0] for m in range(1, 13)}
    for r in db.get('L') or []:
        d = J.norm(r.get('date'))
        if not d or not d.startswith(str(year)):
            continue
        m = int(d[5:7])
        acc[m][0 if (r.get('kind') == 'وارده' or r.get('sender')) else 1] += 1
    return {'title': 'روند نامه‌ها (%s)' % fa(year), 'kind': 'bar', 'unit': 'نامه',
            'labels': list(J.MONTHS),
            'series': [{'name': 'صادره', 'values': [acc[m][1] for m in acc], 'color': C_BLUE},
                       {'name': 'وارده', 'values': [acc[m][0] for m in acc], 'color': C_GREEN}],
            'center': '', 'total': ''}


def residents_gender(db):
    acc = {'مرد': 0, 'زن': 0, 'نامشخص': 0}
    for r in db.get('H') or []:
        g = (r.get('gender') or '').strip()
        acc[g if g in ('مرد', 'زن') else 'نامشخص'] += 1
    labels = [k for k, v in acc.items() if v]
    values = [v for v in acc.values() if v]
    return {'title': 'ترکیب جنسیتی اهالی', 'kind': 'donut', 'labels': labels, 'values': values, 'center': fa(sum(values)) + ' نفر',
            'unit': 'نفر', 'series': [], 'total': ''}


def residents_age(db):
    bands = [('کودک (۰-۹)', 0, 9), ('نوجوان (۱۰-۱۷)', 10, 17), ('جوان (۱۸-۳۵)', 18, 35),
             ('میانسال (۳۶-۵۹)', 36, 59), ('سالمند (۶۰+)', 60, 200)]
    values = [0] * len(bands)
    for r in db.get('H') or []:
        b = J.norm(r.get('birth'))
        if not b:
            continue
        try:
            age = int(J.today()[:4]) - int(b[:4])
        except ValueError:
            continue
        for i, (_, lo, hi) in enumerate(bands):
            if lo <= age <= hi:
                values[i] += 1
                break
    return {'title': 'گروه‌های سنی اهالی', 'kind': 'bar', 'unit': 'نفر',
            'labels': [t for t, _, _ in bands], 'series': [{'name': 'تعداد', 'values': values, 'color': C_TEAL}],
            'center': '', 'total': ''}


def permit_month(db, year=None):
    """پرونده‌های پروانه به تفکیک ماه — اصلاح (بازخورد ۵ نسخه ۸٫۵): تاریخ پرونده در vals['تاریخ'] است،
    نه فیلد سطح بالا (نمودار روند همیشه خالی/صفر نشان داده می‌شد)."""
    year = int(year or J.today()[:4])
    acc = {m: 0 for m in range(1, 13)}
    for p in db.get('P') or []:
        v = p.get('vals') or {}
        d = ''
        for k in ('تاریخ', 'تاریخ درخواست', 'تاریخ ثبت'):
            d = J.norm(v.get(k))
            if d:
                break
        if d and d.startswith(str(year)):
            try:
                acc[int(d[5:7])] += 1
            except (ValueError, IndexError):
                pass
    return {'title': 'روند صدور پروانه (%s)' % fa(year), 'kind': 'bar', 'unit': 'پرونده',
            'labels': list(J.MONTHS), 'series': [{'name': 'پرونده جدید', 'values': [acc[m] for m in acc], 'color': C_PURPLE}],
            'center': '', 'total': ''}


def contract_status(db):
    labels, values = _status_counts([r for r in db.get('CT') or [] if r.get('status')], CT_STATUS)
    return {'title': 'وضعیت قراردادها', 'kind': 'donut', 'labels': labels, 'values': values, 'center': '', 'series': [],
            'total': 'مجموع: %s قرارداد' % fa(sum(values))}


def cultural_status(db):
    labels, values = _status_counts([r for r in db.get('CU') or [] if r.get('status')], CU_STATUS)
    return {'title': 'وضعیت برنامه‌های فرهنگی', 'kind': 'donut', 'labels': labels, 'values': values, 'center': '', 'series': [],
            'total': 'مجموع: %s برنامه' % fa(sum(values))}


def referral_status(db):
    labels, values = _status_counts([r for r in db.get('WF') or [] if r.get('status')], WF_STATUS)
    return {'title': 'وضعیت ارجاعات', 'kind': 'donut', 'labels': labels, 'values': values, 'center': '', 'series': [],
            'total': 'مجموع: %s مورد' % fa(sum(values))}


def todo_status(db):
    labels, values = _status_counts([r for r in db.get('TD') or [] if r.get('status')], TD_STATUS)
    return {'title': 'وضعیت برنامه‌ها', 'kind': 'donut', 'labels': labels, 'values': values, 'center': '', 'series': [],
            'total': 'مجموع: %s برنامه' % fa(sum(values))}


def cashbox_category(db, start='', end=''):
    acc = {}
    for t in db.get('T') or []:
        if t.get('kind') != 'expense':
            continue
        if not FR.in_range(t.get('date'), start, end):
            continue
        k = t.get('category') or 'سایر'
        acc[k] = acc.get(k, 0.0) + FR._to_rial(t.get('amount'), db)   # اصلاح FN-1: نرمال‌سازی ریال
    items = sorted(acc.items(), key=lambda x: -x[1])
    values = [round(v) for _, v in items]
    return {'title': 'هزینه‌های تنخواه بر اساس دسته', 'kind': 'donut', 'labels': [k for k, _ in items], 'values': values,
            'center': '', 'series': [], 'total': 'جمع: %s ریال' % fa(f'{sum(values):,}'.replace(',', '٬'))}


def asset_location(db):
    acc = {}
    for a in db.get('A') or []:
        k = (a.get('location') or 'نامشخص').strip()
        acc[k] = acc.get(k, 0) + 1
    items = sorted(acc.items(), key=lambda x: -x[1])[:8]
    return {'title': 'اموال بر اساس محل استقرار', 'kind': 'bar', 'unit': 'قلم',
            'labels': [k for k, _ in items], 'series': [{'name': 'تعداد', 'values': [v for _, v in items], 'color': C_GREEN}],
            'center': '', 'total': ''}


def finance_project(db):
    rows = FR.by_project(db)[:8]
    return {'title': 'هزینه‌های ثبت‌شده هر پروژه', 'kind': 'hbar',
            'items': [{'label': (k or '—')[:26], 'value': round(v)} for k, v in rows]}


def permit_status(db):
    """وضعیت پرونده‌های پروانه (تعداد مدارک/طبقات نیست؛ صرفاً روند سالانه)."""
    return permit_month(db)


# ----------------------------------------------------------------------------- عمومی طرح‌واره‌ای
def module_charts(db, key):
    """نمودارهای یک ماژول طرح‌واره‌ای: دونات وضعیت + میله‌ای ماهانه (اگر فیلد مبلغ/تاریخ داشته باشد) + دونات دسته.
    برای بخش‌های مالی و پروژه‌ها نمودارهای تخصصی همان بخش برگردانده می‌شود."""
    if key == 'FN':
        return [finance_month(db), finance_category(db), finance_project(db)]
    if key == 'PJ':
        return [project_status(db), project_progress(db), finance_project(db)]
    s = SCHEMAS.get(key)
    out = []
    if not s:
        return out
    rows = db.get(key) or []
    if s.status:
        st = s.field(s.status)
        labels, values = _status_counts(rows, list(st.choices))
        if values:
            out.append({'title': 'وضعیت ' + s.title, 'kind': 'donut', 'labels': labels, 'values': values,
                        'center': fa(sum(values)) + ' مورد', 'series': [], 'total': ''})
    money = next((f for f in s.fields if f.kind == 'money'), None)
    datef = next((f for f in s.fields if f.kind == 'date'), None)
    year = J.today()[:4]
    if money and datef:
        acc = {m: 0.0 for m in range(1, 13)}
        for r in rows:
            d = J.norm(r.get(datef.key))
            if d and d.startswith(year):
                acc[int(d[5:7])] += num(r.get(money.key))
        vals = [round(acc[m]) for m in sorted(acc)]
        if any(vals):
            out.append({'title': '%s ماهانه (%s)' % (money.label, fa(year)), 'kind': 'bar', 'unit': 'ریال',
                        'labels': list(J.MONTHS), 'series': [{'name': money.label, 'values': vals, 'color': C_BLUE}],
                        'center': '', 'total': ''})
    cat = next((f for f in s.fields if f.kind == 'choice' and f.key != (s.status or '') and f.key not in ('kind', 'method')), None)
    if cat:
        acc = {}
        for r in rows:
            k = (r.get(cat.key) or '').strip()
            if k:
                acc[k] = acc.get(k, 0) + 1
        items = sorted(acc.items(), key=lambda x: -x[1])[:10]
        if items:
            out.append({'title': 'توزیع «%s»' % cat.label, 'kind': 'bar', 'unit': 'مورد',
                        'labels': [k for k, _ in items], 'series': [{'name': 'تعداد', 'values': [v for _, v in items], 'color': C_TEAL}],
                        'center': '', 'total': ''})
    return out


def payroll_month(db, year=None):
    """خالص پرداختی حقوق ماهانه (ریال) برای سال مشخص — نمودار تحلیلی حقوق و دستمزد."""
    from . import payroll as PAY
    y = str(year or J.today()[:4])
    net = {m: 0.0 for m in range(1, 13)}
    for e in db.get('PY') or []:
        mth = en(str(e.get('month') or ''))
        if mth[:4] != y:
            continue
        try:
            m = int(mth[5:7])
        except ValueError:
            continue
        if 1 <= m <= 12:
            net[m] += PAY._n(e.get('net'))
    vals = [round(net[m]) for m in sorted(net)]
    return {'title': 'خالص پرداختی حقوق ماهانه (ریال، سال %s)' % fa(y), 'kind': 'bar', 'unit': 'ریال',
            'labels': list(J.MONTHS), 'series': [{'name': 'خالص پرداختی', 'values': vals, 'color': C_BLUE}],
            'center': '', 'total': ''}


def dashboard_charts(db):
    """مجموعه‌ی نمودارهای داشبورد مطابق تصاویر: میله‌ای ماهانه + دونات پروژه‌ها."""
    return [finance_month(db), project_status(db)]


def charts_for(db, section):
    """نمودارهای هر بخش (کلید بخش مثل constants.SECTIONS)."""
    year = J.today()[:4]
    if section == 'dash':
        return dashboard_charts(db)
    if section == 'finance':
        return [finance_month(db, year), finance_category(db), finance_project(db)]
    if section == 'projects':
        return [project_status(db), project_progress(db), finance_project(db)]
    if section == 'complaints':
        return [complaint_status(db), complaint_category(db)]
    if section == 'letters':
        return [letters_month(db, year)]
    if section == 'residents':
        return [residents_gender(db), residents_age(db)]
    if section == 'permit':
        return [permit_month(db, year)]
    if section == 'contracts':
        return [contract_status(db)]
    if section == 'cashbox':
        return [cashbox_category(db)]
    if section == 'assets':
        return [asset_location(db)]
    if section == 'cultural':
        return [cultural_status(db)]
    if section == 'referrals':
        return [referral_status(db)]
    if section == 'todo':
        return [todo_status(db)]
    if section == 'payroll':
        return [payroll_month(db, year)]
    if section == 'reports':
        return [finance_month(db, year), finance_category(db), project_status(db), complaint_status(db), letters_month(db, year)]
    key = {'properties': 'PR', 'orgs': 'OR'}.get(section, section.upper())
    return module_charts(db, key)


def api_payload(db, section=None):
    """خروجی برای نسخه‌ی وب؛ همه‌ی نمودارهای داشبورد یا یک بخش."""
    if section:
        return {'section': section, 'charts': charts_for(db, section), 'kpi': kpi(db) if section == 'dash' else None}
    return {'section': 'dash', 'charts': dashboard_charts(db), 'kpi': kpi(db), 'alerts': RC.alerts(db)}
