"""مفاصاحساب ساکنین: گردآوری وضعیت عوارض و اقساط فرد و ساخت خروجی چاپی مفاصاحساب.

منابع بررسی:
* پرونده‌های پروانه‌ی فرد (کد ملی یا نام مالک) و وضعیت پرداخت عوارض هر پرونده (اقساط ثبت‌شده)
* اسناد مالی ثبت‌شده به نام فرد (طرف حساب)
خروجی: صفحه‌ی HTML قابل چاپ با سربرگ رسمی دهیاری + ثبت سابقه‌ی صدور در بخش «مفاصاحساب‌ها» (MF).
"""
from . import jalali as J
from .brand import header_uri
from .records import full_name
from .textutil import fa, fmt, num


def _norm(s):
    from .textutil import norm_key
    return norm_key(s)


def permits_of(db, resident):
    """پرونده‌های پروانه‌ی متعلق به فرد (بر اساس کد ملی یا نام کامل)."""
    nid, name = str(resident.get('nid') or '').strip(), _norm(full_name(resident) or '')
    out = []
    for p in db.get('P') or []:
        v = p.get('vals') or {}
        p_nid = _norm(v.get('کد ملی') or v.get('شماره ملی') or '')
        p_name = _norm(v.get('نام مالک') or v.get('نام متقاضی') or '')
        if (nid and p_nid and p_nid == _norm(nid)) or (name and p_name and p_name == name):
            out.append(p)
    return out


def pays_status(p):
    """وضعیت پرداخت عوارض یک پرونده: (جمع عوارض، پرداخت‌شده، باقی‌مانده، همه پرداخت‌شده؟).
    اصلاح PM-4: کلید جمع عوارض درست «fee.pay» است (نه fee_total)."""
    pays = p.get('pays') or []
    total = num((p.get('fee') or {}).get('pay')) if p.get('fee') else 0.0
    if not total:
        total = sum(num(x.get('amount')) for x in pays)
    paid = sum(num(x.get('amount')) for x in pays if str(x.get('status') or 'پرداخت‌شده') == 'پرداخت‌شده')
    remaining = max(0.0, total - paid) if total else 0.0
    return total, paid, remaining, (total > 0 and remaining <= 0)


def fn_docs_of(db, resident):
    """اسناد مالی ثبت‌شده به نام فرد."""
    name = _norm(full_name(resident) or '')
    nid = _norm(resident.get('nid') or '')
    rows = []
    for r in db.get('FN') or []:
        party = _norm(r.get('party') or '')
        if party and ((name and party == name) or (nid and party == nid)):
            rows.append(r)
    return rows


def services_of(db, resident):
    """خدمات فروش‌شده به فرد (کارکرد ماشین‌آلات، حفاری، حمل نخاله و ...) — ماده ۲۲ نسخه ۷٫۷.
    تطبیق: لینک مستقیم به بانک اهالی، یا نام/کد ملی در «نام مشتری»."""
    from .dbmodel import find
    from . import residents as R
    nid, name = _norm(resident.get('nid') or ''), _norm(full_name(resident) or '')
    out = []
    for s in db.get('SV') or []:
        if str(s.get('resident') or '') == str(resident.get('id')):
            out.append(s)
            continue
        cname = _norm(s.get('customer_name') or '')
        cnid = ''
        rid = s.get('resident')
        if rid:
            r = find(db.get('H') or [], rid)
            if r:
                cnid = _norm(r.get('nid') or '')
                cname = cname or _norm(R.full_name(r) or '')
        if (nid and cnid and cnid == nid) or (name and cname and cname == name):
            out.append(s)
    return out


def dues_rows(db, resident):
    """سطرهای جدول مفاصاحساب: [نوع، عنوان، تاریخ، مبلغ/وضعیت]."""
    rows = []
    for p in permits_of(db, resident):
        v = p.get('vals') or {}
        total, paid, rem, cleared = pays_status(p)
        rows.append(['پرونده پروانه', ' '.join(x for x in (v.get('شماره پروانه') or p.get('no') or '', v.get('آدرس محل ساخت') or v.get('نشانی محل ساخت') or '') if x),
                     fa(v.get('تاریخ درخواست') or p.get('created') or ''),
                     'تسویه‌شده (%s پرداخت‌شده از %s)' % (fmt(paid), fmt(total)) if cleared else 'باقی‌مانده: %s ریال' % fmt(rem)])
    for r in fn_docs_of(db, resident):
        rows.append(['سند مالی', '%s — %s' % (r.get('no') or '', r.get('category') or ''), fa(r.get('date') or ''),
                     '%s ریال (%s)' % (fmt(num(r.get('amount'))), r.get('kind') or '')])
    for s in services_of(db, resident):
        unpaid = str(s.get('pay_status') or 'در انتظار پرداخت') != 'پرداخت‌شده'
        rows.append(['خدمت دهیاری', '%s — %s%s' % (s.get('kind') or 'خدمت', ' (تسویه‌نشده)' if unpaid else ' (پرداخت‌شده)',
                                                  ('، ' + str(s.get('desc') or '')) if s.get('desc') else ''),
                     fa(s.get('date') or ''),
                     '%s ریال%s' % (fmt(num(s.get('amount'))), ' — مطالبه‌ی باز' if unpaid else '')])
    return rows


def installments_rows(db, resident):
    """همه‌ی اقساط عوارض فرد (پرداخت‌شده و در انتظار) از همه‌ی پرونده‌هایش."""
    rows = []
    for p in permits_of(db, resident):
        v = p.get('vals') or {}
        pno = v.get('شماره پروانه') or p.get('no') or 'پرونده'
        for pay in p.get('pays') or []:
            st = pay.get('status') or 'در انتظار پرداخت'
            rows.append([fa(pno), fa(pay.get('date') or ''), fmt(num(pay.get('amount'))),
                         fa(st), fa(pay.get('method') or pay.get('pay_method') or ''), fa(pay.get('doc_no') or '')])
    return rows


def mf_rows(db, resident):
    """مفاصاحساب‌های صادره برای فرد (از بخش مفاصاحساب‌ها)."""
    out = []
    nid, name = _norm(resident.get('nid') or ''), _norm(full_name(resident) or '')
    for m in db.get('MF') or []:
        if str(m.get('resident')) == str(resident.get('id')):
            out.append(m)
            continue
        # مفاصاحساب‌های قدیمی که فقط متن خلاصه دارند
        hay = _norm(str(m.get('summary') or '') + ' ' + str(m.get('notes') or ''))
        if nid and nid in hay or name and name and name in hay:
            out.append(m)
    return out


def account_html(db, resident, issuer='', notes=''):
    """صورت‌حساب کلی یک فرد از اهالی: همه‌ی تراکنش‌ها — پرونده‌های پروانه و عوارض، اقساط (پرداخت‌شده و
    در انتظار)، اسناد مالی، مفاصاحساب‌های صادره و جمع بدهی/اعتبار — قابل چاپ و PDF."""
    cfg = db.get('cfg') or {}
    org = cfg.get('org') or 'دهیاری'
    village = str(cfg.get('village') or '').strip() or org.replace('دهیاری', '').strip()
    name = full_name(resident) or '—'
    permits = permits_of(db, resident)
    inst = installments_rows(db, resident)
    fns = fn_docs_of(db, resident)
    mfs = mf_rows(db, resident)
    svs = services_of(db, resident)

    total_due = sum(pays_status(p)[0] for p in permits)
    total_paid = sum(pays_status(p)[1] for p in permits)
    total_fn_in = sum(num(r.get('amount')) for r in fns if r.get('kind') == 'درآمد')
    total_fn_out = sum(num(r.get('amount')) for r in fns if r.get('kind') == 'هزینه')
    sv_total = sum(num(s.get('amount')) for s in svs)
    sv_unpaid = sum(num(s.get('amount')) for s in svs if str(s.get('pay_status') or 'در انتظار پرداخت') != 'پرداخت‌شده')

    def _table(heads, rows, empty='موردی ثبت نشده است.'):
        body = ''.join('<tr>%s</tr>' % ''.join('<td>%s</td>' % c for c in row) for row in rows)
        body = body or '<tr><td colspan="%d" style="text-align:center">%s</td></tr>' % (len(heads), empty)
        return ('<table><tr>%s</tr>%s</table>' % (''.join('<th>%s</th>' % h for h in heads), body))

    sec_permits = _table(['شماره پرونده', 'تاریخ', 'جمع عوارض', 'پرداخت‌شده', 'باقی‌مانده'],
                         [[fa(v.get('شماره پروانه') or p.get('no') or '—'),
                           fa(v.get('تاریخ درخواست') or p.get('created') or ''),
                           fmt(pays_status(p)[0]), fmt(pays_status(p)[1]), fmt(pays_status(p)[2])]
                          for p, v in ((p, p.get('vals') or {}) for p in permits)],
                         'پرونده‌ی پروانه‌ای برای این فرد ثبت نشده است.')
    sec_inst = _table(['پرونده', 'تاریخ', 'مبلغ (ریال)', 'وضعیت', 'روش پرداخت', 'شماره سند'], inst)
    sec_fn = _table(['شماره سند', 'تاریخ', 'نوع', 'سرفصل', 'مبلغ (ریال)'],
                    [[fa(r.get('no') or '—'), fa(r.get('date') or ''), fa(r.get('kind') or ''),
                      fa(r.get('category') or ''), fmt(num(r.get('amount')))] for r in fns])
    sec_sv = _table(['نوع خدمت / تعرفه', 'تاریخ', 'مقدار', 'بها واحد', 'مبلغ کل (ریال)', 'وضعیت پرداخت'],
                    [[fa(s.get('kind') or '—'), fa(s.get('date') or ''), fa(s.get('qty') or '—'),
                      fmt(num(s.get('price'))) if num(s.get('price')) else '—', fmt(num(s.get('amount'))),
                      fa(s.get('pay_status') or 'در انتظار پرداخت')] for s in svs])
    sec_mf = _table(['شماره', 'تاریخ صدور', 'نوع', 'خلاصه'],
                    [[fa(m.get('no') or '—'), fa(m.get('date') or ''), fa(m.get('kind') or ''),
                      fa(str(m.get('summary') or '')[:80])] for m in mfs])

    summary = ('جمع مطالبات (عوارض پرونده‌ها): <b>%s</b> ریال · پرداخت‌شده: <b>%s</b> ریال · '
               'باقی‌مانده: <b>%s</b> ریال<br/>خدمات دهیاری (کارکرد ماشین‌آلات، حفاری، حمل نخاله و ...): '
               'جمع <b>%s</b> ریال · تسویه‌نشده <b>%s</b> ریال<br/>اسناد مالی فرد: درآمد <b>%s</b> ریال · هزینه <b>%s</b> ریال'
               % (fmt(total_due), fmt(total_paid), fmt(max(0.0, total_due - total_paid)),
                  fmt(sv_total), fmt(sv_unpaid), fmt(total_fn_in), fmt(total_fn_out)))

    return ('<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8"><title>صورت‌حساب %s</title><style>'
            '@page{size:A4;margin:1.6cm}body{font-family:Vazirmatn,\'B Nazanin\',Tahoma,sans-serif;direction:rtl;color:#111;font-size:12pt}'
            '.hd{text-align:center;border-bottom:2px solid #0f6a35;padding-bottom:10px;margin-bottom:14px}'
            '.hd img{height:78px}.hd h1{color:#0f6a35;font-size:16pt;margin:6px 0}'
            'table{width:100%%;border-collapse:collapse;margin-top:8px}td,th{border:1px solid #666;padding:6px;font-size:11pt}'
            'th{background:#e7f3e2}h2{color:#0f6a35;font-size:13pt;margin:14px 0 4px}'
            '.note{background:#f4f9f0;border:1px solid #cfe3c2;border-radius:8px;padding:10px;margin-top:12px}'
            '.sig{margin-top:44px;width:100%%}.sig td{text-align:center;border:0;padding-top:44px;border-top:1px solid #000;width:33%%}'
            '</style></head><body>'
            '<div class="hd"><img src="%s" alt=""/><h1>%s</h1><div>بخشداری %s — شهرستان %s — استان %s</div></div>'
            '<h2>صورت‌حساب کلی</h2>'
            '<p><b>%s</b> فرزند <b>%s</b> به شماره ملی <b>%s</b> — این صورت‌حساب شامل همه‌ی تراکنش‌های ثبت‌شده '
            'در برنامه است: پرونده‌های پروانه و عوارض، اقساط، اسناد مالی و مفاصاحساب‌های صادره.</p>'
            '<div class="note">%s</div>'
            '<h2>الف) پرونده‌های پروانه و وضعیت عوارض</h2>%s'
            '<h2>ب) اقساط عوارض (همه‌ی اقساط پرداخت‌شده و در انتظار)</h2>%s'
            '<h2>ج) خدمات دهیاری به فرد (کارکرد ماشین‌آلات، حفاری، حمل نخاله و ...)</h2>%s'
            '<h2>د) اسناد مالی مرتبط با فرد</h2>%s'
            '<h2>ه) مفاصاحساب‌های صادره</h2>%s'
            '%s%s'
            '<table class="sig"><tr><td>دهیار</td><td>متقاضی</td><td>مسئول امور مالی</td></tr></table>'
            '</body></html>') % (
        fa(name), header_uri(db, village), fa(org), fa(cfg.get('bakhshdari') or ''), fa(cfg.get('shahrestan') or ''),
        fa(cfg.get('province') or ''), fa(name), fa(resident.get('father') or '—'), fa(resident.get('nid') or '—'),
        summary, sec_permits, sec_inst, sec_sv, sec_fn, sec_mf,
        fa('<br/>ملاحظات: ' + notes) if notes else '',
        ('<div class="note">در تاریخ %s تنظیم شد.</div>' % fa(J.today())))


def html(db, resident, issuer='', notes=''):
    """صفحه‌ی HTML مفاصاحساب قابل چاپ."""
    cfg = db.get('cfg') or {}
    org = cfg.get('org') or 'دهیاری'
    village = str(cfg.get('village') or '').strip() or org.replace('دهیاری', '').strip()
    name = full_name(resident) or '—'
    rows = dues_rows(db, resident)
    unpaid_sv = [s for s in services_of(db, resident) if str(s.get('pay_status') or 'در انتظار پرداخت') != 'پرداخت‌شده']
    uncleared = [x for x in db.get('P') or [] if x in permits_of(db, resident) and not pays_status(x)[3]]
    body_rows = ''.join('<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' % (fa(c[0]), fa(c[1]), fa(c[2]), fa(c[3])) for c in rows) or \
        '<tr><td colspan="4" style="text-align:center">موردی ثبت نشده است.</td></tr>'
    if uncleared or unpaid_sv:
        verdict = ('این فرد پرونده‌ی دارای مانده‌ی پرداخت‌نشده دارد و مفاصاحساب صادر نمی‌شود (صرفاً برای اطلاع).'
                   if uncleared else
                   'خدمات تسویه‌نشده دارد؛ پیش از صدور مفاصاحساب، هزینه‌ی خدمات باید پرداخت شود.')
    else:
        verdict = 'بررسی‌های به‌عمل‌آمده نشان می‌دهد این فرد «حساب تسویه‌شده» دارد و مفاصاحساب صادر می‌شود.'
    return ('<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8"><title>مفاصاحساب %s</title><style>'
            '@page{size:A4;margin:1.6cm}body{font-family:Vazirmatn,\'B Nazanin\',Tahoma,sans-serif;direction:rtl;color:#111;font-size:12.5pt}'
            '.hd{text-align:center;border-bottom:2px solid #0f6a35;padding-bottom:10px;margin-bottom:14px}'
            '.hd img{height:78px}.hd h1{color:#0f6a35;font-size:16pt;margin:6px 0}'
            'table{width:100%%;border-collapse:collapse;margin-top:10px}td,th{border:1px solid #666;padding:7px;font-size:11.5pt}'
            'th{background:#e7f3e2}h2{color:#0f6a35;font-size:14pt;text-align:center}'
            '.note{background:#f4f9f0;border:1px solid #cfe3c2;border-radius:8px;padding:10px;margin-top:12px}'
            '.sig{margin-top:44px;width:100%%}.sig td{text-align:center;border:0;padding-top:44px;border-top:1px solid #000;width:33%%}'
            '.noprint{text-align:center;margin:8px}'
            '</style></head><body>'
            '<div class="noprint"><button onclick="window.print()">چاپ / ذخیره PDF</button></div>'
            '<div class="hd"><img src="%s" alt=""/><h1>%s</h1><div>بخشداری %s — شهرستان %s — استان %s</div></div>'
            '<h2>مفاصاحساب</h2>'
            '<p>بدین‌وسیله تأیید می‌شود؛ <b>%s</b> فرزند <b>%s</b> به شماره ملی <b>%s</b> ساکن %s، '
            'از نظر عوارض ساخت‌وساز، اقساط و سایر مطالبات %s به شرح جدول زیر بررسی شد:</p>'
            '<table><tr><th>نوع</th><th>عنوان / شماره</th><th>تاریخ</th><th>وضعیت</th></tr>%s</table>'
            '<div class="note">%s%s</div>'
            '<table class="sig"><tr><td>دهیار</td><td>متقاضی</td><td>بخشداری</td></tr></table>'
            '</body></html>') % (
        fa(name), header_uri(db, village), fa(org), fa(cfg.get('bakhshdari') or ''), fa(cfg.get('shahrestan') or ''),
        fa(cfg.get('province') or ''), fa(name), fa(resident.get('father') or '—'), fa(resident.get('nid') or '—'),
        fa(village), fa(org), body_rows, fa(verdict),
        fa('<br/>ملاحظات: ' + notes) if notes else '')
