"""جستجوی سراسری در اهالی، املاک، پرونده‌ها، نامه‌ها، پروژه‌ها، قراردادها و ..."""
from ..domain import gsearch
from .helpers import hint
from .qt import (QAbstractItemView, QDialog, QLineEdit, QListWidget, QListWidgetItem, QTimer, QVBoxLayout, Qt)


class SearchDialog(QDialog):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle('جستجوی سراسری')
        self.resize(700, 520)
        root = QVBoxLayout(self)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText('نام، کد ملی، شماره پروانه، پلاک، شماره نامه، موضوع... (حداقل ۲ حرف)')
        root.addWidget(self.edit)
        self.info = hint('برای رفتن به مورد، روی نتیجه دوبار کلیک کنید.')
        root.addWidget(self.info)
        self.list = QListWidget()
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.list.itemDoubleClicked.connect(self._open)
        root.addWidget(self.list, 1)
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(250)
        self.timer.timeout.connect(self._run)
        self.edit.textChanged.connect(lambda *_: self.timer.start())
        self.edit.setFocus()

    def _run(self):
        self.ctx.repo.pull()
        res = gsearch.search(self.ctx.repo.db, self.edit.text(), allowed=self.ctx.repo.allowed)
        self.list.clear()
        for key, label, title, sub, tab, rid in res:
            it = QListWidgetItem('[%s]  %s%s' % (label, title, ('   —   ' + sub) if sub else ''))
            it.setData(Qt.ItemDataRole.UserRole, (tab, rid))
            self.list.addItem(it)
        self.info.setText('%d نتیجه' % len(res) if res else ('موردی پیدا نشد.' if len(self.edit.text().strip()) >= 2 else 'برای رفتن به مورد، روی نتیجه دوبار کلیک کنید.'))

    def _open(self, item):
        tab, rid = item.data(Qt.ItemDataRole.UserRole)
        self.accept()
        self.ctx.go(tab, rid)
