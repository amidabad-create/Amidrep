"""تهیه سند جاری — نسخه ۸٫۴ (بخش ۱۰ و ۱۱ سند الزامات).

سند جاری برای ثبت خرید کالا، پرداخت قبض و سایر پرداخت‌هایی است که از محل تنخواه یا
منابع شخصی پرداخت شده و باید برای ثبت و ارائه به امور مالی سند شود.

منطق مالی (بخش ۱۰ سند الزامات):
  الف) پرداخت از تنخواه:  ثبت هزینه (سند مالی FN) + گردش هزینه در تنخواه (کاهش موجودی تنخواه)
  ب) پرداخت از منابع شخصی: ثبت هزینه + ثبت بدهی دهیاری به شخص پرداخت‌کننده (گردش «خرید شخصی»
     در تنخواه؛ حساب همان شخص در طرف‌های حساب به‌روز می‌شود) + امکان تسویه‌ی بعدی بدون ثبت مجدد هزینه
  ج) پرداخت‌نشده: ثبت هزینه + بدهی به فروشگاه/طرف حساب + نگهداری شماره شبا برای تسویه

بخش ۱۱ — اسناد هزینه (بازخورد: تنخواه‌گردان و سند هزینه یک بخش):
  سند هزینه = فهرستِ گردش‌های تنخواه که برای ارائه به امور مالی در یک سند جمع می‌شوند.
  چرخه‌ی وضعیت گردش: «ثبت در تنخواه» → انتخاب در سند → «ثبت در سند شماره ...» →
  بستن سند (سند = «ثبت شده») → خروج از حساب دهیاری (تسویه) → گردش‌ها «تسویه شده» و
  مبالغ گردش‌های پرداخت‌شده به‌عنوان «شارژ تنخواه» به حساب تنخواه عودت داده می‌شود.
  اگر موجودی تنخواه منفی/کافی نباشد، هزینه‌های شخصی هم در همان تسویه تعیین‌تکلیف می‌شوند."""
import re
import time

from . import finance as F
from . import jalali as J
from .dbmodel import find
from .textutil import en, fmt, num, words

JOURNAL_FA = {'J': 'سند جاری'}


# ------------------------------------------------------------------ اسناد هزینه (بخش ۱۱)
DOC_STATUSES = ('پیش‌نویس', 'ثبت شده', 'تسویه شده')


def docs(db):
    """فهرست اسناد هزینه."""
    out = db.get('JD')
    return out if isinstance(out, list) else []


def next_doc_no(db):
    """شماره‌ی ترتیبی سند هزینه: س‌هـ-۱، س‌هـ-۲ و ..."""
    n = 0
    for d in docs(db):
        m = re.match(r'س‌هـ-(\d+)', str(d.get('no') or ''))
        if m:
            n = max(n, int(m.group(1)))
    return 'س‌هـ-%d' % (n + 1)


def new_doc(db, user=None):
    """ساخت سند هزینه‌ی تازه (پیش‌نویس)؛ هنوز گردشی ندارد."""
    doc = {'id': 'd%d%d' % (int(time.time() * 1000) % 10 ** 10, len(docs(db))),
           'no': next_doc_no(db), 'date': J.today(), 'status': 'پیش‌نویس',
           'tx_ids': [], 'note': '',
           'by': (user or {}).get('name', '') if isinstance(user, dict) else str(user or '')}
    db.setdefault('JD', []).append(doc)
    return doc


def find_doc(db, did):
    return find(docs(db), did)


def doc_txs(db, doc):
    """گردش‌های عضو سند (به ترتیب تاریخ)."""
    ids = {str(t) for t in ((doc or {}).get('tx_ids') or [])}
    rows = [x for x in (db.get('T') or []) if str(x.get('id')) in ids]
    return sorted(rows, key=lambda x: (str(x.get('date') or ''), str(x.get('id') or '')))


def doc_total(db, doc):
    return sum(int(x.get('amount') or 0) for x in doc_txs(db, doc))


def attach(db, doc, tx_ids):
    """انتخاب گردش‌ها از تنخواه برای سند: وضعیت هر گردش از «ثبت در تنخواه» به
    «ثبت در سند شماره ...» تغییر می‌کند. گردشِ عضو سندِ دیگر، پذیرفته نمی‌شود."""
    doc = doc or {}
    doc.setdefault('tx_ids', [])
    have = {str(t) for t in doc['tx_ids']}
    changed = 0
    for tid in (tx_ids or []):
        tid = str(tid)
        if tid in have:
            continue
        tx = find(db.get('T') or [], tid)
        if not tx:
            continue
        other = next((d for d in docs(db) if str(d.get('id')) != str(doc.get('id')) and
                      tid in {str(t) for t in ((d.get('tx_ids') or []) if isinstance(d.get('tx_ids'), list) else [])}), None)
        if other is not None:
            continue          # این گردش قبلاً در سند دیگری ثبت شده است
        if doc.get('status') == 'تسویه شده':
            continue
        doc['tx_ids'].append(tid)
        tx['doc_id'] = str(doc.get('id'))
        tx['document_status'] = 'ثبت در سند %s' % (doc.get('no') or '')
        changed += 1
    return changed


def detach(db, doc, tx_ids):
    """خارج کردن گردش از سند (فقط پیش‌نویس)؛ وضعیت گردش به «ثبت در تنخواه» برمی‌گردد."""
    doc = doc or {}
    ids = {str(t) for t in (tx_ids or [])}
    cur = doc.get('tx_ids') if isinstance(doc.get('tx_ids'), list) else []
    doc['tx_ids'] = [t for t in cur if str(t) not in ids]
    n = 0
    for tx in (db.get('T') or []):
        if str(tx.get('id')) in ids:
            tx['document_status'] = 'ثبت در تنخواه'
            tx.pop('doc_id', None)
            n += 1
    return n


def close_doc(db, doc):
    """بستن سند: وضعیت سند به «ثبت شده» تغییر می‌کند."""
    if str(doc.get('status') or '') == 'تسویه شده':
        return False, 'این سند قبلاً تسویه شده است.'
    doc['status'] = 'ثبت شده'
    return True, 'سند %s به حالت «ثبت شده» رفت.' % (doc.get('no') or '')


def settle_doc(db, doc, pay_date='', user=None):
    """تسویه سند هزینه (خروج از حساب دهیاری): وضعیت سند «تسویه شده» و عودت شارژ تنخواه.
    * گردش «هزینه پرداخت‌شده» → شارژ تنخواه هم‌مبلغ به تنخواه عودت می‌شود.
    * گردش «خرید شخصی»/«بدهی به اشخاص» → بدهی تسویه (پرداخت بدهی) و وجه متناظر به تنخواه
      تأمین می‌شود تا اگر موجودی تنخواه منفی/کافی نبود، هزینه‌های شخصی هم تعیین‌تکلیف شوند."""
    doc = doc or {}
    if str(doc.get('status') or '') == 'تسویه شده':
        return False, 'این سند قبلاً تسویه شده است.'
    doc['status'] = 'تسویه شده'
    doc['settle_date'] = pay_date or J.today()
    pd_ = doc['settle_date']
    n = 0
    for tx in doc_txs(db, doc):
        if str(tx.get('settled') or '') in ('1', 'True', 'true'):
            continue
        k = str(tx.get('kind') or '')
        party_id = str(tx.get('party_id') or '')
        if k == 'expense':
            fund = F.new_tx('fund', tx.get('amount'), 'عودت شارژ تنخواه بابت سند %s — %s' % (doc.get('no') or '', str(tx.get('description') or '')[:60]),
                            pd_, document_status='دارای رسید', note='تسویه سند %s' % (doc.get('no') or ''), party_id=party_id)
            db.setdefault('T', []).append(fund)
            tx['settled'] = '1'
            n += 1
        elif k in ('personal', 'debt'):
            dp = F.new_tx('debt_pay', tx.get('amount'), 'تسویه بدهی بابت سند %s — %s' % (doc.get('no') or '', str(tx.get('payee') or tx.get('description') or '')[:60]),
                          pd_, payee=str(tx.get('payee') or ''), document_status='دارای رسید',
                          note='تسویه از محل امور مالی — سند %s' % (doc.get('no') or ''), party_id=party_id)
            fu = F.new_tx('fund', tx.get('amount'), 'تأمین وجه تسویه سند %s — %s' % (doc.get('no') or '', str(tx.get('payee') or '')[:50]),
                          pd_, document_status='دارای رسید', note='جبران تسویه بدهی سند %s' % (doc.get('no') or ''), party_id=party_id)
            db.setdefault('T', []).append(dp)
            db.setdefault('T', []).append(fu)
            tx['settled'] = '1'
            n += 1
    return True, 'سند %s تسویه شد؛ %s گردش تعیین‌تکلیف و مبالغ پرداخت‌شده به‌عنوان شارژ تنخواه عودت داده شد.' % (doc.get('no') or '', n)


def delete_doc(db, doc):
    """حذف سند فقط در حالت پیش‌نویس؛ گردش‌ها به «ثبت در تنخواه» برمی‌گردند."""
    if str(doc.get('status') or '') != 'پیش‌نویس':
        return False
    detach(db, doc, list((doc.get('tx_ids') or [])))
    db['JD'] = [d for d in docs(db) if str(d.get('id')) != str(doc.get('id'))]
    return True


def _party_label(db, party_id):
    p = find(db.get('PT') or [], party_id)
    if not p:
        return ''
    parts = [p.get('name') or '', p.get('shop') or '']
    return ' — '.join(x for x in parts if x)


def default_iban(db, party_id):
    """شماره شبا حساب پیش‌فرض طرف حساب (برای سند پرداخت‌نشده)."""
    p = find(db.get('PT') or [], party_id)
    if not p:
        return ''
    accs = p.get('accs') or []
    d = next((a for a in accs if str(a.get('default') or '') in ('1', 'True', 'true')), None)
    d = d or (accs[0] if accs else None)
    return str((d or {}).get('iban') or '')


def sync(db, rec, user=None):
    """پس از ذخیره‌ی هر سند جاری، آثار مالی آن را با یک اقدام می‌سازد (idempotent):
    سند مالی هزینه + گردش تنخواه متناسب با منبع پرداخت. شناسه‌ها روی خود رکورد نگه داشته می‌شوند."""
    amount = num(rec.get('amount'))
    if amount <= 0:
        return rec
    user_obj = {'name': user} if isinstance(user, str) else (user or {})
    from . import records as RC
    from .schemas import SCHEMAS
    from . import postings as PS
    from . import log as LOG

    party_id = str(rec.get('party') or '')
    party_title = _party_label(db, party_id) or str(rec.get('person') or '') or str(rec.get('notes') or '')
    # ---- سند مالی هزینه (همیشه؛ حذف مستقیم ممنوع — از حذف‌شده‌ها قابل بازگردانی است)
    fn_id = str(rec.get('fn_id') or '')
    if not fn_id or find(db.get('FN') or [], fn_id) is None:
        cat = str(rec.get('category') or '')
        desc = 'سند جاری %s: %s' % (rec.get('no') or '', str(rec.get('desc') or '').splitlines()[0] if str(rec.get('desc') or '').strip() else (rec.get('kind') or ''))
        fn_id = PS.ensure_fn(db, 'هزینه', amount, rec.get('date') or J.today(), cat,
                             party=party_title, desc=desc, user=user, tag='سند جاری %s' % (rec.get('no') or ''))
        rec['fn_id'] = fn_id
    # ---- گردش تنخواه متناسب با منبع/وضعیت پرداخت
    tx_id = str(rec.get('tx_id') or '')
    tx_exists = tx_id and any(str(x.get('id')) == tx_id for x in (db.get('T') or []))
    if not tx_exists:
        if str(rec.get('pay_status') or '') == 'پرداخت‌شده' and str(rec.get('source') or '') == 'تنخواه':
            tx = F.new_tx('expense', amount, '%s — %s' % (rec.get('kind') or 'خرید', str(rec.get('desc') or '')[:70] or party_title),
                          rec.get('date') or J.today(), payee=party_title, document_status='دارای فاکتور',
                          note='سند جاری %s' % (rec.get('no') or ''), party_id=party_id)
            db.setdefault('T', []).append(tx)
            rec['tx_id'] = tx['id']
        elif str(rec.get('pay_status') or '') == 'پرداخت‌شده' and str(rec.get('source') or '') == 'شخصی':
            # بدهی دهیاری به شخص پرداخت‌کننده (خرید شخصی) — تسویه‌ی بعدی بدون ثبت مجدد هزینه
            tx = F.new_tx('personal', amount, '%s — پرداخت شخصی %s' % (rec.get('kind') or 'خرید', party_title),
                          rec.get('date') or J.today(), payee=party_title, document_status='دارای فاکتور',
                          note='سند جاری %s — بدهی به پرداخت‌کننده' % (rec.get('no') or ''), party_id=party_id)
            db.setdefault('T', []).append(tx)
            rec['tx_id'] = tx['id']
        elif str(rec.get('pay_status') or '') == 'پرداخت‌نشده':
            # بدهی به فروشگاه/طرف حساب + شبا برای تسویه
            tx = F.new_tx('debt', amount, '%s — پرداخت‌نشده %s' % (rec.get('kind') or 'خرید', party_title),
                          rec.get('date') or J.today(), payee=party_title, document_status='فاقد مدرک',
                          note='سند جاری %s — بدهی پرداخت‌نشده' % (rec.get('no') or ''),
                          party_id=party_id, iban=str(rec.get('iban') or ''))
            db.setdefault('T', []).append(tx)
            rec['tx_id'] = tx['id']
    try:
        LOG.event(db, 'info', 'آثار مالی سند جاری %s ثبت شد (%s ریال).' % (rec.get('no') or '', f'{int(amount):,}'),
                  where='journal.sync')
    except Exception:  # noqa: BLE001
        pass
    return rec


def settle(db, rec, user=None, pay_date='', from_treasury=True):
    """ثبت تسویه‌ی بدهی سند جاری بدون ثبت مجدد هزینه (بخش ۱۰–ب سند الزامات).
    from_treasury=True → پرداخت از تنخواه (گردش «پرداخت بدهی»؛ موجودی تنخواه کم می‌شود).
    خروجی: (موفق؟، پیام)"""
    amount = num(rec.get('amount'))
    if amount <= 0:
        return False, 'مبلغ سند معتبر نیست.'
    if str(rec.get('pay_status') or '') == 'پرداخت‌شده' and str(rec.get('pay_tx_id') or ''):
        return False, 'این سند قبلاً تسویه شده است.'
    tx = F.new_tx('debt_pay', amount, 'تسویه بدهی سند جاری %s' % (rec.get('no') or ''),
                  pay_date or J.today(), payee=_party_label(db, rec.get('party')) or str(rec.get('person') or ''),
                  document_status='دارای رسید', note='تسویه بدهی — بدون ثبت مجدد هزینه',
                  party_id=str(rec.get('party') or ''))
    db.setdefault('T', []).append(tx)
    rec['pay_tx_id'] = tx['id']
    rec['pay_status'] = 'پرداخت‌شده'
    if pay_date:
        rec['settle_date'] = pay_date
    if not from_treasury:
        tx['note'] = 'تسویه بدهی از منبع غیرتنخواه (خارج از موجودی تنخواه)'
    return True, 'تسویه ثبت شد و گردش «پرداخت بدهی» در تنخواه ثبت گردید.'


# ------------------------------------------------------------------ خروجی چاپی
def _esc(t):
    return str(t if t is not None else '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def doc_html(db, recs, d_from='', d_to=''):
    """سند رسمی «سند جاری دهیاری» — قالب چاپی A4 (بخش ۱۰ سند الزامات).
    recs: فهرست سندهای جاری؛ اگر یک سند باشد همان، وگرنه سند جمعی بازه‌ی تاریخ."""
    cfg = db.get('cfg') or {}
    org = cfg.get('org') or 'دهیاری'
    recs = [r for r in recs if num(r.get('amount')) > 0]
    total = sum(num(r.get('amount')) for r in recs)
    head_date = recs[0].get('date') if len(recs) == 1 else (d_from or (recs[0].get('date') if recs else ''))
    no = recs[0].get('no') if len(recs) == 1 else (recs[-1].get('no') if recs else '')
    if len(recs) > 1:
        no = 'س‌ج-%s' % fa_range(recs)
    rows = []
    for i, r in enumerate(recs, 1):
        unpaid = str(r.get('pay_status') or '') != 'پرداخت‌شده'
        party = find(db.get('PT') or [], r.get('party')) or {}
        # بازخورد چاپ سند هزینه: ستون جدا برای شبا نیست؛ اگر پرداخت شده باشد «پرداخت شده»
        # و در غیر این‌صورت شماره شبا در همان ستون درج می‌شود.
        pay_cell = _esc(r.get('iban') or '') if unpaid else 'پرداخت شده'
        rows.append(
            '<tr>'
            '<td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td class="amt">%s</td>'
            '</tr>' % (en(str(i)), _esc(str(r.get('desc') or r.get('kind') or '')),
                       pay_cell,
                       _esc(party.get('shop') or _party_label(db, r.get('party')) or '—'),
                       _esc(party.get('name') or r.get('person') or '—'),
                       _esc(party.get('nid') or r.get('person_nid') or '—'),
                       fmt(num(r.get('amount')))))
    period = ''
    if d_from and d_to:
        period = 'از تاریخ %s تا تاریخ %s' % (d_from, d_to)
    html = """<!doctype html><html dir="rtl" lang="fa"><head><meta charset="utf-8">
<style>
@page { size: A4; margin: 14mm 12mm; }
body { font-family: Tahoma, 'Noto Naskh Arabic', sans-serif; font-size: 10.5pt; color: #111; }
.hd { text-align: center; border: 1.6pt solid #222; padding: 8px 6px; margin-bottom: 4px; }
.hd h1 { margin: 0; font-size: 15pt; }
.hd .sub { font-size: 9.5pt; color: #333; margin-top: 3px; }
.meta { display: flex; justify-content: space-between; border: 1pt solid #444; border-top: 0; padding: 5px 8px; font-size: 10pt; }
table { width: 100%%; border-collapse: collapse; margin-top: 8px; font-size: 9.5pt; }
th, td { border: 1pt solid #555; padding: 4px 5px; text-align: center; vertical-align: middle; }
th { background: #eceff4; font-weight: bold; }
td.amt { direction: ltr; font-weight: bold; }
.total { margin-top: 8px; border: 1pt solid #444; padding: 7px 9px; font-size: 10.5pt; background: #f6f7f9; }
.signs { display: flex; justify-content: space-between; margin-top: 42px; }
.sign { text-align: center; width: 40%%; }
.sign .box { height: 58px; border-bottom: 1pt dashed #666; margin-bottom: 6px; }
.foot { margin-top: 14px; font-size: 8.5pt; color: #555; text-align: center; }
</style></head><body>
<div class="hd"><h1>سند جاری دهیاری</h1>
<div class="sub">%s — تاریخ: %s%s</div></div>
<div class="meta"><span>شماره سند: <b>%s</b></span><span>تعداد اقلام: <b>%s</b></span><span>واحد: <b>ریال</b></span></div>
<table><thead><tr><th>ردیف</th><th>شرح</th><th>وضعیت پرداخت / شماره شبا</th><th>نام فروشگاه</th><th>نام فروشنده</th><th>شماره ملی</th><th>مبلغ (ریال)</th></tr></thead>
<tbody>%s</tbody></table>
<div class="total"><b>جمع مبلغ:</b> %s ریال &nbsp;&nbsp;&nbsp; <b>به حروف:</b> %s ریال</div>
<div class="signs">
<div class="sign"><div class="box"></div><b>دهیار</b><div>(سمت راست)</div></div>
<div class="sign"><div class="box"></div><b>رئیس شورا</b><div>(سمت چپ)</div></div>
</div>
<div class="foot">این سند به‌صورت خودکار از نرم‌افزار دبیرخانه دهیاری (بخش «تهیه سند جاری») صادر شده است.</div>
</body></html>""" % (
        _esc(org), _esc(head_date or ''), (' — ' + _esc(period)) if period else '',
        _esc(no or ''), fmt(len(recs)), ''.join(rows),
        fmt(total), _esc(words(total)))
    return html


def fa_range(recs):
    """شماره سند جمعی بر اساس اولین و آخرین شماره‌ی بازه."""
    if not recs:
        return ''
    first, last = recs[0].get('no') or '', recs[-1].get('no') or ''
    return '%s_تا_%s' % (first, last)


# ------------------------------------------------------------------ چاپ سند هزینه بر اساس شماره سند
def doc_cost_html(db, doc):
    """قالب چاپی A4 «سند هزینه دهیاری» بر اساس شماره سند (بازخورد کاربر):
    جدول گردش‌های عضو سند با ستون واحد «وضعیت پرداخت / شماره شبا» — اگر گردش پرداخت شده
    باشد «پرداخت شده» و در غیر این‌صورت شماره شبا (از گردش یا حساب پیش‌فرض طرف حساب)."""
    cfg = db.get('cfg') or {}
    org = cfg.get('org') or 'دهیاری'
    doc = doc or {}
    txs = doc_txs(db, doc)
    total = sum(int(x.get('amount') or 0) for x in txs)
    rows = []
    for i, x in enumerate(txs, 1):
        party = find(db.get('PT') or [], x.get('party_id')) or {}
        paid = str(x.get('kind') or '') in ('expense', 'personal') or str(x.get('settled') or '') in ('1', 'True', 'true') \
            or str(x.get('kind') or '') == 'fund'
        iban = str(x.get('iban') or '') or default_iban(db, x.get('party_id'))
        pay_cell = 'پرداخت شده' if paid else (_esc(iban) or 'پرداخت نشده')
        rows.append('<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td class="amt">%s</td></tr>' % (
            en(str(i)), _esc(F.KIND_FA.get(x.get('kind'), x.get('kind') or '—')),
            _esc(x.get('date') or '—'), _esc(str(x.get('description') or '')[:90] or '—'),
            _esc(party.get('shop') or party.get('name') or x.get('payee') or '—'),
            _esc(x.get('category') or '—'), pay_cell, fmt(num(x.get('amount')))))
    status = str(doc.get('status') or 'پیش‌نویس')
    settle_note = ''
    if status == 'تسویه شده' and doc.get('settle_date'):
        settle_note = ' — تاریخ تسویه: %s' % doc.get('settle_date')
    html = """<!doctype html><html dir="rtl" lang="fa"><head><meta charset="utf-8">
<style>
@page { size: A4; margin: 14mm 12mm; }
body { font-family: Tahoma, 'Noto Naskh Arabic', sans-serif; font-size: 10.5pt; color: #111; }
.hd { text-align: center; border: 1.6pt solid #222; padding: 8px 6px; margin-bottom: 4px; }
.hd h1 { margin: 0; font-size: 15pt; }
.hd .sub { font-size: 9.5pt; color: #333; margin-top: 3px; }
.meta { display: flex; justify-content: space-between; border: 1pt solid #444; border-top: 0; padding: 5px 8px; font-size: 10pt; }
table { width: 100%%; border-collapse: collapse; margin-top: 8px; font-size: 9.5pt; }
th, td { border: 1pt solid #555; padding: 4px 5px; text-align: center; vertical-align: middle; }
th { background: #eceff4; font-weight: bold; }
td.amt { direction: ltr; font-weight: bold; }
.total { margin-top: 8px; border: 1pt solid #444; padding: 7px 9px; font-size: 10.5pt; background: #f6f7f9; }
.signs { display: flex; justify-content: space-between; margin-top: 42px; }
.sign { text-align: center; width: 40%%; }
.sign .box { height: 58px; border-bottom: 1pt dashed #666; margin-bottom: 6px; }
.foot { margin-top: 14px; font-size: 8.5pt; color: #555; text-align: center; }
</style></head><body>
<div class="hd"><h1>سند هزینه دهیاری</h1>
<div class="sub">%s — تاریخ سند: %s — وضعیت: %s%s</div></div>
<div class="meta"><span>شماره سند: <b>%s</b></span><span>تعداد گردش‌ها: <b>%s</b></span><span>واحد: <b>ریال</b></span></div>
<table><thead><tr><th>ردیف</th><th>نوع گردش</th><th>تاریخ</th><th>شرح</th><th>طرف حساب</th><th>دسته / سرفصل</th><th>وضعیت پرداخت / شماره شبا</th><th>مبلغ (ریال)</th></tr></thead>
<tbody>%s</tbody></table>
<div class="total"><b>جمع مبلغ:</b> %s ریال &nbsp;&nbsp;&nbsp; <b>به حروف:</b> %s ریال</div>
<div class="signs">
<div class="sign"><div class="box"></div><b>تنخواه‌گردان</b><div>(سمت راست)</div></div>
<div class="sign"><div class="box"></div><b>دهیار</b><div>(سمت چپ)</div></div>
</div>
<div class="foot">این سند به‌صورت خودکار از نرم‌افزار دبیرخانه دهیاری (بخش «تنخواه‌گردان و اسناد هزینه») صادر شده است.</div>
</body></html>""" % (
        _esc(org), _esc(doc.get('date') or ''), _esc(status), settle_note,
        _esc(doc.get('no') or ''), fmt(len(txs)), ''.join(rows) or '<tr><td colspan="8">گردشی در این سند ثبت نشده است.</td></tr>',
        fmt(total), _esc(words(total)))
    return html
