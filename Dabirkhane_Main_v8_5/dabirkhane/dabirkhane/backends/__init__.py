"""لایه‌ی دسترسی به داده: رابط Qt فقط با backend فعلی حرف می‌زند.

  LocalBackend  : مستقیم با دیتابیس و فایل‌های همین رایانه
  RemoteBackend : از طریق HTTP با سرور (python main.py server)
"""
from .base import BackendError

_current = None


def use(backend):
    global _current
    _current = backend


def current():
    global _current
    if _current is None:
        from .local import LocalBackend
        _current = LocalBackend()
    return _current


def normalize_url(text):
    """«192.168.1.5:8080» → «http://192.168.1.5:8080»؛ متن خالی یعنی کار محلی."""
    t = (text or '').strip().rstrip('/')
    if not t:
        return ''
    if not t.lower().startswith(('http://', 'https://')):
        t = 'http://' + t
    return t


def make_backend(url):
    url = normalize_url(url)
    if url:
        from .remote import RemoteBackend
        return RemoteBackend(url)
    from .local import LocalBackend
    return LocalBackend()


class _FilesProxy:
    """میانبر برای صفحه‌ها: همیشه با backend فعلی کار می‌کند."""

    def save_image(self, data):
        return current().save_image(data)

    def image_path(self, iid):
        return current().image_path(iid)

    def delete_image(self, iid):
        return current().delete_image(iid)

    def save_attachment(self, data, filename):
        return current().save_attachment(data, filename)

    def attachment_path(self, aid):
        return current().attachment_path(aid)

    def delete_attachment(self, aid):
        return current().delete_attachment(aid)

    def add_word_template(self, data, filename, cat):
        return current().add_word_template(data, filename, cat)

    def delete_word_template(self, tid):
        return current().delete_word_template(tid)


files = _FilesProxy()

__all__ = ['BackendError', 'files', 'use', 'current', 'make_backend', 'normalize_url']
