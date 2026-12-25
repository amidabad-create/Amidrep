"""جعبه‌ی پیوست‌ها: افزودن، باز کردن و حذف فایل‌های یک رکورد (فهرست در record['atts'])."""
import os

from .. import backends
from ..domain.jalali import today
from ..domain.textutil import fa
from .helpers import button, confirm, hint, pick_open, warn
from .qt import (QAbstractItemView, QDesktopServices, QHeaderView, QHBoxLayout, QTableWidget, QTableWidgetItem, QUrl)
from .widgets import SectionBox


def open_attachment(parent, att):
    path = backends.current().attachment_path(att['id'])
    if not path or not os.path.exists(path):
        warn(parent, 'فایل پیوست پیدا نشد (ممکن است از روی سرور حذف شده باشد).')
        return
    QDesktopServices.openUrl(QUrl.fromLocalFile(path))


class AttachmentsBox(SectionBox):
    def __init__(self, ctx, record, parent=None):
        super().__init__('پیوست‌ها (فایل، تصویر، PDF)', 'clip', parent=parent)
        self.ctx, self.record = ctx, record
        record.setdefault('atts', [])
        self._added = []
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(['نام فایل', 'تاریخ', 'حجم (کیلوبایت)', 'ثبت‌کننده'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setMinimumHeight(240)
        self.table.itemDoubleClicked.connect(lambda it: self._open(it.row()))
        self.body.addWidget(self.table)
        row = QHBoxLayout()
        row.addWidget(button('+ افزودن پیوست', 'secondary', self._add))
        row.addWidget(button('باز کردن', 'secondary', lambda: self._open(self.table.currentRow())))
        row.addWidget(button('حذف پیوست', 'secondary', self._del))
        row.addStretch(1)
        self.body.addLayout(row)
        self._fill()

    def _fill(self):
        atts = self.record['atts']
        self.table.setRowCount(len(atts))
        for i, a in enumerate(atts):
            for j, v in enumerate([a.get('name', ''), fa(a.get('date', '')), fa(max(1, int((a.get('size') or 0) / 1024))), a.get('by', '')]):
                self.table.setItem(i, j, QTableWidgetItem(str(v)))

    def _add(self):
        path = pick_open(self, 'انتخاب فایل پیوست', 'فایل‌ها (*.pdf *.jpg *.jpeg *.png *.docx *.doc *.xlsx *.xls *.txt *.zip *.csv)')
        if not path:
            return
        try:
            with open(path, 'rb') as f:
                res = backends.current().save_attachment(f.read(), os.path.basename(path))
        except Exception as e:
            warn(self, 'افزودن پیوست ناموفق بود: %s' % e)
            return
        self.record['atts'].append({'id': res['id'], 'name': res['name'], 'size': res.get('size', 0), 'date': today(),
                                    'by': self.ctx.repo.user['name']})
        self._added.append(res['id'])
        self._fill()

    def _open(self, row):
        atts = self.record['atts']
        if 0 <= row < len(atts):
            open_attachment(self, atts[row])

    def _del(self):
        row = self.table.currentRow()
        atts = self.record['atts']
        if 0 <= row < len(atts) and confirm(self, 'این پیوست از رکورد حذف شود؟'):
            a = atts.pop(row)
            self._deleted = getattr(self, '_deleted', []) + [a['id']]
            self._fill()

    def finalize(self, saved):
        """پس از بستن فرم: اگر ذخیره نشد، فایل‌های تازه اضافه‌شده پاک می‌شوند؛ اگر ذخیره شد، فایل‌های حذف‌شده."""
        if saved:
            for aid in getattr(self, '_deleted', []):
                backends.current().delete_attachment(aid)
        else:
            for aid in self._added:
                backends.current().delete_attachment(aid)
