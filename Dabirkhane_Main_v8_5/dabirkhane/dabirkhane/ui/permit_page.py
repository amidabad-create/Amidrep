"""پروانه ساخت: فهرست پرونده‌ها، مهندسین و ویرایشگر."""
import time

from ..domain.dbmodel import find, tomb
from ..domain.ids import new_id
from ..domain.seeds import ROLES
from ..domain.textutil import fa
from .helpers import button, confirm, fit_dialog, hint, warn
from .charts import ChartCard
from .permit_editor import PermitEditor
from .qt import (QAbstractItemView, QCheckBox, QDialog, QHBoxLayout, QHeaderView, QLineEdit, QListWidget,
                 QListWidgetItem, QStackedWidget, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)
from .widgets import FlowGrid, SectionBox


class EngineerDialog(QDialog):
    def __init__(self, repo, eng=None, parent=None):
        super().__init__(parent)
        self.repo, self.eng = repo, eng
        self.setWindowTitle('مهندس')
        fit_dialog(self, 640, 360)
        e = eng or {'n': '', 'f': '', 'g': '', 'fl': '', 'lic': '', 'roles': []}
        root = QVBoxLayout(self)
        grid = FlowGrid()
        self.n, self.f, self.g, self.fl, self.lic = (QLineEdit(e.get(k) or '') for k in ('n', 'f', 'g', 'fl', 'lic'))
        grid.add_field('نام و نام خانوادگی', self.n, 240)
        grid.add_field('نام پدر', self.f, 160)
        grid.add_field('پایه', self.g, 110)
        grid.add_field('رشته', self.fl, 170)
        grid.add_field('شماره پروانه اشتغال', self.lic, 170)
        root.addWidget(grid)
        self.roles = {}
        rb = SectionBox('نقش‌ها', 'tool', nested=True)
        rg = FlowGrid()
        for r in ROLES:
            cb = QCheckBox(r)
            cb.setChecked(r in (e.get('roles') or []))
            self.roles[r] = cb
            rg.add_field('', cb, 130)
        rb.body.addWidget(rg)
        root.addWidget(rb)
        row = QHBoxLayout()
        row.addWidget(button('ذخیره', on_click=self._save))
        row.addWidget(button('بازگشت', 'secondary', self.reject))
        if eng:
            row.addWidget(button('حذف', 'danger', self._delete))
        root.addLayout(row)

    def _save(self):
        if not self.n.text().strip():
            warn(self, 'نام مهندس را وارد کنید.')
            return
        self.repo.pull()
        db = self.repo.db
        o = {'id': self.eng['id'] if self.eng else new_id(), 'n': self.n.text().strip(),
             'f': self.f.text().strip(), 'g': self.g.text().strip(), 'fl': self.fl.text().strip(),
             'lic': self.lic.text().strip(), 'roles': [r for r, cb in self.roles.items() if cb.isChecked()]}
        if self.eng:
            db['E'] = [o if x['id'] == o['id'] else x for x in db['E']]
        else:
            db['E'].append(o)
        self.repo.save()
        self.accept()

    def _delete(self):
        if confirm(self, 'این مهندس حذف شود؟'):
            tomb(self.repo.db, self.eng['id'])
            self.repo.db['E'] = [x for x in self.repo.db['E'] if x['id'] != self.eng['id']]
            self.repo.save()
            self.accept()


class EngineersDialog(QDialog):
    def __init__(self, repo, parent=None):
        super().__init__(parent)
        self.repo = repo
        self.setWindowTitle('مهندسین')
        fit_dialog(self, 560, 480)
        root = QVBoxLayout(self)
        root.addWidget(hint('مهندسین را یک بار ثبت کنید؛ در پرونده پروانه فقط انتخاب می‌شوند. برای ویرایش دابل‌کلیک کنید.'))
        root.addWidget(button('+ مهندس جدید', on_click=lambda: self.edit(None)))
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(lambda it: self.edit(it.data(256)))
        root.addWidget(self.list)
        root.addWidget(button('بستن', 'secondary', self.accept))
        self.fill()

    def fill(self):
        self.list.clear()
        for e in self.repo.db['E']:
            it = QListWidgetItem('%s — %s %s' % (e['n'], '، '.join(e.get('roles') or []), e.get('lic') or ''))
            it.setData(256, e['id'])
            self.list.addItem(it)

    def edit(self, id_):
        e = find(self.repo.db['E'], id_) if id_ else None
        if EngineerDialog(self.repo, e, self).exec():
            self.fill()


class PermitPage(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        root = QVBoxLayout(self)
        # ---- نمودار روند پرونده‌های پروانه (جمع‌شدنی با فلش)
        from .widgets import ChartPanel
        self.charts = ChartPanel('نمودارهای پروانه ساخت')
        self.trend_chart = ChartCard('روند پرونده‌های پروانه ساخت', 'chart')
        self.trend_chart.setMinimumHeight(210)
        self.charts.body_layout.addWidget(self.trend_chart, 1)
        root.addWidget(self.charts)
        self.stack = QStackedWidget()
        root.addWidget(self.stack)

        lw = QWidget()
        ll = QVBoxLayout(lw)
        sbox = SectionBox('پرونده‌های پروانه ساخت', 'home')
        top = sbox.body
        row = QHBoxLayout()
        row.addWidget(button('+ پرونده پروانه جدید', on_click=lambda: self.open_editor(None)))
        row.addWidget(button('مهندسین', 'secondary', lambda: EngineersDialog(ctx.repo, self).exec()))
        row.addStretch(1)
        top.addLayout(row)
        top.addWidget(hint('فرم‌های پروانه را در بخش «نمونه‌ها» (متنی یا Word) ثبت کنید. در هر پرونده مشخصات را یک بار پر می‌کنید و همه فرم‌ها پر می‌شوند.'))
        ll.addWidget(sbox)
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(['عنوان پرونده', 'مرحله‌ی فعلی', 'وضعیت مراحل', 'تعداد فرم', 'ثبت‌کننده'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.cellDoubleClicked.connect(lambda r, c: self.open_editor(self._ids[r]))
        ll.addWidget(self.table, 1)
        ll.addWidget(hint('برای باز کردن پرونده روی آن دابل‌کلیک کنید؛ پرونده‌محور و مرحله‌ای: هفت مرحله، '
                          'با ورود مجدد، آخرین مرحله باز می‌شود (بخش ۴ سند الزامات).'))
        self.stack.addWidget(lw)

        self.editor = PermitEditor(ctx, self.close_editor)
        self.stack.addWidget(self.editor)

    def refresh(self):
        if self.stack.currentWidget() is self.editor:
            return
        try:
            from ..domain import chartdata as CD
            self.trend_chart.set_data(CD.permit_month(self.ctx.repo.db))
        except Exception:
            pass
        from .permit_editor import PERMIT_STAGES, _stage_of_form, STAGE_NAMES
        from ..domain import permit as PM
        db = self.ctx.repo.db
        items = list(reversed(db['P']))
        self._ids = [p['id'] for p in items]
        self.table.setUpdatesEnabled(False)   # بهینه‌سازی سرعت (بازخورد ۲ نسخه ۸٫۵)
        try:
            self.table.setRowCount(len(items))
            for i, p in enumerate(items):
                # آخرین مرحله + وضعیت مراحل (تکمیل‌شده ● / در دست اقدام ◐ / شروع‌نشده ○)
                last = str(p.get('last_stage') or '')
                last_lbl = next((l for k, l, _ic, _d in PERMIT_STAGES if k == last), '—')
                try:
                    orders = [PM.order_name((PM.pk(db, k) or {}).get('n') or '') for k in p.get('tids', [])]
                    touched = {_stage_of_form(o) for o in orders}
                except Exception:
                    touched = set()
                stages = (p.get('stages') or {})
                dots = []
                for k, _l, _ic, _d in PERMIT_STAGES:
                    st = str((stages.get(k) or {}).get('state') or '')
                    if not st:
                        st = 'در دست اقدام' if k in touched else 'شروع‌نشده'
                    dots.append({'شروع‌نشده': '○', 'در دست اقدام': '◐', 'تکمیل‌شده': '●'}.get(st, '○'))
                for j, v in enumerate((p.get('title') or 'بدون عنوان', last_lbl, ' '.join(dots),
                                       fa(len(p.get('tids', []))), p.get('by') or '')):
                    self.table.setItem(i, j, QTableWidgetItem(str(v)))
        finally:
            self.table.setUpdatesEnabled(True)

    def open_record(self, rid):
        self.open_editor(rid)

    def open_editor(self, id_):
        self.editor.load(id_)
        self.stack.setCurrentWidget(self.editor)

    def close_editor(self):
        self.stack.setCurrentIndex(0)
        self.refresh()
