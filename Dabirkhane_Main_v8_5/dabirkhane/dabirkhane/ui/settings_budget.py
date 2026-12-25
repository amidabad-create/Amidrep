"""بخش‌های باقی‌مانده‌ی تنظیمات نسخه ۷٫۶: حذف شده‌ها (سطل بازیافت).

سرفصل‌های بودجه، قوانین بخشنامه و ضرایب پیش‌بینی بودجه از نسخه ۷٫۶ به بخش «بودجه»
(گروه مالی و عمرانی) منتقل شده‌اند.
"""
from ..domain import recycle as RB
from ..domain.textutil import fa
from .helpers import button, confirm, hint, info, warn
from .qt import (QHBoxLayout, QHeaderView, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, Qt)
from .widgets import SectionBox


class RecycleBinBox(SectionBox):
    """حذف شده‌ها: بازگرداندن یا حذف قطعی آیتم‌های حذف‌شده."""

    def __init__(self, ctx, parent=None):
        super().__init__('حذف شده‌ها (سطل بازیافت)', 'trash', parent=parent)
        self.ctx = ctx
        self.body.addWidget(hint('هر اهالی، پرسنل، نامه، پروانه، سند مالی و هر آیتم دیگری که حذف می‌شود، اول به اینجا '
                                 'منتقل می‌شود. «بازگرداندن» آیتم را به بخش اصلی برمی‌گرداند و «حذف قطعی» آن را برای '
                                 'همیشه پاک می‌کند (با پیوست‌ها).'))
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(['نام بخش', 'عنوان مورد', 'تاریخ حذف', 'حذف‌کننده', ''])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setMinimumHeight(320)
        self.body.addWidget(self.table, 1)
        row = QHBoxLayout()
        row.addWidget(button('بازگرداندن مورد انتخاب‌شده', 'secondary', self.restore))
        row.addWidget(button('حذف قطعی مورد انتخاب‌شده', 'danger', self.purge_one))
        row.addWidget(button('تخلیه‌ی کامل سطل', 'danger', self.purge_all))
        row.addStretch(1)
        self.body.addLayout(row)
        self.load()

    def load(self):
        repo = self.ctx.repo
        repo.pull()
        rows = RB.items(repo.db)
        self.table.setRowCount(len(rows))
        for i, b in enumerate(rows):
            self.table.setItem(i, 0, QTableWidgetItem(b.get('label') or ''))
            self.table.setItem(i, 1, QTableWidgetItem(b.get('title') or ''))
            self.table.setItem(i, 2, QTableWidgetItem(fa(b.get('date') or '') + ' ' + fa(b.get('time') or '')))
            self.table.setItem(i, 3, QTableWidgetItem(b.get('by') or ''))
            it = QTableWidgetItem('')
            it.setData(Qt.ItemDataRole.UserRole, str(b.get('id')))
            self.table.setItem(i, 4, it)

    def _selected_id(self):
        r = self.table.currentRow()
        if r < 0 or not self.table.item(r, 4):
            warn(self, 'ابتدا یک مورد از فهرست انتخاب کنید.')
            return None
        return self.table.item(r, 4).data(Qt.ItemDataRole.UserRole)

    def restore(self):
        bid = self._selected_id()
        if not bid:
            return
        repo = self.ctx.repo
        repo.pull()
        ok, msg = RB.restore(repo.db, bid)
        repo.save()
        (info if ok else warn)(self, msg)
        self.load()

    def purge_one(self):
        bid = self._selected_id()
        if not bid or not confirm(self, 'این مورد برای همیشه حذف شود؟ (با پیوست‌ها؛ قابل بازگشت نیست)'):
            return
        repo = self.ctx.repo
        repo.pull()
        att_ids, ok = RB.purge(repo.db, bid)
        repo.save()
        for iid in att_ids:
            try:
                from .. import backends
                backends.current().delete_attachment(iid)
            except Exception:  # noqa: BLE001
                pass
        info(self, 'حذف قطعی انجام شد.')
        self.load()

    def purge_all(self):
        if not confirm(self, 'همه‌ی موارد سطل برای همیشه حذف شوند؟ (قابل بازگشت نیست)'):
            return
        repo = self.ctx.repo
        repo.pull()
        att_ids = RB.clear_all(repo.db)
        repo.save()
        for iid in att_ids:
            try:
                from .. import backends
                backends.current().delete_attachment(iid)
            except Exception:  # noqa: BLE001
                pass
        info(self, 'سطل بازیافت تخلیه شد.')
        self.load()
