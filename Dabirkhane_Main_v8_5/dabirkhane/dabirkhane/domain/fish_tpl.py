"""قالب فیش حقوقی: قالب پیش‌فرض (حلقه‌ی تکرارشونده‌ی مزایا/کسورات) + پر کردن قالب HTML کاربر.

قواعد قالب کاربر:
  * هر {{نام}} با مقدار متناظر جایگزین می‌شود؛ متغیرها: لوگو، دهیاری، ماه_سال، مشخصات_فردی، کد_پرسنلی،
    سمت، شماره_بیمه، تاریخ_استخدام، روزهای_کارکرد، وضعیت_تأهل، شماره_حساب، نام_بانک، جمع_مزایا،
    جمع_کسورات، خالص_پرداختی.
  * سطر جدولی که {{عنوان_مزایا}} یا {{عنوان_کسورات}} دارد، به تعداد آیتم‌های همان شخص تکرار می‌شود
    (فقط آیتم‌های موجود چاپ می‌شوند؛ مثلاً برای کارگری که مزایای سرپرستی ندارد، آن سطر چاپ نمی‌شود).
"""
import base64
import re

from .textutil import fmt

# آرم رسمی دهیاری (سبز مصوب: چرخ‌دنده + خوشه گندم + خانه و خورشید) با نام دهیاری زیر آن؛
# در فیش حقوقی، هدر وب و دیگر بخش‌ها با نام واقعی دهیاری رندر می‌شود.
EMBLEM_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 132">'
    '<defs>'
    '<radialGradient id="sun" cx="50%" cy="42%" r="55%">'
    '<stop offset="0%" stop-color="#f2fbe9"/><stop offset="70%" stop-color="#8fbf5f"/><stop offset="100%" stop-color="#4f8f2c"/>'
    '</radialGradient>'
    '<linearGradient id="ring" x1="0" y1="0" x2="1" y2="1">'
    '<stop offset="0%" stop-color="#1a7d43"/><stop offset="55%" stop-color="#0f6a35"/><stop offset="100%" stop-color="#0a5229"/>'
    '</linearGradient>'
    '</defs>'
    '<circle cx="60" cy="52" r="48" fill="url(#ring)"/>'
    '<circle cx="60" cy="52" r="42.5" fill="none" stroke="#e9f5df" stroke-width="1.8"/>'
    '<circle cx="60" cy="52" r="39.5" fill="none" stroke="#e9f5df" stroke-width="0.8" stroke-dasharray="2.6 2.2"/>'
    '<circle cx="60" cy="40" r="14.5" fill="url(#sun)"/>'
    '<g fill="#f2fbe9">'
    '<path d="M42 68 L54 56 L62.5 64 L69.5 58 L79 68 Z"/>'
    '<rect x="56.5" y="63" width="6" height="6.6" rx="1"/>'
    '</g>'
    '<g stroke="#dcefcd" stroke-width="2.2" stroke-linecap="round" fill="none">'
    '<path d="M38 76 C44 72.5 50 72.5 56 76"/>'
    '<path d="M64 76 C70 72.5 76 72.5 82 76"/>'
    '<path d="M30 79 C42 75.5 54 75.5 60 79"/>'
    '<path d="M60 79 C66 75.5 78 75.5 90 79"/>'
    '</g>'
    '<g fill="#dcefcd">'
    '<ellipse cx="33" cy="70" rx="2.3" ry="5.2" transform="rotate(-32 33 70)"/>'
    '<ellipse cx="29" cy="61.5" rx="2.1" ry="4.7" transform="rotate(-52 29 61.5)"/>'
    '<ellipse cx="27.5" cy="52" rx="1.9" ry="4.3" transform="rotate(-72 27.5 52)"/>'
    '<ellipse cx="87" cy="70" rx="2.3" ry="5.2" transform="rotate(32 87 70)"/>'
    '<ellipse cx="91" cy="61.5" rx="2.1" ry="4.7" transform="rotate(52 91 61.5)"/>'
    '<ellipse cx="92.5" cy="52" rx="1.9" ry="4.3" transform="rotate(72 92.5 52)"/>'
    '</g>'
    '<path d="M60 24 L63.5 32.5 L56.5 32.5 Z" fill="#c7e2a8"/>'
    '<text x="60" y="94" text-anchor="middle" font-family="Tahoma" font-size="10" font-weight="bold" fill="#f2fbe9">دهیاری</text>'
    '<text x="60" y="107" text-anchor="middle" font-family="Tahoma" font-size="9" fill="#dcefcd">{{نام_دهیاری}}</text>'
    '</svg>')


def emblem_uri(org_name=''):
    """آرم با نام دهیاری (از تنظیمات)؛ بدون نام فقط نماد رسمی است."""
    name = str(org_name or '').strip()
    svg = EMBLEM_SVG.replace('{{نام_دهیاری}}', _esc_svg(name) if name else '&nbsp;')
    return 'data:image/svg+xml;base64,' + base64.b64encode(svg.encode('utf-8')).decode('ascii')


def _esc_svg(x):
    return str(x).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


EMBLEM_URI = emblem_uri()

# قالب پیش‌فرض — همان نمونه‌ی مورد تأیید کاربر با پشتیبانی حلقه‌ی مزایا/کسورات و حساب بانکی
DEFAULT_FISH_HTML = """<!DOCTYPE html><html lang="fa" dir="rtl"><head><meta charset="UTF-8"><title>قالب فیش حقوقی دهیاری</title>
<style>@page{size:A4;margin:1.5cm}body{font-family:'Vazirmatn','B Nazanin','Tahoma',sans-serif;direction:rtl;background-color:#fff;color:#000;font-size:13pt}
.header{text-align:center;border-bottom:2px solid #2c3e50;padding-bottom:10px;margin-bottom:15px}
.header h1{color:#2c3e50;margin:0 0 5px 0;font-size:18pt}.header p{margin:0;color:#555;font-size:14pt}
.header .logo{margin-bottom:6px}.header .logo img{height:86px}
.info-table{width:100%;border-collapse:collapse;margin-bottom:20px;background-color:#f8f9fa}
.info-table td{padding:8px;border:1px solid #ddd}.info-table .label{font-weight:bold;color:#555;width:15%}
.info-table .value{width:35%;color:#0000FF;font-weight:bold}
.main-table{width:100%;border-collapse:collapse;margin-bottom:20px}
.main-table th{background-color:#2c3e50;color:#fff;padding:10px;border:1px solid #2c3e50;text-align:center;font-size:12pt}
.main-table td{padding:8px;border:1px solid #ccc}
.main-table .amount{text-align:left;direction:ltr;font-family:'Tahoma',sans-serif;font-weight:bold;color:#0000FF}
.main-table .amount.in{color:#1a7d43}      /* مزایا: سبز */
.main-table .amount.out{color:#c0392b}     /* کسورات: قرمز */
.summary-table{width:100%;border-collapse:collapse;margin-top:10px;margin-bottom:40px}
.summary-table th{background-color:#f1c40f;color:#000;padding:10px;border:1px solid #ddd}
.summary-table td{padding:12px;border:1px solid #ddd;text-align:center;font-weight:bold;font-size:14pt;direction:ltr;color:#0000FF}
.summary-table .net-pay{background-color:#d4edda;color:#155724;font-size:16pt}
.bank-table{width:100%;border-collapse:collapse;margin-bottom:20px}
.bank-table td{padding:7px;border:1px solid #ddd}.bank-table .label{font-weight:bold;color:#555;width:20%}
.signatures{width:100%;margin-top:50px}
.signatures td{text-align:center;width:33%;padding-top:50px;border-top:1px solid #000;vertical-align:bottom}
.signatures .title{font-size:13pt;color:#333;padding-bottom:40px;font-weight:bold}
.adjnote{font-size:10pt;color:#555;margin-bottom:12px}
.adjnote ul{margin:4px 16px 4px 0;padding:0}
</style></head><body>
<div class="header"><div class="logo">{{لوگو}}</div><h1>دهیاری {{دهیاری}}</h1><p><strong>فیش حقوقی {{ماه_سال}}</strong></p></div>
<table class="info-table">
<tr><td class="label">مشخصات فردی:</td><td class="value" colspan="3">{{مشخصات_فردی}}</td></tr>
<tr><td class="label">کد پرسنلی:</td><td class="value">{{کد_پرسنلی}}</td><td class="label">سمت:</td><td class="value">{{سمت}}</td></tr>
<tr><td class="label">شماره بیمه:</td><td class="value">{{شماره_بیمه}}</td><td class="label">تاریخ استخدام:</td><td class="value">{{تاریخ_استخدام}}</td></tr>
<tr><td class="label">روزهای کارکرد:</td><td class="value">{{روزهای_کارکرد}}</td><td class="label">وضعیت تأهل:</td><td class="value">{{وضعیت_تأهل}}</td></tr>
</table>
<table class="main-table">
<tr><th style="width:25%;">شرح مزایا</th><th style="width:25%;">مبلغ (ریال)</th><th style="width:25%;">شرح کسورات</th><th style="width:25%;">مبلغ (ریال)</th></tr>
<tr><td>{{عنوان_مزایا}}</td><td class="amount in">{{مبلغ_مزایا}}</td><td>{{عنوان_کسورات}}</td><td class="amount out">{{مبلغ_کسورات}}</td></tr>
</table>
<table class="summary-table"><tr><th>جمع کل مزایا</th><th>جمع کل کسورات</th><th>خالص پرداختی</th></tr>
<tr><td style="color:#1a7d43;">{{جمع_مزایا}}</td><td style="color:#c0392b;">{{جمع_کسورات}}</td><td class="net-pay">{{خالص_پرداختی}}</td></tr></table>
<div class="adjnote">{{تشویقی_تنبیهی}}</div>
<table class="bank-table">
<tr><td class="label">شماره حساب / شبا:</td><td style="color:#0000FF;font-weight:bold;direction:ltr;text-align:left">{{شماره_حساب}}</td>
<td class="label">بانک:</td><td style="color:#0000FF;font-weight:bold">{{نام_بانک}}</td></tr></table>
<table class="signatures"><tr><td class="title">فرد (دریافت‌کننده)</td><td class="title">مسئول امور مالی</td><td class="title">دهیار</td></tr></table>
</body></html>"""

_VAR_RE = re.compile(r'\{\{([^}]+)\}\}')
_TR_RE = re.compile(r'<tr[^>]*>[\s\S]*?</tr>', re.I)
_LOOP_KEYS = ('عنوان_مزایا', 'مبلغ_مزایا', 'عنوان_کسورات', 'مبلغ_کسورات')


def _esc(x):
    return str(x if x is not None else '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def default_template():
    return {'name': 'قالب پیش‌فرض فیش حقوقی دهیاری', 'html': DEFAULT_FISH_HTML}


def fish_template(db):
    """قالب فیش ذخیره‌شده‌ی کاربر؛ نبود آن = قالب پیش‌فرض."""
    t = (db.get('cfg') or {}).get('fish_tpl') or {}
    if t.get('html'):
        return t
    return default_template()


def _fill_vars(html, mapping):
    # متغیر بدون مقدار در خروجی چاپ خالی می‌شود تا {{نام}} در فیش نماند
    return _VAR_RE.sub(lambda m: str(mapping.get(m.group(1).strip(), '')), html)


_BODY_RE = re.compile(r'<body[^>]*>([\s\S]*?)</body>', re.I)
_STYLE_RE = re.compile(r'(<style[^>]*>[\s\S]*?</style>)', re.I)

_PRINT_CSS = """
body{font-family:Vazirmatn,'B Nazanin',Tahoma,sans-serif;direction:rtl;margin:0;color:#111;background:#fff}
.slip{box-sizing:border-box;width:190mm;margin:8mm auto;padding:6mm 8mm;border:1.5px solid #2c3e50;border-radius:6px;page-break-after:always;background:#fff}
.slip:last-child{page-break-after:auto}
.slip .header{text-align:center;border-bottom:2px solid #2c3e50;padding-bottom:8px;margin-bottom:10px}
.slip h1{margin:0;font-size:18pt;color:#2c3e50}
.slip .info-table td{padding:6px;border:1px solid #ddd}
.slip .main-table th{background:#2c3e50;color:#fff;padding:8px;border:1px solid #2c3e50}
.slip .main-table td{padding:6px;border:1px solid #ccc}
.slip .amount{text-align:left;direction:ltr;font-weight:bold;color:#0000FF}
.slip .amount.in{color:#1a7d43}
.slip .amount.out{color:#c0392b}
.slip .summary-table td{padding:10px;border:1px solid #ddd;text-align:center;font-weight:bold}
.slip .net-pay{background:#d4edda;color:#155724}
.slip .signatures td{text-align:center;width:33%;padding-top:44px;border-top:1px solid #000;vertical-align:bottom}
@media print{.noprint{display:none}.slip{margin:0 auto;border-width:1px}}
"""


def render_fish(V, earn, ded, template_html=None):
    """فیش به‌صورت HTML کامل (وقتی قالب، سند کامل است) یا فقط بدنه؛ قالب کاربر یا پیش‌فرض."""
    tpl = template_html if template_html is not None else DEFAULT_FISH_HTML
    mapping = dict(V)
    n = max(len(earn), len(ded))

    def row_body(tr):
        out = []
        for i in range(n):
            m = dict(mapping)
            e = earn[i] if i < len(earn) else ('', '')
            d = ded[i] if i < len(ded) else ('', '')
            m['عنوان_مزایا'] = _esc(e[0])
            m['مبلغ_مزایا'] = fmt(e[1]) if e[1] != '' else ''
            m['عنوان_کسورات'] = _esc(d[0])
            m['مبلغ_کسورات'] = fmt(d[1]) if d[1] != '' else ''
            out.append(_fill_vars(tr, m))
        return ''.join(out)

    def tr_sub(m):
        tr = m.group(0)
        keys = {k.group(1).strip() for k in _VAR_RE.finditer(tr)}
        if keys & set(_LOOP_KEYS):
            return row_body(tr)
        return _fill_vars(tr, mapping)

    html = _TR_RE.sub(tr_sub, tpl)
    # اگر قالب سطر حلقه نداشت: جایگزینی ساده با متن چندخطی
    if '{{عنوان_مزایا}}' in html:
        html = html.replace('{{عنوان_مزایا}}', '<br>'.join(_esc(t) for t, _ in earn) or '—')
        html = html.replace('{{مبلغ_مزایا}}', '<br>'.join(fmt(v) for _, v in earn) or '—')
    if '{{عنوان_کسورات}}' in html:
        html = html.replace('{{عنوان_کسورات}}', '<br>'.join(_esc(t) for t, _ in ded) or '—')
        html = html.replace('{{مبلغ_کسورات}}', '<br>'.join(fmt(v) for _, v in ded) or '—')
    # متغیرهای ساده‌ی خارج از سطر جدول (هدر، جمع‌ها، حساب بانکی و ...)
    html = _fill_vars(html, mapping)
    return html


def slips_page(bodies, autoprint=False):
    """صفحه‌ی کامل HTML یک یا چند فیش (هر فیش یک صفحه‌ی چاپ). «bodies» ممکن است سند کامل HTML باشند."""
    styles, inner = [], []
    for b in bodies:
        m = _BODY_RE.search(b)
        core = m.group(1) if m else b
        for st in _STYLE_RE.findall(core):
            if st not in styles:
                styles.append(st)
            core = core.replace(st, '')
        inner.append(core)
    btn = '<div class="noprint" style="text-align:center;margin:8px"><button onclick="window.print()">چاپ / ذخیره PDF</button></div>'
    page = ('<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8"><title>فیش حقوقی</title>'
            '<style>%s</style>%s</head><body>%s%s%s</body></html>') % (
        _PRINT_CSS, ''.join(styles), btn, ''.join('<div class="slip">%s</div>' % i for i in inner),
        '<script>window.onload=function(){window.print()}</script>' if autoprint else '')
    return page
