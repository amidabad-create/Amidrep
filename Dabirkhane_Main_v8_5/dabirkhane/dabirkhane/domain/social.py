"""انتشار پیام در فضای مجازی (ماده ۲۰ اصلاحات نسخه‌ی ۷٫۸ + ۱۵ و ۸ و ۱۲ اصلاحات ۸٫۰).

ارسال هم‌زمانِ متن و تصویر به پیام‌رسان‌های تلگرام، ایتا، روبیکا و بله از طریق ربات‌ها.

اصلاحات ۸٫۰ بر اساس فهرست جدید کاربر و «کدهای نمونه‌ی پیوست»:
* ایتا: ارسال تصویر با مسیر رسمی eitaayar.ir/api/{TOKEN}/sendFile (فایل چندبخشی + caption) —
  همان کد نمونه‌ی پیوست؛ متن با sendMessage.
* تلگرام: **فهرست پروکسی‌های MTProto** (لینک t.me/proxy?server=..&port=..&secret=..) در تنظیمات؛
  هر پروکسی با «آزمون اتصال» سبز (سالم) یا قرمز (قطع) می‌شود؛ ارسال به ترتیب از سالم‌ها با
  Telethon (API ID/Hash + توکن ربات) انجام می‌شود؛ بدون نتیجه، مسیر جایگزین (API ربات با پروکسی
  HTTP/SOCKS تنظیمی و بعد مسیر مستقیم) امتحان می‌شود.
* روبیکا: الگوی رسمی botapi.rubika.ir/v3/{TOKEN}/sendMessage (ماده ۱۵ اصلاحات ۷٫۹).
* ارسال با urllib (بدون وابستگی اجباری)؛ Telethon فقط برای پروکسی MTProto لازم است و اگر نصب
  نباشد پیام روشن می‌دهد. همه‌ی مسیرها در آزمون با _post تزریقی قابل شبیه‌سازی‌اند.
"""
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request

CHANNELS = [
    ('telegram', 'تلگرام'),
    ('eitaa', 'ایتا'),
    ('rubika', 'روبیکا'),
    ('bale', 'بله'),
]
TIMEOUT = 30
PROXY_MODES = ('off', 'telegram', 'all')
# ارسال زنجیره‌ای به اهالی و دفترچه‌ی مقاصد به درخواست کاربر کامل حذف شد (نسخه ۸٫۲ — مورد ۲)؛
# مقادیر ذخیره‌شده‌ی قدیمی هم هنگام بارگذاری تنظیمات پاک می‌شود.


def cfg_social(db):
    c = dict((db.get('cfg') or {}).get('social') or {})
    if 'dm_registry' in c:               # پاک‌سازی مقدار زنجیره‌ی حذف‌شده از تنظیمات
        c.pop('dm_registry', None)
        try:
            (db.setdefault('cfg', {}).get('social') or {}).pop('dm_registry', None)
        except Exception:
            pass
    proxies = c.get('tg_proxies') if isinstance(c.get('tg_proxies'), list) else []
    return {'tokens': dict(c.get('tokens') or {}),
            'chat_ids': dict(c.get('chat_ids') or {}),
            'channels': list(c.get('channels') or []),
            'proxy': dict(c.get('proxy') or {'mode': 'off', 'url': ''}),
            'tg_proxies': [dict(x) for x in proxies],
            'tg_api_id': str(c.get('tg_api_id') or '').strip(),
            'tg_api_hash': str(c.get('tg_api_hash') or '').strip()}


def save_cfg(db, data):
    proxy = dict(data.get('proxy') or {})
    db.setdefault('cfg', {})['social'] = {
        'tokens': dict(data.get('tokens') or {}),
        'chat_ids': dict(data.get('chat_ids') or {}),
        'channels': [x for x in (data.get('channels') or []) if x],
        'proxy': {'mode': proxy.get('mode') if proxy.get('mode') in PROXY_MODES else 'off',
                  'url': str(proxy.get('url') or '').strip()},
        'tg_proxies': [dict(x) for x in (data.get('tg_proxies') or [])],
        'tg_api_id': str(data.get('tg_api_id') or '').strip(),
        'tg_api_hash': str(data.get('tg_api_hash') or '').strip(),
    }


def _api(kind, token):
    """نشانی پایه‌ی API هر پیام‌رسان — مطابق راهنمای پیوست (ماده ۱۵ اصلاحات ۷٫۹)."""
    token = str(token or '').strip()
    if kind == 'telegram':
        return 'https://api.telegram.org/bot%s' % token
    if kind == 'eitaa':
        return 'https://eitaayar.ir/api/%s' % token
    if kind == 'rubika':
        return 'https://botapi.rubika.ir/v3/%s' % token
    if kind == 'bale':
        return 'https://tapi.bale.ai/bot%s' % token
    raise ValueError(kind)


# ------------------------------------------------------------------ پروکسی (تلگرام در ایران)
def _proxy_for(db, kind):
    """نشانی پروکسی برای این سرویس یا ''؛ بر اساس حالت انتخابی در تنظیمات."""
    p = cfg_social(db)['proxy']
    mode, url = str(p.get('mode') or 'off'), str(p.get('url') or '').strip()
    if mode == 'off' or not url:
        return ''
    if mode == 'telegram' and kind != 'telegram':
        return ''
    return url


def _opener(proxy_url):
    """urllib opener با پروکسی HTTP/SOCKS5 (SOCKS5 نیازمند PySocks نصب‌شده است)."""
    if not proxy_url:
        return None
    scheme = urllib.parse.urlparse(proxy_url).scheme.lower()
    if scheme.startswith('socks'):
        try:
            import socks  # noqa: F401  (PySocks)
        except ImportError:
            raise RuntimeError('برای پروکسی SOCKS باید ماژول PySocks نصب باشد '
                               '(pip install pysocks) یا از پروکسی HTTP استفاده کنید.')
        import socket as _socket
        import socks
        pr = urllib.parse.urlparse(proxy_url)
        socks.set_default_proxy(socks.SOCKS5 if scheme == 'socks5' else socks.SOCKS4,
                                pr.hostname or '', pr.port or 1080,
                                username=pr.username or None, password=pr.password or None)
        _socket.socket = socks.socksocket     # فقط برای همین فراخوانی بازمی‌گردد (نهایی در finally)
    return urllib.request.build_opener(
        urllib.request.ProxyHandler({'http': proxy_url, 'https': proxy_url}))


def post_json(url, data, files=None, file_field='photo', _post=None, proxy_url=''):
    """POST به API ربات؛ _post برای آزمون تزریقی است. پاسخ JSON دیکشنری.
    file_field: نام فیلد فایل در درخواست چندبخشی (اصلاح SM-1: ایتا = file، بقیه = photo)."""
    if _post is not None:
        return _post(url, data, files)
    opener = _opener(proxy_url) if not (proxy_url or '').lower().startswith('socks') else None
    sock_patched, _orig = False, None
    try:
        if (proxy_url or '').lower().startswith('socks'):
            # PySocks: جایگزینی موقت سوکت فقط برای همین درخواست
            import socket as _socket
            import socks as _socks
            pr = urllib.parse.urlparse(proxy_url)
            scheme = pr.scheme.lower()
            _socks.set_default_proxy(_socks.SOCKS5 if scheme == 'socks5' else _socks.SOCKS4,
                                     pr.hostname or '', pr.port or 1080,
                                     username=pr.username or None, password=pr.password or None)
            _orig = _socket.socket
            _socket.socket = _socks.socksocket
            sock_patched = True
        if files:
            boundary = '----DabirkhaneBoundary%s' % os.urandom(8).hex()
            body = []
            for k, v in (data or {}).items():
                body.append('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n' % (boundary, k, v))
            fname, fdata = files
            body.append('--%s\r\nContent-Disposition: form-data; name="%s"; filename="%s"\r\n'
                        'Content-Type: image/jpeg\r\n\r\n' % (boundary, file_field, fname))
            body_bytes = ''.join(body).encode('utf-8') + bytes(fdata) + ('\r\n--%s--\r\n' % boundary).encode('utf-8')
            headers = {'Content-Type': 'multipart/form-data; boundary=%s' % boundary}
        else:
            # ماده ۱۵ اصلاحات ۷٫۹: ارسال متن با بدنه‌ی JSON — همان روش موفق راهنمای پیوست
            body_bytes = json.dumps(data, ensure_ascii=False).encode('utf-8')
            headers = {'Content-Type': 'application/json'}
        req = urllib.request.Request(url, data=body_bytes, method='POST', headers=headers)
        f = opener.open(req, timeout=TIMEOUT) if opener else urllib.request.urlopen(req, timeout=TIMEOUT)
        with f:
            return json.loads(f.read().decode('utf-8') or '{}')
    finally:
        if sock_patched and _orig is not None:
            import socket as _socket
            _socket.socket = _orig


def _explain(kind, r):
    """تفسیر پاسخ هر سرویس بر اساس مستندات (ماده ۱۵ اصلاحات ۷٫۹). خروجی: (ok, پیام).
    اصلاح SM-3: برای ایتا دیگر «موفقیت خوش‌بینانه» نداریم؛ فقط نشانه‌های صریح موفقیت
    (status OK یا ok:true یا presence of message id) موفق حساب می‌شود."""
    if not isinstance(r, dict):
        return False, str(r)[:160]
    txt = json.dumps(r, ensure_ascii=False)
    if kind == 'rubika':
        st = str(r.get('status') or '').upper()
        if st == 'OK':
            return True, 'ارسال شد.'
        return False, 'روبیکا: %s' % (str(r.get('message') or r.get('status') or txt)[:140])
    if r.get('ok') is True:
        return True, 'ارسال شد.'
    if r.get('ok') is False:
        return False, '%s' % (str(r.get('description') or txt)[:150])
    if kind == 'eitaa':
        # اصلاح SM-3: فقط پاسخ صریحاً موفق پذیرفته می‌شود
        if str(r.get('status') or '').upper() == 'OK' or r.get('ok') is True or r.get('message_id'):
            return True, 'ارسال شد.'
        bad = ('error' in txt.lower()) or ('false' in txt.lower())
        if bad:
            return False, ('ایتا: %s' % txt[:140])
        # پاسخ شناخته‌نشده و بدون خطای صریح: محتاطانه ناموفق گزارش می‌شود تا پیام گم نشود
        return False, 'ایتا: پاسخ نامشخص — وضعیت ارسال تأیید نشد (%s)' % txt[:100]
    # بقیه سرویس‌ها: اگر هیچ نشانه‌ی موفقیت نیست، ناموفق گزارش می‌شود
    return False, txt[:150]


def send(db, kind, text, image_bytes=None, image_name='image.jpg', chat_id='', _post=None):
    """ارسال متن (+ تصویر) به یک پیام‌رسان. خروجی: (ok، پیام نتیجه).
    ماده ۸ اصلاحات ۸٫۰: ایتا تصویر را با sendFile رسمی می‌فرستد؛ تلگرام در صورت تنظیم
    پروکسی‌های MTProto از مسیر Telethon استفاده می‌کند."""
    cfg = cfg_social(db)
    token = str(cfg['tokens'].get(kind) or '').strip()
    if not token:
        return False, 'توکن ربات تنظیم نشده است (تنظیمات ← پیام‌رسان‌ها).'
    base = _api(kind, token)
    chat = str(chat_id or cfg['chat_ids'].get(kind) or '').strip()
    if not chat:
        return False, 'شناسه کانال تنظیم نشده است (تنظیمات ← پیام‌رسان‌ها).'
    proxy_url = _proxy_for(db, kind)
    note = ''
    try:
        if kind == 'telegram' and image_bytes and _telegram_mtproto_available(cfg):
            ok, msg = telegram_send_mtproto(db, text, image_bytes, image_name, chat)
            if ok:
                return True, msg
            note = ' (پروکسی‌های MTProto ناموفق: %s)' % msg
        if kind == 'eitaa' and image_bytes:
            # ماده ۸ اصلاحات ۸٫۰ + اصلاح SM-1: مسیر رسمی ایتا برای فایل — فیلد فایل «file» است
            # (نه «photo»)؛ نام فیلد نادرست باعث می‌شد تصویر در ایتا ارسال نشود.
            r = post_json(base + '/sendFile',
                          {'chat_id': chat, 'caption': (text or '')[:1000]},
                          files=(image_name or 'image.jpg', image_bytes), file_field='file', _post=_post, proxy_url=proxy_url)
            ok, msg = _explain(kind, r)
            if not ok:
                # اگر sendFile پذیرفته نشد، حداقل متن برسد
                r2 = post_json(base + '/sendMessage', {'chat_id': chat, 'text': text or ''}, _post=_post, proxy_url=proxy_url)
                ok2, msg2 = _explain(kind, r2)
                return ok2, (msg2 + ' — ارسال تصویر ناموفق بود: %s' % msg) if ok2 else ('ارسال ناموفق: %s / %s' % (msg, msg2))
            return ok, msg + ' (تصویر + متن با sendFile ایتا)'
        if image_bytes and kind in ('telegram', 'bale'):
            r = post_json(base + '/sendPhoto',
                          {'chat_id': chat, 'caption': (text or '')[:1000]},
                          files=(image_name or 'image.jpg', image_bytes), _post=_post, proxy_url=proxy_url)
        elif image_bytes:
            # روبیکا: مسیر رسمی ارسال فایل ربات وجود ندارد؛ فقط متن ارسال می‌شود
            note = ' (تصویر در این پیام‌رسان ارسال نشد؛ فقط متن)'
            r = post_json(base + '/sendMessage', {'chat_id': chat, 'text': text or ''}, _post=_post, proxy_url=proxy_url)
        else:
            r = post_json(base + '/sendMessage', {'chat_id': chat, 'text': text or ''}, _post=_post, proxy_url=proxy_url)
        ok, msg = _explain(kind, r)
        return ok, msg + note
    except urllib.error.HTTPError as e:
        body = ''
        try:
            body = e.read().decode('utf-8', 'ignore')[:140]
        except Exception:
            pass
        if e.code == 404:
            return False, 'خطای 404 — نشانی API یا شناسه مقصد اشتباه است (%s) %s' % (e.code, body)
        return False, 'خطای سرویس (%s) %s' % (e.code, body)
    except Exception as e:  # noqa: BLE001
        return False, str(e)[:160]


def send_all(db, text, image_bytes=None, image_name='image.jpg', kinds=None, chat_id='', _post=None, progress=None):
    """ارسال هم‌زمان به چند پیام‌رسان — پشت سر هم با تاخیر کوتاه (اصلاح SM-3: مدیریت نرخ) و
    یک تلاش مجدد برای هر کانال. خروجی: {کلید: (ok, پیام)}. progress(kind_i, total) اختیاری."""
    import time as _time
    out = {}
    todo = [k for k, _label in CHANNELS if not kinds or k in kinds]
    for i, k in enumerate(todo):
        if progress:
            progress(i + 1, len(todo))
        ok, msg = send(db, k, text, image_bytes=image_bytes, image_name=image_name, chat_id=chat_id, _post=_post)
        if not ok:
            _time.sleep(1.2)                 # تاخیر کوتاه قبل از تلاش مجدد (مدیریت نرخ)
            ok, msg = send(db, k, text, image_bytes=image_bytes, image_name=image_name, chat_id=chat_id, _post=_post)
        out[k] = (ok, msg)
        if i < len(todo) - 1:
            _time.sleep(0.6)                 # فاصله بین کانال‌ها
    return out


def save_history(db, text, results, image_name='', audience='', user=None):
    """ثبت سابقه انتشار (اصلاح SM-7): هر ارسال یک رکورد SH با نتیجه هر کانال."""
    from . import jalali as J
    from .ids import new_id
    from .textutil import fa
    rec = {'id': new_id(), 'date': J.today(), 'time': _now_hm(), 'text': str(text or '')[:2000],
           'image': str(image_name or ''), 'audience': str(audience or ''), 'by': (user or {}).get('name', '') if isinstance(user, dict) else str(user or ''),
           'results': [{'channel': k, 'ok': bool(ok), 'msg': str(m)[:200]} for k, (ok, m) in (results or {}).items()]}
    db.setdefault('SH', []).append(rec)
    return rec


def _now_hm():
    import datetime as _dt
    return _dt.datetime.now().strftime('%H:%M')


def history_rows(db, n=60):
    """سطرهای سابقه انتشار برای نمایش (جدیدترین اول)."""
    rows = list(db.get('SH') or [])[-n:]
    rows.reverse()
    out = []
    for r in rows:
        ok = [x['channel'] for x in r.get('results') or [] if x.get('ok')]
        fail = [x['channel'] for x in r.get('results') or [] if not x.get('ok')]
        lbl = dict(CHANNELS)
        out.append({'id': r.get('id'), 'date': r.get('date'), 'time': r.get('time'),
                    'text': (r.get('text') or '')[:80], 'audience': r.get('audience') or '',
                    'ok': '، '.join(lbl.get(k, k) for k in ok) or '—',
                    'fail': '، '.join(lbl.get(k, k) for k in fail) or '—', 'by': r.get('by') or ''})
    return out


# ------------------------------------------------------------------ پروکسی‌های MTProto تلگرام (ماده ۸ اصلاحات ۸٫۰)
def parse_proxy_link(link):
    """تفسیر لینک پروکسی تلگرام از هر شکل رایج:
    * https://t.me/proxy?server=..&port=..&secret=.. (یا tg://proxy?...)
    * رشته‌ی خام server:port:secret یا server,port,secret یا با فاصله
    خروجی {'server','port','secret'} یا None."""
    t = str(link or '').strip()
    if not t:
        return None
    m = re.search(r'[?&]server=([^&\s]+)', t)
    if m:
        server = m.group(1)
        mp = re.search(r'[?&]port=(\d+)', t)
        ms = re.search(r'[?&]secret=([^&\s]+)', t)
        if mp and ms:
            return {'server': server, 'port': int(mp.group(1)), 'secret': ms.group(1).strip()}
        return None
    parts = re.split(r'[:,\s]+', t)
    parts = [p for p in parts if p]
    if len(parts) >= 3 and parts[1].isdigit():
        return {'server': parts[0], 'port': int(parts[1]), 'secret': parts[2]}
    return None


def save_proxies(db, links):
    """ثبت/به‌روزرسانی فهرست پروکسی‌ها؛ لینک تکراری دوباره اضافه نمی‌شود. تعداد افزوده‌شده."""
    cfg = cfg_social(db)
    have = {str(x.get('raw') or '') for x in cfg['tg_proxies']}
    n = 0
    for raw in links or []:
        raw = str(raw or '').strip()
        if not raw or raw in have:
            continue
        p = parse_proxy_link(raw)
        if not p:
            continue
        p.update({'raw': raw, 'state': '', 'checked': ''})
        cfg['tg_proxies'].append(p)
        have.add(raw)
        n += 1
    cfg2 = dict(cfg)
    cfg2['proxy'] = cfg['proxy']
    save_cfg(db, cfg2)
    return n


def remove_proxy(db, raw):
    cfg = cfg_social(db)
    cfg['tg_proxies'] = [x for x in cfg['tg_proxies'] if str(x.get('raw') or '') != str(raw or '')]
    save_cfg(db, cfg)


def set_proxy_state(db, raw, ok):
    """رنگ وضعیت پروکسی: سبز (ok=True) یا قرمز (ok=False) — ماده ۸ اصلاحات ۸٫۰."""
    from .jalali import today
    cfg = cfg_social(db)
    for x in cfg['tg_proxies']:
        if str(x.get('raw') or '') == str(raw or ''):
            x['state'] = 'ok' if ok else 'fail'
            x['checked'] = today()
    save_cfg(db, cfg)


def _telegram_mtproto_available(cfg=None):
    try:
        import telethon  # noqa: F401
        return True
    except ImportError:
        return False


def telegram_send_mtproto(db, text, image_bytes=None, image_name='image.jpg', chat=''):
    """ارسال به تلگرام از طریق پروکسی‌های MTProto فهرست‌شده (با Telethon — کد نمونه‌ی پیوست کاربر).
    هر پروکسیِ ناموفق قرمز و موفق سبز می‌شود. خروجی (ok، پیام)."""
    cfg = cfg_social(db)
    proxies = [x for x in cfg['tg_proxies'] if parse_proxy_link(x.get('raw') or '')]
    if not proxies:
        return False, 'پروکسی‌ای در فهرست نیست.'
    if not _telegram_mtproto_available(cfg):
        return False, 'ماژول Telethon نصب نیست (pip install telethon) — ارسال با API ربات انجام شد.'
    api_id, api_hash = str(cfg.get('tg_api_id') or '').strip(), str(cfg.get('tg_api_hash') or '').strip()
    token = str(cfg['tokens'].get('telegram') or '').strip()
    if not (api_id and api_hash):
        return False, 'API ID و API Hash تلگرام در تنظیمات ثبت نشده است.'
    if not token:
        return False, 'توکن ربات تلگرام تنظیم نشده است.'
    chat = str(chat or cfg['chat_ids'].get('telegram') or '').strip()
    if not chat:
        return False, 'شناسه کانال تلگرام تنظیم نشده است.'
    errs = []
    # ابتدا پروکسی‌های سبز، بعد بقیه
    order = [x for x in proxies if x.get('state') == 'ok'] + \
            [x for x in proxies if x.get('state') != 'ok']
    from .. import config as _config
    _config.ensure_dirs()
    for x in order:
        p = parse_proxy_link(x.get('raw') or '')
        try:
            _mtproto_send_once(p, api_id, api_hash, token, chat, text, image_bytes, image_name)
            set_proxy_state(db, x.get('raw'), True)
            return True, 'ارسال شد (پروکسی %s:%s).' % (p['server'], p['port'])
        except Exception as e:  # noqa: BLE001
            set_proxy_state(db, x.get('raw'), False)
            errs.append('%s:%s → %s' % (p['server'], p['port'], str(e)[:60]))
    return False, '؛ '.join(errs[:4])


def _mtproto_send_once(proxy, api_id, api_hash, bot_token, chat, text, image_bytes, image_name):
    """یک تلاش ارسال با Telethon و پروکسی MTProto (ConnectionTcpMTProxyRandomizedIntermediate)."""
    import asyncio
    import io
    try:
        from telethon import TelegramClient, connection
    except ImportError:
        raise RuntimeError('Telethon نصب نیست')
    session_path = os.path.join(_data_dir(), 'tg_bot_session')

    async def _run():
        client = TelegramClient(session_path, int(api_id), api_hash,
                                connection=connection.ConnectionTcpMTProxyRandomizedIntermediate,
                                proxy=(proxy['server'], int(proxy['port']), proxy['secret']),
                                connection_retries=2, auto_reconnect=False, timeout=25)
        try:
            await client.start(bot_token=bot_token)
            if image_bytes:
                await client.send_file(chat, io.BytesIO(image_bytes), caption=(text or '')[:1000],
                                       file_name=image_name or 'image.jpg', force_document=False)
            else:
                await client.send_message(chat, text or '')
        finally:
            if client.is_connected():
                await client.disconnect()
    asyncio.run(_run())


def _data_dir():
    from .. import config as _config
    return _config.DATA


def test_proxy(db, raw):
    """آزمون اتصال یک پروکسی MTProto (فقط اتصال، بدون ارسال). True = سبز."""
    cfg = cfg_social(db)
    api_id, api_hash = str(cfg.get('tg_api_id') or '').strip(), str(cfg.get('tg_api_hash') or '').strip()
    p = parse_proxy_link(raw)
    if not p:
        set_proxy_state(db, raw, False)
        return False, 'لینک پروکسی قابل تفسیر نیست (server، port و secret لازم است).'
    if not (api_id and api_hash):
        return False, 'برای آزمون پروکسی، API ID و API Hash تلگرام در تنظیمات لازم است.'
    if not _telegram_mtproto_available(cfg):
        return False, 'ماژول Telethon نصب نیست (pip install telethon).'
    import asyncio
    try:
        from telethon import TelegramClient, connection
    except ImportError:
        return False, 'ماژول Telethon نصب نیست.'
    session_path = os.path.join(_data_dir(), 'tg_probe_session')

    async def _run():
        client = TelegramClient(session_path, int(api_id), api_hash,
                                connection=connection.ConnectionTcpMTProxyRandomizedIntermediate,
                                proxy=(p['server'], int(p['port']), p['secret']),
                                connection_retries=1, auto_reconnect=False, timeout=20)
        try:
            await client.connect()
            if not client.is_connected():
                raise RuntimeError('اتصال برقرار نشد')
        finally:
            if client.is_connected():
                await client.disconnect()
    try:
        asyncio.run(_run())
        set_proxy_state(db, raw, True)
        return True, 'اتصال برقرار است (سبز).'
    except Exception as e:  # noqa: BLE001
        set_proxy_state(db, raw, False)
        return False, 'اتصال ناموفق: %s' % str(e)[:120]
