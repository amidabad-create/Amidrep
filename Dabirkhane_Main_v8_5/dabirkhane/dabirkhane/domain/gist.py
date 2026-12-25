"""یادآور ابری روی GitHub Gist (ماده ۲۵ اصلاحات نسخه ۷٫۸).

* تنظیمات محلی: شناسه Gist + نام فایل + توکن دسترسی (PAT) در بخش تنظیمات.
* «دریافت یادآورها»: متن فایل روی گیت‌هاب خوانده می‌شود، هر سطر/شیء به «برنامه‌ها» (TD) اضافه
  می‌شود و سپس همان فایل روی گیت‌هاب خالی می‌شود تا برنامه‌ی امروز دوباره بارگذاری نشود.
* اپ موبایل همراه (yadavar-app.html) همین فایل را از هر جا مقدار می‌گذارد/اضافه می‌کند.

فرمت فایل (هر سطر یا JSON):
  تاریخ | عنوان | ساعت | توضیح   (ساعت و توضیح اختیاری؛ مثلاً ۱۴۰۵/۰۹/۲۱ | جلسه بخشداری | ۱۰:۳۰)
  یا [{"date": "1405/09/21", "title": "...", "time": "10:30", "note": "..."}]
"""
import base64
import json
import urllib.error
import urllib.request

from .textutil import en, fa

GIST_API = 'https://api.github.com/gists/%s'
TIMEOUT = 20


def cfg_gist(db):
    c = (db.get('cfg') or {}).get('gist') or {}
    return {'gist_id': str(c.get('gist_id') or '').strip(), 'filename': str(c.get('filename') or 'dabirkhane-reminders.txt').strip(),
            'token': str(c.get('token') or '').strip(), 'auto': bool(c.get('auto'))}


def save_cfg(db, data):
    db.setdefault('cfg', {})['gist'] = {
        'gist_id': str(data.get('gist_id') or '').strip(),
        'filename': str(data.get('filename') or 'dabirkhane-reminders.txt').strip() or 'dabirkhane-reminders.txt',
        'token': str(data.get('token') or '').strip(),
        'auto': bool(data.get('auto')),
    }


def _req(url, token=None, method='GET', data=None):
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'dabirkhane-app'}
    if token:
        headers['Authorization'] = 'Bearer %s' % token
    body = json.dumps(data).encode('utf-8') if data is not None else None
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read().decode('utf-8') or '{}')


def fetch(db, transport=None):
    """(متن فایل، شناسه commit) از گیت‌هاب؛ خطای خوانا در ValueError. transport برای آزمون تزریقی."""
    g = cfg_gist(db)
    if not g['gist_id']:
        raise ValueError('شناسه Gist در تنظیمات ثبت نشده است.')
    do = transport or _req
    try:
        r = do(GIST_API % g['gist_id'], g['token'] or None)
    except urllib.error.HTTPError as e:
        raise ValueError('خطای گیت‌هاب (%s) — شناسه/توکن را بررسی کنید.' % e.code)
    except Exception as e:  # noqa: BLE001
        raise ValueError('اتصال به گیت‌هاب ناموفق بود: %s' % str(e)[:120])
    files = r.get('files') or {}
    if g['filename'] in files:
        f = files[g['filename']]
        content = f.get('content')
        if content is None and f.get('raw_url'):
            content = _req_raw(f['raw_url'], g['token'])
        return content or '', r.get('updated_at') or ''
    return '', ''


def _req_raw(url, token):
    headers = {'User-Agent': 'dabirkhane-app'}
    if token:
        headers['Authorization'] = 'Bearer %s' % token
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read().decode('utf-8')


_TIME_RE = None


def _looks_like_time(s):
    """«۱۰:۳۰» یا «10:30» یا «۱۰٫۳۰» → زمان (ماده ۱۳ اصلاحات ۷٫۹)"""
    import re
    t = en(str(s or '')).strip().replace('٫', ':').replace('/', ':')
    return bool(re.match(r'^\d{1,2}[:.]\d{2}$', t))


def _norm_time(s):
    import re
    t = en(str(s or '')).strip().replace('٫', ':').replace('/', ':')
    m = re.match(r'^(\d{1,2})[:.](\d{2})$', t)
    if not m:
        return ''
    return fa('%s:%s' % (int(m.group(1)), m.group(2)))


def parse(content):
    """سطرهای فایل → [{'date','title','time','note'}]؛ سطرهای خالی/توضیح (#) نادیده.
    فرمت سطر (ماده ۱۳ اصلاحات ۷٫۹):
      تاریخ | عنوان | ساعت | توضیح   یا   تاریخ | عنوان | توضیح   یا   تاریخ | عنوان"""
    out = []
    content = (content or '').strip()
    if not content:
        return out
    if content[0] in '[{':
        try:
            data = json.loads(content)
            rows = data if isinstance(data, list) else [data]
            for x in rows:
                if isinstance(x, dict) and str(x.get('title') or '').strip():
                    out.append({'date': str(x.get('date') or '').strip(), 'title': str(x.get('title') or '').strip(),
                                'time': str(x.get('time') or '').strip(), 'note': str(x.get('note') or '').strip()})
            return out
        except ValueError:
            pass
    for ln in content.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith('#'):
            continue
        parts = [p.strip() for p in ln.split('|')]
        if len(parts) == 1:
            out.append({'date': '', 'title': parts[0], 'time': '', 'note': ''})
            continue
        row = {'date': parts[0], 'title': parts[1], 'time': '', 'note': ''}
        rest = parts[2:]
        if rest and _looks_like_time(rest[0]):
            row['time'] = _norm_time(rest[0])
            rest = rest[1:]
        row['note'] = rest[0] if rest else ''
        out.append(row)
    return out


def apply_to_todo(db, rows):
    """سطرها را به «برنامه‌ها» (TD) اضافه می‌کند؛ تعداد موارد تازه را برمی‌گرداند.
    ماده ۱۳ اصلاحات ۷٫۹: نوع هر یادآور «یادآور» و وضعیت «در انتظار» ثابت است
    (بدون تنظیم از سوی کاربر) و ساعت درخواستی هم روی برنامه می‌نشیند."""
    from .ids import new_id
    from .jalali import today
    from . import todo as TD
    if not rows:
        return 0
    td = db.setdefault('TD', [])
    have = {(str(x.get('date') or ''), str(x.get('title') or '')) for x in td}
    n = 0
    for r in rows:
        key = (r.get('date') or today(), r['title'])
        if key in have:
            continue
        td.append({'id': new_id(), 'date': key[0], 'title': r['title'], 'note': r.get('note') or '',
                   'time': str(r.get('time') or ''), 'type': 'یادآور', 'status': TD.OPEN, 'by': 'یادآور ابری', 'done': ''})
        have.add(key)
        n += 1
    return n


EMPTY_MARKER = '# — خالی — یادآور تازه‌ای در این فایل نیست (ماده ۱۳ اصلاحات ۷٫۹)'


def clear_file(db, transport=None):
    """حذف متن یادآور از فایل روی گیت‌هاب (پس از اعمال) — PATCH.
    ماده ۱۳ اصلاحات ۷٫۹: گیت‌هاب برای «محتوای خالی» خطای 422 می‌دهد؛ در نتیجه دکمهٔ
    «خالی کردن کل فایل» و گزینهٔ مشابه اپ موبایل هر دو خطا می‌دادند. حالا یک سطر توضیح
    (کامنت) جای متن گذاشته می‌شود که هنگام خواندن نادیده گرفته می‌شود (parse با # شروع می‌کند)."""
    g = cfg_gist(db)
    if not g['gist_id']:
        raise ValueError('شناسه Gist تنظیم نشده است.')
    do = transport or _req
    try:
        do(GIST_API % g['gist_id'], g['token'] or None, method='PATCH',
           data={'files': {g['filename']: {'content': EMPTY_MARKER}}})
        return True
    except urllib.error.HTTPError as e:
        raise ValueError('خالی‌کردن فایل روی گیت‌هاب ناموفق بود (%s).' % e.code)


def sync(db, transport=None):
    """دریافت + اعمال + خالی‌کردن فایل. خروجی: (تعداد برنامه‌های تازه، متن خطا یا '').
    فایلی که فقط «مارکر خالی» (سطر کامنت) دارد، خالی در نظر گرفته می‌شود (ماده ۱۳)."""
    try:
        content, _updated = fetch(db, transport=transport)
    except ValueError as e:
        return 0, str(e)
    rows = parse(content)
    if not rows:
        stripped = content.strip()
        return 0, '' if (not stripped or stripped.startswith('#')) else 'فایل خوانده شد اما سطر معتبری نداشت.'
    n = apply_to_todo(db, rows)
    try:
        clear_file(db, transport=transport)
    except ValueError as e:
        return n, str(e)
    return n, ''
