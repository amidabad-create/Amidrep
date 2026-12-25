"""مذاکرات، نتیجه‌ی رأی‌گیری مصوبات، پیوست‌های جلسه و جستجو/گزارش مصوبات شورا."""
import copy

from ..domain import council as C
from ..domain import reports as RP
from ..domain.jalali import today, year_range
from ..domain.schemas import F, Sub
from ..services.xlsx_export import build_xlsx
from .attach_widget import AttachmentsBox
from .helpers import button, fit_dialog, hint, save_bytes, warn
from .jdate import JalaliDateEdit
from .module_page import SubTableEditor
from .qt import (QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QLineEdit, QScrollArea, QTableWidget, QTableWidgetItem,
                 QVBoxLayout, QWidget)
from .widgets import AutoHeightTextEdit, FlowGrid, SectionBox

VOTE_SUB = Sub('votes', 'نتیجه‌ی رأی‌گیری مصوبات', [
    F('text', 'مصوبه (دقیقاً مطابق متن مصوبه)', required=True), F('yes', 'موافق', 'int'), F('no', 'مخالف', 'int'), F('abstain', 'ممتنع', 'int')])


class Holder:
    def __init__(self, repo):
        self.repo = repo


class SessionExtrasDialog(QDialog):
    """مذاکرات و رأی‌گیری و پیوست‌های یک جلسه‌ی ذخیره‌شده."""

    def __init__(self, repo, session, parent=None):
        super().__init__(parent)
        self.repo, self.session = repo, session
        self.work = copy.deepcopy({k: session.get(k) for k in ('disc', 'votes', 'atts')})
        self.work['votes'] = self.work.get('votes') or []
        self.work['atts'] = self.work.get('atts') or []
        self.setWindowTitle('مذاکرات، رأی‌گیری و پیوست‌های جلسه %s' % session.get('no'))
        fit_dialog(self, 860, 720)
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        host = QWidget()
        v = QVBoxLayout(host)
        scroll.setWidget(host)
        outer.addWidget(scroll, 1)
        b = SectionBox('خلاصه‌ی مذاکرات جلسه', 'edit')
        self.disc = AutoHeightTextEdit(self.work.get('disc') or '', 4, 14)
        b.body.addWidget(self.disc)
        v.addWidget(b)
        resolutions = C.items_of(session, 'res')
        v.addWidget(hint('مصوبه‌های این جلسه: ' + (' | '.join(resolutions[:6]) if resolutions else 'هنوز مصوبه‌ای ثبت نشده.')))
        self.votes = SubTableEditor(repo.db, VOTE_SUB, self.work['votes'])
        v.addWidget(self.votes)
        v.addWidget(hint('اسکن نسخه‌ی امضاشده‌ی صورتجلسه (و سایر مدارک جلسه) را همین‌جا بارگذاری کنید؛ '
                         'با دکمه‌ی «افزودن پیوست» می‌توانید فایل را انتخاب یا مستقیم اسکن کنید.'))
        self.att = AttachmentsBox(Holder(repo), self.work)
        v.addWidget(self.att)
        row = QHBoxLayout()
        row.addWidget(button('ذخیره', on_click=self._save))
        row.addWidget(button('انصراف', 'secondary', self.reject))
        row.addStretch(1)
        outer.addLayout(row)

    def _save(self):
        members = len(C.members(self.repo.db))
        errs = C.validate_votes(self.work['votes'], members)
        if errs:
            warn(self, '\n'.join(errs))
            return
        self.repo.pull()
        from ..domain.dbmodel import find
        s = find(self.repo.db['S'], self.session['id'])
        if s is None:
            warn(self, 'این جلسه دیگر وجود ندارد.')
            return
        s['disc'] = self.disc.toPlainText().strip()
        s['votes'] = self.work['votes']
        s['atts'] = self.work['atts']
        self.repo.save()
        self.att.finalize(True)
        self.accept()

    def reject(self):
        self.att.finalize(False)
        super().reject()


class ResolutionsDialog(QDialog):
    """جستجوی مصوبات بر اساس بازه‌ی زمانی و موضوع + خروجی Excel."""

    def __init__(self, repo, parent=None):
        super().__init__(parent)
        self.repo = repo
        self.setWindowTitle('جستجو و گزارش مصوبات شورا')
        fit_dialog(self, 960, 620)
        root = QVBoxLayout(self)
        g = FlowGrid()
        self.start = JalaliDateEdit(year_range(int(today()[:4]))[0])
        self.end = JalaliDateEdit(today())
        self.text = QLineEdit()
        self.text.setPlaceholderText('بخشی از موضوع مصوبه')
        g.add_field('از تاریخ', self.start, 150)
        g.add_field('تا تاریخ', self.end, 150)
        g.add_field('موضوع', self.text, 300)
        root.addWidget(g)
        row = QHBoxLayout()
        row.addWidget(button('جستجو', on_click=self.run))
        row.addWidget(button('خروجی Excel', 'secondary', self.export, 'download'))
        row.addStretch(1)
        root.addLayout(row)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(['جلسه', 'تاریخ', 'مصوبه', 'نتیجه رأی‌گیری'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        root.addWidget(self.table, 1)
        self.res = None
        self.run()

    def run(self):
        self.repo.pull()
        self.res = RP.run(self.repo.db, 'resolutions', {'start': self.start.value(), 'end': self.end.value(), 'text': self.text.text().strip()})
        self.table.setRowCount(len(self.res['rows']))
        for i, r in enumerate(self.res['rows']):
            for j, v in enumerate(r):
                self.table.setItem(i, j, QTableWidgetItem(str(v)))

    def export(self):
        if self.res:
            save_bytes(self, build_xlsx([(self.res['title'], self.res['headers'], self.res['rows'], self.res['notes'])]), 'مصوبات-شورا.xlsx', 'Excel (*.xlsx)')
