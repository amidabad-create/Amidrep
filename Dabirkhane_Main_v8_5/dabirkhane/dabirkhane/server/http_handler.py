"""سرور HTTP نسخه شبکه‌ای (برای مرورگر/موبایل). رابط وب از web/index.html سرو می‌شود."""
import json, os, re, time
from datetime import datetime
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, quote
from ..config import IMGDIR, TPLDIR, ROLE_NAMES
from ..docx.template_fill import scan_vars
from ..images import jpeg_size
from ..importers import parse_resident_import
from ..services.documents import make_docs
from ..services.backup import make_backup, restore_backup
from ..services import files, attachments
from ..domain import audit
from ..domain.dbmodel import fix_db
from . import api_v6
from ..services.scanner import scan_to_jpeg
from ..constants import clean_perms
from ..store import filter_for
from ..state import store, FAILS
from ..version import APP_VERSION

WEB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")
UI_HTML = open(os.path.join(WEB_DIR, "index.html"), encoding="utf-8").read().replace(
    "</body>", '<link rel="stylesheet" href="/app/v6.css?v=%s"><script src="/app/v6.js?v=%s"></script>'
               '<script src="/app/v7.js?v=%s"></script></body>' % (APP_VERSION, APP_VERSION, APP_VERSION), 1)
STATIC = {"/app/v6.js": ("v6.js", "application/javascript; charset=utf-8"), "/app/v7.js": ("v7.js", "application/javascript; charset=utf-8"),
          "/app/v6.css": ("v6.css", "text/css; charset=utf-8"),
          "/app/banner.jpg": ("banner.jpg", "image/jpeg"), "/app/logo.png": ("logo.png", "image/png")}


def sync_bank_mirrors(db):
    """حساب اول دهیاری/شورا (از تب حساب‌های بانکی تنظیمات) به‌صورت خودکار در
    bank_dehyari/bank_council هم بازتاب داده می‌شود تا قالب فیش و موتور حقوق از هر دو مسیر کار کند."""
    cfg = db.get('cfg')
    if not isinstance(cfg, dict):
        return
    accs = cfg.get('accounts') or {}

    def first(kind):
        for a in accs.get(kind) or []:
            if a.get('no') or a.get('bank'):
                return {'bank': a.get('bank') or '', 'account': a.get('no') or ''}
        return None

    d, c = first('dehyari'), first('council')
    if d:
        cfg['bank_dehyari'] = d
    if c:
        cfg['bank_council'] = c

class H(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a):
        pass

    def _send(self, code, body=b'', ctype='application/json; charset=utf-8', extra=None, cacheable=False):
        if isinstance(body, str):
            body = body.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        if cacheable:
            # اصلاح SE-5: دارایی‌های ثابت (js/css/تصاویر با نسخه) کش می‌شوند تا هر بار دوباره دانلود نشوند
            self.send_header('Cache-Control', 'public, max-age=86400')
        else:
            # جلوگیری قطعی از کش شدن ظاهر در مرورگر (مشکل «بالا آمدن با ظاهر قبلی»)
            self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate, max-age=0')
            self.send_header('Pragma', 'no-cache')
            self.send_header('Expires', '0')
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get('Content-Length') or 0)
        return self.rfile.read(n) if n else b''

    def _json(self, obj, code=200, extra=None):
        self._send(code, json.dumps(obj, ensure_ascii=False), extra=extra)

    def _cookie(self):
        for part in (self.headers.get('Cookie') or '').split(';'):
            k, _, v = part.strip().partition('=')
            if k == 'dsid':
                return v
        return ''

    def _auth(self, *roles):
        u = store.session_user(self._cookie())
        if not u:
            self._send(401, 'login required', 'text/plain; charset=utf-8')
            return None
        if roles and u['role'] not in roles:
            self._send(403, 'forbidden', 'text/plain; charset=utf-8')
            return None
        return u

    def _login_ok(self, u):
        t = store.new_session(u['id'])
        self._json({'user': u}, extra={'Set-Cookie': 'dsid=%s; Path=/; HttpOnly; SameSite=Lax; Max-Age=%d' % (t, 30 * 86400)})

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path in STATIC:
                fn, ctype = STATIC[u.path]
                with open(os.path.join(WEB_DIR, fn), 'rb') as f:
                    return self._send(200, f.read(), ctype, cacheable=True)   # اصلاح SE-5
            if u.path.startswith('/api/v6/'):
                return api_v6.handle(self, 'GET', u, q, b'')
            if u.path in ('/', '/index.html'):
                self._send(200, UI_HTML, 'text/html; charset=utf-8')
            elif u.path == '/api/me':
                self._json({'user': store.session_user(self._cookie()), 'setup': store.users_count() == 0, 'version': APP_VERSION})
            elif u.path == '/api/db':
                me = self._auth()
                if not me:
                    return
                db, rev = store.get()
                if q.get('rev') and q['rev'][0] == str(rev) and db is not None:
                    self._json({'same': True, 'rev': rev})
                else:
                    from ..store import sanitize_for_role
                    # اصلاح SM-5: تنظیمات رمزی (توکن‌ها) در خروجی وب برای نقش غیرمدیر حذف می‌شود
                    self._json({'rev': rev, 'db': sanitize_for_role(filter_for(me['role'], db, me.get('perms')), me['role'])})
            elif u.path == '/api/users':
                if self._auth('dehyar'):
                    self._json(store.list_users())
            elif u.path == '/api/backup':
                if self._auth('dehyar'):
                    fn = 'dabirkhane-backup-%s.zip' % datetime.now().strftime('%Y%m%d-%H%M')
                    self._send(200, make_backup(), 'application/zip',
                               {'Content-Disposition': 'attachment; filename="%s"' % fn})
            elif u.path == '/api/att':
                if self._auth('dehyar', 'clerk', 'council'):
                    fn = attachments.path(int(q['id'][0]))
                    if not fn:
                        self._send(404, b'not found', 'text/plain')
                    else:
                        with open(fn, 'rb') as f:
                            self._send(200, f.read(), 'application/octet-stream', {'X-Filename': quote(os.path.basename(fn))})
            elif u.path == '/api/logo':
                # ماده ۱۵ اصلاحات ۸٫۰: لوگوی بارگذاری‌شده در تنظیمات برای هدر وب (بدون نیاز به ورود)
                from ..domain import brand as _BR
                try:
                    db, _ = store.get()
                    data = _BR.logo_bytes(db or {})
                except Exception:
                    data = None
                if data:
                    self._send(200, data, 'image/jpeg', {'Cache-Control': 'no-cache'})
                else:
                    return self._send(200, open(os.path.join(WEB_DIR, 'logo.png'), 'rb').read(), 'image/png',
                                      {'Cache-Control': 'no-cache'})
            elif u.path == '/api/img':
                if self._auth('dehyar', 'clerk'):
                    fn = os.path.join(IMGDIR, '%d.jpg' % int(q['id'][0]))
                    with open(fn, 'rb') as f:
                        self._send(200, f.read(), 'image/jpeg')
            else:
                self._send(404, b'not found', 'text/plain')
        except Exception as e:
            self._send(500, str(e), 'text/plain; charset=utf-8')

    def do_PUT(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path == '/api/db':
                me = self._auth()
                if not me:
                    return
                j = json.loads(self._body().decode('utf-8'))
                sync_bank_mirrors(j.get('db') or {})
                # سوابق تغییرات: تفاوت نسخه‌ی ارسالی با آنچه اکنون روی سرور است
                cur, _ = store.get()
                if cur is not None:
                    audit.log(j['db'], audit.snapshot(filter_for(me['role'], fix_db(cur)[0], me.get('perms'))), me)
                rev, merged = store.put_role(me['role'], int(j.get('rev', 0)), j['db'], me.get('perms'))
                self._json({'rev': rev, 'db': filter_for(me['role'], merged, me.get('perms')) if merged is not None else None})
            elif u.path == '/api/users':
                me = self._auth('dehyar')
                if not me:
                    return
                j = json.loads(self._body().decode('utf-8'))
                uid = int(q['id'][0])
                if j.get('role') and j['role'] not in ROLE_NAMES:
                    raise ValueError('bad role')
                if uid == me['id'] and j.get('role') and j['role'] != 'dehyar':
                    raise ValueError('cannot demote yourself')
                if j.get('password') and len(j['password']) < 4:
                    raise ValueError('password too short')
                kw = {'perms': clean_perms(j['perms'])} if 'perms' in j else {}
                store.update_user(uid, (j.get('name') or '').strip(), j.get('role'), j.get('password') or None, (j.get('username') or '').strip(), **kw)
                self._json({'ok': True})
            else:
                self._send(404, b'not found', 'text/plain')
        except Exception as e:
            self._send(400, str(e), 'text/plain; charset=utf-8')

    def do_POST(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            body = self._body()
            if u.path.startswith('/api/v6/'):
                return api_v6.handle(self, 'POST', u, q, body)
            if u.path == '/api/login':
                j = json.loads(body.decode('utf-8'))
                name = (j.get('username') or '').strip()
                key = (self.client_address[0], name)
                now = time.time()
                FAILS[key] = [t for t in FAILS.get(key, []) if now - t < 300]
                if len(FAILS[key]) >= 5:
                    self._send(429, 'too many attempts', 'text/plain; charset=utf-8')
                    return
                me = store.check_login(name, j.get('password') or '')
                if not me:
                    FAILS[key].append(now)
                    self._json({'error': 'bad'}, 401)
                    return
                self._login_ok(me)
            elif u.path == '/api/setup':
                if store.users_count() > 0:
                    self._send(403, 'already set up', 'text/plain')
                    return
                j = json.loads(body.decode('utf-8'))
                if len(j.get('password') or '') < 4 or not (j.get('username') or '').strip():
                    raise ValueError('bad input')
                uid = store.add_user(j['username'].strip(), (j.get('name') or j['username']).strip(), 'dehyar', j['password'])
                self._login_ok({'id': uid, 'name': (j.get('name') or j['username']).strip(), 'role': 'dehyar', 'username': j['username'].strip()})
            elif u.path == '/api/logout':
                store.drop_session(self._cookie())
                self._json({'ok': True}, extra={'Set-Cookie': 'dsid=; Path=/; Max-Age=0'})
            elif u.path == '/api/users':
                if not self._auth('dehyar'):
                    return
                j = json.loads(body.decode('utf-8'))
                if j.get('role') not in ROLE_NAMES or len(j.get('password') or '') < 4 or not (j.get('username') or '').strip():
                    raise ValueError('bad input')
                store.add_user(j['username'].strip(), (j.get('name') or j['username']).strip(), j['role'], j['password'], clean_perms(j.get('perms')))
                self._json({'ok': True})
            elif u.path == '/api/docx':
                if not self._auth():
                    return
                data, ctype, info = make_docs(json.loads(body.decode('utf-8')))
                self._send(200, data, ctype, {'X-Info': quote(json.dumps(info, ensure_ascii=False))})
            elif u.path == '/api/residents/import':
                if not self._auth('dehyar', 'clerk'):
                    return
                self._json({'rows': parse_resident_import(body)})
            elif u.path == '/api/dt':
                if not self._auth('dehyar', 'clerk'):
                    return
                self._json(files.add_word_template(body, q.get('name', ['قالب'])[0], q.get('cat', ['letter'])[0]))
            elif u.path == '/api/scan':
                if not self._auth('dehyar', 'clerk'):
                    return
                self._json(scan_to_jpeg())
            elif u.path == '/api/img':
                if not self._auth('dehyar', 'clerk'):
                    return
                self._json(files.save_image(body))
            elif u.path == '/api/att':
                if not self._auth('dehyar', 'clerk', 'council'):
                    return
                self._json(attachments.save(body, q.get('name', ['file'])[0]))
            elif u.path == '/api/restore':
                if not self._auth('dehyar'):
                    return
                restore_backup(body)
                self._json({'ok': True})
            else:
                self._send(404, b'not found', 'text/plain')
        except Exception as e:
            self._send(400, str(e), 'text/plain; charset=utf-8')

    def do_DELETE(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path == '/api/dt':
                if not self._auth('dehyar', 'clerk'):
                    return
                fn = os.path.join(TPLDIR, '%d.docx' % int(q['id'][0]))
                if os.path.exists(fn):
                    os.remove(fn)
                self._json({'ok': True})
            elif u.path == '/api/att':
                if not self._auth('dehyar', 'clerk', 'council'):
                    return
                attachments.delete(int(q['id'][0]))
                self._json({'ok': True})
            elif u.path == '/api/img':
                if not self._auth('dehyar', 'clerk'):
                    return
                fn = os.path.join(IMGDIR, '%d.jpg' % int(q['id'][0]))
                if os.path.exists(fn):
                    os.remove(fn)
                self._json({'ok': True})
            elif u.path == '/api/users':
                me = self._auth('dehyar')
                if not me:
                    return
                uid = int(q['id'][0])
                users = store.list_users()
                if uid == me['id']:
                    raise ValueError('cannot delete yourself')
                store.delete_user(uid)
                self._json({'ok': True})
            else:
                self._send(404, b'not found', 'text/plain')
        except Exception as e:
            self._send(400, str(e), 'text/plain; charset=utf-8')
