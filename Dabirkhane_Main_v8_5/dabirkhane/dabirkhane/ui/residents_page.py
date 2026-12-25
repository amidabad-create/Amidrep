"""بانک اطلاعات اهالی + سربرگ خانوارها (نسخه ۷٫۶) + صورت‌حساب کلی هر فرد.

نسخه ۷٫۶: بخش «خانوارها» از نوار کنار حذف و به‌صورت سربرگ همین صفحه آمد (ماده ۱۵)؛
دکمه‌ی «صورت‌حساب کامل فرد» همه‌ی تراکنش‌های هر اهالی را یک‌جا نشان می‌دهد (ماده ۷)."""
from ..domain import residents as R
from ..domain.textutil import fa
from ..importers import parse_resident_import
from .helpers import button, confirm, fit_dialog, hint, info, pick_open, warn
from .charts import ChartCard
from .jdate import JalaliDateEdit
from .qt import (QAbstractItemView, QDialog, QFrame, QHBoxLayout, QHeaderView, QLineEdit, QScrollArea, QTabWidget, QTableWidget, QTableWidgetItem,
                 QVBoxLayout, QWidget, QGroupBox, Qt, QComboBox, QMessageBox)
from .widgets import AutoHeightTextEdit, FlowGrid, SectionBox


class ResidentDialog(QDialog):
    """ثبت/ویرایش یک ساکن. بعد از accept ‎self.resident‎ شی ذخیره‌شده در db است (ذخیره در repo با فراخواننده)."""

    def __init__(self, repo, resident=None, seed=None, parent=None):
        super().__init__(parent)
        self.repo, self.editing, self.resident, self.deleted = repo, resident, None, False
        self.setWindowTitle('مشخصات فرد' if resident else 'ثبت اطلاعات ساکن جدید')
        fit_dialog(self, 760, 650)
        src = resident or seed or {}
        # فرم بلند است؛ کل محتوا قابل اسکرول باشد
        root = QVBoxLayout(self)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.Shape.NoFrame)
        body = QWidget()
        sc.setWidget(body)
        root.addWidget(sc, 1)
        inner = QVBoxLayout(body)
        grid = FlowGrid()
        self.edits = {}
        widths = {'nid': 150, 'name': 170, 'family': 200, 'father': 170, 'birth': 150, 'mobile': 160, 'postal': 150, 'household_no': 150, 'relation': 150, 'gender': 110, 'edu': 150}
        for key, label in R.FIELDS:
            w = JalaliDateEdit(src.get(key, '')) if key == 'birth' else QComboBox() if key in ('relation', 'gender', 'edu') else QLineEdit(str(src.get(key) or ''))
            if key == 'relation':
                w.addItems(['', 'سرپرست', 'همسر', 'فرزند', 'پدر', 'مادر', 'خواهر', 'برادر', 'سایر'])
                w.setCurrentText(src.get(key) or '')
            elif key == 'gender':
                w.addItems(['', 'مرد', 'زن', 'نامشخص'])
                w.setCurrentText(src.get(key) or '')
            elif key == 'edu':
                w.addItems([''] + R.EDU_CHOICES)
                w.setCurrentText(src.get(key) or '')
            self.edits[key] = w
            grid.add_field(label, w, widths[key])
        self.address = AutoHeightTextEdit(src.get('address') or '', 2, 4)
        grid.add_field('نشانی', self.address, None)
        inner.addWidget(grid)

        family_box = QGroupBox('اعضای خانواده')
        family_layout = QVBoxLayout(family_box)
        self.family_table = QTableWidget(0, 4)
        self.family_table.setHorizontalHeaderLabels(['نام و نام خانوادگی', 'شماره ملی', 'نام پدر', 'نسبت'])
        self.family_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.family_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.family_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.family_table.setMinimumHeight(280)
        self.family_table.cellClicked.connect(self._select_family_member)
        self.family_table.setToolTip('برای دیدن یا ویرایش هر عضو، روی نام او کلیک کنید.')
        family_layout.addWidget(self.family_table, 1)
        inner.addWidget(family_box)
        self.edits['household_no'].textChanged.connect(self._refresh_family)
        self._refresh_family()
        self._snapshot = self._current_snapshot()

        row = QHBoxLayout()
        row.addWidget(button('ذخیره', on_click=self._save))
        row.addWidget(button('انصراف', 'secondary', self.reject))
        if resident:
            row.addWidget(button('حذف فرد', 'danger', self._delete))
        root.addLayout(row)  # ردیف دکمه‌ها همیشه دیده می‌شود

    def _refresh_family(self, *_):
        """اعضای دارای شماره خانوار یکسان را نشان می‌دهد (فرد جاری هم علامت می‌خورد)."""
        number = self.edits['household_no'].text().strip()
        current_id = str(self.editing.get('id')) if self.editing else None
        rows = []
        if number:
            rows = [r for r in self.repo.db.get('H', [])
                    if str(r.get('household_no') or '').strip() == number]
        self.family_table.blockSignals(True)
        self.family_table.clearContents()
        self.family_table.setRowCount(len(rows))
        for i, resident in enumerate(rows):
            values = [R.full_name(resident) or 'بدون نام', fa(resident.get('nid') or '—'), resident.get('father') or '—', resident.get('relation') or '—']
            for j, value in enumerate(values):
                self.family_table.setItem(i, j, QTableWidgetItem(str(value)))
            self.family_table.item(i, 0).setData(Qt.ItemDataRole.UserRole, str(resident.get('id')))
            if current_id is not None and str(resident.get('id')) == current_id:
                self.family_table.selectRow(i)
        self.family_table.blockSignals(False)

    def _current_snapshot(self):
        return dict(self._values(), id=str(self.editing.get('id')) if self.editing else '')

    def _is_dirty(self):
        return self._current_snapshot() != self._snapshot

    def _select_family_member(self, row, column):
        item = self.family_table.item(row, 0)
        rid = item.data(Qt.ItemDataRole.UserRole) if item else None
        if rid is None:
            return
        if self.editing and str(self.editing.get('id')) == str(rid):
            return
        selected = R.find_by_id(self.repo.db, rid)
        if not selected:
            return
        # ویرایش‌های ذخیره‌نشده‌ی فرد فعلی هرگز بی‌صدا دور ریخته نمی‌شوند
        if self._is_dirty():
            choice = self._ask_unsaved()
            if choice == 'cancel':
                self._refresh_family()
                return
            if choice == 'save' and not self._save_current():
                self._refresh_family()
                return
        self._load_resident(selected)

    def _ask_unsaved(self):
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle('تغییرات ذخیره نشده')
        box.setText('اطلاعات این فرد تغییر کرده و هنوز ذخیره نشده است. پیش از رفتن به فرد دیگر چه شود؟')
        save = box.addButton('ذخیره و ادامه', QMessageBox.ButtonRole.AcceptRole)
        drop = box.addButton('رها کردن تغییرات', QMessageBox.ButtonRole.DestructiveRole)
        box.addButton('انصراف', QMessageBox.ButtonRole.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        return 'save' if clicked is save else 'drop' if clicked is drop else 'cancel'

    def _load_resident(self, resident):
        """فرم را با مشخصات همان رکورد (بر پایه‌ی شناسه‌ی یکتا) پر می‌کند."""
        self.editing = resident
        self.setWindowTitle('مشخصات فرد: ' + (R.full_name(resident) or ''))
        # در زمان پر کردن فرم، سیگنال‌ها قطع می‌شوند تا جدول خانواده وسط کار بازسازی نشود
        for widget in self.edits.values():
            widget.blockSignals(True)
        try:
            for key, widget in self.edits.items():
                value = str(resident.get(key) or '')
                if key == 'birth':
                    widget.setText(value)
                elif key in ('relation', 'gender', 'edu'):
                    widget.setCurrentText(value)
                else:
                    widget.setText(value)
            self.address.setPlainText(resident.get('address') or '')
        finally:
            for widget in self.edits.values():
                widget.blockSignals(False)
        self._refresh_family()
        self._snapshot = self._current_snapshot()

    def _save_current(self):
        """ذخیره‌ی فرد جاری بدون بستن پنجره؛ در صورت خطا False برمی‌گرداند."""
        o = R.make(**self._values(), id_=self.editing['id'] if self.editing else None)
        if not o['fullName'] and not o['nid']:
            warn(self, 'نام یا شماره ملی را وارد کنید.')
            return False
        dup = R.duplicate_nid(self.repo.db, o['nid'], self.editing['id'] if self.editing else None)
        if dup:
            warn(self, 'این شماره ملی قبلاً برای %s ثبت شده است.' % R.full_name(dup))
            return False
        if self.editing:
            self.editing.update(o)
            self.resident = self.editing
        else:
            self.repo.db['H'].append(o)
            self.editing = self.resident = o
        self.repo.save()
        return True

    def _values(self):
        e = self.edits
        get = lambda k: (e[k].value() if k == 'birth' else e[k].currentText() if k in ('relation', 'gender', 'edu') else e[k].text()).strip()  # noqa: E731
        return dict(nid=get('nid'), name=get('name'), family=get('family'), father=get('father'), birth=get('birth'),
                    mobile=get('mobile'), postal=get('postal'), household_no=get('household_no'), relation=get('relation'),
                    gender=get('gender'), edu=get('edu'), address=self.address.toPlainText())

    def _save(self):
        db = self.repo.db
        o = R.make(**self._values(), id_=self.editing['id'] if self.editing else None)
        if not o['fullName'] and not o['nid']:
            warn(self, 'نام یا شماره ملی را وارد کنید.')
            return
        # بانک خیابان‌ها/کوچه‌ها/پلاک‌ها: استخراج خودکار از نشانی فرد (ماده ۱۸ نسخه ۷٫۷)
        try:
            from ..domain import geos as GEO
            GEO.capture_resident(db, o)
        except Exception:
            pass
        if self.editing:
            dup = R.duplicate_nid(db, o['nid'], self.editing['id'])
            if dup:
                warn(self, 'این شماره ملی قبلاً برای %s ثبت شده است.' % R.full_name(dup))
                return
            self.editing.update(o)
            self.resident = self.editing
        else:
            dup = R.duplicate_nid(db, o['nid']) or next(
                (x for x in db['H'] if o['fullName'] and R.full_name(x) == o['fullName']), None)
            if dup:
                info(self, 'این فرد قبلاً در بانک اهالی ثبت شده است؛ اطلاعات همان فرد به‌روزرسانی می‌شود.')
                for k, v in o.items():
                    if v and k != 'id':
                        dup[k] = v
                self.resident = dup
            else:
                db['H'].append(o)
                self.resident = o
        self.repo.save()
        self.accept()

    def _delete(self):
        if not confirm(self, 'این فرد به «حذف شده‌ها» منتقل شود؟\nاز تنظیمات ← حذف شده‌ها قابل بازگرداندن است و حذف قطعی فقط از آنجا انجام می‌شود.'):
            return
        R.delete(self.repo.db, self.editing['id'], self.repo.user.get('name', ''))
        self.repo.save()
        self.deleted = True
        self.accept()


def ask_register_resident(repo, parent, seed, message='این متقاضی در بانک اطلاعات اهالی پیدا نشد. مایلید مشخصات کامل او را ثبت کنید؟'):
    """اگر کاربر بپذیرد دیالوگ ثبت را باز می‌کند و ساکن ثبت‌شده را برمی‌گرداند."""
    if not confirm(parent, message, 'ثبت کنم', 'نه'):
        return None
    dlg = ResidentDialog(repo, seed=seed, parent=parent)
    return dlg.resident if dlg.exec() else None


class ResidentPickerDialog(QDialog):
    """انتخاب فرد از بانک اهالی با نمایش کامل مشخصات (نام پدر، کد ملی، همراه، نشانی)
    تا افراد دارای تشابه اسمی از روی اطلاعات کامل تفکیک شوند."""

    def __init__(self, db, preselect=None, parent=None, title='انتخاب از بانک اهالی'):
        super().__init__(parent)
        self.db = db
        self.resident = None
        self.setWindowTitle(title)
        fit_dialog(self, 780, 540)
        root = QVBoxLayout(self)
        self.search = QLineEdit()
        self.search.setPlaceholderText('جستجو بر اساس نام، کد ملی، نام پدر، شماره همراه یا نشانی...')
        self.search.textChanged.connect(self.fill)
        root.addWidget(self.search)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(['نام و نام خانوادگی', 'نام پدر', 'کد ملی', 'سال تولد', 'شماره خانوار', 'شماره همراه', 'نشانی'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.itemDoubleClicked.connect(lambda _it: self._ok())
        root.addWidget(self.table, 1)
        self.count = hint('')
        root.addWidget(self.count)
        row = QHBoxLayout()
        row.addWidget(button('انتخاب', on_click=self._ok))
        row.addWidget(button('انصراف', 'secondary', self.reject))
        row.addStretch(1)
        root.addLayout(row)
        self._items = []
        self.fill()
        if preselect:
            self.search.setText(str(preselect))
        else:
            self.search.setFocus()

    def fill(self, *_):
        self._items = R.search(self.db, self.search.text())
        self.table.setRowCount(len(self._items))
        for i, r in enumerate(self._items):
            vals = [R.full_name(r) or 'بدون نام', r.get('father') or '—', fa(r.get('nid') or '—'),
                    fa(str(r.get('birth') or '')[:4] or '—'), fa(r.get('household_no') or '—'),
                    fa(r.get('mobile') or '—'), (r.get('address') or '—')]
            for j, v in enumerate(vals):
                self.table.setItem(i, j, QTableWidgetItem(str(v)))
        self.count.setText('تعداد افراد یافته‌شده: %s — فرد موردنظر را انتخاب و «انتخاب» را بزنید.' % fa(len(self._items)))

    def _selected(self):
        row = self.table.currentRow()
        if 0 <= row < len(self._items):
            return self._items[row]
        return None

    def _ok(self):
        r = self._selected()
        if not r:
            warn(self, 'ابتدا یک فرد را از فهرست انتخاب کنید.')
            return
        self.resident = r
        self.accept()


def pick_resident(db, parent, preselect=None, title='انتخاب از بانک اهالی', single_ok=False):
    """دیالوگ انتخاب فرد از بانک اهالی را باز می‌کند؛ رکورد انتخاب‌شده یا None.
    پارامتر title (مثلاً «چند نفر با این نام/کد ملی پیدا شد») پشتیبانی می‌شود؛ خطای نسخه قبل رفع شد.
    با single_ok=True و یک نتیجه‌ی واحد، همان فرد بدون باز شدن پنجره برمی‌گردد."""
    matches = R.search(db, str(preselect or ''))
    if single_ok and len(matches) == 1:
        return matches[0]
    dlg = ResidentPickerDialog(db, preselect=preselect, parent=parent, title=title)
    return dlg.resident if dlg.exec() else None


class ResidentsPage(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        root = QVBoxLayout(self)
        self.tabs = QTabWidget()          # نسخه ۷٫۶: خانوارها هم سربرگ همین صفحه است
        root.addWidget(self.tabs, 1)

        # ---------------- سربرگ بانک اهالی
        resident_body = QWidget()
        rl = QVBoxLayout(resident_body)
        # ---- نمودارهای بانک اهالی: ترکیب جنسیتی + گروه‌های سنی (جمع‌شدنی با فلش)
        from .widgets import ChartPanel
        self.charts = ChartPanel('نمودارهای بانک اهالی')
        crow = self.charts.body_layout
        self.gender_chart = ChartCard('ترکیب جنسیتی اهالی', 'users')
        self.age_chart = ChartCard('گروه‌های سنی اهالی', 'list')
        for c in (self.gender_chart, self.age_chart):
            c.setMinimumHeight(200)
            crow.addWidget(c, 1)
        rl.addWidget(self.charts)
        sbox = SectionBox('بانک اطلاعات اهالی', 'users')
        top = sbox.body
        top.addWidget(hint('اطلاعات ساکنین در این بخش ثبت می‌شود و هنگام تشکیل پرونده پروانه یا ثبت متقاضی نامه قابل جستجو و استفاده است.'))
        self.search = QLineEdit()
        self.search.setPlaceholderText('جستجو بر اساس نام، کد ملی، تلفن، شماره خانوار یا نشانی...')
        self.search.textChanged.connect(self.fill)
        top.addWidget(self.search)
        row = QHBoxLayout()
        row.addWidget(button('+ افزودن فرد جدید', on_click=lambda: self.edit(None)))
        row.addWidget(button('ورود اطلاعات از Excel', 'secondary', self.import_file))
        row.addWidget(button('صورت‌حساب کامل فرد', 'secondary', self.account, 'card'))
        row.addWidget(button('صدور مفاصاحساب', 'secondary', self.issue_clearance, 'file'))
        row.addStretch(1)
        top.addLayout(row)
        top.addWidget(hint('«صورت‌حساب کامل فرد» همه‌ی تراکنش‌های یک شخص — پروانه و عوارض، اقساط، خدمات، اسناد مالی و مفاصاحساب — را یک‌جا نشان می‌دهد.'))
        top.addWidget(hint('برای فایل Excel، سطر اول باید عنوان ستون‌ها باشد: شماره ملی، نام، نام خانوادگی، نام پدر، تاریخ تولد، شماره همراه، کد پستی، شماره خانوار، نسبت با سرپرست، جنسیت، تحصیلات و نشانی.'))
        rl.addWidget(sbox)
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(['نام و نام خانوادگی', 'کد ملی', 'همراه', 'نام پدر', 'شماره خانوار', 'نسبت', 'جنسیت', 'تحصیلات'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.itemDoubleClicked.connect(self._open_table_item)
        self.table.setSortingEnabled(True)
        rl.addWidget(self.table, 1)
        self.tabs.addTab(resident_body, 'بانک اهالی')

        # ---------------- سربرگ خانوارها (بدون آیتم جدا در نوار کنار)
        from ..domain.schemas import SCHEMAS
        from .module_page import ModulePage
        self.hh_page = ModulePage(ctx, SCHEMAS['HH'])
        self.tabs.addTab(self.hh_page, 'خانوارها')

    def refresh(self):
        self.fill()
        try:
            from ..domain import chartdata as CD
            db = self.ctx.repo.db
            self.gender_chart.set_data(CD.residents_gender(db))
            self.age_chart.set_data(CD.residents_age(db))
        except Exception:
            pass
        self.hh_page.refresh()          # سربرگ خانوارها هم تازه شود

    def fill(self):
        items = R.search(self.ctx.repo.db, self.search.text())
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(items))
        for i, r in enumerate(items):
            vals = [R.full_name(r) or 'بدون نام', fa(r.get('nid') or '—'), fa(r.get('mobile') or '—'),
                    r.get('father') or '—', fa(r.get('household_no') or '—'), r.get('relation') or '—',
                    r.get('gender') or '—', r.get('edu') or '—']
            for j, v in enumerate(vals):
                cell = QTableWidgetItem(v)
                if j == 0:
                    cell.setData(Qt.ItemDataRole.UserRole, str(r.get('id')))
                self.table.setItem(i, j, cell)
        self.table.setSortingEnabled(True)

    def issue_clearance(self):
        """صدور مفاصاحساب برای یک ساکن (انتخاب از فهرست + خروجی چاپی در پنجره‌ی برنامه)."""
        db = self.ctx.repo.db
        r = pick_resident(db, self, title='انتخاب فرد برای صدور مفاصاحساب')
        if not r:
            return
        from ..domain import clearance as CL
        from .qt import QDialog, QTextBrowser
        from .widgets import SectionBox
        from .pdf_output import preview_html
        html = CL.html(db, r)
        dlg = QDialog(self)
        dlg.setWindowTitle('مفاصاحساب — %s' % (R.full_name(r) or ''))
        fit_dialog(dlg, 860, 900)
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        root = QVBoxLayout(dlg)
        box = SectionBox('مفاصاحساب', 'file', parent=dlg)
        from .helpers import html_browser as _html_browser
        br = _html_browser()
        br.setMinimumHeight(430)
        br.setHtml(html)
        box.body.addWidget(br, 1)
        root.addWidget(box, 1)
        row = QHBoxLayout()
        row.addWidget(button('چاپ / PDF (پیش‌نمایش چاپگر)', 'secondary', lambda: preview_html(dlg, html), 'printer'))
        row.addWidget(button('بستن', 'secondary', dlg.reject))
        row.addStretch(1)
        root.addLayout(row)
        dlg.exec()

    def open_record(self, rid):
        """باز کردن رکورد: اگر اهالی بود سربرگ اول، وگرنه سربرگ خانوارها."""
        from ..domain.dbmodel import find
        if find(self.ctx.repo.db.get('H') or [], rid) is not None:
            self.tabs.setCurrentIndex(0)
            self.edit(rid)
            return
        self.tabs.setCurrentIndex(1)
        self.hh_page.open_record(rid)

    def _open_table_item(self, item):
        """شناسه از همان ردیفِ کلیک‌شده خوانده می‌شود (حتی بعد از مرتب‌سازی یا جستجو)."""
        first = self.table.item(item.row(), 0)
        id_ = first.data(Qt.ItemDataRole.UserRole) if first else None
        if id_ is not None:
            self.edit(id_)

    def edit(self, id_):
        self.ctx.repo.pull()
        r = R.find_by_id(self.ctx.repo.db, id_) if id_ is not None else None
        if id_ is not None and r is None:
            warn(self, 'این فرد دیگر در بانک اهالی وجود ندارد؛ فهرست به‌روز شد.')
            self.fill()
            return
        dlg = ResidentDialog(self.ctx.repo, resident=r, parent=self)
        if dlg.exec():
            self.refresh()          # جدول + نمودارها هر دو تازه می‌شوند

    def account(self):
        """صورت‌حساب کلی یک فرد: همه‌ی تراکنش‌ها (پروانه و عوارض، اقساط، اسناد مالی، مفاصاحساب) در پنجره‌ی برنامه."""
        db = self.ctx.repo.db
        r = pick_resident(db, self, title='انتخاب فرد برای صورت‌حساب کلی')
        if not r:
            return
        from ..domain import clearance as CL
        from .qt import QTextBrowser
        from .widgets import SectionBox
        from .pdf_output import preview_html, to_pdf_bytes
        from .helpers import save_bytes
        html = CL.account_html(db, r)
        dlg = QDialog(self)
        dlg.setWindowTitle('صورت‌حساب کامل — %s' % (R.full_name(r) or ''))
        fit_dialog(dlg, 860, 900)
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        root = QVBoxLayout(dlg)
        box = SectionBox('صورت‌حساب کامل فرد', 'card', parent=dlg)
        from .helpers import html_browser as _html_browser
        br = _html_browser()
        br.setMinimumHeight(430)
        br.setHtml(html)
        box.body.addWidget(br, 1)
        root.addWidget(box, 1)
        row = QHBoxLayout()
        row.addWidget(button('چاپ / PDF (پیش‌نمایش چاپگر)', 'secondary', lambda: preview_html(dlg, html), 'printer'))
        row.addWidget(button('ذخیره PDF', 'secondary', lambda: self._save_account_pdf(dlg, html, r), 'download'))
        row.addWidget(button('بستن', 'secondary', dlg.reject))
        row.addStretch(1)
        root.addLayout(row)
        dlg.exec()

    def _save_account_pdf(self, parent, html, r):
        from .pdf_output import to_pdf_bytes
        from .helpers import save_bytes
        try:
            data = to_pdf_bytes(html)
        except Exception as e:  # noqa: BLE001
            warn(parent, 'ساخت PDF ناموفق بود: %s' % e)
            return
        save_bytes(parent, data, 'صورت‌حساب-%s.pdf' % (R.full_name(r) or 'فرد').replace(' ', '-'), 'PDF (*.pdf)')

    def import_file(self):
        path = pick_open(self, 'انتخاب فایل Excel یا CSV', 'Excel/CSV (*.xlsx *.csv)')
        if not path:
            return
        try:
            with open(path, 'rb') as f:
                rows = parse_resident_import(f.read())
        except Exception as e:
            warn(self, 'ورود فایل ناموفق بود: %s' % e)
            return
        self.ctx.repo.pull()
        created, updated = R.import_rows(self.ctx.repo.db, rows)
        self.ctx.repo.save()
        info(self, 'ورود اطلاعات انجام شد.\nافراد جدید: %s\nبه‌روزرسانی‌شده: %s' % (fa(created), fa(updated)))
        self.fill()
