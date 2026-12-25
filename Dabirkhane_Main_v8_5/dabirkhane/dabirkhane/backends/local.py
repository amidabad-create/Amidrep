"""کار مستقیم با دیتابیس و پوشه‌ی data همین رایانه."""
import time

from .base import Backend, BackendError


class LocalBackend(Backend):
    kind = 'local'
    label = 'محلی (همین رایانه)'

    def __init__(self):
        from ..state import FAILS, store
        self.store, self._fails = store, FAILS

    # --- احراز هویت
    def needs_setup(self):
        return self.store.users_count() == 0

    def login(self, username, password):
        name = (username or '').strip()
        key = ('local', name)
        now = time.time()
        self._fails[key] = [t for t in self._fails.get(key, []) if now - t < 300]
        if len(self._fails[key]) >= 5:
            raise BackendError('تعداد تلاش‌های ناموفق زیاد است؛ چند دقیقه بعد دوباره امتحان کنید.')
        u = self.store.check_login(name, password or '')
        if not u:
            self._fails[key].append(now)
        return u

    def setup(self, username, name, password):
        uid = self.store.add_user(username, name or username, 'dehyar', password)
        return {'id': uid, 'name': name or username, 'role': 'dehyar', 'username': username}

    def session_user(self, token):
        return self.store.session_user(token) if token else None

    def new_token(self, user):
        return self.store.new_session(user['id'])

    def drop_token(self, token):
        self.store.drop_session(token)

    # --- کاربران
    def list_users(self):
        return self.store.list_users()

    def add_user(self, username, name, role, password, perms=None):
        try:
            self.store.add_user(username, name or username, role, password, perms)
        except Exception as e:
            raise BackendError('ذخیره ممکن نشد (شاید نام کاربری تکراری است): %s' % e)

    def update_user(self, uid, name, role, password, username, perms=None):
        try:
            self.store.update_user(uid, name, role, password, username, perms=perms)
        except Exception as e:
            raise BackendError('ذخیره ممکن نشد (شاید نام کاربری تکراری است): %s' % e)

    def delete_user(self, uid):
        self.store.delete_user(uid)

    # --- داده
    def make_repo(self, user):
        from ..domain.repository import Repo
        return Repo(user, store=self.store)

    # --- فایل‌ها
    def save_image(self, data):
        from ..services import files
        try:
            return files.save_image(data)
        except ValueError as e:
            raise BackendError(str(e))

    def image_path(self, iid):
        from ..services import files
        return files.image_path(iid)

    def delete_image(self, iid):
        from ..services import files
        files.delete_image(iid)

    def save_attachment(self, data, filename):
        from ..services import attachments
        try:
            return attachments.save(data, filename)
        except ValueError as e:
            raise BackendError(str(e))

    def attachment_path(self, aid):
        from ..services import attachments
        return attachments.path(aid)

    def delete_attachment(self, aid):
        from ..services import attachments
        attachments.delete(aid)

    def add_word_template(self, data, filename, cat):
        from ..services import files
        try:
            return files.add_word_template(data, filename, cat)
        except Exception:
            raise BackendError('بارگذاری فایل Word ممکن نشد. فقط فایل docx پشتیبانی می‌شود.')

    def delete_word_template(self, tid):
        from ..services import files
        files.delete_word_template(tid)

    def scan(self):
        from ..services.scanner import scan_to_jpeg
        try:
            return scan_to_jpeg()
        except ValueError as e:
            raise BackendError(str(e))

    # --- خروجی و پشتیبان
    def make_docs(self, spec):
        from ..services.documents import make_docs
        return make_docs(spec)

    def backup(self):
        from ..services.backup import make_backup
        return make_backup()

    def restore(self, data):
        from ..services.backup import restore_backup
        try:
            restore_backup(data)
        except Exception:
            raise BackendError('فایل پشتیبان معتبر نیست.')
