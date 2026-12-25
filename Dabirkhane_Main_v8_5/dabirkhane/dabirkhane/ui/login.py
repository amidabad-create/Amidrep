"""ورود به برنامه (محلی یا اتصال به سرور) و راه‌اندازی اولیه."""
import hashlib

from .. import backends
from .helpers import APP_TITLE, hint, settings, title, warn
from .qt import QCheckBox, QDialog, QLineEdit, QPushButton, QVBoxLayout
from .widgets import FlowGrid


def _session_key(url):
    return 'session_' + hashlib.md5((url or 'local').encode('utf-8')).hexdigest()[:10]


class _AuthDialog(QDialog):
    def __init__(self, heading, parent=None):
        super().__init__(parent)
        self.setWindowTitle(APP_TITLE)
        self.setMinimumWidth(460)
        self.user = None
        self.backend = None
        self.root = QVBoxLayout(self)
        self.root.addWidget(title(heading))
        self.grid = FlowGrid()
        self.username = QLineEdit()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.remember = QCheckBox('مرا در این رایانه به خاطر بسپار')
        self.remember.setChecked(True)


class SetupDialog(_AuthDialog):
    """ساخت حساب دهیار روی سرور/دیتابیسی که هنوز کاربری ندارد."""

    def __init__(self, backend, parent=None):
        super().__init__('راه‌اندازی اولیه', parent)
        self.backend = backend
        self.root.addWidget(hint('حساب «دهیار» را بسازید. این حساب همه بخش‌ها و مدیریت کاربران را دارد. (%s)' % backend.label))
        self.fullname = QLineEdit()
        self.grid.add_field('نام و نام خانوادگی', self.fullname, 400)
        self.grid.add_field('نام کاربری', self.username, 190)
        self.grid.add_field('رمز عبور (حداقل ۴ حرف)', self.password, 190)
        self.root.addWidget(self.grid)
        self.root.addWidget(self.remember)
        ok = QPushButton('ساخت حساب')
        ok.clicked.connect(self._create)
        self.root.addWidget(ok)

    def _create(self):
        uname, pw = self.username.text().strip(), self.password.text()
        if len(pw) < 4 or not uname:
            warn(self, 'نام کاربری و رمز عبور (حداقل ۴ حرف) را وارد کنید.')
            return
        try:
            self.user = self.backend.setup(uname, self.fullname.text().strip() or uname, pw)
        except Exception as e:
            warn(self, str(e))
            return
        self.accept()


class LoginDialog(_AuthDialog):
    def __init__(self, server_url='', error='', parent=None):
        super().__init__('ورود به دبیرخانه', parent)
        self.server = QLineEdit(server_url)
        self.server.setPlaceholderText('مثلاً 192.168.1.10:8080  —  خالی = کار مستقیم روی همین رایانه')
        if error:
            self.root.addWidget(hint(error))
        self.grid.add_field('آدرس سرور (اختیاری)', self.server, 410)
        self.grid.add_field('نام کاربری', self.username, 190)
        self.grid.add_field('رمز عبور', self.password, 190)
        self.root.addWidget(self.grid)
        self.root.addWidget(self.remember)
        ok = QPushButton('ورود')
        ok.setDefault(True)
        ok.clicked.connect(self._login)
        self.password.returnPressed.connect(self._login)
        self.root.addWidget(ok)

    def _login(self):
        url = backends.normalize_url(self.server.text())
        backend = backends.make_backend(url)
        try:
            if backend.needs_setup():
                dlg = SetupDialog(backend, self)
                if dlg.exec() and dlg.user:
                    self._done(backend, dlg.user, url)
                return
            u = backend.login(self.username.text().strip(), self.password.text())
        except Exception as e:
            warn(self, str(e))
            return
        if not u:
            warn(self, 'نام کاربری یا رمز عبور درست نیست.')
            return
        self._done(backend, u, url)

    def _done(self, backend, user, url):
        self.backend, self.user, self.url = backend, user, url
        self.accept()


def authenticate():
    """(کاربر) را برمی‌گرداند و backend فعلی را تنظیم می‌کند؛ اگر کاربر انصراف داد None."""
    st = settings()
    url = backends.normalize_url(str(st.value('server_url', '') or ''))
    error = ''
    backend = backends.make_backend(url)
    token = str(st.value(_session_key(url), '') or '')
    try:
        if token:
            u = backend.session_user(token)
            if u:
                backends.use(backend)
                return u
            st.remove(_session_key(url))
    except Exception as e:
        error = 'اتصال به سرور ممکن نشد: %s' % e
    dlg = LoginDialog(url, error)
    if not dlg.exec() or not dlg.user:
        return None
    st.setValue('server_url', dlg.url)
    backends.use(dlg.backend)
    if dlg.remember.isChecked():
        st.setValue(_session_key(dlg.url), dlg.backend.new_token(dlg.user))
    return dlg.user


def logout():
    st = settings()
    url = backends.normalize_url(str(st.value('server_url', '') or ''))
    key = _session_key(url)
    token = str(st.value(key, '') or '')
    if token:
        try:
            backends.current().drop_token(token)
        except Exception:
            pass
    st.remove(key)
