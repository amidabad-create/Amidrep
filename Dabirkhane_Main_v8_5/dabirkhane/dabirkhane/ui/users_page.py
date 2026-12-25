"""مدیریت کاربران (فقط دهیار)."""
from .. import backends
from ..constants import ROLE_NAMES, SECTIONS
from .helpers import button, confirm, fit_dialog, hint, warn
from .qt import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QGridLayout, QHBoxLayout, QHeaderView, QLineEdit, QScrollArea,
                 QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)
from .widgets import FlowGrid, SectionBox


class UserDialog(QDialog):
    def __init__(self, user, me, parent=None):
        super().__init__(parent)
        self.user, self.me, self.deleted = user, me, False
        self.setWindowTitle('ویرایش کاربر' if user else 'کاربر جدید')
        fit_dialog(self, 620, 620)
        root = QVBoxLayout(self)
        grid = FlowGrid()
        self.name = QLineEdit(user['name'] if user else '')
        self.username = QLineEdit(user['username'] if user else '')
        self.role = QComboBox()
        for k, v in ROLE_NAMES.items():
            self.role.addItem(v, k)
        if user:
            self.role.setCurrentIndex(list(ROLE_NAMES).index(user['role']))
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        grid.add_field('نام و نام خانوادگی', self.name, 240)
        grid.add_field('نام کاربری', self.username, 180)
        grid.add_field('نقش', self.role, 160)
        grid.add_field('رمز عبور' + (' (خالی = بدون تغییر)' if user else ''), self.password, 220)
        root.addWidget(grid)
        # ---- دسترسی به بخش‌ها (فقط برای «کاربر دهیاری»؛ دهیار همه‌چیز را می‌بیند و شورا فقط بخش شورا)
        self.perm_box = SectionBox('دسترسی به بخش‌ها', 'shield')
        self.custom = QCheckBox('دسترسی دستی (فقط بخش‌های علامت‌خورده)')
        self.custom.setChecked(bool(user) and user.get('perms') is not None)
        self.perm_box.body.addWidget(self.custom)
        self.perm_box.body.addWidget(hint('بدون تیک، دسترسی طبق نقش است. با تیک، فقط بخش‌های انتخابی باز می‌شوند (داشبورد همیشه باز است). '
                                          'بخش «کاربران» فقط برای دهیار است.'))
        host = QWidget()
        g = QGridLayout(host)
        self.checks = {}
        have = set((user or {}).get('perms') or [])
        for i, (k, label) in enumerate(SECTIONS):
            cb = QCheckBox(label)
            cb.setChecked(k in have)
            self.checks[k] = cb
            g.addWidget(cb, i // 2, i % 2)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(host)
        sc.setMinimumHeight(240)
        self.perm_box.body.addWidget(sc)
        pr = QHBoxLayout()
        pr.addWidget(button('انتخاب همه', 'secondary', lambda: self._all(True)))
        pr.addWidget(button('هیچ‌کدام', 'secondary', lambda: self._all(False)))
        pr.addStretch(1)
        self.perm_box.body.addLayout(pr)
        root.addWidget(self.perm_box, 1)
        self.custom.toggled.connect(self._perm_state)
        self.role.currentIndexChanged.connect(self._perm_state)
        self._perm_state()
        row = QHBoxLayout()
        row.addWidget(button('ذخیره', on_click=self._save))
        row.addWidget(button('بازگشت', 'secondary', self.reject))
        if user and user['id'] != me['id']:
            row.addWidget(button('حذف', 'danger', self._delete))
        root.addLayout(row)

    def _all(self, on):
        for cb in self.checks.values():
            cb.setChecked(on)

    def _perm_state(self, *_):
        is_clerk = self.role.currentData() == 'clerk'
        self.custom.setEnabled(is_clerk)
        for cb in self.checks.values():
            cb.setEnabled(is_clerk and self.custom.isChecked())

    def perms(self):
        """فهرست بخش‌های مجاز؛ None یعنی طبق نقش."""
        if self.role.currentData() != 'clerk' or not self.custom.isChecked():
            return None
        return [k for k, cb in self.checks.items() if cb.isChecked()]

    def _save(self):
        name, uname = self.name.text().strip(), self.username.text().strip()
        role, pw = self.role.currentData(), self.password.text()
        if not uname or (not self.user and len(pw) < 4):
            warn(self, 'نام کاربری و رمز عبور (حداقل ۴ حرف) را وارد کنید.')
            return
        if pw and len(pw) < 4:
            warn(self, 'رمز عبور خیلی کوتاه است.')
            return
        try:
            if self.user:
                if self.user['id'] == self.me['id'] and role != 'dehyar':
                    warn(self, 'نقش خودتان را نمی‌توانید تنزل دهید.')
                    return
                backends.current().update_user(self.user['id'], name, role, pw or None, uname, self.perms())
            else:
                backends.current().add_user(uname, name or uname, role, pw, self.perms())
        except Exception as e:
            warn(self, str(e))
            return
        self.accept()

    def _delete(self):
        if confirm(self, 'این کاربر حذف شود؟'):
            try:
                backends.current().delete_user(self.user['id'])
            except Exception as e:
                warn(self, str(e))
                return
            self.accept()


class UsersPage(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        root = QVBoxLayout(self)
        sbox = SectionBox('کاربران', 'users')
        top = sbox.body
        row = QHBoxLayout()
        row.addWidget(button('+ کاربر جدید', on_click=lambda: self.edit(None)))
        row.addStretch(1)
        top.addLayout(row)
        root.addWidget(sbox)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(['نام', 'نام کاربری', 'نقش', 'دسترسی'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.cellDoubleClicked.connect(lambda r, c: self.edit(self._users[r]))
        root.addWidget(self.table, 1)

    def refresh(self):
        try:
            self._users = backends.current().list_users()
        except Exception as e:
            warn(self, str(e))
            self._users = []
        self.table.setRowCount(len(self._users))
        for i, u in enumerate(self._users):
            perms = u.get('perms')
            access = 'کامل' if u['role'] == 'dehyar' else ('طبق نقش' if perms is None else 'سفارشی (%d بخش)' % len(perms))
            for j, v in enumerate((u['name'], u['username'], ROLE_NAMES.get(u['role'], u['role']), access)):
                self.table.setItem(i, j, QTableWidgetItem(v))

    def edit(self, user):
        if UserDialog(user, self.ctx.repo.user, self).exec():
            self.refresh()
