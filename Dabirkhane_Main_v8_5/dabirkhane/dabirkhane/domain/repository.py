"""دسترسی به db برای یک کاربر واردشده (جایگزین fetch/PUT در نسخه وب)."""
from ..constants import CLERK_DENIED_TABS
from ..store import filter_for
from . import audit
from .dbmodel import fix_db, find


def tab_allowed(role, tab, perms=None):
    """بخش‌های مجاز هر کاربر (مشترک بین رابط Qt و نسخه‌ی وب).
    perms: فهرست بخش‌های مجاز برای کاربر دهیاری (دسترسی سفارشی)؛ None یعنی طبق نقش."""
    if role == 'dehyar':
        return True
    if tab == 'users':
        return False
    if role == 'clerk' and perms is not None:
        if tab == 'personnel':
            # بازخورد ۴ (نسخه ۸٫۵): هاب پرسنل با هر یک از کلیدهای پرسنل / حضور و غیاب / حقوق باز می‌شود؛
            # سربرگ‌های داخل هاب جداگانه کنترل می‌شوند (حضور و غیاب بدون حقوق و مزایا).
            return bool({'personnel', 'attendance', 'payroll'} & set(perms))
        return tab == 'dash' or tab in perms
    if role == 'council':
        return tab in ('council', 'resolutions')
    return tab not in CLERK_DENIED_TABS


class Repo:
    def __init__(self, user, store=None):
        self.user = user
        if store is None:
            from ..state import store as default_store
            store = default_store
        self.store = store
        self.rev = 0
        self.db = None
        self._shadow = None

    # --- همگام‌سازی
    def load(self):
        db, rev = self.store.get()
        self.rev = rev
        self.db, changed = fix_db(filter_for(self.user['role'], db, self.user.get('perms')) if db is not None else None)
        if db is None or changed:
            self.save()
        self._shadow = audit.snapshot(self.db)
        return self.db

    def pull(self):
        """آخرین تغییرات سایر کاربران را می‌گیرد (اگر عوض شده باشد)."""
        changed = getattr(self.store, 'get_if_changed', None)
        db, rev = changed(self.rev) if changed else self.store.get()
        if db is not None and rev != self.rev:
            self.rev = rev
            self.db, changed = fix_db(filter_for(self.user['role'], db, self.user.get('perms')))
            if changed:
                self.save()
            self._shadow = audit.snapshot(self.db)
        return self.db

    def save(self):
        # بهینه‌سازی سرعت (بازخورد ۲ نسخه ۸٫۵): snapshot از log بازاستفاده می‌شود — یک پاس کامل
        # هش روی کل رکوردها به‌جای دو پاس (پاس دوم فقط پس از ادغام چندکاربره لازم است)؛
        # فهرست‌های تغییرکرده هم به Store داده می‌شود تا فقط سطرهای واقعاً تغییرکرده نوشته شود.
        _n, new_shadow, dirty = audit.log(self.db, self._shadow, self.user)
        import inspect as _inspect
        try:
            has_dirty = 'dirty' in _inspect.signature(type(self.store).put_role).parameters
        except (TypeError, ValueError):
            has_dirty = False
        if has_dirty:
            rev, merged = self.store.put_role(self.user['role'], self.rev, self.db, self.user.get('perms'), dirty=dirty)
        else:                      # فروشگاه راه‌دور (نسخه وب) بدون پارامتر dirty
            rev, merged = self.store.put_role(self.user['role'], self.rev, self.db, self.user.get('perms'))
        self.rev = rev
        if merged is not None:
            self.db, _ = fix_db(filter_for(self.user['role'], merged, self.user.get('perms')))
            self._shadow = audit.snapshot(self.db)
        elif new_shadow is not None:
            self._shadow = new_shadow
        else:
            self._shadow = audit.snapshot(self.db)

    # --- میانبرها
    @property
    def cfg(self):
        return self.db['cfg']

    def find(self, key, id_):
        return find(self.db.get(key), id_)

    def allowed(self, tab):
        return tab_allowed(self.user['role'], tab, self.user.get('perms'))
