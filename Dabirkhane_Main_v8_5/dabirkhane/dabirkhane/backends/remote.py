"""اتصال به سرور HTTP (python main.py server) فقط با کتابخانه‌ی استاندارد."""
import hashlib
import json
import os
import socket
import tempfile
import urllib.error
import urllib.request
from urllib.parse import quote, unquote, urlparse

from .base import Backend, BackendError


class ApiClient:
    def __init__(self, base_url, timeout=30):
        self.base = base_url.rstrip('/')
        self.timeout = timeout
        self.token = ''

    def request(self, method, path, body=None, timeout=None):
        """(بایت‌های پاسخ، هدرها). body می‌تواند bytes (خام) یا شیء JSON باشد."""
        data, ctype = None, None
        if isinstance(body, (bytes, bytearray)):
            data, ctype = bytes(body), 'application/octet-stream'
        elif body is not None:
            data, ctype = json.dumps(body, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8'
        req = urllib.request.Request(self.base + path, data=data, method=method)
        if ctype:
            req.add_header('Content-Type', ctype)
        if self.token:
            req.add_header('Cookie', 'dsid=' + self.token)
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout) as resp:
                return resp.read(), resp.headers
        except urllib.error.HTTPError as e:
            text = e.read().decode('utf-8', 'replace').strip()
            if e.code == 401 and path != '/api/login':
                msg = 'نشست شما در سرور منقضی شده است؛ از برنامه خارج شوید و دوباره وارد شوید.'
            elif e.code == 403:
                msg = 'شما به این بخش دسترسی ندارید.'
            elif e.code == 429:
                msg = 'تعداد تلاش‌های ناموفق زیاد است؛ چند دقیقه بعد دوباره امتحان کنید.'
            else:
                msg = text or ('خطای سرور (%d)' % e.code)
            raise BackendError(msg, e.code)
        except (urllib.error.URLError, socket.timeout, ConnectionError, OSError) as e:
            reason = getattr(e, 'reason', e)
            raise BackendError('ارتباط با سرور برقرار نشد (%s). آدرس سرور و روشن بودن آن را بررسی کنید.\n%s' % (self.base, reason))

    def json(self, method, path, body=None, timeout=None):
        data, headers = self.request(method, path, body, timeout)
        try:
            return json.loads(data.decode('utf-8')) if data else {}
        except ValueError:
            raise BackendError('پاسخ سرور قابل‌خواندن نیست (آیا آدرس سرور دبیرخانه درست است؟).')

    @staticmethod
    def cookie_from(headers):
        for c in headers.get_all('Set-Cookie') or []:
            k, _, rest = c.partition('=')
            if k.strip() == 'dsid':
                return rest.split(';', 1)[0]
        return ''


class RemoteStore:
    """هم‌رابط Store برای Repo: خواندن و نوشتن db روی سرور."""

    def __init__(self, api):
        self.api = api

    def get(self):
        j = self.api.json('GET', '/api/db')
        return j.get('db'), j.get('rev', 0)

    def get_if_changed(self, rev):
        """اگر ویرایشی از سایر کاربران نیامده باشد (None, rev) برمی‌گرداند و db دوباره دانلود نمی‌شود."""
        j = self.api.json('GET', '/api/db?rev=%s' % rev)
        if j.get('same'):
            return None, j.get('rev', rev)
        return j.get('db'), j.get('rev', 0)

    def put_role(self, role, rev, db, perms=None):
        j = self.api.json('PUT', '/api/db', {'rev': rev, 'db': db}, timeout=60)
        return j.get('rev', rev), j.get('db')


class RemoteBackend(Backend):
    kind = 'remote'

    def __init__(self, url):
        self.url = url
        self.label = 'سرور ' + (urlparse(url).netloc or url)
        self.api = ApiClient(url)
        self.store = RemoteStore(self.api)
        key = hashlib.md5(url.encode('utf-8')).hexdigest()[:10]
        self._cache = os.path.join(tempfile.gettempdir(), 'dabirkhane-cache', key)

    # --- احراز هویت
    def needs_setup(self):
        return bool(self.api.json('GET', '/api/me').get('setup'))

    def login(self, username, password):
        try:
            data, headers = self.api.request('POST', '/api/login', {'username': username, 'password': password})
        except BackendError as e:
            if e.status == 401:
                return None
            raise
        self.api.token = ApiClient.cookie_from(headers)
        return json.loads(data.decode('utf-8')).get('user')

    def setup(self, username, name, password):
        try:
            data, headers = self.api.request('POST', '/api/setup', {'username': username, 'name': name, 'password': password})
        except BackendError as e:
            raise BackendError('راه‌اندازی انجام نشد: %s' % e.message, e.status)
        self.api.token = ApiClient.cookie_from(headers)
        return json.loads(data.decode('utf-8')).get('user')

    def session_user(self, token):
        if not token:
            return None
        self.api.token = token
        u = self.api.json('GET', '/api/me').get('user')
        if not u:
            self.api.token = ''
        return u

    def new_token(self, user):
        return self.api.token

    def drop_token(self, token):
        try:
            self.api.token = token or self.api.token
            self.api.request('POST', '/api/logout', {})
        except BackendError:
            pass
        self.api.token = ''

    # --- کاربران
    def list_users(self):
        return self.api.json('GET', '/api/users')

    def add_user(self, username, name, role, password, perms=None):
        self.api.json('POST', '/api/users', {'username': username, 'name': name or username, 'role': role, 'password': password, 'perms': perms})

    def update_user(self, uid, name, role, password, username, perms=None):
        self.api.json('PUT', '/api/users?id=%d' % int(uid), {'name': name, 'role': role, 'password': password or '', 'username': username, 'perms': perms})

    def delete_user(self, uid):
        self.api.json('DELETE', '/api/users?id=%d' % int(uid))

    # --- داده
    def make_repo(self, user):
        from ..domain.repository import Repo
        return Repo(user, store=self.store)

    # --- فایل‌ها
    def save_image(self, data):
        res = self.api.json('POST', '/api/img', data, timeout=90)
        self._write_cache(res['id'], data)
        return res

    def image_path(self, iid):
        """تصویر را از سرور می‌گیرد و در پوشه‌ی موقت نگه می‌دارد؛ مسیر فایل محلی را برمی‌گرداند."""
        path = os.path.join(self._cache, '%d.jpg' % int(iid))
        if not os.path.exists(path):
            try:
                data, _ = self.api.request('GET', '/api/img?id=%d' % int(iid), timeout=60)
            except BackendError:
                return ''
            self._write_cache(iid, data)
        return path

    def _write_cache(self, iid, data):
        try:
            os.makedirs(self._cache, exist_ok=True)
            with open(os.path.join(self._cache, '%d.jpg' % int(iid)), 'wb') as f:
                f.write(data)
        except OSError:
            pass

    def delete_image(self, iid):
        try:
            os.remove(os.path.join(self._cache, '%d.jpg' % int(iid)))
        except (OSError, ValueError, TypeError):
            pass
        try:
            self.api.json('DELETE', '/api/img?id=%d' % int(iid))
        except (BackendError, ValueError, TypeError):
            pass

    def save_attachment(self, data, filename):
        res = self.api.json('POST', '/api/att?name=%s' % quote(filename or 'file'), data, timeout=180)
        self._write_att(res['id'], filename, data)
        return res

    def attachment_path(self, aid):
        d = os.path.join(self._cache, 'att')
        for f in (os.listdir(d) if os.path.isdir(d) else []):
            if f.startswith('%d.' % int(aid)):
                return os.path.join(d, f)
        try:
            data, headers = self.api.request('GET', '/api/att?id=%d' % int(aid), timeout=180)
        except BackendError:
            return ''
        name = unquote(headers.get('X-Filename') or '')
        return self._write_att(aid, name or 'file.pdf', data)

    def _write_att(self, aid, filename, data):
        try:
            d = os.path.join(self._cache, 'att')
            os.makedirs(d, exist_ok=True)
            p = os.path.join(d, '%d%s' % (int(aid), os.path.splitext(filename)[1].lower()))
            with open(p, 'wb') as f:
                f.write(data)
            return p
        except OSError:
            return ''

    def delete_attachment(self, aid):
        try:
            self.api.json('DELETE', '/api/att?id=%d' % int(aid))
        except (BackendError, ValueError, TypeError):
            pass

    def add_word_template(self, data, filename, cat):
        return self.api.json('POST', '/api/dt?name=%s&cat=%s' % (quote(filename or 'قالب'), quote(cat or 'letter')), data, timeout=90)

    def delete_word_template(self, tid):
        self.api.json('DELETE', '/api/dt?id=%d' % int(tid))

    def scan(self):
        return self.api.json('POST', '/api/scan', {}, timeout=240)

    # --- خروجی و پشتیبان
    def make_docs(self, spec):
        data, headers = self.api.request('POST', '/api/docx', spec, timeout=180)
        try:
            info = json.loads(unquote(headers.get('X-Info') or '{}'))
        except ValueError:
            info = {}
        return data, (headers.get('Content-Type') or '').split(';')[0].strip(), info

    def backup(self):
        data, _ = self.api.request('GET', '/api/backup', timeout=180)
        return data

    def restore(self, data):
        self.api.json('POST', '/api/restore', data, timeout=300)
