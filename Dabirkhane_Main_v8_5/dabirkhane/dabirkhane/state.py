"""نمونه‌ی مشترک Store برای کل برنامه (هم سرور وب و هم رابط Qt)."""
from .store import Store

from .config import ensure_dirs

ensure_dirs()

store = Store()
FAILS = {}
