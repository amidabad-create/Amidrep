"""گزارش ماهانه‌ی بخشداری: هر آنچه در یک ماه انجام شده در یک گزارش قابل چاپ.

شامل: اقدامات روزانه‌ی ثبت‌شده، پروانه‌های صادرشده، پیگیری‌ها، نامه‌های صادره/وارده با نمودار
ارتباط با دستگاه‌های مختلف، برنامه‌های فرهنگی برگزارشده، جلسات شورا و خلاصه‌ی مالی ماه.
خروجی مشترک دسکتاپ و وب (HTML چاپی + جدول‌ها برای Excel).
"""
from . import jalali as J
from . import records as RC
from .dbmodel import find
from .brand import header_uri
from .textutil import fa, fmt, norm_key, num

SECTIONS_TITLE = 'گزارش عملکرد ماهانه دهیاری'


def _in_month(d, y, m):
    d = str(d or '')[:7]
    return d == '%s/%02d' % (y, m)


def build(db, year=None, month=None):
    year = int(fa_num(year) or str(J.today())[:4]) if year else int(J.today()[:4])
    month = int(fa_num(month) or 1) if month else int(str(J.today())[5:7])
    ym = '%s/%02d' % (year, month)
    cfg = db.get('cfg') or {}
    sections = []

    # ۱) اقدامات و پیگیری‌های روزانه
    acts = [r for r in db.get('DL') or [] if _in_month(r.get('date'), year, month)]
    rows = [[fa(r.get('date')), fa(r.get('time') or ''), r.get('kind') or '', r.get('title') or '',
             RC.link_title(db, 'OR', r.get('org')) if r.get('org') else (r.get('org_text') or ''),
             (r.get('result') or '')[:120]] for r in sorted(acts, key=lambda x: (str(x.get('date')), str(x.get('time') or '')))]
    sections.append(('۱) اقدامات و پیگیری‌های ثبت‌شده روزانه', ['تاریخ', 'ساعت', 'نوع', 'شرح', 'طرف مرتبط', 'نتیجه'], rows,
                     ['تعداد اقدامات ماه: %s' % fa(len(rows))]))

    # ۲) پروانه‌های صادرشده در ماه
    rows = []
    for p in db.get('P') or []:
        v = p.get('vals') or {}
        d = v.get('تاریخ درخواست') or v.get('تاریخ') or p.get('created') or ''
        if _in_month(d, year, month):
            rows.append([fa(v.get('شماره پروانه') or p.get('no') or ''), fa(v.get('نام مالک') or ''),
                         fa(v.get('آدرس محل ساخت') or v.get('نشانی محل ساخت') or v.get('کاربری') or ''), fa(d)])
    sections.append(('۲) پرونده‌های پروانه‌ی ساخت تشکیل‌شده در ماه', ['شماره پروانه', 'مالک', 'محل / کاربری', 'تاریخ'], rows,
                     ['تعداد پرونده‌ها: %s' % fa(len(rows))]))

    # ۳) پیگیری‌ها (برنامه‌ها + ارجاعات باز ماه)
    rows = [[fa(r.get('date')), r.get('title') or '', r.get('place') or '', r.get('status') or '']
            for r in db.get('TD') or [] if _in_month(r.get('date'), year, month)]
    sections.append(('۳) برنامه‌ها و پیگیری‌های ماه', ['تاریخ', 'عنوان', 'محل', 'وضعیت'], rows, ['تعداد: %s' % fa(len(rows))]))

    # ۴) نامه‌های صادره و وارده + نمودار ارتباط با دستگاه‌ها
    letters = [r for r in db.get('L') or [] if _in_month(r.get('date'), year, month)]
    out_n = sum(1 for r in letters if not r.get('in'))
    in_n = len(letters) - out_n
    by_org = {}
    for r in letters:
        who = str(r.get('to') or r.get('who') or '').strip() or 'سایر'
        by_org[who] = by_org.get(who, 0) + 1
    chart = {'title': 'ارتباط با دستگاه‌ها و مراجع (نامه‌های ماه)', 'labels': [k[:24] for k in by_org],
             'values': list(by_org.values())}
    rows = [[fa(r.get('no') or ''), fa(r.get('date') or ''), 'صادره' if not r.get('in') else 'وارد', (r.get('sub') or r.get('subject') or ''), (r.get('to') or r.get('who') or '')]
            for r in sorted(letters, key=lambda x: str(x.get('date') or ''))]
    sections.append(('۴) نامه‌های صادره و وارده', ['شماره', 'تاریخ', 'نوع', 'موضوع', 'طرف'], rows,
                     ['صادره: %s · وارده: %s' % (fa(out_n), fa(in_n))]))

    # ۵) برنامه‌های فرهنگی و اجتماعی ماه
    rows = [[fa(r.get('date') or ''), r.get('title') or '', r.get('category') or '', r.get('status') or '']
            for r in db.get('CU') or [] if _in_month(r.get('date'), year, month)]
    sections.append(('۵) برنامه‌های فرهنگی و اجتماعی', ['تاریخ', 'برنامه', 'دسته', 'وضعیت'], rows,
                     ['تعداد: %s' % fa(len(rows))]))

    # ۶) جلسات و مصوبات شورا
    from .council import resolution_rows
    start, end = '%s/01/01' % ym, '%s/31/12' % ym
    res = resolution_rows(db, '%s/%02d/01' % (year, month), '%s/%02d/31' % (year, month), '')
    rows = [[fa(r['session']), fa(r['date']), r['text'][:150], r['result']] for r in res]
    sections.append(('۶) مصوبات شورا در ماه', ['جلسه', 'تاریخ', 'مصوبه', 'نتیجه'], rows, ['تعداد مصوبه: %s' % fa(len(rows))]))

    # ۷) خلاصه مالی ماه
    from . import finance_report as FR
    t = FR.totals(db, '%s/%02d/01' % (year, month), '%s/%02d/31' % (year, month))
    rows = [['درآمد ماه', fmt(t['income'])], ['هزینه ماه', fmt(t['expense'])], ['مانده', fmt(t['net'])]]
    sections.append(('۷) خلاصه مالی ماه (ریال)', ['شرح', 'مبلغ'], rows, []))

    return {'year': year, 'month': month, 'month_fa': J.MONTHS[month - 1] if 1 <= month <= 12 else '', 'sections': sections,
            'chart': chart, 'org': cfg.get('org') or ''}


def fa_num(x):
    from .textutil import en
    t = en(str(x or '')).strip()
    try:
        return int(t)
    except ValueError:
        return None


def html(db, year=None, month=None, today_label=''):
    """خروجی HTML گزارش ماهانه با سربرگ رسمی و نمودار میله‌ای SVG ارتباط با دستگاه‌ها."""
    rep = build(db, year, month)
    cfg = db.get('cfg') or {}
    village = str(cfg.get('village') or '').strip() or (rep['org'].replace('دهیاری', '').strip())
    parts = ['<h1>گزارش عملکرد ماهانه — %s %s</h1><p class="sub">دهیاری %s · بخشداری %s · شهرستان %s · استان %s</p>' % (
        fa(rep['month_fa']), fa(rep['year']), fa(rep['org'] or ''), fa(cfg.get('bakhshdari') or ''),
        fa(cfg.get('shahrestan') or ''), fa(cfg.get('province') or ''))]
    c = rep['chart']
    if c['values'] and sum(c['values']):
        mx = max(c['values'])
        bars = ''
        for lab, v in zip(c['labels'], c['values']):
            w = max(4, int(v / mx * 100)) if mx else 0
            bars += '<div class="brow"><span class="blab">%s</span><span class="bbar"><i style="width:%d%%"></i></span><span class="bval">%s</span></div>' % (
                fa(lab), w, fa(v))
        parts.append('<div class="chart"><h3>%s</h3>%s</div>' % (fa(c['title']), bars))
    for title, headers, rows, notes in rep['sections']:
        parts.append('<h3>%s</h3>' % fa(title))
        if rows:
            parts.append('<table dir="rtl"><tr>%s</tr>%s</table>' % (
                ''.join('<th>%s</th>' % fa(h) for h in headers),
                ''.join('<tr>%s</tr>' % ''.join('<td>%s</td>' % fa(col) for col in r) for r in rows)))
        else:
            parts.append('<p class="empty">موردی در این ماه ثبت نشده است.</p>')
        for n in notes:
            parts.append('<p class="note">%s</p>' % fa(n))
    return ('<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8"><title>گزارش ماهانه</title><style>'
            '@page{size:A4;margin:1.4cm}body{font-family:Vazirmatn,\'B Nazanin\',Tahoma,sans-serif;direction:rtl;color:#122;background:#fff;font-size:11.5pt}'
            'h1{color:#0f6a35;text-align:center;margin-bottom:2px}h2,h3{color:#0f4c2c;border-bottom:2px solid #cfe3c2;padding-bottom:4px;margin-top:22px}'
            '.sub{text-align:center;color:#456;margin-top:0}.hd{text-align:center;margin-bottom:6px}.hd img{height:66px}'
            'table{width:100%%;border-collapse:collapse}td,th{border:1px solid #777;padding:5px;font-size:10.5pt}th{background:#e7f3e2}'
            '.empty{color:#789}.note{color:#0f6a35;font-weight:bold}.chart .brow{display:flex;align-items:center;gap:8px;margin:4px 0}'
            '.chart .blab{width:220px;flex-shrink:0}.chart .bbar{flex:1;background:#eef3ee;border-radius:4px;position:relative;height:16px}'
            '.chart .bbar i{display:block;height:100%%;background:#2e8b57;border-radius:4px}.chart .bval{width:44px;text-align:left}'
            '.noprint{text-align:center;margin:10px}'
            '</style></head><body>'
            '<div class="noprint"><button onclick="window.print()">چاپ / ذخیره PDF</button> <small>تاریخ گزارش: %s</small></div>'
            '<div class="hd"><img src="%s"/></div>%s</body></html>') % (
        fa(today_label or J.today()), header_uri(db, village), ''.join(parts))
