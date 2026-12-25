"""تقویم شمسی: تبدیل تاریخ و ابزارهای کمکی (پورت مستقیم از نسخه وب)."""
import datetime

from .textutil import en

MONTHS = ['فروردین', 'اردیبهشت', 'خرداد', 'تیر', 'مرداد', 'شهریور', 'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند']
WEEKDAYS = ['ش', 'ی', 'د', 'س', 'چ', 'پ', 'ج']


def g2j(gy, gm, gd):
    m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    jy = 979 if gy > 1600 else 0
    gy -= 1600 if gy > 1600 else 621
    g2 = gy + 1 if gm > 2 else gy
    d = 365 * gy + (g2 + 3) // 4 - (g2 + 99) // 100 + (g2 + 399) // 400 - 80 + gd + m[gm - 1]
    jy += 33 * (d // 12053)
    d %= 12053
    jy += 4 * (d // 1461)
    d %= 1461
    if d > 365:
        jy += (d - 1) // 365
        d = (d - 1) % 365
    jm = 1 + d // 31 if d < 186 else 7 + (d - 186) // 30
    jd = 1 + (d % 31 if d < 186 else (d - 186) % 30)
    return jy, jm, jd


def j2g(jy, jm, jd):
    if jy > 979:
        gy, jy = 1600, jy - 979
    else:
        gy = 621
    d = (365 * jy) + (jy // 33) * 8 + (((jy % 33) + 3) // 4) + 78 + jd + ((jm - 1) * 31 if jm < 7 else ((jm - 7) * 30) + 186)
    gy += 400 * (d // 146097)
    d %= 146097
    if d > 36524:
        d -= 1
        gy += 100 * (d // 36524)
        d %= 36524
        if d >= 365:
            d += 1
    gy += 4 * (d // 1461)
    d %= 1461
    if d > 365:
        gy += (d - 1) // 365
        d = (d - 1) % 365
    gd = d + 1
    leap = (gy % 4 == 0 and gy % 100 != 0) or gy % 400 == 0
    sa = [0, 31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    gm = 0
    while gm < 13:
        if gd <= sa[gm]:
            break
        gd -= sa[gm]
        gm += 1
    return gy, gm, gd


def days_in_month(y, m):
    if m < 7:
        return 31
    if m < 12:
        return 30
    g = j2g(y, 12, 30)
    j = g2j(*g)
    return 30 if (j[0] == y and j[1] == 12 and j[2] == 30) else 29


def today(now=None):
    n = now or datetime.date.today()
    j = g2j(n.year, n.month, n.day)
    return '%d/%02d/%02d' % j


def add_year(s):
    a = en(str(s or '')).split('/')
    try:
        y, m, d = [int(x) for x in a]
    except ValueError:
        return ''
    if len(a) != 3 or not (y and m and d):
        return ''
    y += 1
    d = min(d, days_in_month(y, m))
    return '%d/%02d/%02d' % (y, m, d)


def weekday_index(jy, jm, jd):
    """۰ = شنبه … ۶ = جمعه."""
    gy, gm, gd = j2g(jy, jm, jd)
    return (datetime.date(gy, gm, gd).weekday() + 2) % 7


def mask_date(text):
    """ماسک تاریخ ۱۴۰۰/۰۱/۰۱ هنگام تایپ."""
    d = ''.join(c for c in en(text) if c.isdigit())[:8]
    if len(d) > 4:
        d = d[:4] + '/' + d[4:]
    if len(d) > 7:
        d = d[:7] + '/' + d[7:]
    return d


def mask_time(text):
    """ماسک ساعت ۱۴:۳۰ هنگام تایپ: دو رقم ساعت، دونقطه، دو رقم دقیقه (خودکار)."""
    d = ''.join(c for c in en(text) if c.isdigit())[:4]
    return d[:2] + ':' + d[2:] if len(d) > 2 else d


def norm_time(text):
    """«۹:۵»، «930»، «09:30» → «09:30»؛ ورودی نامعتبر یا خالی → ''."""
    t = en(str(text or '')).strip()
    if not t:
        return ''
    if ':' in t:
        h, _, m = t.partition(':')
        digits = (h, m)
    else:
        d = ''.join(c for c in t if c.isdigit())
        if len(d) not in (3, 4):
            return ''
        digits = (d[:-2], d[-2:])
    try:
        hh, mm = int(digits[0]), int(digits[1])
    except ValueError:
        return ''
    return '%02d:%02d' % (hh, mm) if 0 <= hh <= 23 and 0 <= mm <= 59 else ''


def parse(s):
    """«۱۴۰۵/۰۲/۱۰» → (۱۴۰۵، ۲، ۱۰)؛ در صورت نامعتبر بودن None."""
    a = en(str(s or '')).strip().split('/')
    try:
        y, m, d = [int(x) for x in a]
    except ValueError:
        return None
    if len(a) != 3 or not (1200 <= y <= 1700 and 1 <= m <= 12 and 1 <= d <= 31):
        return None
    return y, m, d


def norm(s):
    """تاریخ را به قالب یکنواخت YYYY/MM/DD (ارقام انگلیسی) درمی‌آورد تا مقایسه‌ی متنی درست باشد."""
    p = parse(s)
    return '%d/%02d/%02d' % p if p else ''


def to_ordinal(s):
    """شماره‌ی روز میلادی برای محاسبه‌ی اختلاف روزها؛ None اگر تاریخ نامعتبر باشد."""
    p = parse(s)
    if not p:
        return None
    try:
        return datetime.date(*j2g(*p)).toordinal()
    except ValueError:
        return None


def days_between(a, b):
    """b - a بر حسب روز (مثبت یعنی b بعد از a)؛ اگر یکی نامعتبر باشد None."""
    x, y = to_ordinal(a), to_ordinal(b)
    return None if x is None or y is None else y - x


def add_days(s, n):
    o = to_ordinal(s)
    if o is None:
        return ''
    g = datetime.date.fromordinal(o + int(n))
    return '%d/%02d/%02d' % g2j(g.year, g.month, g.day)


def add_months(s, n):
    p = parse(s)
    if not p:
        return ''
    y, m, d = p
    t = (y * 12 + (m - 1)) + int(n)
    y, m = t // 12, t % 12 + 1
    return '%d/%02d/%02d' % (y, m, min(d, days_in_month(y, m)))


def year_range(year):
    return '%d/01/01' % int(year), '%d/12/%02d' % (int(year), days_in_month(int(year), 12))
