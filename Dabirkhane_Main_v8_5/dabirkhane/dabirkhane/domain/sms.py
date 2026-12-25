"""اتصال به سامانه‌ی پیامکی از راه API (HTTP) و ارسال خودکار: تبریک تولد اهالی و یادآور برنامه‌ها به مجری.

سامانه‌های پیامکی در قالب درخواست تفاوت دارند؛ بنابراین دو حالت هست:
 • «کاوه‌نگار» (پیش‌تنظیم): آدرس و پارامترها خودکار ساخته می‌شود؛
 • «سفارشی»: آدرس، روش (GET/POST) و بدنه را خودتان با نشانه‌های {to} {text} {sender} {apikey} می‌نویسید.
پیش از استفاده‌ی واقعی، با دکمه‌ی «ارسال آزمایشی» و مستندات سامانه‌ی خودتان تطبیق دهید.
بدون Qt و بدون وابستگی خارجی؛ ارسال از راه urllib و قابل‌جایگزینی در آزمون.
"""
import json
import re
import urllib.error
import urllib.parse
import urllib.request

from . import jalali as J
from .textutil import en, fa

PROVIDERS = {'kavenegar': 'کاوه‌نگار', 'custom': 'سفارشی (API دلخواه)'}
DEFAULT = {
    'enabled': False, 'provider': 'kavenegar', 'api_key': '', 'sender': '', 'send_time': '09:00',
    'url': '', 'method': 'GET', 'body': '', 'content_type': 'form',   # حالت سفارشی
    'birthday': False, 'birthday_text': 'به نام خدا\nتولدتان مبارک {name} عزیز؛ از طرف دهیاری {village}',
    'reminder': False, 'reminder_text': 'یادآوری: {title} در تاریخ {date} {time}',
    'reminder_days': 1, 'log': [],
}
LOG_CAP = 500


def conf(db):
    c = dict(DEFAULT)
    c.update((db.get('cfg') or {}).get('sms') or {})
    return c


def phone(v):
    """شماره‌ی همراه ایرانی را به ۰۹xxxxxxxxx تبدیل می‌کند؛ نامعتبر → ''."""
    d = ''.join(c for c in en(str(v or '')) if c.isdigit())
    if d.startswith('0098'):
        d = '0' + d[4:]
    elif d.startswith('98') and len(d) == 12:
        d = '0' + d[2:]
    elif len(d) == 10 and d.startswith('9'):
        d = '0' + d
    return d if re.fullmatch(r'09\d{9}', d) else ''


def render(tpl, **kw):
    out = str(tpl or '')
    for k, v in kw.items():
        out = out.replace('{%s}' % k, str(v))
    return out


# ----------------------------------------------------------------------------- هدف‌های ارسال
def birthday_messages(db, today=None):
    today = today or J.today()
    t = J.parse(today)
    c, out = conf(db), []
    village = (db.get('cfg') or {}).get('village') or ''
    for r in db.get('H') or []:
        b = J.parse(r.get('birth'))
        to = phone(r.get('mobile'))
        if b and t and (b[1], b[2]) == (t[1], t[2]) and to and b[0] < t[0]:
            name = ' '.join(x for x in (r.get('name'), r.get('family')) if x) or 'دوست'
            out.append({'key': 'B:%s:%s' % (r.get('id'), today), 'kind': 'تولد', 'to': to,
                        'text': render(c['birthday_text'], name=name, family=r.get('family') or '', village=village,
                                       age=fa(t[0] - b[0]))})
    return out


def reminder_messages(db, today=None):
    today = today or J.today()
    c, out = conf(db), []
    try:
        days = max(0, int(c.get('reminder_days') or 0))
    except ValueError:
        days = 1
    for r in db.get('TD') or []:
        d = J.norm(r.get('date'))
        to = phone(r.get('executor_phone'))
        if r.get('status', 'در انتظار') != 'در انتظار' or str(r.get('sms')) not in ('1', 'True', 'true') or not d or not to:
            continue
        if today <= d <= J.add_days(today, days):
            out.append({'key': 'T:%s:%s' % (r.get('id'), d), 'kind': 'یادآور', 'to': to,
                        'text': render(c['reminder_text'], title=r.get('title') or '', date=fa(d),
                                       time=('ساعت ' + fa(r['time'])) if r.get('time') else '', place=r.get('place') or '')})
    return out


def plan(db, today=None, now_hm=None):
    """پیام‌های سررسیدشده و هنوز ارسال‌نشده؛ فقط اگر ارسال فعال و ساعت ارسال رسیده باشد."""
    c = conf(db)
    if not c['enabled']:
        return []
    if now_hm is not None and (J.norm_time(now_hm) or '00:00') < (J.norm_time(c['send_time']) or '09:00'):
        return []
    done = {x.get('key') for x in c.get('log') or [] if x.get('ok')}
    msgs = (birthday_messages(db, today) if c['birthday'] else []) + (reminder_messages(db, today) if c['reminder'] else [])
    return [m for m in msgs if m['key'] not in done]


def record(db, results, today=None):
    """نتیجه‌ی ارسال‌ها را در گزارش (log) تنظیمات می‌نویسد و گزارش را کوتاه نگه می‌دارد."""
    cfg = db.setdefault('cfg', {})
    s = cfg.setdefault('sms', {})
    log = s.setdefault('log', [])
    for m, ok, detail in results:
        log.append({'key': m['key'], 'kind': m['kind'], 'to': m['to'], 'ok': bool(ok), 'detail': str(detail)[:200],
                    'date': today or J.today()})
    del log[:-LOG_CAP]
    return len(results)


# ----------------------------------------------------------------------------- ارسال
def build_request(c, to, text):
    """(روش، آدرس، بدنه‌ی بایتی یا None، هدرها) برای سامانه‌ی انتخابی."""
    q = urllib.parse.quote
    if c['provider'] == 'kavenegar':
        qs = urllib.parse.urlencode({'receptor': to, 'sender': c.get('sender') or '', 'message': text})
        return 'GET', 'https://api.kavenegar.com/v1/%s/sms/send.json?%s' % (q(c['api_key'], safe=''), qs), None, {}
    url = c.get('url') or ''
    if not url.lower().startswith(('http://', 'https://')):
        raise ValueError('آدرس API پیامک باید با http یا https شروع شود.')
    kw = {'to': to, 'text': text, 'sender': c.get('sender') or '', 'apikey': c.get('api_key') or ''}
    method = (c.get('method') or 'GET').upper()
    if method == 'GET':
        return 'GET', render_url(url, kw), None, {}
    body = c.get('body') or ''
    if c.get('content_type') == 'json':
        data = json.dumps(json.loads(render_json(body, kw)), ensure_ascii=False).encode('utf-8')
        return 'POST', render_url(url, kw), data, {'Content-Type': 'application/json; charset=utf-8'}
    data = render(body, **{k: urllib.parse.quote(v, safe='') for k, v in kw.items()}).encode('utf-8')
    return 'POST', render_url(url, kw), data, {'Content-Type': 'application/x-www-form-urlencoded'}


def render_url(url, kw):
    return render(url, **{k: urllib.parse.quote(v, safe='') for k, v in kw.items()})


def render_json(body, kw):
    out = body
    for k, v in kw.items():
        out = out.replace('{%s}' % k, json.dumps(v, ensure_ascii=False)[1:-1])
    return out


def send(c, to, text, opener=None, timeout=20):
    """یک پیامک می‌فرستد؛ (موفق؟، توضیح) برمی‌گرداند و هرگز استثنا نمی‌اندازد."""
    to = phone(to)
    if not to:
        return False, 'شماره‌ی همراه نامعتبر است.'
    if not (text or '').strip():
        return False, 'متن پیام خالی است.'
    try:
        method, url, data, headers = build_request(c, to, text)
        req = urllib.request.Request(url, data=data, method=method, headers=headers)
        with (opener or urllib.request.urlopen)(req, timeout=timeout) as resp:
            body = resp.read().decode('utf-8', 'replace')
            code = getattr(resp, 'status', 200)
        if not 200 <= code < 300:
            return False, 'کد پاسخ %s' % code
        if c['provider'] == 'kavenegar':
            st = ((json.loads(body).get('return') or {}).get('status')) if body.strip().startswith('{') else None
            if st != 200:
                return False, 'پاسخ سامانه: ' + body[:150]
        return True, body[:150]
    except urllib.error.HTTPError as e:
        return False, 'خطای HTTP %s' % e.code
    except Exception as e:  # noqa: BLE001 - شبکه، JSON قالب سفارشی و ...
        return False, 'خطا: %s' % e


def run_due(db, today=None, now_hm=None, sender=None):
    """برنامه‌ریزی + ارسال + ثبت در یک مرحله (حالت محلی/آزمون). تعداد (موفق، ناموفق) را برمی‌گرداند."""
    c = conf(db)
    results = []
    for m in plan(db, today, now_hm):
        ok, detail = (sender or send)(c, m['to'], m['text'])
        results.append((m, ok, detail))
    record(db, results, today)
    good = sum(1 for _, ok, _ in results if ok)
    return good, len(results) - good
