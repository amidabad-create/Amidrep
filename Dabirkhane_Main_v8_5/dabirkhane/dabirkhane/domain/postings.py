"""پل پرداخت به سند مالی (اصلاح FN-3): وصولی‌ها (اقساط عوارض، خدمات) خودکار به سند مالی (FN) تبدیل می‌شوند.

قواعد:
  * هر پرداخت «پرداخت‌شده» فقط یک سند درآمد می‌گیرد؛ پیوند با کلید fn_id روی خود ردیف نگه داشته می‌شود
    و شناسه منبع در شرح سند هم می‌آید تا دوباره‌سازی نشود.
  * حذف/بازگردانی سند دستی کاربر را نمی‌شکند: اگر سند حذف شده باشد، سند تازه ساخته می‌شود.
  * همه‌ی ثبت‌ها در لاگ برنامه (log.event) ثبت می‌شود.
"""
from . import jalali as J
from .textutil import en, num


def _find_fn(db, fn_id):
    try:
        from .dbmodel import find
        return find(db.get('FN') or [], fn_id)
    except Exception:  # noqa: BLE001
        return None


def ensure_fn(db, kind, amount, date, category, party='', desc='', user=None, tag=''):
    """ساخت سند درآمد/هزینه اگر هنوز سندِ این منبع ساخته نشده باشد؛ شناسه سند را برمی‌گرداند."""
    if not amount or num(amount) <= 0:
        return ''
    from . import records as RC
    from .schemas import SCHEMAS
    user_obj = {'name': user} if isinstance(user, str) else (user or {})
    r = RC.new_record(db, SCHEMAS['FN'], user_obj, numbered=True)
    r.update(date=en(str(date or '')) or J.today(), kind=kind, category=category or '',
             party=party or '', amount=str(int(num(amount))), method='نقد', desc=(desc or '') + (('\nمنبع: ' + tag) if tag else ''))
    RC.upsert(db, SCHEMAS['FN'], r)
    try:
        from . import log as LOG
        LOG.event(db, 'info', 'سند مالی خودکار #%s از «%s» ساخته شد (%s ریال).' % (r.get('no'), tag or desc or category, f'{int(num(amount)):,}'), where='postings.ensure_fn')
    except Exception:  # noqa: BLE001
        pass
    return str(r.get('id'))


def sync_service(db, sv, user=None):
    """خدمات (SV): وقتی pay_status پرداخت‌شده شد، سند درآمد خودکار ساخته می‌شود (FN-3)."""
    if str(sv.get('pay_status') or '') != 'پرداخت‌شده':
        return ''
    fn_id = str(sv.get('fn_id') or '')
    if fn_id and _find_fn(db, fn_id) is not None:
        return fn_id
    amount = num(sv.get('amount'))
    if amount <= 0:
        return ''
    from . import jalali as _J
    nid = ensure_fn(db, 'درآمد', amount, sv.get('pay_date') or sv.get('date') or _J.today(),
                    'سایر درآمدها', party=sv.get('customer_name') or '',
                    desc='درآمد خدمت: %s%s' % (sv.get('kind') or 'خدمت', (' — %s' % sv.get('desc')) if sv.get('desc') else ''),
                    user=user, tag='خدمات %s' % (sv.get('no') or ''))
    if nid:
        sv['fn_id'] = nid
    return nid


def sync_permit_pays(db, p, user=None):
    """اقساط عوارض پرونده پروانه: هر قسط «پرداخت‌شده» سند درآمد عوارض می‌گیرد (FN-3)."""
    from . import jalali as J
    v = p.get('vals') or {}
    made = 0
    for pay in p.get('pays') or []:
        if str(pay.get('status') or '') != 'پرداخت‌شده':
            continue
        fn_id = str(pay.get('fn_id') or '')
        if fn_id and _find_fn(db, fn_id) is not None:
            continue
        amount = num(pay.get('amount'))
        if amount <= 0:
            continue
        nid = ensure_fn(db, 'درآمد', amount, pay.get('pay_date') or pay.get('due') or v.get('تاریخ') or J.today(),
                        'عوارض ساخت‌وساز', party=v.get('نام مالک') or v.get('نام متقاضی') or '',
                        desc='وصول عوارض پروانه %s%s' % (v.get('شماره پروانه') or '',
                                                         (' — چک/رسید %s' % pay.get('receipt_no') or pay.get('check_no')) if (pay.get('receipt_no') or pay.get('check_no')) else ''),
                        user=user, tag='پرونده %s' % (v.get('شماره پروانه') or p.get('title') or ''))
        if nid:
            pay['fn_id'] = nid
            made += 1
    return made


def charge_cashbox(db, amount, date, source='بانک', holder='', holder_party_id='', user=None):
    """بخش ۹–۳ سند الزامات: عملیات شارژ تنخواه از دکمه‌ی مستقل بخش تنخواه.
    با یک اقدام: گردش «شارژ تنخواه» در دفتر تنخواه ثبت و سند حسابداری مرتبط (FN) خودکار ساخته می‌شود.
    سند خودکار از نوع انتقال داخلی است (درآمد/هزینه نیست و در اجرای بودجه هم شمرده نمی‌شود) و
    با کلید tx_id به گردش تنخواه و با party_id به تنخواه‌گردان پیوند داده می‌شود.
    خروجی: (tx, fn_id)"""
    from . import finance as F
    from . import records as RC
    from .schemas import SCHEMAS
    desc = 'شارژ تنخواه%s از %s' % ((' — %s' % holder) if holder else '', source)
    tx = F.new_tx('fund', amount, desc, date, payee=holder, document_status='دارای رسید واریز',
                  note='سند حسابداری خودکار', party_id=holder_party_id or '')
    db.setdefault('T', []).append(tx)
    user_obj = {'name': user} if isinstance(user, str) else (user or {})
    r = RC.new_record(db, SCHEMAS['FN'], user_obj, numbered=True)
    r.update(date=str(date), kind='شارژ تنخواه (انتقال داخلی)', category='',
             party=holder or '', amount=str(int(num(amount))),
             method='حواله / واریز' if str(source).strip() == 'بانک' else 'نقد',
             desc='شارژ تنخواه گردان%s — منبع: %s (سند خودکار؛ بخش تنخواه)' % ((' ' + holder) if holder else '', source),
             tx_id=tx['id'])
    RC.upsert(db, SCHEMAS['FN'], r)
    tx['fn_id'] = str(r.get('id'))
    try:
        from . import log as LOG
        LOG.event(db, 'info', 'شارژ تنخواه %s ریال ثبت شد و سند خودکار #%s ساخته شد.' % (f'{int(num(amount)):,}', r.get('no')),
                  where='postings.charge_cashbox')
    except Exception:  # noqa: BLE001
        pass
    return tx, str(r.get('id'))
