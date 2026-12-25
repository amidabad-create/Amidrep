"""ابزارهای متن و عدد فارسی (معادل fa/en/num/fmt/words در نسخه وب)."""
import math
import re

FA_DIGITS = '۰۱۲۳۴۵۶۷۸۹'


def js_round(x):
    """گرد کردن مثل Math.round در جاوااسکریپت (۰٫۵ به بالا)."""
    return int(math.floor(x + 0.5))


def fa(s):
    if isinstance(s, float) and s == int(s):
        s = int(s)
    return '' if s is None else re.sub(r'\d', lambda m: FA_DIGITS[int(m.group())], str(s))


def jn(x):
    """عدد اعشاری با مقدار صحیح را مثل جاوااسکریپت صحیح برمی‌گرداند (۱۲٫۰ → ۱۲)."""
    return int(x) if isinstance(x, float) and x == int(x) else x


def en(s):
    return re.sub('[۰-۹]', lambda m: str(FA_DIGITS.index(m.group())), '' if s is None else str(s))


def num(s):
    """تبدیل هر رشته‌ی عددی فارسی/انگلیسی به float.
    اصلاح PM-8: ممیز فارسی «٫» مثل نقطه پارس می‌شود (۱۲٫۵ = ۱۲.۵) و
    جداکننده‌های هزار «٬» و «,» و «،» و فاصله حذف می‌شوند."""
    t = en('' if s is None else s)
    t = t.replace('٫', '.').replace('٬', '').replace(',', '').replace('،', '').strip()
    m = re.match(r'\s*[-+]?(\d+\.?\d*|\.\d+)', t)
    return float(m.group().strip()) if m else 0.0


def fmt(n):
    return fa('{:,}'.format(js_round(n)).replace(',', '٬'))


def fnum(n):
    if not n:
        return ''
    v = js_round(n * 100) / 100
    return fa(str(int(v)) if v == int(v) else repr(v))


_U = ['', 'یک', 'دو', 'سه', 'چهار', 'پنج', 'شش', 'هفت', 'هشت', 'نه', 'ده', 'یازده', 'دوازده', 'سیزده',
      'چهارده', 'پانزده', 'شانزده', 'هفده', 'هجده', 'نوزده']
_T = ['', '', 'بیست', 'سی', 'چهل', 'پنجاه', 'شصت', 'هفتاد', 'هشتاد', 'نود']
_H = ['', 'صد', 'دویست', 'سیصد', 'چهارصد', 'پانصد', 'ششصد', 'هفتصد', 'هشتصد', 'نهصد']
_S = ['', 'هزار', 'میلیون', 'میلیارد', 'تریلیون']


def _three(x):
    p, h, r = [], x // 100, x % 100
    if h:
        p.append(_H[h])
    if r:
        if r < 20:
            p.append(_U[r])
        else:
            t, u = r // 10, r % 10
            p.append(_T[t])
            if u:
                p.append(_U[u])
    return ' و '.join(p)


def words(n):
    n = js_round(n)
    if n == 0:
        return 'صفر'
    neg = n < 0
    n = abs(n)
    parts, i = [], 0
    while n > 0:
        c = n % 1000
        if c:
            parts.insert(0, _three(c) + (' ' + _S[i] if _S[i] else ''))
        n //= 1000
        i += 1
    return ('منفی ' if neg else '') + ' و '.join(parts)


def norm_key(x):
    """نرمال‌سازی برای مقایسه نام/کد ملی (rNorm در نسخه وب)."""
    s = re.sub(r'[\s\u200c]+', '', en(x))
    return s.replace('ي', 'ی').replace('ى', 'ی').replace('ك', 'ک').lower()


# ----------------------------------------------------------------------------- کد ملی (اصلاح SE-3)
def nid_clean(x):
    """کد ملی به شکل ۱۰ رقم انگلیسی؛ ورودی نامعتبر = رشته‌ی خالی."""
    t = en(str(x or '')).strip()
    t = ''.join(c for c in t if c.isdigit())
    return t.zfill(10) if 0 < len(t) <= 10 else t if t else ''


def nid_state(x):
    """وضعیت کد ملی: '' خالی | 'ok' معتبر | 'short' طول نامعتبر | 'sum' رقمی کنترل نادرست.
    الگوریتم رسمی: مجموع ضرب ۹ رقم اول در وزن ۱۰ تا ۲، باقیمانده بر ۱۱."""
    t = nid_clean(x)
    if not t:
        return ''
    if len(t) != 10 or t == '0000000000' or re.match(r'^(\d)\1{9}$', t):
        return 'short'
    s = sum(int(t[i]) * (10 - i) for i in range(9)) % 11
    d9 = int(t[9])
    return 'ok' if (d9 == s if s < 2 else d9 == 11 - s) else 'sum'
