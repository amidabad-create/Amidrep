"""خروجی/ورودی تنظیمات برای انتقال به رایانه‌ی دیگر (کاهش کار تکراری): فقط تنظیمات قابل‌حمل.
شماره‌شمارنده‌ها، تصاویر (امضا/مهر/نقشه)، کلید API و گزارش پیامک عمداً منتقل نمی‌شوند."""
import copy
import json

PORTABLE = ('org', 'sub', 'council', 'head', 'name', 'font', 'fs', 'sz', 'cw', 'ch', 'lh', 'pre', 'village', 'dehestan', 'bakhsh',
            'bakhshSabti', 'shahrestan', 'bakhshdari', 'province', 'bakhshdar', 'pfont', 'pfs', 'members', 'fee', 'payroll',
            'payroll_year', 'grade', 'bank_dehyari', 'bank_council', 'fish_tpl',
            'def_att', 'minutesTpl', 'dts', 'accounts')
SMS_PORTABLE = ('enabled', 'provider', 'sender', 'send_time', 'url', 'method', 'body', 'content_type', 'birthday', 'birthday_text',
                'reminder', 'reminder_text', 'reminder_days')
FORMAT = 'dabirkhane-settings-v1'


def export_settings(cfg):
    out = {k: copy.deepcopy(cfg[k]) for k in PORTABLE if k in cfg}
    sms = cfg.get('sms') or {}
    out['sms'] = {k: sms[k] for k in SMS_PORTABLE if k in sms}
    return {'format': FORMAT, 'settings': out}


def dumps(cfg):
    return json.dumps(export_settings(cfg), ensure_ascii=False, indent=1).encode('utf-8')


def import_settings(cfg, raw):
    """تنظیمات فایل را روی cfg می‌نویسد؛ فهرست کلیدهای تغییرکرده را برمی‌گرداند. ValueError برای فایل نامعتبر."""
    try:
        data = json.loads(raw if isinstance(raw, str) else raw.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        raise ValueError('فایل تنظیمات معتبر نیست.')
    if not isinstance(data, dict) or data.get('format') != FORMAT or not isinstance(data.get('settings'), dict):
        raise ValueError('این فایل، خروجی تنظیمات دبیرخانه نیست.')
    s, changed = data['settings'], []
    for k in PORTABLE:
        if k not in s:
            continue
        if isinstance(cfg.get(k), dict) and isinstance(s[k], dict):
            merged = copy.deepcopy(cfg[k])
            merged.update(s[k])
            new = merged
        else:
            new = s[k]
        if cfg.get(k) != new:
            cfg[k] = new
            changed.append(k)
    sms = s.get('sms')
    if isinstance(sms, dict):
        cur = cfg.setdefault('sms', {})
        for k in SMS_PORTABLE:
            if k in sms and cur.get(k) != sms[k]:
                cur[k] = sms[k]
                changed.append('sms.' + k)
    return changed
