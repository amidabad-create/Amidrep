"""منطق گردش تنخواه — نسخه ۸٫۳ (بخش ۹ سند الزامات: بازطراحی کامل تنخواه).

انواع گردش:
  fund      شارژ تنخواه (دریافت وجه از خزانه/بانک) → موجودی +
  expense   هزینه‌ی پرداخت‌شده از تنخواه          → موجودی −
  personal  خرید شخصی (با پول شخصی تنخواه‌گردان)  → موجودی بدون تغییر؛ بدهی دهیاری به آن شخص
  debt      ثبت بدهی به اشخاص (پرداخت‌نشده)       → موجودی بدون تغییر؛ بدهی به آن شخص/فروشگاه
  debt_pay  پرداخت بدهی (تسویه)                  → موجودی −؛ بدهی کم می‌شود
  return    برگشت وجه به خزانه (وجه استفاده‌نشده) → موجودی −  (اصلاح ۸٫۳: قبلاً اشتباهاً جمع می‌شد؛
             مطابق اصول حسابداری تنخواه، برگشت وجه به خزانه موجودی تنخواه را کم می‌کند.)

شارژ تنخواه دیگر در پنجره‌ی سند مالی وجود ندارد؛ با دکمه‌ی مستقل «شارژ تنخواه» در بخش تنخواه
انجام می‌شود و سند حسابداری مرتبط (FN) خودکار ساخته می‌شود (postings.charge_cashbox)."""
import time

from .ids import new_id
from .textutil import en, num

# کلیدهای مجاز گردش
KINDS = ('fund', 'expense', 'personal', 'debt', 'debt_pay', 'return')

KIND_FA = {'fund': 'شارژ تنخواه', 'expense': 'هزینه پرداخت‌شده', 'personal': 'خرید شخصی',
           'debt': 'بدهی به اشخاص', 'debt_pay': 'پرداخت بدهی', 'return': 'برگشت وجه به خزانه'}

# اثر هر نوع گردش روی موجودی نقد تنخواه
CASH_SIGN = {'fund': 1, 'expense': -1, 'return': -1, 'debt_pay': -1, 'personal': 0, 'debt': 0}
# اثر هر نوع گردش روی بدهی دهیاری به اشخاص (خرید شخصی/ثبت بدهی = بدهی جدید؛ پرداخت بدهی = تسویه)
DEBT_SIGN = {'personal': 1, 'debt': 1, 'debt_pay': -1, 'fund': 0, 'expense': 0, 'return': 0}


def new_tx(kind, amount, description, date, category='', payee='', document_status='فاقد مدرک', note='',
           party_id='', **extra):
    """ساخت گردش تازه؛ kind از KINDS. خرید شخصی/بدهی/پرداخت بدهی طرف حساب می‌خواهد."""
    try:
        amount = int(float(en(str(amount)).replace(',', '').replace('٬', '').strip() or 0))
    except ValueError:
        raise ValueError('مبلغ باید عدد باشد.')
    if amount <= 0:
        raise ValueError('مبلغ باید بیشتر از صفر باشد.')
    if kind not in KINDS:
        raise ValueError('نوع تراکنش معتبر نیست.')
    if kind in ('expense', 'personal', 'debt', 'debt_pay') and not str(description).strip():
        raise ValueError('شرح الزامی است.')
    if kind in ('personal', 'debt', 'debt_pay') and not (str(party_id).strip() or str(payee).strip()):
        raise ValueError('برای خرید شخصی و بدهی، طرف حساب (فرد/فروشگاه) را از بانک طرف‌های حساب انتخاب کنید.')
    tx = {'id': new_id(), 'kind': kind, 'amount': amount, 'description': str(description).strip(),
          'date': str(date), 'category': str(category), 'payee': str(payee),
          'document_status': str(document_status), 'note': str(note), 'created_at': time.time()}
    if str(party_id).strip():
        tx['party_id'] = str(party_id).strip()
    for k, v in extra.items():
        if v not in (None, ''):
            tx[k] = v
    return tx


def in_period(x, d_from='', d_to=''):
    d = str(x.get('date') or '')
    if d_from and d < str(d_from):
        return False
    if d_to and d > str(d_to):
        return False
    return True


def turnover(all_rows, d_from='', d_to='', person_id=''):
    """گزارش کامل گردش تنخواه (بخش ۹–۴ سند الزامات).
    خروجی: dict با همه‌ی سطرهای استاندارد + موجودی اول و پایان دوره.
    موجودی اول دوره = اثر نقدی همه‌ی گردش‌های قبل از «از تاریخ».
    person_id: فقط گردش‌های یک تنخواه‌گردان مشخص."""
    all_rows = list(all_rows or [])
    if person_id:
        all_rows = [x for x in all_rows if str(x.get('party_id') or '') == str(person_id)]
    rows = [x for x in all_rows if in_period(x, d_from, d_to)]
    before = [x for x in all_rows if str(x.get('date') or '') < str(d_from)] if d_from else []

    def s(kind, src=None):
        return sum(int(x.get('amount') or 0) for x in (src if src is not None else rows) if x.get('kind') == kind)

    out = {
        'opening': sum(int(x.get('amount') or 0) * CASH_SIGN.get(x.get('kind'), 0) for x in before),
        'fund': s('fund'),
        'expense': s('expense'),
        'personal': s('personal'),
        'debt': s('debt'),
        'debt_pay': s('debt_pay'),
        'return': s('return'),
        'rows': rows,
    }
    out['closing'] = out['opening'] + out['fund'] - out['expense'] - out['return'] - out['debt_pay']
    # مانده بدهی به اشخاص: خرید شخصی + ثبت بدهی − پرداخت بدهی (بر اساس همه‌ی گردش‌های همان طرف تا امروز)
    debt_rows = [x for x in all_rows if DEBT_SIGN.get(x.get('kind'), 0)]
    out['debt_balance'] = sum(int(x.get('amount') or 0) * DEBT_SIGN.get(x.get('kind'), 0) for x in debt_rows)
    return out


def balance(rows):
    """موجودی نقد تنخواه (سازگار با منطق صحیح ۸٫۳)."""
    return sum(int(x.get('amount') or 0) * CASH_SIGN.get(x.get('kind'), 0) for x in rows or [])


def totals(rows):
    rows = rows or []
    t = turnover(rows)
    return {'fund': t['fund'], 'expense': t['expense'], 'return': t['return'], 'balance': t['closing']}


def party_debt(rows, party_id):
    """مانده بدهی دهیاری به یک شخص/فروشگاه مشخص (خرید شخصی + بدهی − پرداخت بدهی)."""
    return sum(int(x.get('amount') or 0) * DEBT_SIGN.get(x.get('kind'), 0)
               for x in (rows or []) if str(x.get('party_id') or '') == str(party_id))


def parties_debts(rows):
    """مانده بدهی هر طرف حساب: {party_id: مانده} — فقط بدهکارها."""
    out = {}
    for x in (rows or []):
        pid = str(x.get('party_id') or '')
        if not pid:
            continue
        out[pid] = out.get(pid, 0) + int(x.get('amount') or 0) * DEBT_SIGN.get(x.get('kind'), 0)
    return {k: v for k, v in out.items() if v}


def num2(v):
    return num(v)
