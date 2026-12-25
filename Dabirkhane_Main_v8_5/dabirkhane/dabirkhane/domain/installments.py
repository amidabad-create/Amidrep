"""برنامه‌ریز اقساط (ماده ۱ اصلاحات نسخه ۷٫۷).

در زمان افزودن اقساط فقط این موارد ثبت می‌شود:
  * تعداد اقساط، مبلغ اولین قسط، اولین سررسید، شماره چک اولین سررسید
  * نحوه پرداخت: «ماهانه در روز ...» (مثلاً روز ۲۸ هر ماه) یا «فصلی»
سایر اقساط خودکار محاسبه می‌شوند؛ مثال متن ماده:
  عوارض ۱۰ میلیون، ماهانه در روز ۲۸، ۶ قسط، قسط اول ۲٫۵ میلیون →
  مابقی در پنج قسط هر قسط ۱٫۵ میلیون با شماره چک سریالی (یک رقم/گام بالاتر از چک اول).
همه‌ی سطرها پس از تولید در جدول اقساط قابل ویرایش می‌مانند.
"""
from .jalali import add_months, days_in_month, parse, today
from .textutil import en, fa, fmt, num


def parse_mode(mode, day_text=''):
    """نحوه پرداخت → ('monthly', روز) یا ('quarterly', روز یا ۰). متن فارسی هم پذیرفته می‌شود."""
    t = str(mode or '').strip()
    day = int(en(str(day_text or '')).strip() or '0')
    if 'فصل' in t:
        return 'quarterly', day
    return 'monthly', day


def _due_step(first_due, i, mode, day):
    """سررسید قسط i (از ۱): قسط اول = اولین سررسید؛ ماهانه: ماه‌های بعدی در «روز» انتخابی؛ فصلی: هر سه ماه."""
    if i == 1 or not first_due:
        return str(first_due)
    step = (i - 1) * 3 if mode == 'quarterly' else (i - 1)
    nxt = add_months(str(first_due), step)
    p = parse(nxt)
    if p and day and 1 <= day <= 31:
        y, m, d = p
        d = min(day, days_in_month(y, m))
        return '%d/%02d/%02d' % (y, m, d)
    return nxt


def plan(total, count, first_amount, first_due, mode='monthly', day_text='', first_check=''):
    """تولید خودکار اقساط.
    * total: جمع عوارض قابل پرداخت (اگر خالی، جمع اقساط = first_amount مبنای باقی‌مانده می‌شود)
    * count: تعداد کل اقساط (حداقل ۱)
    * first_amount: مبلغ قسط اول؛ مابقی = (باقی‌مانده ÷ تعداد باقی اقساط) با اصلاح آخرین قسط
    * first_due: سررسید قسط اول؛ بعدی‌ها بر اساس نحوه پرداخت خودکار می‌آیند
    * first_check: شماره چک قسط اول؛ اقساط بعدی سریالی (۱+شماره قبلی) و قابل ویرایش
    خروجی: فهرست dict با کلیدهای جدول اقساط پرونده."""
    count = max(1, int(en(str(count or '')).strip() or '1'))
    first_amount = num(first_amount)
    total = num(total)
    mode, day = parse_mode(mode, day_text)
    rest_total = max(0.0, (total - first_amount)) if total else first_amount * (count - 1)
    rest_each = round(rest_total / (count - 1)) if count > 1 else 0.0
    rows = []
    for i in range(1, count + 1):
        if i == 1:
            amt = first_amount
        elif i == count:
            amt = max(0.0, rest_total - rest_each * (count - 2))
        else:
            amt = rest_each
        due = _due_step(first_due, i, mode, day)
        ch = ''
        if first_check:
            ch = str(int(en(str(first_check)).strip() or 0) + (i - 1)) if en(str(first_check)).strip().isdigit() \
                else ('%s-%d' % (str(first_check).strip(), i) if i > 1 else str(first_check).strip())
        # اصلاح FN-6: قسط صفر هم ردیفش حفظ می‌شود (قبلاً «صفرهای چک» از جدول می‌پرید)
        rows.append({'amount': ('%d' % int(amt)) if amt else '0', 'due': en(due), 'way': 'چک',
                     'check_no': en(ch), 'check_bank': '', 'receipt_no': '', 'pay_date': '',
                     'status': 'در انتظار پرداخت'})
    return rows


def summary_text(total, count, first_amount, first_due, mode, day_text):
    """خلاصه‌ی فارسی برنامه‌ی اقساط برای پیش‌نمایش پنجره."""
    rows = plan(total, count, first_amount, first_due, mode, day_text)
    mode_txt = 'فصلی' if parse_mode(mode, day_text)[0] == 'quarterly' else 'ماهانه در روز %s هر ماه' % fa(day_text or '—')
    out = ['نحوه پرداخت: %s · تعداد اقساط: %s' % (mode_txt, fa(len(rows)))]
    for i, r in enumerate(rows, 1):
        out.append('قسط %s: %s ریال — سررسید %s%s' % (fa(i), fmt(num(r['amount'])), fa(r['due']),
                                                      (' — چک %s' % fa(r['check_no'])) if r['check_no'] else ''))
    return '\n'.join(out)
