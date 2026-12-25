"""گزارش‌ساز: هر گزارش جدول (عنوان ستون‌ها، ردیف‌ها) و خلاصه برمی‌گرداند و برای Excel/چاپ مشترک است."""
from . import finance_report as FR
from . import jalali as J
from . import records as RC
from .dbmodel import find
from .schemas import SCHEMAS
from .textutil import fa, fmt, num


class Report:
    def __init__(self, key, title, fn, needs=(), roles=('dehyar', 'clerk')):
        self.key, self.title, self.fn, self.needs, self.roles = key, title, fn, tuple(needs), roles


def _status(db, key, start='', end='', date_key='date'):
    rows = [r for r in db.get(key) or [] if FR.in_range(r.get(date_key), start, end) or (not start and not end)]
    return rows


def residents(db, p):
    rows = [[RC.full_name(r), fa(r.get('nid')), r.get('father') or '', fa(r.get('mobile')), fa(r.get('household_no')),
             r.get('relation') or '', r.get('gender') or '', fa(r.get('birth'))] for r in sorted(db.get('H') or [], key=lambda x: RC.full_name(x))]
    return ['نام و نام خانوادگی', 'کد ملی', 'نام پدر', 'همراه', 'شماره خانوار', 'نسبت', 'جنسیت', 'تاریخ تولد'], rows, ['تعداد: %s نفر' % fa(len(rows))]


def households(db, p):
    groups = {}
    for r in db.get('H') or []:
        groups.setdefault(str(r.get('household_no') or '').strip() or '—', []).append(r)
    rows = []
    for k in sorted(groups, key=lambda x: (x == '—', x)):
        members = groups[k]
        head = next((m for m in members if m.get('relation') == 'سرپرست'), members[0])
        rows.append([fa(k), RC.full_name(head), fa(len(members)), '، '.join(RC.full_name(m) for m in members)])
    return ['شماره خانوار', 'سرپرست', 'تعداد اعضا', 'اعضا'], rows, ['تعداد خانوار: %s' % fa(len([k for k in groups if k != '—']))]


def properties(db, p):
    s = SCHEMAS['PR']
    rows = [[RC.cell_text(db, s, f, r) for f in s.columns()] + [RC.owner_names(db, r) or '—'] for r in RC.search(db, s)]
    return [f.label for f in s.columns()] + ['مالکان'], rows, ['تعداد املاک: %s' % fa(len(rows))]


def loans(db, p):
    rows = []
    for l in db.get('AM') or []:
        if l.get('returned'):
            continue
        a = find(db.get('A'), l.get('asset_id')) or {}
        late = J.norm(l.get('due_date')) and J.norm(l['due_date']) < J.today()
        rows.append([a.get('name') or '؟', a.get('code') or '', l.get('receiver') or '', fa(l.get('handover_date')), fa(l.get('due_date')), 'معوق' if late else 'در موعد'])
    return ['مال', 'کد', 'تحویل‌گیرنده', 'تاریخ تحویل', 'موعد بازگشت', 'وضعیت'], rows, ['تعداد امانت‌های برنگشته: %s' % fa(len(rows))]


def assets_by_location(db, p):
    groups = {}
    for a in db.get('A') or []:
        groups.setdefault((a.get('location') or 'نامشخص', a.get('asset_kind') or 'اموال و تجهیزات'), []).append(a)
    rows = [[loc, kind, fa(len(v)), '، '.join(x.get('name') or '' for x in v)] for (loc, kind), v in sorted(groups.items())]
    return ['محل استقرار', 'نوع', 'تعداد', 'موارد'], rows, ['جمع اقلام: %s' % fa(len(db.get('A') or []))]


def maintenance(db, p):
    rows, total = [], 0.0
    for a in db.get('A') or []:
        for m in a.get('maint') or []:
            if FR.in_range(m.get('date'), p.get('start', ''), p.get('end', '')):
                total += num(m.get('cost'))
                rows.append([a.get('name') or '', a.get('location') or '', fa(m.get('date')), m.get('kind') or '', str(m.get('text') or ''), fmt(num(m.get('cost')))])
    rows.sort(key=lambda r: r[2], reverse=True)
    return ['مال', 'محل', 'تاریخ', 'نوع', 'شرح', 'هزینه (ریال)'], rows, ['جمع هزینه: %s ریال' % fmt(total)]


def finance_summary(db, p):
    s, e = p.get('start', ''), p.get('end', '')
    rows = [[k, fmt(i), fmt(o)] for k, i, o in FR.by_category(db, s, e)]
    t = FR.totals(db, s, e)
    fin, box, diff = FR.transfer_mismatch(db, s, e)
    notes = ['جمع درآمد: %s ریال' % fmt(t['income']), 'جمع هزینه: %s ریال (شامل هزینه‌های تنخواه: %s)' % (fmt(t['expense']), fmt(t['cashbox_expense'])),
             'مانده (درآمد − هزینه): %s ریال' % fmt(t['net'])]
    if diff:
        notes.append('هشدار: شارژهای تنخواه در امور مالی (%s) با شارژهای صفحه‌ی تنخواه (%s) برابر نیست.' % (fmt(fin), fmt(box)))
    return ['سرفصل', 'درآمد (ریال)', 'هزینه (ریال)'], rows, notes


def finance_monthly(db, p):
    year = int(num(p.get('year')) or int(J.today()[:4]))
    rows = [[J.MONTHS[m - 1], fmt(i), fmt(o), fmt(i - o)] for m, i, o in FR.by_month(db, year)]
    return ['ماه', 'درآمد (ریال)', 'هزینه (ریال)', 'مانده'], rows, ['سال %s' % fa(year)]


def projects(db, p):
    s = SCHEMAS['PJ']
    rows = []
    for r in RC.search(db, s):
        st = RC.project_stats(r)
        rows.append([r.get('no') or '', r.get('title') or '', r.get('status') or '', fmt(st['amount']), fmt(st['paid']),
                     fa(round(st['physical'], 1)) + '٪', fa(round(st['financial'], 1)) + '٪', fa(r.get('end_plan')) or '—',
                     'دارد' if RC.overdue(s, r) else ''])
    return ['شماره', 'پروژه', 'وضعیت', 'مبلغ (ریال)', 'پرداخت‌شده', 'پیشرفت فیزیکی', 'پیشرفت مالی', 'پایان طبق برنامه', 'تأخیر'], rows, ['تعداد پروژه: %s' % fa(len(rows))]


def contracts(db, p):
    days = int(num(p.get('days')) or 90)
    rows = []
    for r in db.get('CT') or []:
        st = RC.contract_stats(r)
        if r.get('status') == 'فعال' and st['days_left'] is not None and st['days_left'] <= days:
            rows.append([r.get('no') or '', r.get('title') or '', r.get('party') or RC.link_title(db, 'OR', r.get('party_org')), fa(st['end']),
                         fa(st['days_left']) if st['days_left'] >= 0 else 'منقضی', fmt(st['amount'])])
    rows.sort(key=lambda x: x[3])
    return ['شماره', 'موضوع', 'طرف قرارداد', 'پایان', 'روز مانده', 'مبلغ (ریال)'], rows, ['قراردادهای فعال با پایان تا %s روز آینده یا منقضی‌شده' % fa(days)]


def complaints(db, p):
    s = SCHEMAS['CP']
    rs = [r for r in RC.search(db, s) if FR.in_range(r.get('date'), p.get('start', ''), p.get('end', ''))]
    rows = [[r.get('no') or '', fa(r.get('date')), r.get('kind') or '', r.get('subject') or '', r.get('applicant_name') or RC.link_title(db, 'H', r.get('applicant')),
             r.get('assignee') or '', r.get('status') or '', 'گذشته' if RC.overdue(s, r) else ''] for r in rs]
    cnt = {}
    for r in rs:
        cnt[r.get('status')] = cnt.get(r.get('status'), 0) + 1
    return ['شماره', 'تاریخ', 'نوع', 'موضوع', 'متقاضی', 'مسئول', 'وضعیت', 'مهلت'], rows, ['%s: %s' % (k, fa(v)) for k, v in cnt.items()]


def referrals(db, p):
    s = SCHEMAS['WF']
    rows = [[r.get('no') or '', fa(r.get('date')), r.get('subject') or '', r.get('to') or '', fa(r.get('due')) or '—', r.get('status') or '',
             'معوق' if RC.overdue(s, r) else ''] for r in RC.search(db, s) if not RC.is_final(s, r)]
    return ['شماره', 'تاریخ', 'موضوع', 'مسئول', 'مهلت', 'وضعیت', ''], rows, ['ارجاعات باز: %s' % fa(len(rows))]


def cultural(db, p):
    s = SCHEMAS['CU']
    rs = [r for r in RC.search(db, s) if FR.in_range(r.get('date'), p.get('start', ''), p.get('end', ''))]
    rows, total = [], 0.0
    for r in rs:
        c = sum(num(x.get('amount')) for x in r.get('expenses') or [])
        total += c
        rows.append([r.get('no') or '', fa(r.get('date')), r.get('title') or '', r.get('category') or '', r.get('status') or '',
                     fa(len(r.get('participants') or [])), fmt(c)])
    return ['شماره', 'تاریخ', 'برنامه', 'دسته', 'وضعیت', 'مشارکت‌کننده', 'هزینه (ریال)'], rows, ['جمع هزینه: %s ریال' % fmt(total)]


def resolutions(db, p):
    from .council import resolution_rows
    rows = [[fa(r['session']), fa(r['date']), r['text'], r['result']] for r in resolution_rows(db, p.get('start', ''), p.get('end', ''), p.get('text', ''))]
    return ['جلسه', 'تاریخ', 'مصوبه', 'نتیجه رأی‌گیری'], rows, ['تعداد مصوبه: %s' % fa(len(rows))]


# ------------------------------------------------------------------ گزارش‌های پروانه ساخت (بازخورد ۵ نسخه ۸٫۵)
_STAGE_FA = {'request': 'درخواست و استعلام', 'commit': 'تعهدات و گواهی‌ها', 'issue': 'صدور پروانه', 'extend': 'تمدید و اصلاح',
             'build': 'مراحل ساخت', 'violation': 'تخلفات', 'finish': 'پایان ساخت'}
_OWNER_KEYS = ('نام مالک', 'نام متقاضی')
_NID_KEYS = ('کد ملی', 'کارت ملی', 'شماره ملی')
_TEL_KEYS = ('تلفن', 'موبایل', 'همراه')


def _permit_date(p):
    v = p.get('vals') or {}
    for k in ('تاریخ', 'تاریخ درخواست', 'تاریخ ثبت'):
        d = J.norm(v.get(k))
        if d:
            return d
    return ''


def _permit_progress(p):
    """درصد پیشرفت پرونده = سهم مراحلِ «تکمیل‌شده» از ۷ مرحله."""
    st = p.get('stages') or {}
    done = sum(1 for k in _STAGE_FA if str((st.get(k) or {}).get('state') or '') == 'تکمیل‌شده')
    return int(round(done * 100.0 / len(_STAGE_FA))), done


def _permit_owner(p):
    v = p.get('vals') or {}
    name = next((v.get(k) for k in _OWNER_KEYS if v.get(k)), '') or ''
    nid = next((v.get(k) for k in _NID_KEYS if v.get(k)), '') or ''
    tel = next((v.get(k) for k in _TEL_KEYS if v.get(k)), '') or ''
    return fa(name), fa(nid), fa(tel)


def permits_summary(db, p):
    """تعداد پرونده‌های پروانه در بازه زمانی + تفکیک وضعیت مراحل و صدور (بازخورد ۵)."""
    start, end = p.get('start', ''), p.get('end', '')
    rs = [r for r in db.get('P') or [] if FR.in_range(_permit_date(r), start, end)]
    done_cnt = {k: 0 for k in _STAGE_FA}
    cur_cnt = {}
    issued = 0
    for r in rs:
        st = r.get('stages') or {}
        for k in _STAGE_FA:
            if str((st.get(k) or {}).get('state') or '') == 'تکمیل‌شده':
                done_cnt[k] += 1
        last = str(r.get('last_stage') or '')
        cur_cnt[_STAGE_FA.get(last, last or '—')] = cur_cnt.get(_STAGE_FA.get(last, last or '—'), 0) + 1
        if str((r.get('vals') or {}).get('شماره پروانه') or '').strip():
            issued += 1
    notes = ['تعداد پرونده در بازه: %s' % fa(len(rs)),
             'صادرشده (شماره پروانه دارند): %s — در جریان: %s' % (fa(issued), fa(len(rs) - issued)),
             'مراحل تکمیل‌شده: ' + '، '.join('%s: %s' % (fa(t), fa(c)) for t, c in done_cnt.items()),
             'مرحله فعلی پرونده‌ها: ' + '، '.join('%s: %s' % (fa(t), fa(c)) for t, c in cur_cnt.items())]
    rows = [[fa(t), fa(done_cnt[k])] for k, t in _STAGE_FA.items()]
    return ['مرحله پرونده', 'تعداد تکمیل‌شده'], rows, notes


def permits_applicants(db, p):
    """فهرست متقاضیان پروانه در بازه زمانی با پیشرفت مراحل و وضعیت اقساط (بازخورد ۵)."""
    start, end = p.get('start', ''), p.get('end', '')
    rs = [r for r in db.get('P') or [] if FR.in_range(_permit_date(r), start, end)]
    rs.sort(key=lambda r: _permit_date(r) or '', reverse=True)
    rows = []
    for r in rs:
        v = r.get('vals') or {}
        name, nid, tel = _permit_owner(r)
        pct, done = _permit_progress(r)
        pays = r.get('pays') or []
        paid = sum(1 for x in pays if str(x.get('status') or '') == 'پرداخت‌شده')
        rows.append([fa(_permit_date(r)), r.get('title') or '', name, nid, tel,
                     fa(v.get('شماره پروانه') or '') or '—',
                     _STAGE_FA.get(str(r.get('last_stage') or ''), str(r.get('last_stage') or '') or '—'),
                     '%s٪ (%s از ۷ مرحله)' % (fa(pct), fa(done)), fa(len(r.get('tids') or [])),
                     '%s از %s' % (fa(paid), fa(len(pays))) if pays else '—', r.get('by') or ''])
    notes = ['تعداد متقاضیان بازه: %s' % fa(len(rs)),
             'صادرشده: %s' % fa(sum(1 for r in rs if str((r.get('vals') or {}).get('شماره پروانه') or '').strip())),
             'پیشرفت = سهم مراحل تکمیل‌شده از ۷ مرحله پرونده']
    return ['تاریخ ثبت', 'عنوان پرونده', 'متقاضی', 'کد ملی', 'تماس', 'شماره پروانه', 'مرحله فعلی', 'پیشرفت', 'تعداد فرم', 'اقساط پرداخت‌شده', 'ثبت‌کننده'], rows, notes


def todos(db, p):
    s = SCHEMAS['TD']
    rs = [r for r in RC.search(db, s) if FR.in_range(r.get('date'), p.get('start', ''), p.get('end', ''))]
    rows = [[fa(r.get('date')), fa(r.get('time')), r.get('kind') or '', r.get('title') or '', r.get('place') or '', r.get('status') or ''] for r in rs]
    return ['تاریخ', 'ساعت', 'نوع', 'عنوان', 'محل / طرف تماس', 'وضعیت'], rows, ['تعداد: %s' % fa(len(rows))]


def audit(db, p):
    rows = [[fa(x.get('date')), fa(x.get('time')), x.get('user') or '', {'add': 'افزودن', 'edit': 'ویرایش', 'del': 'حذف'}.get(x.get('op'), ''),
             __import__('dabirkhane.domain.audit', fromlist=['LABELS']).LABELS.get(x.get('list'), ''), x.get('title') or '']
            for x in reversed(db.get('AU') or []) if FR.in_range(x.get('date'), p.get('start', ''), p.get('end', ''))]
    return ['تاریخ', 'ساعت', 'کاربر', 'عملیات', 'بخش', 'مورد'], rows, ['تعداد ثبت: %s' % fa(len(rows))]


REPORTS = [
    Report('residents', 'فهرست اهالی', residents), Report('households', 'خانوارها', households),
    Report('properties', 'فهرست املاک', properties),
    Report('permits_summary', 'پروانه ساخت — تعداد در بازه زمانی', permits_summary, ('range',)),
    Report('permits_applicants', 'پروانه ساخت — فهرست متقاضیان با پیشرفت', permits_applicants, ('range',)),
    Report('loans', 'امانت‌های برنگشته', loans, roles=('dehyar',)), Report('assets_loc', 'اموال بر اساس محل و نوع', assets_by_location, roles=('dehyar',)),
    Report('maint', 'هزینه‌های تعمیر و سرویس', maintenance, ('range',), roles=('dehyar',)),
    Report('fin_sum', 'خلاصه مالی بر اساس سرفصل', finance_summary, ('range',), roles=('dehyar',)),
    Report('fin_month', 'گزارش ماهانه‌ی مالی (سالانه)', finance_monthly, ('year',), roles=('dehyar',)),
    Report('projects', 'پیشرفت پروژه‌ها', projects),
    Report('contracts', 'قراردادهای در آستانه‌ی پایان', contracts, ('days',), roles=('dehyar',)),
    Report('complaints', 'درخواست‌ها و شکایات', complaints, ('range',)),
    Report('todos', 'برنامه‌ها و یادآورها', todos, ('range',)), Report('referrals', 'ارجاعات باز', referrals), Report('cultural', 'برنامه‌های فرهنگی و اجتماعی', cultural, ('range',)),
    Report('resolutions', 'مصوبات شورا', resolutions, ('range', 'text'), roles=('dehyar',)),
    Report('audit', 'سوابق تغییرات کاربران', audit, ('range',), roles=('dehyar',)),
]
BY_KEY = {r.key: r for r in REPORTS}


def run(db, key, params=None):
    rep = BY_KEY[key]
    headers, rows, notes = rep.fn(db, params or {})
    return {'title': rep.title, 'headers': headers, 'rows': rows, 'notes': notes}


def to_html(result, org='', date=''):
    """جدول گزارش را برای چاپ/PDF به HTML ساده تبدیل می‌کند."""
    from xml.sax.saxutils import escape
    th = ''.join('<th bgcolor="#e6edef">%s</th>' % escape(str(h)) for h in result['headers'])
    trs = ''.join('<tr>%s</tr>' % ''.join('<td>%s</td>' % escape(str(c)) for c in r) for r in result['rows'])
    notes = ''.join('<p dir="rtl">%s</p>' % escape(n) for n in result['notes'])
    return ('<html><head><meta charset="utf-8"/></head><body dir="rtl" style="font-family:\'B Nazanin\',\'Tahoma\';font-size:10pt">'
            '<h3 align="center">%s</h3><p align="center">%s &nbsp; %s</p>'
            '<table width="100%%" dir="rtl" border="1" bordercolor="#222" cellspacing="0" cellpadding="3" style="border-collapse:collapse"><tr>%s</tr>%s</table>%s</body></html>'
            % (escape(result['title']), escape(org), escape(date), th, trs, notes))
