"""لاگ سبک برنامه (اصلاح SE-4): ثبت رویدادهای مهم و خطاهای بی‌صدای بلوک‌های try/except.

فایل لاگ: data/logs/app.log (JSONL — هر خط یک رویداد) + نگه‌داشتن ۵۰۰ رویداد آخر در db برای نمایش داشبوردی.
استفاده: log.event(db, kind, text) برای رویدادهای مهم؛ log.except_(db, where, exc) در بلوک‌های بی‌صدا.
"""
import json
import os
import traceback
from datetime import datetime

from ..config import DATA

LOG_DIR = os.path.join(DATA, 'logs')
LOG_FILE = os.path.join(LOG_DIR, 'app.log')
MAX_IN_DB = 300


def _write(kind, where, text, detail=''):
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        row = {'ts': datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'kind': kind, 'where': where, 'text': str(text)[:400]}
        if detail:
            row['detail'] = str(detail)[:1200]
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
        return row
    except OSError:
        return None


def event(db, kind, text, where='', detail=''):
    """ثبت رویداد: kind یکی از info/warn/error/security. در db هم (تا ۳۰۰ مورد آخر) نگه داشته می‌شود."""
    row = _write(kind, where, text, detail)
    try:
        if isinstance(db, dict):
            lst = db.setdefault('LOG', [])
            if row:
                lst.append(row)
            if len(db.get('LOG') or []) > MAX_IN_DB:
                del db['LOG'][:-MAX_IN_DB]
    except Exception:  # noqa: BLE001
        pass
    return row


def except_(db, where, exc=None, level='error'):
    """ثبت خطای بلوک‌های بی‌صدا؛ متن کامل استک هم در فایل می‌رود."""
    detail = traceback.format_exc(limit=4) if exc is None else str(exc)
    return event(db, level, ('خطای بی‌صدا در %s: %s' % (where, str(exc)[:200] if exc else '')), where=where, detail=detail)


def recent(db, n=40):
    return list(reversed((db.get('LOG') or [])[-n:]))
