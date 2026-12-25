"""بارگذاری قالب‌ها و مقادیر پیش‌فرض از data/seeds.json.

اگر فایل data/seeds.json در بستهٔ نصب‌شده موجود نباشد یا خراب باشد،
از نسخهٔ داخلی seeds_fallback استفاده می‌شود و فایل JSON دوباره ساخته می‌شود؛
بنابراین برنامه هرگز به‌خاطر نبودِ این فایل متوقف نمی‌شود.
"""
import copy
import json
import os

_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'seeds.json')

_SEEDS = None
try:
    with open(_PATH, encoding='utf-8') as _f:
        _SEEDS = json.load(_f)
except (OSError, ValueError):
    _SEEDS = None

if not isinstance(_SEEDS, dict) or 'default_db' not in _SEEDS:
    try:
        from .seeds_fallback import SEEDS_FALLBACK as _SEEDS
    except Exception:
        _SEEDS = {}
    try:  # خودترمیمی: بازسازی فایل seeds.json از نسخهٔ داخلی
        os.makedirs(os.path.dirname(_PATH), exist_ok=True)
        with open(_PATH, 'w', encoding='utf-8') as _f:
            json.dump(_SEEDS, _f, ensure_ascii=False, indent=1)
    except OSError:
        pass

OPT = _SEEDS.get('OPT', {})
REQ = _SEEDS.get('REQ', [])
ROLES = _SEEDS.get('ROLES', {})


def letter_templates():
    return copy.deepcopy(_SEEDS['letter_templates'])


def permit_templates():
    return copy.deepcopy(_SEEDS['permit_templates'])


def fee_default():
    return copy.deepcopy(_SEEDS['fee_default'])


def default_db():
    return copy.deepcopy(_SEEDS['default_db'])
