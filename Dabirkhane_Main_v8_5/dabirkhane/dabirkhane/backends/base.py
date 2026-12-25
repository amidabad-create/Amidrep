"""رابط مشترک backend ها."""


class BackendError(Exception):
    """خطای قابل‌نمایش به کاربر (ارتباط با سرور، دسترسی، ورودی نامعتبر)."""

    def __init__(self, message, status=None):
        super().__init__(message)
        self.message, self.status = message, status


class Backend:
    kind = 'base'
    label = ''

    # --- احراز هویت
    def needs_setup(self): raise NotImplementedError
    def login(self, username, password): raise NotImplementedError
    def setup(self, username, name, password): raise NotImplementedError
    def session_user(self, token): raise NotImplementedError
    def new_token(self, user): raise NotImplementedError
    def drop_token(self, token): raise NotImplementedError

    # --- کاربران (فقط دهیار)
    def list_users(self): raise NotImplementedError
    def add_user(self, username, name, role, password, perms=None): raise NotImplementedError
    def update_user(self, uid, name, role, password, username, perms=None): raise NotImplementedError
    def delete_user(self, uid): raise NotImplementedError

    # --- داده
    def make_repo(self, user): raise NotImplementedError

    # --- فایل‌ها
    def save_image(self, data): raise NotImplementedError
    def image_path(self, iid): raise NotImplementedError
    def delete_image(self, iid): raise NotImplementedError
    def add_word_template(self, data, filename, cat): raise NotImplementedError
    def delete_word_template(self, tid): raise NotImplementedError
    def scan(self): raise NotImplementedError
    def save_attachment(self, data, filename): raise NotImplementedError
    def attachment_path(self, aid): raise NotImplementedError
    def delete_attachment(self, aid): raise NotImplementedError

    # --- خروجی و پشتیبان
    def make_docs(self, spec): raise NotImplementedError
    def backup(self): raise NotImplementedError
    def restore(self, data): raise NotImplementedError
