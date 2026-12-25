"""صفحه و فرم عمومیِ ماژول‌ها؛ همه‌ی بخش‌های جدید از روی طرح‌واره‌ی domain/schemas.py ساخته می‌شوند."""
import copy

from ..domain import audit
from ..domain import budget as BG
from ..domain import geos as GEO
from ..domain import records as RC
from ..domain import tariffs as TR
from ..domain.dbmodel import find
from ..domain.jalali import add_days, today
from ..domain.schemas import REF_SRC
from ..domain.textutil import en, fa, fmt, norm_key, num
from ..services.xlsx_export import build_xlsx
from .attach_widget import AttachmentsBox
from .charts import ChartCard
from .helpers import button, confirm, fit_dialog, hint, info, save_bytes, save_docx, warn
from .jdate import JalaliDateEdit, TimeEdit
from .qt import (QAbstractItemView, QBrush, QCheckBox, QColor, QComboBox, QCompleter, QDialog, QFrame, QHBoxLayout, QHeaderView, QLabel,
                 QLineEdit, QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, Qt)
from .residents_page import pick_resident
from .widgets import AutoHeightTextEdit, ChartPanel, FlowGrid, MoneyEdit, SearchCombo, SectionBox

REF_KIND = {'PR': 'ملک', 'PJ': 'پروژه', 'CT': 'قرارداد', 'CP': 'درخواست / شکایت', 'A': 'سایر', 'CU': 'سایر', 'FN': 'سایر',
            'L': 'نامه', 'P': 'پرونده پروانه', 'DL': 'اقدام', 'S': 'جلسه شورا', 'H': 'فرد (اهالی)'}
# بخش ۱ سند الزامات: انواع اقدام و نوع دوم هر دسته
DL_KINDS = {
    'خدماتی': ['جمع‌آوری زباله', 'نظافت معابر', 'لکه‌گیری', 'روشنایی', 'سایر خدمات'],
    'اداری و سایر': ['پیگیری', 'تماس تلفنی', 'مکاتبه', 'بازدید', 'جلسه', 'سایر'],
}
WARN_BG = QColor(255, 235, 230)


# ----------------------------------------------------------------------------- ویجت فیلدها
def link_items(db, key):
    """فهرست گزینه‌های پیوندی؛ اهالی با نام پدر، کد ملی و نشانی نمایش داده می‌شوند تا افراد هم‌نام
    قابل تفکیک باشند (ماده ۱۵)؛ عناوین مستقیم از خود رکورد ساخته می‌شوند (بدون جستجوی خطی — سرعت)."""
    out = []
    for r in db.get(key) or []:
        t = RC.resident_label(r) if key == 'H' else RC.display_label(db, key, r)
        if key == 'H':
            addr = ' '.join(str(r.get('address') or '').split())
            if addr:
                t += ' — ' + (addr[:44] + '…' if len(addr) > 44 else addr)
        out.append((t, r.get('id')))
    return sorted(out, key=lambda x: x[0])


class ResidentPicker(QLineEdit):
    """ماده ۲۷ اصلاحات نسخه ۷٫۸: ساز و کار واحدِ «انتخاب فرد از بانک اهالی» در همه‌ی بخش‌ها —
    همان روش انتخاب متقاضی پروانه: تایپ = جستجوی زنده با تفکیک هم‌نام‌ها (نام پدر، کد ملی، نشانی)؛
    دکمه‌ی سمت کادر = پنجره‌ی انتخاب با مشخصات کامل؛ با انتخاب، شناسه فرد ذخیره و
    callback picked_cb فراخوانی می‌شود تا فیلدهای دستی (نام، کد ملی، تلفن و ...) خودکار پر شوند."""

    def __init__(self, db, value='', parent=None):
        super().__init__(parent)
        self.db = db
        self._rid = str(value or '')
        self.quick_add_cb = None          # ثبت فرد جدید همان‌جا (بازخورد: موردی که در بانک نیست)
        self._rows = []
        self._completer = None
        self._build_rows()
        self.editingFinished.connect(self._resolve_text)
        self.setPlaceholderText('بخشی از نام یا کد ملی را بنویسید… (دکمه سمت کادر = پنجره انتخاب)')
        try:
            from .icons import icon as svg_icon
            ic = svg_icon('users')
            icp = svg_icon('plus')
        except Exception:
            ic, icp = None, None
        if ic is not None:
            act = self.addAction(ic, QLineEdit.ActionPosition.TrailingPosition)
            act.triggered.connect(self.open_dialog)
        if icp is not None:
            act2 = self.addAction(icp, QLineEdit.ActionPosition.TrailingPosition)
            act2.setToolTip('اگر فرد در بانک اهالی نیست، همین‌جا ثبتش کنید')
            act2.triggered.connect(self.quick_add)
        if value:
            self._set_title_for_id(value)

    def _build_rows(self):
        self._rows = []
        for r in self.db.get('H') or []:
            t = RC.resident_label(r)
            addr = ' '.join(str(r.get('address') or '').split())
            if addr:
                t += ' — ' + (addr[:44] + '…' if len(addr) > 44 else addr)
            self._rows.append((t, str(r.get('id')), r))
        self._completer = QCompleter([t for t, _r, _rec in self._rows], self)
        self._completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self.setCompleter(self._completer)
        self._completer.activated.connect(self._from_completer)

    def quick_add(self):
        """اگر مورد در بانک اهالی نبود، پنجره‌ی ثبت فرد جدید همان‌جا باز می‌شود و پس از ثبت انتخاب می‌شود."""
        if not self.quick_add_cb:
            return
        rec = self.quick_add_cb(str(self.text() or '').strip())
        if rec:
            self._build_rows()
            self._pick(rec, str(rec.get('id')))

    def _set_title_for_id(self, rid):
        for t, r, _rec in self._rows:
            if r == str(rid):
                self.setText(t)
                self._rid = str(rid)
                return

    def _from_completer(self, text):
        for t, r, rec in self._rows:
            if t == text:
                self._pick(rec, r)
                return

    def _pick(self, rec, rid):
        self._rid = str(rid)
        t = next((t for t, r, _rec in self._rows if r == str(rid)), '')
        self.setText(t)
        if self.picked_cb:
            self.picked_cb(rec)

    def _resolve_text(self):
        """با پایان ویرایش: منطبق واحد = انتخاب خودکار؛ چند مورد = پنجره انتخاب (تفکیک هم‌نام‌ها)."""
        text = self.text().strip()
        if not text:
            self._rid = ''
            return
        if any(t == text for t, _r, _rec in self._rows):
            return                      # همان انتخاب قبلی
        r = pick_resident(self.db, self, preselect=text, single_ok=True,
                          title='انتخاب از بانک اهالی')
        if r:
            self._pick(r, r.get('id'))
        else:
            self._set_title_for_id(self._rid)

    def open_dialog(self):
        r = pick_resident(self.db, self, preselect=self.text().strip())
        if r:
            self._pick(r, r.get('id'))

    def current_id(self):
        return self._rid

    def set_id(self, rid):
        self._rid = str(rid or '')
        self._set_title_for_id(rid)


class LazyLinkCombo(QComboBox):
    """کمبوی پیوندی با جستجوی زنده: فهرست کامل پیشاپیش پر نمی‌شود تا فرم‌های بانک بزرگ
    (مثل بانک اهالی) بدون تأخیر باز شوند؛ با تایپ، حداکثر ۴۰ مورد منطبق نشان داده می‌شود.
    مقدار همیشه با «data_for» خوانده شود تا انتخاب‌های خارج از فهرست نمایشی هم درست ذخیره شوند.
    نسخه ۷٫۶: متن تایپ‌شده‌ی کاربر هنگام بازسازی فهرست حفظ می‌شود (رفع «تایپ نمی‌شود / مقدار نمی‌گیرد»)
    و عناوین بدون جستجوی خطی ساخته می‌شوند (رفع کندی فرم پرسنل و خانوار)."""

    def __init__(self, db, list_key, value='', placeholder='جستجو و انتخاب...', limit=40, parent=None):
        super().__init__(parent)
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.setLineEdit(QLineEdit())
        self.lineEdit().setPlaceholderText(placeholder)
        self.db, self.list_key, self.limit = db, list_key, limit
        # عناوین یک بار و از خود رکوردها ساخته می‌شوند؛ اهالی با نام پدر، کد ملی و نشانی (تفکیک هم‌نام‌ها — ماده ۱۵)
        self._rows = []
        for r in db.get(list_key) or []:
            t = RC.resident_label(r) if list_key == 'H' else RC.display_label(db, list_key, r)
            if list_key == 'H':
                addr = ' '.join(str(r.get('address') or '').split())
                if addr:
                    t += ' — ' + (addr[:44] + '…' if len(addr) > 44 else addr)
            self._rows.append((t, str(r.get('id'))))
        self.lineEdit().textEdited.connect(self._filter)
        self._filter('')
        if value not in (None, ''):
            self.set_id(value)

    def _filter(self, text):
        q = norm_key(text)
        self.blockSignals(True)
        cur = self.currentData()
        self.clear()
        self.addItem('', '')
        n = 0
        for title, rid in self._rows:
            if not q or q in norm_key(title):
                self.addItem(title, rid)
                n += 1
                if n >= self.limit:
                    break
        if cur:
            i = self.findData(cur)
            if i >= 0:
                self.setCurrentIndex(i)
        # متن تایپ‌شده‌ی کاربر برقرار بماند (clear() متن کادر را هم پاک می‌کرد — علت اصلی خطای «تایپ نمی‌شود»)
        le = self.lineEdit()
        if le.text() != text:
            le.setText(text)
            le.setCursorPosition(len(text))
        self.blockSignals(False)

    def set_id(self, rid):
        """انتخاب مقدار از روی شناسه (برای پر کردن خودکار فرم)."""
        rid = str(rid)
        for title, r in self._rows:
            if r == rid:
                self.blockSignals(True)
                self.clear()
                self.addItem('', '')
                self.addItem(title, rid)
                self.setCurrentIndex(1)
                self.lineEdit().setText(title)     # کادر قابل تایپ هم مقدار را نشان دهد
                self.blockSignals(False)
                return

    def current_id(self):
        """شناسه انتخاب فعلی: اول از data کمبو، وگرنه از تطابق متن با فهرست کامل."""
        d = self.currentData()
        if d not in (None, ''):
            return d
        t = norm_key(self.currentText())
        if not t:
            return ''
        for title, rid in self._rows:
            if norm_key(title) == t:
                return rid
        return ''

    def append_row(self, title, rid):
        """افزودن مورد تازه‌ثبت‌شده به فهرست و انتخاب آن (ثبت سریع همان‌جا)."""
        title, rid = str(title), str(rid)
        if not any(r == rid for _t, r in self._rows):
            self._rows.append((title, rid))
        self.blockSignals(True)
        self.clear()
        self.addItem('', '')
        self.addItem(title, rid)
        self.setCurrentIndex(1)
        self.lineEdit().setText(title)
        self.blockSignals(False)


class RefLinkCombo(QWidget):
    """بخش ۳ سند الزامات: فیلد «اطلاعات مرتبط» در پنجره‌ی ارجاع جدید — وابسته به نوع مرجع.
    با تغییر «مربوط به»، فهرست رکوردهای همان بانک (نامه‌ها، پرونده‌های پروانه، اقدامات، پروژه‌ها،
    اسناد مالی، جلسات شورا و ...) در کادر جستجوپذیر می‌آید و انتخاب با «شناسه‌ی یکتای رکورد»
    ذخیره می‌شود (نه صرفاً عنوان)؛ عنوان نمایشی هم خودکار در «عنوان مورد مرتبط» می‌نشیند."""

    def __init__(self, db, value='', on_pick=None, parent=None):
        super().__init__(parent)
        self.db = db
        self._on_pick = on_pick
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.combo = SearchCombo('ابتدا «مربوط به» را انتخاب کنید…')
        self.combo.addItem('', '')
        lay.addWidget(self.combo, 1)
        self._rows = []
        self._pending = str(value or '')
        if self._pending:
            self._restore_pending()

    def _restore_pending(self):
        """با باز شدن فرم ویرایش: رکورد پیوندشده‌ی قبلی (با شناسه) در کادر نمایش داده می‌شود."""
        for key, items in (('L', self.db.get('L') or []), ('P', self.db.get('P') or []),
                           ('PR', self.db.get('PR') or []), ('PJ', self.db.get('PJ') or []),
                           ('CT', self.db.get('CT') or []), ('CP', self.db.get('CP') or []),
                           ('DL', self.db.get('DL') or []), ('FN', self.db.get('FN') or []),
                           ('S', self.db.get('S') or []), ('H', self.db.get('H') or [])):
            rec = find(items, self._pending)
            if rec is not None:
                self.set_kind(REF_KIND.get(key, 'سایر'))
                self.set_id(self._pending)
                return
        # پیوند قدیمی به رکورد حذف‌شده: کادر خالی می‌ماند و شناسه حفظ می‌شود تا دستی جایگزین شود

    def set_kind(self, kind):
        """بازسازی فهرست بر اساس نوع مرجع انتخاب‌شده (وابستگی مستقیم به «مربوط به»)."""
        list_key = REF_SRC.get(str(kind or '').strip())
        self._rows = []
        self.combo.blockSignals(True)
        self.combo.clear()
        if not list_key:
            self.combo.addItem('— برای این نوع مرجع، عنوان را دستی بنویسید —', '')
            self.combo.setEnabled(False)
            self.combo.blockSignals(False)
            return
        self.combo.setEnabled(True)
        self.combo.addItem('', '')
        for r in self.db.get(list_key) or []:
            t = RC.resident_label(r) if list_key == 'H' else RC.display_label(self.db, list_key, r)
            if list_key == 'H':
                addr = ' '.join(str(r.get('address') or '').split())
                if addr:
                    t += ' — ' + (addr[:44] + '…' if len(addr) > 44 else addr)
            self._rows.append((t, str(r.get('id'))))
        for t, rid in sorted(self._rows, key=lambda x: x[0]):
            self.combo.addItem(t, rid)
        self.combo.blockSignals(False)

    def current_id(self):
        d = self.combo.currentData()
        if d not in (None, ''):
            return str(d)
        t = norm_key(self.combo.currentText())
        for title, rid in self._rows:
            if norm_key(title) == t:
                return rid
        return ''

    def set_id(self, rid):
        rid = str(rid or '')
        for t, r in self._rows:
            if r == rid:
                self.combo.blockSignals(True)
                self.combo.setCurrentIndex(max(self.combo.findData(rid), 0))
                self.combo.lineEdit().setText(t)
                self.combo.blockSignals(False)
                if self._on_pick:
                    try:
                        self._on_pick(t)
                    except Exception:  # noqa: BLE001
                        pass
                return


def make_widget(db, f, value, schema_key=''):
    k = f.kind
    if schema_key == 'FI' and f.key == 'reporter':
        # بخش ۱۶ سند الزامات (بازخورد): نام آتش‌نشان از بانک پرسنل به‌عنوان گزارش‌دهنده
        # در برگه گزارش حادثه ثبت می‌شود؛ انتخاب از فهرست آتش‌نشان‌ها + امکان تایپ دستی.
        from ..domain.crisis import firefighters
        w = SearchCombo('انتخاب آتش‌نشان (از بانک پرسنل) یا تایپ نام گزارش‌دهنده...')
        w.addItem('', '')
        seen = set()
        for p in firefighters(db):
            nm = ' '.join(x for x in (p.get('name') or '', p.get('family') or '') if x).strip()
            if nm and nm not in seen:
                seen.add(nm)
                w.addItem(nm)
        if value and w.findText(str(value)) < 0:
            w.addItem(str(value))          # مقادیر قدیمیِ دستی حفظ می‌شوند
        w.setCurrentText(str(value or ''))
        return w
    if k == 'multi':
        return AutoHeightTextEdit(str(value or ''), 2, 6)
    if k == 'date':
        return JalaliDateEdit(str(value or ''))
    if k == 'time':
        return TimeEdit(str(value or ''))
    if k == 'choice':
        if f.key == 'budget':
            # ماده ۱۴ اصلاحات ۷٫۹: انتخاب سرفصل بودجه درختی از کل به جز یا ورود مستقیم کد تفضیلی
            from .budget_picker import BudgetPicker
            return BudgetPicker(db, value).widget()
        if f.key == 'actor_member':
            # بخش ۱–۳ سند الزامات: انتخاب عضو شورا از بانک مربوطه (cfg.members)
            w = QComboBox()
            w.addItem('', '')
            for m in (db.get('cfg') or {}).get('members') or []:
                n = str((m or {}).get('n') or '').strip()
                if n:
                    w.addItem(n, n)
            if value and w.findText(str(value)) < 0:
                w.addItem(str(value))
            w.setCurrentText(str(value or ''))
            return w
        w = QComboBox()
        choices = list(f.choices)
        if f.key == 'kind' and not choices:          # نوع خدمت از تعرفه‌های خدمات (نسخه ۷٫۷) یا نوع اقدام
            choices = [] if schema_key == 'DL' else (TR.names(db) + [c for c in choices if c])
        w.addItems([''] + choices)
        if value and w.findText(str(value)) < 0:
            w.addItem(str(value))
        w.setCurrentText(str(value or ''))
        return w
    if k == 'link':
        if f.link == 'H':               # ماده ۲۷: ساز و کار واحد انتخاب فرد از بانک اهالی
            return ResidentPicker(db, value)
        if len(db.get(f.link) or []) > 120:         # بانک بزرگ: جستجوی زنده (باز شدن سریع فرم)
            return LazyLinkCombo(db, f.link, value)
        w = SearchCombo('جستجو و انتخاب...')
        w.addItem('', '')
        for title, rid in link_items(db, f.link):
            w.addItem(title, rid)
        idx = w.findData(value) if value not in (None, '') else 0
        if idx < 0:
            for i in range(w.count()):
                if str(w.itemData(i)) == str(value):
                    idx = i
                    break
        w.setCurrentIndex(max(idx, 0))
        return w
    if k == 'bool':
        w = QCheckBox()
        w.setChecked(str(value) in ('1', 'True', 'true'))
        return w
    if k == 'money':
        return MoneyEdit(str(value if value is not None else ''))
    w = QLineEdit(str(value if value is not None else ''))
    if f.ro:
        w.setReadOnly(True)
    if f.hint:
        w.setPlaceholderText(f.hint)
    return w


def read_widget(f, w):
    k = f.kind
    if k == 'multi':
        return w.toPlainText().strip()
    if k in ('date', 'time'):
        return w.value()
    if k == 'choice':
        if hasattr(w, 'current_id') and not isinstance(w, QComboBox):
            return w.current_id()               # RefLinkCombo — شناسه یکتای رکورد مرتبط
        bp = getattr(w, '_budget_picker', None) if f.key in ('budget', 'category') else None
        if bp is not None:
            # ماده ۱۴ اصلاحات ۷٫۹ + ماده ۹ اصلاحات ۸٫۰: کد تایپ‌شده به عنوان استاندارد «کد عنوان» تبدیل می‌شود
            try:
                return bp.resolve()
            except Exception:
                pass
        return w.currentText().strip()
    if k == 'link':
        if hasattr(w, 'current_id'):                # LazyLinkCombo
            return w.current_id()
        i = w.findText(w.currentText())
        return w.itemData(i) if i >= 0 else ''
    if k == 'bool':
        return '1' if w.isChecked() else ''
    if k == 'money':
        return w.value()
    t = w.text().strip()
    if k in ('int', 'money', 'pct'):
        t = en(t).replace(',', '').replace('٬', '').replace('٫', '.')
    return t


def field_width(f):
    if f.width != 'auto':
        return f.width
    if f.kind == 'multi':
        return None
    if f.kind in ('money',):
        return 170
    if f.kind in ('int', 'pct', 'date', 'time'):
        return 140
    if f.kind == 'link':
        return 260
    return 'auto'


# ----------------------------------------------------------------------------- جدول درون‌رکورد
class SubRowDialog(QDialog):
    def __init__(self, db, sub, row, parent=None):
        super().__init__(parent)
        self.setWindowTitle(sub.label)
        fit_dialog(self, 640, 460)
        self.db, self.sub, self.row, self.widgets = db, sub, dict(row), {}
        root = QVBoxLayout(self)
        # فرم‌های بلند قابل اسکرول باشند
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.Shape.NoFrame)
        host = QWidget()
        sc.setWidget(host)
        root.addWidget(sc, 1)
        g = FlowGrid()
        for f in sub.fields:
            w = make_widget(db, f, row.get(f.key))
            self.widgets[f.key] = w
            g.add_field(f.label, w, field_width(f), f.required)
        host_lay = QVBoxLayout(host)
        host_lay.setContentsMargins(0, 0, 0, 0)
        host_lay.addWidget(g)
        host_lay.addStretch(1)
        r = QHBoxLayout()
        r.addWidget(button('تأیید', on_click=self._ok))
        r.addWidget(button('انصراف', 'secondary', self.reject))
        root.addLayout(r)

    def _ok(self):
        new = dict(self.row)
        for f in self.sub.fields:
            new[f.key] = read_widget(f, self.widgets[f.key])
        errs = RC.validate(self.db, _FakeSchema(self.sub), new)
        if errs:
            warn(self, '\n'.join(errs[:6]))
            return
        self.row = new
        self.accept()


class _FakeSchema:
    """برای استفاده از validate روی یک ردیف جدول."""
    key, subs = 'SUB', []

    def __init__(self, sub):
        self.fields = sub.fields


class SubTableEditor(SectionBox):
    changed_signal = None

    def __init__(self, db, sub, rows, on_change=None, parent=None):
        super().__init__(sub.label, 'list', nested=True, parent=parent)
        self.db, self.sub, self.rows, self.on_change = db, sub, rows, on_change
        self.table = QTableWidget(0, len(sub.fields))
        self.table.setHorizontalHeaderLabels([f.label for f in sub.fields])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setMinimumHeight(280)
        self.table.itemDoubleClicked.connect(lambda it: self._edit(it.row()))
        self.body.addWidget(self.table, 1)
        self.total = QLabel('')
        self.total.setObjectName('hint')
        self.body.addWidget(self.total)
        row = QHBoxLayout()
        row.addWidget(button('+ افزودن ردیف', 'secondary', self._add))
        row.addWidget(button('ویرایش', 'secondary', lambda: self._edit(self.table.currentRow())))
        row.addWidget(button('حذف ردیف', 'secondary', self._del))
        row.addStretch(1)
        self.body.addLayout(row)
        self.fill()

    def fill(self):
        self.table.setRowCount(len(self.rows))
        for i, r in enumerate(self.rows):
            for j, f in enumerate(self.sub.fields):
                self.table.setItem(i, j, QTableWidgetItem(RC.cell_text(self.db, None, f, r)))
        if self.sub.total:
            tf = next(f for f in self.sub.fields if f.key == self.sub.total)
            self.total.setText('جمع «%s»: %s' % (tf.label, fmt(sum(num(r.get(self.sub.total)) for r in self.rows))))
        if self.on_change:
            self.on_change()

    def _add(self):
        d = SubRowDialog(self.db, self.sub, RC.new_sub_row(self.sub), self)
        if d.exec():
            self.rows.append(d.row)
            self.fill()

    def _edit(self, i):
        if 0 <= i < len(self.rows):
            d = SubRowDialog(self.db, self.sub, self.rows[i], self)
            if d.exec():
                self.rows[i] = d.row
                self.fill()

    def _del(self):
        i = self.table.currentRow()
        if 0 <= i < len(self.rows) and confirm(self, 'این ردیف حذف شود؟'):
            self.rows.pop(i)
            self.fill()


# ----------------------------------------------------------------------------- فرم رکورد
class HistoryDialog(QDialog):
    def __init__(self, db, key, rid, parent=None):
        super().__init__(parent)
        self.setWindowTitle('سوابق تغییرات')
        fit_dialog(self, 640, 420)
        root = QVBoxLayout(self)
        entries = list(reversed(audit.history_of(db, key, rid)))
        t = QTableWidget(len(entries), 4)
        t.setHorizontalHeaderLabels(['تاریخ', 'ساعت', 'کاربر', 'عملیات'])
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        for i, e in enumerate(entries):
            for j, v in enumerate([fa(e.get('date')), fa(e.get('time')), e.get('user'), audit.OPS.get(e.get('op'), '')]):
                t.setItem(i, j, QTableWidgetItem(str(v or '')))
        root.addWidget(t, 1)
        if not entries:
            root.addWidget(hint('هنوز سابقه‌ای ثبت نشده است (فقط تغییرات پس از به‌روزرسانی برنامه ثبت می‌شوند).'))


class RecordDialog(QDialog):
    def __init__(self, ctx, schema, record=None, parent=None, prefill=None):
        super().__init__(parent)
        self.ctx, self.schema = ctx, schema
        self.repo = ctx.repo
        self.is_new = record is None
        db = self.repo.db
        self.work = copy.deepcopy(record) if record else RC.new_record(db, schema, self.repo.user, numbered=False)
        if prefill:
            self.work.update(prefill)
        self.result_record, self.deleted = None, False
        self.setWindowTitle(('%s جدید' if self.is_new else 'ویرایش %s') % schema.singular)
        fit_dialog(self, 900, 760)
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        host = QWidget()
        self.host = QVBoxLayout(host)
        scroll.setWidget(host)
        outer.addWidget(scroll, 1)
        self.widgets = {}
        self._grid_cells = {}
        grid = FlowGrid()
        # بخش ۱۴ سند الزامات: فیلدهای «پروژه عمرانی» برنامه سال آتی در کادر جداگانه و وابسته به نوع برنامه
        PL_OMRANI = ('op_task', 'op_program', 'op_plan', 'op_project', 'eco_class', 'proj_addr', 'start_year', 'end_year',
                     'est_total', 'volume', 'unit_price', 'unit', 'est_annual', 'prev_credit', 'prev_perf', 'next_credit')
        self._omrani_widgets = {}
        for f in schema.fields:
            if schema.key == 'PS' and f.key == 'resident':
                continue          # کادر «گام اول» جداگانه، قبل از مشخصات پرسنل
            val = self.work.get(f.key)
            if f.ro and not val and self.is_new and schema.number:
                val = ''
            if schema.key in ('FN', 'J') and f.key == 'category':
                # ماده ۹ اصلاحات ۸٫۰ + بخش ۸ سند الزامات: سرفصل بودجه با فیلتر نوع سند (درآمد/هزینه)
                from .budget_picker import BudgetPicker
                w = BudgetPicker(db, val, kind='هزینه' if schema.key == 'J' else None).widget()
            elif schema.key == 'WF' and f.key == 'ref_id':
                # بخش ۳ سند الزامات: اطلاعات مرتبط وابسته به نوع مرجع، با شناسه‌ی یکتا
                w = RefLinkCombo(db, val)
            else:
                w = make_widget(db, f, val, schema_key=schema.key)
            if f.ro and self.is_new and schema.number:
                w.setPlaceholderText('پس از ذخیره خودکار داده می‌شود')
            self.widgets[f.key] = w
            if schema.key == 'PL' and f.key in PL_OMRANI:
                self._omrani_widgets[f.key] = w      # در کادر «پروژه عمرانی» چیده می‌شود
            else:
                self._grid_cells[f.key] = grid.add_field(f.label, w, field_width(f), f.required)
        box = SectionBox('مشخصات %s' % schema.singular, schema.icon)
        box.body.addWidget(grid)
        if schema.key == 'PS':
            # گام اول: انتخاب از بانک اهالی — قبل از همه‌ی فیلدها، بدون مقدار پیش‌فرض، با جستجوی سریع
            step = SectionBox('گام اول — انتخاب از بانک اهالی', 'users')
            step.body.addWidget(hint('اگر فرد در بانک اهالی هست، اینجا بخشی از نام یا کد ملی را بنویسید و انتخاب کنید؛ نام، نام خانوادگی، '
                                     'کد ملی و شماره همراه خودکار پر می‌شود. اگر در بانک نیست، بدون انتخاب، مشخصات را دستی وارد کنید.'))
            rf = schema.field('resident')
            rw = make_widget(db, rf, self.work.get('resident'))
            self.widgets['resident'] = rw
            step.body.addWidget(rw)
            self.host.addWidget(step)
        self.host.addWidget(box)
        if schema.key == 'PL' and self._omrani_widgets:
            self._pl_omrani_box()
        if schema.key == 'DL':
            self._dl_wire(box)
        if schema.key == 'WF':
            self._wf_wire()
        if schema.key == 'J':
            self._j_wire()
        if schema.key == 'PT':
            self._pt_wire()
        # بازخورد: هرجا فیلد «انتخاب از بانک» هست و مورد در بانک نیست، با «+ جدید» همان‌جا ثبت می‌شود
        self._wire_quick_add()
        if schema.key in ('FN', 'J'):
            # نسخه ۸٫۲ (بازخورد ۳) + بخش ۸ سند الزامات: پیشنهاد هوشمند سرفصل با فیلتر نوع سند
            self._fn_suggest_box(db)
        if schema.key == 'HH':
            # اعضای خانوار از بانک اهالی (همان «شماره خانوار») — همیشه روّیت می‌شود
            self.host.addWidget(self._hh_members_box())
        self.summary = QLabel('')
        self.summary.setWordWrap(True)
        self.summary.setObjectName('hint')
        self.host.addWidget(self.summary)
        self.subs = []
        for s in schema.subs:
            self.work.setdefault(s.key, [])
            ed = SubTableEditor(db, s, self.work[s.key], on_change=self._update_summary)
            self.subs.append(ed)
            self.host.addWidget(ed)
        self.att = None
        if schema.attachments:
            self.att = AttachmentsBox(ctx, self.work)
            self.host.addWidget(self.att)
        self.host.addStretch(1)
        row = QHBoxLayout()
        row.addWidget(button('ذخیره', on_click=self._save))
        row.addWidget(button('انصراف', 'secondary', self.reject))
        if schema.key == 'PR':
            row.addWidget(button('انتخاب ملک از روی نقشه', 'secondary', self._pick_from_map, 'map'))
        if schema.key == 'PY' and not self.is_new:
            row.addWidget(button('نمایش و چاپ فیش', 'secondary', self._show_slip, 'print'))
        if schema.key == 'MF' and not self.is_new:
            row.addWidget(button('چاپ مفاصاحساب', 'secondary', self._print_clearance, 'print'))
        if not self.is_new:
            if schema.referral and 'WF' in self.repo.db:
                row.addWidget(button('ارجاع این مورد', 'secondary', self._refer))
            if self.repo.user['role'] == 'dehyar':
                row.addWidget(button('سوابق تغییرات', 'secondary', lambda: HistoryDialog(self.repo.db, schema.key, self.work['id'], self).exec(), 'clock'))
            if schema.key == 'CP':
                row.addWidget(button('ارجاع به شورا', 'secondary', self._to_council))
            if schema.key == 'PR':
                row.addWidget(button('پرونده‌ها و سوابق ملک', 'secondary', self._property_history))
            if schema.key == 'WF' and str(self.work.get('ref_id') or ''):
                row.addWidget(button('باز کردن مورد مرتبط', 'secondary', self._open_linked, 'search'))
            if schema.key == 'J' and str(self.work.get('pay_status') or '') == 'پرداخت‌نشده':
                row.addWidget(button('ثبت تسویه بدهی', 'secondary', self._settle_journal, 'card'))
            if schema.key == 'J':
                row.addWidget(button('چاپ سند هزینه', 'secondary', self._print_journal, 'print'))
        row.addStretch(1)
        if not self.is_new and self.repo.user['role'] == 'dehyar':
            row.addWidget(button('حذف', 'danger', self._delete))
        outer.addLayout(row)
        self._update_summary()
        for f in schema.fields:
            w = self.widgets[f.key]
            if isinstance(w, QLineEdit):
                w.textChanged.connect(self._update_summary)
            elif isinstance(w, QComboBox):
                w.currentTextChanged.connect(self._update_summary)
        # ماده ۲۷ و ۱۳ اصلاحات ۷٫۸: انتخابگر واحد بانک اهالی در همه‌ی فرم‌ها + پر کردن خودکار فیلدهای دستی
        for f in schema.fields:
            w = self.widgets.get(f.key)
            if isinstance(w, ResidentPicker):
                w.picked_cb = lambda r, fk=f.key: self._resident_picked(fk, r)
        # فرم حقوق: با تغییر ماه، روزهای کارکرد همان ماه خودکار می‌آید (۳۱/۳۰/۲۹) و قابل تغییر است
        if schema.key == 'PY':
            mw, wdw = self.widgets.get('month'), self.widgets.get('work_days')
            if mw is not None and wdw is not None and hasattr(mw, 'textChanged'):
                mw.textChanged.connect(self._auto_work_days)
                self._auto_work_days()
        # فرم خانوار: با تغییر شماره خانوار، فهرست اعضا از بانک اهالی تازه می‌شود
        if schema.key == 'HH' and hasattr(self, '_hh_no_edit'):
            self._hh_no_edit.textChanged.connect(lambda *_: self._hh_members_fill())
        # فرم خدمات (نسخه ۷٫۷): با انتخاب تعرفه، واحد و بها خودکار می‌آید و مبلغ کل = مقدار × بها
        if schema.key == 'SV':
            self._sv_wire()
        # فرم ملک: نام خیابان/کوچه/پلاک از بانک خیابان‌ها هنگام ورود لیست می‌شود (ماده ۱۸)
        if schema.key == 'PR':
            self._attach_geo_completers()

    def _auto_work_days(self, *_):
        """روزهای کارکرد ماه: شش‌ماهه اول ۳۱، شش‌ماهه دوم ۳۰، اسفند کبیسه ۳۰ و سال معمولی ۲۹.
        پاره‌وقت (دستورالعمل ۱۴۰۵ ماده ۱۷): ۱۷ تا ۲۷ روز بر اساس جمعیت روستا."""
        from ..domain import payroll as PAY
        wdw, mw = self.widgets.get('work_days'), self.widgets.get('month')
        if wdw is None or mw is None or not hasattr(wdw, 'setText'):
            return
        m = en(mw.text()) if hasattr(mw, 'text') else ''
        if not m.strip():
            wdw.setText('')
            return
        dim = PAY.month_days(m)
        days = dim
        try:
            pid = self.widgets.get('person').currentData() if hasattr(self.widgets.get('person'), 'currentData') else ''
            per = next((x for x in self.repo.db.get('PS') or [] if str(x.get('id')) == str(pid or '')), None)
            if per and str(per.get('work_type') or PAY.WORK_TYPES[0]).strip() == PAY.WORK_TYPES[1]:
                p = PAY.params(self.repo.db)
                days = PAY.parttime_days(p.get('village_population'), dim)
        except Exception:  # noqa: BLE001
            pass
        wdw.setText(fa(days))

    # ---------------------------------------------------------------- خدمات (نسخه ۷٫۷)
    def _sv_wire(self):
        """اتصال زنده‌ی فرم خدمات: تعرفه → واحد و بها؛ مقدار × بها → مبلغ کل؛ مشتری → نام."""
        kw, uw, qw, pw, aw = (self.widgets.get(k) for k in ('kind', 'unit', 'qty', 'price', 'amount'))
        if kw is not None:
            kw.currentTextChanged.connect(self._sv_tariff)
        for w in (qw, pw):
            if w is not None and hasattr(w, 'textChanged'):
                w.textChanged.connect(self._sv_amount)
        for lk, key in (('resident', 'resident'), ('org', 'org')):
            w = self.widgets.get(lk)
            if w is not None and isinstance(w, QComboBox):
                w.activated.connect(lambda *_i, k=key: self._sv_customer(k))

    def _sv_tariff(self, *_):
        from ..domain import tariffs as TR
        name = self.widgets['kind'].currentText() if self.widgets.get('kind') else ''
        t = TR.get(self.repo.db, name)
        if not t:
            return
        uw, pw = self.widgets.get('unit'), self.widgets.get('price')
        if uw is not None and hasattr(uw, 'setText'):
            uw.setText(t.get('unit') or '')
        if pw is not None and hasattr(pw, 'setValue') and not pw.value():
            pw.setValue(fa(int(t.get('price') or 0)))
        self._sv_amount()

    def _sv_amount(self, *_):
        qw, pw, aw = self.widgets.get('qty'), self.widgets.get('price'), self.widgets.get('amount')
        if None in (qw, pw, aw):
            return
        try:
            total = num(en(qw.text())) * num(en(pw.value() if hasattr(pw, 'value') else pw.text()))
        except Exception:
            return
        if total > 0 and hasattr(aw, 'setValue'):
            aw.setValue(fa(int(round(total))))

    def _sv_customer(self, key):
        """نام مشتری از بانک اهالی/دستگاه‌ها خودکار در «نام مشتری» می‌آید."""
        w = self.widgets.get(key)
        if w is None:
            return
        rid = w.current_id() if hasattr(w, 'current_id') else (w.currentData() if isinstance(w, QComboBox) else '')
        db = self.repo.db
        if key == 'resident':
            from ..domain import residents as R
            r = R.find_by_id(db, rid) if rid else None
            title = R.full_name(r) if r else ''
        else:
            from ..domain import orgs as ORG
            o = next((x for x in db.get('OR') or [] if str(x.get('id')) == str(rid or '')), None)
            title = (o or {}).get('name') or ''
        cw = self.widgets.get('customer_name')
        if title and cw is not None and hasattr(cw, 'setText') and not cw.text().strip():
            cw.setText(title)

    def _attach_geo_completers(self):
        """تکمیل خودکار نام خیابان/کوچه/پلاک از بانک خیابان‌ها (ماده ۱۸ + ماده ۴ اصلاحات ۸٫۰):
        کوچه فقط از خیابان تایپ‌شده و پلاک فقط از کوچه تایپ‌شده پیشنهاد می‌شود — پیشنهادِ بی‌ربط
        (کوچه‌های خیابان‌های دیگر) در کادر کوچه/پلاک هرگز نشان داده نمی‌شود."""
        db = self.repo.db

        def set_model(w, names):
            if not isinstance(w, QLineEdit):
                return
            names = sorted(set(n for n in names if n))
            if not names:
                w.setCompleter(None)
                return
            comp = QCompleter(names, w)
            comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            comp.setFilterMode(Qt.MatchFlag.MatchContains)
            w.setCompleter(comp)

        st, al, pl = (self.widgets.get(k) for k in ('street', 'alley', 'plak'))
        set_model(st, GEO.names_for(db, 'street'))

        def upd_alley():
            street = st.text().strip() if isinstance(st, QLineEdit) else ''
            set_model(al, GEO.names_for(db, 'alley', street) if street else [])

        def upd_plak():
            alley = al.text().strip() if isinstance(al, QLineEdit) else ''
            set_model(pl, GEO.names_for(db, 'plak', alley) if alley else [])

        upd_alley()
        upd_plak()
        if isinstance(st, QLineEdit):
            st.textEdited.connect(upd_alley)
            st.editingFinished.connect(upd_alley)
        if isinstance(al, QLineEdit):
            al.textEdited.connect(upd_plak)
            al.editingFinished.connect(upd_plak)

    def _hh_members_box(self):
        """کادر «اعضای خانوار از بانک اهالی»: افراد دارای همان شماره خانوار در بانک اهالی."""
        from .helpers import hint
        box = SectionBox('اعضای خانوار (از بانک اهالی)', 'users')
        box.body.addWidget(hint('این فهرست از افراد بانک اهالی با همان «شماره خانوار» ساخته می‌شود؛ '
                                'برای افزودن یا ویرایش عضو، شماره خانوار او را در بانک اهالی همین مقدار بگذارید.'))
        self._hh_table = QTableWidget(0, 5)
        self._hh_table.setHorizontalHeaderLabels(['نام و نام خانوادگی', 'کد ملی', 'نسبت', 'شماره همراه', 'تحصیلات'])
        self._hh_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._hh_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._hh_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._hh_table.setMinimumHeight(260)
        self._hh_table.setAlternatingRowColors(True)
        self._hh_table.itemDoubleClicked.connect(self._hh_open_member)
        box.body.addWidget(self._hh_table, 1)
        self._hh_hint = QLabel('')
        self._hh_hint.setObjectName('hint')
        self._hh_hint.setWordWrap(True)
        box.body.addWidget(self._hh_hint)
        no_w = self.widgets.get('no')
        self._hh_no_edit = no_w if hasattr(no_w, 'textChanged') else None
        self._hh_members_fill()
        return box

    def _hh_members_fill(self, *_):
        from ..domain import residents as RSD
        from ..domain.textutil import fa as _fa
        no = ''
        if self._hh_no_edit is not None:
            no = self._hh_no_edit.text().strip()
        rows = [r for r in self.repo.db.get('H') or [] if no and str(r.get('household_no') or '').strip() == no]
        self._hh_table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [RSD.full_name(r) or 'بدون نام', _fa(r.get('nid') or '—'), r.get('relation') or '—',
                    _fa(r.get('mobile') or '—'), r.get('edu') or '—']
            for j, v in enumerate(vals):
                cell = QTableWidgetItem(str(v))
                if j == 0:
                    cell.setData(Qt.ItemDataRole.UserRole, str(r.get('id')))
                self._hh_table.setItem(i, j, cell)
        self._hh_hint.setText('تعداد اعضا: %s نفر%s' % (_fa(len(rows)), '' if rows else ' — فردی با این شماره خانوار در بانک اهالی پیدا نشد.'))

    def _hh_open_member(self, item):
        rid = item.data(Qt.ItemDataRole.UserRole) if item else None
        if not rid:
            return
        from ..domain import residents as RSD
        r = RSD.find_by_id(self.repo.db, rid)
        if not r:
            return
        from .residents_page import ResidentDialog
        ResidentDialog(self.repo, resident=r, parent=self).exec()

    # --------------------------------------------------------------- محاسبات
    def _resident_picked(self, key, r):
        """با انتخاب فرد از بانک اهالی (ساز و کار واحد ماده ۲۷): شناسه در فیلد پیوندی ذخیره و
        فیلدهای دستی متناظر (نام، نام خانوادگی، کد ملی، تلفن تماس، نشانی و ...) خودکار پر می‌شوند (ماده ۱۳).
        فیلدهای پرشده دست‌نخورده می‌مانند؛ فقط نام نمایشی همیشه به‌روز می‌شود."""
        self.work[key] = r.get('id')
        from ..domain import residents as R
        full = R.full_name(r)
        mapping = {'applicant_name': full, 'customer_name': full, 'owner_name': full,
                   'name': r.get('name'), 'family': r.get('family'), 'nid': r.get('nid'),
                   'father': r.get('father'), 'phone': r.get('mobile'), 'mobile': r.get('mobile'),
                   'address': r.get('address'), 'postal': r.get('postal')}
        for fk, val in mapping.items():
            if fk == key or not val:
                continue
            w = self.widgets.get(fk)
            if w is None or not hasattr(w, 'setText'):
                continue
            if fk in ('applicant_name', 'customer_name', 'owner_name') or not str(w.text() or '').strip():
                w.setText(str(val))
                self.work[fk] = str(val)

    def _resident_autofill(self, *_):
        """در فرم پرسنل، با انتخاب فرد از بانک اهالی سایر مشخصات خودکار در فیلدها قرار می‌گیرند."""
        rw = self.widgets.get('resident')
        if not isinstance(rw, QComboBox):
            return
        rid = rw.currentData()
        if rid in (None, '', 0, '0'):
            return
        from ..domain import residents as R
        r = R.find_by_id(self.repo.db, rid)
        if not r:
            return
        for key, val in (('name', r.get('name')), ('family', r.get('family')),
                         ('nid', r.get('nid')), ('phone', r.get('mobile'))):
            w = self.widgets.get(key)
            if val and w is not None and hasattr(w, 'setText'):
                w.setText(str(val))

    def collect(self):
        rec = dict(self.work)
        for f in self.schema.fields:
            if f.ro and self.is_new:
                continue
            if f.ro:
                continue
            rec[f.key] = read_widget(f, self.widgets[f.key])
        return rec

    def _fn_suggest_box(self, db):
        """پیشنهاد هوشمند سرفصل بودجه سند مالی/سند جاری (بخش ۸ سند الزامات):
        فیلتر قطعی نوع سند (درآمد/هزینه) همیشه اعمال می‌شود و پیشنهادها نمی‌توانند نقضش کنند."""
        from .widgets import SectionBox as _SB
        from .budget_suggest import BudgetSuggest
        bp = getattr(self.widgets.get('category'), '_budget_picker', None)
        sugbox = _SB('پیشنهاد هوشمند سرفصل بودجه (محوریت بودجه)', 'chart')
        sugbox.body.addWidget(hint('بر اساس شرح سند، طرف حساب و نوع سند پیشنهاد می‌شود؛ فقط سرفصل‌های هم‌نوع با سند پیشنهاد می‌شوند. با انتخاب هر گزینه، کادر «سرفصل بودجه» بالای فرم پر می‌شود.'))
        kind_w = self.widgets.get('kind')
        is_j = self.schema.key == 'J'
        pw = self.widgets.get('party')

        def _src_text():
            parts = []
            dw = self.widgets.get('desc')
            if dw is not None and hasattr(dw, 'toPlainText'):
                parts.append(dw.toPlainText())
            if pw is not None:
                if hasattr(pw, 'currentText'):
                    parts.append(pw.currentText())
                elif hasattr(pw, 'text'):
                    parts.append(pw.text())
            return ' '.join(x for x in parts if x)

        sug = BudgetSuggest(db, kind='هزینه' if is_j else None,
                            on_pick=(lambda lab: bp.setText(lab)) if bp is not None else None)
        sugbox.body.addWidget(sug)
        self._fn_sug = sug

        def _kind_now():
            if is_j:
                return 'هزینه'
            t = kind_w.currentText() if kind_w is not None else ''
            return t if t in ('درآمد', 'هزینه') else None

        def refresh():
            sug.set_kind(_kind_now())
            sug.update_for(_src_text(), force=True)

        dw = self.widgets.get('desc')
        if dw is not None and hasattr(dw, 'textChanged'):
            dw.textChanged.connect(lambda: sug.update_for(_src_text()))
        if pw is not None and hasattr(pw, 'currentIndexChanged'):
            pw.currentIndexChanged.connect(lambda *_: refresh())
        elif pw is not None and hasattr(pw, 'textChanged'):
            pw.textChanged.connect(lambda: sug.update_for(_src_text()))
        if kind_w is not None and hasattr(kind_w, 'currentTextChanged'):
            kind_w.currentTextChanged.connect(lambda *_: refresh())
        # فیلتر قطعی کادر سرفصل با نوع سند هم هماهنگ می‌شود (بخش ۸–۴ سند الزامات)
        if bp is not None and not is_j and kind_w is not None:
            kind_w.currentTextChanged.connect(
                lambda *_: bp.set_kind(_kind_now()))
            bp.set_kind(_kind_now())
        # انتخاب خودکار با کد کامل: کرسر به فیلد بعدی می‌رود (بخش ۸–۳ سند الزامات)
        if bp is not None:
            bp.on_auto = lambda: self._focus_next('category')
        self.host.addWidget(sugbox)

    def _focus_next(self, key):
        """انتقال کرسر به فیلد بعدی (بعد از انتخاب خودکار سرفصل با کد کامل)."""
        keys = [f.key for f in self.schema.fields if f.key in self.widgets]
        try:
            i = keys.index(key)
        except ValueError:
            return
        for k in keys[i + 1:]:
            w = self.widgets.get(k)
            if w is not None and hasattr(w, 'setFocus'):
                w.setFocus()
                return

    # ------------------------------ ثبت سریع مورد جدید از داخل فرم (بازخورد: موردی که در بانک نیست)
    def _quick_add_H(self, text=''):
        """ثبت سریع فرد در بانک اهالی؛ رکورد تازه یا None."""
        from .residents_page import ResidentDialog
        self.repo.pull()
        dlg = ResidentDialog(self.repo, seed={'name': text}, parent=self)
        dlg.exec()
        return dlg.resident or None

    def _quick_add_bank(self, f, w):
        """ثبت سریع مورد جدید در بانک پیوندی غیر از اهالی (طرف حساب، دستگاه، پرسنل و ...):
        پنجره‌ی همان فرم با پیش‌پر کردن نام از متن تایپ‌شده باز می‌شود؛ پس از ثبت،
        مورد تازه انتخاب می‌شود و فرم جاری دست‌نخورده می‌ماند."""
        from ..domain.schemas import SCHEMAS as SCH
        target = SCH.get(f.link)
        if target is None:
            return
        typed = ''
        try:
            typed = str(w.lineEdit().text() if hasattr(w, 'lineEdit') and w.lineEdit() else w.currentText() or '').strip()
        except Exception:
            typed = ''
        if isinstance(typed, str) and typed and any(t == typed for t, _r, _rec in (w._rows if isinstance(w, LazyLinkCombo) else [])):
            return                      # همان انتخاب قبلی؛ نیازی به ثبت جدید نیست
        dlg = RecordDialog(self.ctx, target, prefill={'name': typed} if any(x.key == 'name' for x in target.fields) else None, parent=self)
        if not dlg.exec():
            return
        rec = dlg.result_record
        if not rec:
            return
        self.repo.pull()
        fresh = next((x for x in self.repo.db.get(target.key) or [] if str(x.get('id')) == str(rec.get('id'))), rec)
        title = RC.display_label(self.repo.db, target.key, fresh) or str(rec.get('name') or '')
        if isinstance(w, LazyLinkCombo):
            w.append_row(title, str(rec.get('id')))
        else:
            for i in range(w.count()):
                if str(w.itemData(i)) == str(rec.get('id')):
                    w.setCurrentIndex(i)
                    return
            w.addItem(title, str(rec.get('id')))
            w.setCurrentIndex(w.count() - 1)
        info(self, 'مورد جدید در بانک «%s» ثبت و انتخاب شد.' % target.singular)

    def _wire_quick_add(self):
        """بازخورد: وقتی موردی در بانک اطلاعات وجود ندارد (فرد اهالی، طرف حساب، دستگاه و ...)
        لازم نیست کاربر به بانک مربوطه برود؛ با زدن «+ جدید» کنار فیلد یا آیکون + در کادر
        انتخاب اهالی، پنجره‌ی ثبت مورد جدید همان‌جا باز می‌شود و پس از ثبت، انتخاب می‌شود."""
        for f in self.schema.fields:
            if f.kind != 'link':
                continue
            w = self.widgets.get(f.key)
            if w is None:
                continue
            if isinstance(w, ResidentPicker):
                w.quick_add_cb = self._quick_add_H
                continue
            if isinstance(w, (LazyLinkCombo, SearchCombo)):
                b = button('+ جدید', 'secondary', lambda _=None, ff=f, ww=w: self._quick_add_bank(ff, ww), 'plus')
                b.setToolTip('اگر مورد موردنظر در بانک نیست، با همین دکمه ثبتش کنید')
                b.setFixedHeight(26)
                cell = self._grid_cells.get(f.key)
                if cell is not None and hasattr(cell, 'layout') and cell.layout() is not None:
                    cell.layout().addWidget(b)
                else:
                    self.host.addWidget(b)

    def _pt_wire(self):
        """تعریف طرف حساب: با انتخاب از بانک اهالی، نام، کد ملی و تلفن خودکار پر می‌شود."""
        rw = self.widgets.get('resident')
        if not isinstance(rw, ResidentPicker):
            return

        def fill(rec):
            if not rec:
                return
            pairs = [('name', '%s %s' % (rec.get('name') or '', rec.get('family') or '').strip()),
                     ('nid', rec.get('nid') or ''), ('phone', rec.get('mobile') or '')]
            for key, val in pairs:
                if not val:
                    continue
                tgt = self.widgets.get(key)
                if tgt is not None and hasattr(tgt, 'setText') and not str(tgt.text() or '').strip():
                    tgt.setText(str(val))

        rw.picked_cb = fill

    # -------------------------------------------------- بخش ۱۴: پروژه عمرانی برنامه سال آتی
    OMRANI_AUTO = {'op_task': 'تملک دارایی ها', 'op_program': 'ساختمان و سایر محدثات',
                   'op_plan': 'احداث خیابان و بهسازی معابر روستا'}

    def _pl_omrani_box(self):
        obox = SectionBox('اطلاعات پروژه عمرانی (طبقه‌بندی عملیاتی و اقتصادی، برآورد و اعتبار سالانه)', 'tool')
        obox.body.addWidget(hint('این کادر فقط برای «نوع برنامه: پروژه عمرانی» تکمیل می‌شود؛ اطلاعات پایه پروژه از '
                                 'اطلاعات مالی سالانه تفکیک است و اعتبار/عملکرد هر سال در جدول پایین فرم ثبت می‌شود.'))
        og = FlowGrid()
        for f in self.schema.fields:
            w = self._omrani_widgets.get(f.key)
            if w is not None:
                og.add_field(f.label, w, field_width(f), f.required)
        obox.body.addWidget(og)
        self.host.addWidget(obox)
        self._omrani_box = obox
        ptw = self.widgets.get('ptype')
        tw = self.widgets.get('title')
        bw = self.widgets.get('budget')
        bp = getattr(bw, '_budget_picker', None)          # BudgetPicker داخل قاب
        self._pl_proj_prev = str(self.work.get('op_project') or '')

        def autofill(*_):
            """بازخورد: با انتخاب «پروژه عمرانی» و سرفصل بودجه، طبقه‌بندی عملیاتی خودکار پر می‌شود:
            وظیفه=تملک دارایی‌ها، برنامه=ساختمان و سایر محدثات، طرح=احداث خیابان و بهسازی معابر روستا؛
            عنوان پروژه = همان عنوان برنامه (برنامه سال آتی)."""
            on = str(ptw.currentText() or '').strip() == 'پروژه عمرانی' if ptw is not None else True
            obox.setVisible(on)
            if not on:
                return
            bg = ''
            if bp is not None and hasattr(bp, 'text'):
                bg = str(bp.text() or '').strip()
            elif bw is not None and hasattr(bw, 'text'):
                bg = str(bw.text() or '').strip()
            if not bg:
                return
            for key, val in self.OMRANI_AUTO.items():
                w = self._omrani_widgets.get(key)
                if w is not None and hasattr(w, 'text') and not str(w.text() or '').strip():
                    w.setText(val)
            # عنوان پروژه = عنوان برنامه (همراه تغییر عنوان برنامه هم به‌روز می‌شود، مگر کاربر دستی تغییرش داده باشد)
            opw = self._omrani_widgets.get('op_project')
            title = str(tw.text() or '').strip() if tw is not None else ''
            if opw is not None and hasattr(opw, 'setText') and title:
                cur = str(opw.text() or '').strip()
                if not cur or cur == getattr(self, '_pl_proj_prev', ''):
                    opw.setText(title)
                self._pl_proj_prev = cur or title

        def on_title(*_):
            if ptw is not None and str(ptw.currentText() or '').strip() == 'پروژه عمرانی':
                autofill()

        if ptw is not None and hasattr(ptw, 'currentTextChanged'):
            ptw.currentTextChanged.connect(autofill)
        if bp is not None and hasattr(bp, 'editingFinished'):
            bp.editingFinished.connect(autofill)
        if tw is not None and hasattr(tw, 'textChanged'):
            tw.textChanged.connect(on_title)
        autofill()

    # -------------------------------------------------- بخش ۱: بازطراحی پنجره اقدام جدید
    def _dl_wire(self, box):
        # بازخورد: تاریخ به‌صورت پیش‌فرض «امروز» پر می‌شود (نیازی به دکمه‌ی امروز نیست)؛ فقط دکمه‌ی
        # «روز قبل» باقی می‌ماند که با هر کلیک یک روز به عقب می‌رود (قابل استفاده برای چند روز گذشته).
        qrow = QHBoxLayout()
        ql = QLabel('انتخاب سریع تاریخ:')
        ql.setObjectName('hint')
        qrow.addWidget(ql)
        qrow.addWidget(button('روز قبل', 'secondary', self._dl_prev_day, 'calendar'))
        qrow.addStretch(1)
        box.body.addLayout(qrow)
        cat_w, kind_w = self.widgets.get('cat'), self.widgets.get('kind')

        def fill_kind(*_):
            if cat_w is None or kind_w is None:
                return
            cat = str(cat_w.currentText() or '').strip()
            items = DL_KINDS.get(cat, [])
            cur = str(kind_w.currentText() or '').strip()
            kind_w.blockSignals(True)
            kind_w.clear()
            kind_w.addItem('', '')
            for c in items:
                kind_w.addItem(c)
            if cur and kind_w.findText(cur) < 0:
                kind_w.addItem(cur)          # مقدار قدیمی رکوردهای قبل حفظ می‌شود
            kind_w.setCurrentText(cur)
            kind_w.blockSignals(False)

        if cat_w is not None and hasattr(cat_w, 'currentTextChanged'):
            cat_w.currentTextChanged.connect(fill_kind)
        fill_kind()
        ak_w = self.widgets.get('actor_kind')
        ap_w = self.widgets.get('actor_person')
        am_w = self.widgets.get('actor_member')

        def sync_actor(*_):
            k = str(ak_w.currentText() or '').strip() if ak_w is not None else 'دهیار'
            for w, want in ((ap_w, 'پرسنل'), (am_w, 'عضو شورا')):
                if w is not None:
                    w.setEnabled(k == want)
                    w.setToolTip('فقط با انتخاب «%s» در «اقدام‌کننده» فعال می‌شود.' % want if k != want else '')

        if ak_w is not None and hasattr(ak_w, 'currentTextChanged'):
            ak_w.currentTextChanged.connect(sync_actor)
        sync_actor()
        fo_w = self.widgets.get('follow')
        fd_w = self.widgets.get('follow_date')
        ft_w = self.widgets.get('follow_time')

        def sync_follow(*_):
            on = bool(fo_w.isChecked()) if fo_w is not None else True
            for w in (fd_w, ft_w):
                if w is not None:
                    w.setEnabled(on)

        if fo_w is not None and hasattr(fo_w, 'toggled'):
            fo_w.toggled.connect(sync_follow)
        sync_follow()

    def _dl_prev_day(self):
        """هر کلیک، تاریخ کادر «تاریخ» را یک روز عقب می‌برد؛ مبنای محاسبه مقدار فعلی کادر است،
        بنابراین با چند بار کلیک می‌توان به روزهای گذشته رفت. اگر کادر خالی یا نامعتبر بود از امروز شروع می‌شود."""
        dw = self.widgets.get('date')
        if dw is None or not hasattr(dw, 'setText'):
            return
        cur = str(dw.text() or '').strip()
        base = cur if add_days(cur, 0) else today()
        dw.setText(fa(add_days(base, -1)))

    # -------------------------------------------------- بخش ۳: ارجاع جدید وابسته به نوع مرجع
    def _wf_wire(self):
        rk_w = self.widgets.get('ref_kind')
        rl_w = self.widgets.get('ref_id')
        rt_w = self.widgets.get('ref_title')
        if not isinstance(rl_w, RefLinkCombo) or rk_w is None:
            return

        def on_pick(title):
            if title and rt_w is not None and hasattr(rt_w, 'setText'):
                rt_w.setText(str(title))

        rl_w._on_pick = on_pick

        def sync_kind(*_):
            rl_w.set_kind(str(rk_w.currentText() or ''))

        rk_w.currentTextChanged.connect(sync_kind)
        sync_kind()
        if self.work.get('ref_id'):
            rl_w.set_id(self.work.get('ref_id'))

    # -------------------------------------------------- بخش ۱۰: سند جاری — پر کردن خودکار از طرف‌های حساب
    def _j_wire(self):
        from ..domain import journal as JR
        pw = self.widgets.get('party')
        db = self.repo.db

        def fill(*_):
            pid = ''
            if pw is not None:
                if hasattr(pw, 'current_id'):
                    pid = pw.current_id()
                elif isinstance(pw, QComboBox):
                    pid = str(pw.currentData() or '')
            p = next((x for x in db.get('PT') or [] if str(x.get('id')) == str(pid or '')), None) if pid else None
            if not p:
                return
            ib = JR.default_iban(db, p.get('id'))
            for key, val in (('person', p.get('name') or ''), ('person_nid', p.get('nid') or ''), ('iban', ib)):
                if not val:
                    continue
                w = self.widgets.get(key)
                if w is not None and hasattr(w, 'setText') and not str(w.text() or '').strip():
                    w.setText(str(val))

        if pw is not None and hasattr(pw, 'currentIndexChanged'):
            pw.currentIndexChanged.connect(fill)
        fill()

    def _show_slip(self):
        """فیش حقوقی ذخیره‌شده‌ی همین رکورد: پیش‌نمایش در پنجره‌ی برنامه (نه مرورگر) با چاپ،
        ذخیره PDF و ذخیره Word (اگر قالب Word تعریف شده باشد)."""
        from ..domain import payroll as PAY
        from .slips_dialog import SlipPreviewDialog
        entry = next((e for e in self.repo.db.get('PY') or [] if str(e.get('id')) == str(self.work.get('id'))), None)
        if entry is None:
            warn(self, 'فیش پیدا نشد؛ ابتدا رکورد را ذخیره کنید.')
            return
        SlipPreviewDialog(self.ctx, [entry], self, title='پیش‌نمایش فیش حقوقی').exec()

    def _pick_from_map(self):
        """چهار گوشه‌ی ملک را روی نقشه‌ی کالیبره‌شده انتخاب می‌کند و مختصات X/Y (و نقطه‌ی موقعیت) را خودکار در فرم می‌نویسد."""
        from .map_dialog import MapDialog
        stub = {'vals': {}}
        MapDialog(self.ctx, stub, self, mode='approx', pick=True).exec()
        v, n = stub['vals'], 0
        for i in range(1, 5):
            for ax in ('x', 'y'):
                self.n_set('%s%d' % (ax, i), v.get('%s نقطه %s' % (ax.upper(), fa(i))))
        for ax in ('x', 'y'):
            self.n_set(ax + 'p', v.get('%s نقطه موقعیت ملک' % ax.upper()))

    def n_set(self, key, value):
        w = self.widgets.get(key)
        if value and w is not None:
            if hasattr(w, 'set_id'):                                      # LazyLinkCombo
                w.set_id(value)
                return
            if hasattr(w, 'findData') and hasattr(w, 'setCurrentIndex'):   # فیلد پیوندی (SearchCombo)
                for i in range(w.count()):
                    if str(w.itemData(i)) == str(value):
                        w.setCurrentIndex(i)
                        return
                return
            if hasattr(w, 'setText'):
                w.setText(str(value))

    def _update_summary(self, *_):
        try:
            lines = RC.summary_lines(self.repo.db, self.schema, self.collect())
        except Exception:
            lines = []
        self.summary.setText('\n'.join(lines))

    # --------------------------------------------------------------- عملیات
    def _save(self):
        self.repo.pull()
        db = self.repo.db
        rec = self.collect()
        errs = RC.validate(db, self.schema, rec)
        if errs:
            warn(self, '\n'.join(errs[:8]))
            return
        if self.is_new and self.schema.number:
            RC.assign_number(db, self.schema, rec)
        if self.schema.key == 'CP' and rec.get('status') in ('انجام شد', 'مختومه / رد') and not str(rec.get('result') or '').strip():
            if not confirm(self, 'برای وضعیت نهایی، «نتیجه اقدامات» ثبت نشده است. همین‌طور ذخیره شود؟', 'ذخیره', 'بازگشت'):
                return
        RC.upsert(db, self.schema, rec)
        if self.schema.key == 'J':
            # بخش ۱۰ سند الزامات: آثار مالی سند جاری (سند هزینه + گردش تنخواه/بدهی) خودکار ثبت می‌شود
            try:
                from ..domain import journal as JR
                JR.sync(db, rec, self.repo.user.get('name', ''))
            except Exception:
                pass
        # بانک خیابان‌ها/کوچه‌ها/پلاک‌ها: هر مقدار تازه‌ی خیابان، کوچه و پلاک در بانک ثبت می‌شود (ماده ۱۸)
        if self.schema.key == 'PR':
            try:
                self._check_plate_owner(db, rec)
                GEO.capture(db, rec)
            except Exception:
                pass
        self.repo.save()
        self.result_record = rec
        if self.att:
            self.att.finalize(True)
        self.accept()

    def _check_plate_owner(self, db, rec):
        """ماده ۱۵ اصلاحات: اگر پلاک ملک قبلاً به کس دیگر تعلق گرفته، با تایید کاربر مالک جایگزین می‌شود."""
        plak = str(rec.get('plak') or '').strip()
        if not plak:
            return
        nid = name = ''
        owners = rec.get('owners') or []
        if owners:
            from ..domain.residents import find, full_name
            r = find(db.get('H') or [], owners[0].get('resident'))
            if r:
                nid, name = str(r.get('nid') or '').strip(), full_name(r)
        c = GEO.plate_owner_conflict(db, plak, nid=nid, owner=name,
                                     alley=str(rec.get('alley') or ''), street=str(rec.get('street') or ''))
        if not c:
            return
        _rec, prev = c
        if confirm(self, 'پلاک «%s» متعلق به %s است؛ مالک پلاک به «%s» تغییر کند؟' %
                   (plak, prev, name or 'مالک جدید'), 'تغییر مالک پلاک', 'انصراف'):
            GEO.set_plate_owner(db, plak, owner=name, nid=nid,
                                alley=str(rec.get('alley') or ''), street=str(rec.get('street') or ''))

    def reject(self):
        if self.att:
            self.att.finalize(False)
        super().reject()

    def _delete(self):
        if confirm(self, 'این %s به «حذف شده‌ها» منتقل شود؟\n\nاز بخش تنظیمات ← حذف شده‌ها می‌توانید آن را بازگردانید؛ '
                         'حذف قطعی فقط از همان بخش انجام می‌شود.' % self.schema.singular):
            self.repo.pull()
            RC.delete(self.repo.db, self.schema, self.work['id'], self.repo.user.get('name', ''))
            self.repo.save()
            if self.att:
                self.att.finalize(False)     # پیوست‌ها با رکورد به سطل می‌روند؛ فقط در حذف قطعی پاک می‌شوند
            self.deleted = True
            self.accept()

    def _print_clearance(self):
        """چاپ مفاصاحساب برای ساکن انتخاب‌شده در فرم مفاصاحساب."""
        from ..domain import clearance as CL
        from .helpers import open_html
        rid = self.widgets['resident'].currentData() if hasattr(self.widgets.get('resident'), 'currentData') else ''
        r = next((x for x in self.repo.db.get('H') or [] if str(x.get('id')) == str(rid or self.work.get('resident'))), None) \
            or next((x for x in self.repo.db.get('H') or [] if str(x.get('id')) == str(self.work.get('resident'))), None)
        if not r:
            warn(self, 'ابتدا ساکن را ذخیره کنید و ساکن معتبری انتخاب شده باشد.')
            return
        open_html(CL.html(self.repo.db, r, notes=self.widgets.get('notes').toPlainText() if self.widgets.get('notes') else ''), 'clearance')

    def _refer(self):
        from ..domain.schemas import SCHEMAS
        db = self.repo.db
        wf = RC.new_record(db, SCHEMAS['WF'], self.repo.user, numbered=False)
        wf.update(ref_kind=REF_KIND.get(self.schema.key, 'سایر'), ref_id=self.work['id'], from_=self.repo.user['name'],
                  ref_title=RC.record_title(db, self.schema, self.work), subject='پیگیری: ' + RC.record_title(db, self.schema, self.work))
        d = RecordDialog(self.ctx, SCHEMAS['WF'], None, self, prefill={k: wf[k] for k in ('ref_kind', 'ref_id', 'from_', 'ref_title', 'subject')})
        d.exec()

    def _open_linked(self):
        """بخش ۳ سند الزامات: باز کردن مستقیم رکورد مرتبط به ارجاع (با شناسه‌ی یکتا)."""
        from ..domain.schemas import REF_SRC
        db = self.repo.db
        rid = str(self.work.get('ref_id') or '')
        kind = str(self.work.get('ref_kind') or '').strip()
        list_key = REF_SRC.get(kind)
        if not rid or not list_key:
            info(self, 'این ارجاع به رکوردی پیوند نشده است؛ در فرم، «مربوط به» و «اطلاعات مرتبط» را انتخاب کنید.')
            return
        rec = find(db.get(list_key) or [], rid)
        if rec is None:
            warn(self, 'رکورد مرتبط پیدا نشد (ممکن است حذف شده باشد).')
            return
        tab = {'L': 'letters', 'P': 'permit', 'PR': 'properties', 'PJ': 'projects', 'CT': 'contracts',
               'CP': 'complaints', 'DL': 'dailylog', 'FN': 'finance', 'S': 'council', 'H': 'residents'}.get(list_key)
        if tab and hasattr(self.ctx, 'window'):
            self.accept()
            self.ctx.window.go(tab, rid)

    def _settle_journal(self):
        """بخش ۱۰–ب سند الزامات: ثبت تسویه بدهی سند جاری بدون ثبت مجدد هزینه."""
        from ..domain import journal as JR
        from ..domain.jalali import today as _today
        self.repo.pull()
        rec = next((x for x in self.repo.db.get('J') or [] if str(x.get('id')) == str(self.work.get('id'))), self.work)
        ok, msg = JR.settle(self.repo.db, rec, self.repo.user.get('name', ''), pay_date=_today())
        if ok:
            self.repo.save()
            info(self, msg)
            self.accept()
        else:
            warn(self, msg)

    def _print_journal(self):
        """بخش ۱۰ سند الزامات: خروجی چاپی «سند جاری دهیاری» (فرم A4 با امضاها)."""
        from ..domain import journal as JR
        from . import pdf_output
        self.repo.pull()
        rec = next((x for x in self.repo.db.get('J') or [] if str(x.get('id')) == str(self.work.get('id'))), self.work)
        html = JR.doc_html(self.repo.db, [rec])
        pdf_output.preview_or_pdf(self, html, name='سند-جاری-%s' % (rec.get('no') or ''))

    def _to_council(self):
        from ..domain import council as C
        db = self.repo.db
        rec = self.collect()
        req = C.new_request(db)
        req.update(title=rec.get('subject') or '', who=rec.get('applicant_name') or RC.link_title(db, 'H', rec.get('applicant')),
                   phone=rec.get('phone') or '', subject=rec.get('desc') or rec.get('subject') or '')
        if not confirm(self, 'یک درخواست در بخش «شورا» با همین موضوع ثبت شود؟', 'ثبت در شورا', 'انصراف'):
            return
        self.repo.pull()
        C.save_request(self.repo, req)
        info(self, 'درخواست در بخش شورا ثبت شد.')

    def _property_history(self):
        from ..domain import properties as PRP
        rows = PRP.history(self.repo.db, self.work['id'])
        d = QDialog(self)
        d.setWindowTitle('سوابق ملک')
        fit_dialog(d, 720, 420)
        lay = QVBoxLayout(d)
        t = QTableWidget(len(rows), 3)
        t.setHorizontalHeaderLabels(['نوع', 'عنوان', 'تاریخ'])
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        for i, (kind, title_, date, tab, rid) in enumerate(rows):
            for j, v in enumerate([kind, title_, fa(date)]):
                t.setItem(i, j, QTableWidgetItem(str(v)))
        lay.addWidget(t, 1)
        if not rows:
            lay.addWidget(hint('برای این ملک هنوز پرونده یا سابقه‌ای ثبت نشده است.'))
        d.exec()


# ----------------------------------------------------------------------------- صفحه‌ی فهرست
def flag_of(schema, r):
    return RC.flag(schema, r)


class ModulePage(QWidget):
    def __init__(self, ctx, schema):
        super().__init__()
        self.ctx, self.schema = ctx, schema
        root = QVBoxLayout(self)
        # ---- نوار نمودارهای بخش (جمع‌شدنی با فلش)
        self.charts = ChartPanel('نمودارهای این بخش')
        root.addWidget(self.charts)
        box = SectionBox(schema.title, schema.icon)
        top = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText('جستجو در %s...' % schema.title)
        self.search.textChanged.connect(self.fill)
        top.addWidget(self.search, 1)
        self.status = None
        if schema.status:
            self.status = QComboBox()
            self.status.addItem('همه وضعیت‌ها', '')
            for c in schema.field(schema.status).choices:
                self.status.addItem(c, c)
            self.status.currentIndexChanged.connect(self.fill)
            top.addWidget(self.status)
        box.body.addLayout(top)
        row = QHBoxLayout()
        row.addWidget(button('+ %s جدید' % schema.singular, on_click=lambda: self.edit(None)))
        row.addWidget(button('خروجی Excel', 'secondary', self.export_xlsx, 'download'))
        if schema.key == 'FN':
            row.addWidget(button('+ خرید کالا (سند هزینه + ثبت اموال)', 'secondary', self.new_purchase, 'box'))
            row.addWidget(button('صورتحساب بانک و مغایرت‌گیری', 'secondary', self.bank_stmt, 'check'))
            # بخش ۱۰ سند الزامات: امکان مستقل «تهیه سند جاری» در امور مالی
            row.addWidget(button('+ تهیه سند جاری', 'secondary', self.new_journal, 'card'))
        if schema.key == 'J':
            row.addWidget(button('چاپ سند هزینه (بازه تاریخ)', 'secondary', self.print_journal_range, 'printer'))
        if schema.key == 'PL':
            # بخش ۱۴–۶ سند الزامات: گزارش پروژه‌ها و اعتبار موردنیاز هر سال
            row.addWidget(button('گزارش پروژه‌ها و اعتبار هر سال', 'secondary', self.projects_credit_report, 'chart'))
        if schema.key == 'PR':
            row.addWidget(button('بانک خیابان‌ها و پلاک‌ها', 'secondary', self.geo_bank, 'pin'))
        if schema.key == 'PS':
            # ماده ۱۴ اصلاحات ۸٫۰: مرخصی و ماموریت پرسنل با فرم‌های رسمی قابل چاپ
            row.addWidget(button('مرخصی و ماموریت (فرم‌های رسمی)', 'secondary', self.lm_dialog, 'calendar'))
        if schema.key == 'HH':
            row.addWidget(button('بازبینی و ویرایش سریع وضعیت اقتصادی', 'secondary', self.quick_econ, 'check'))
        self.count = QLabel('')
        self.count.setObjectName('hint')
        row.addWidget(self.count)
        row.addStretch(1)
        box.body.addLayout(row)
        root.addWidget(box)
        self.cols = schema.columns()
        self.table = QTableWidget(0, len(self.cols) + 1)
        self.table.setHorizontalHeaderLabels([f.label for f in self.cols] + ['هشدار'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.itemDoubleClicked.connect(self._open_item)
        root.addWidget(self.table, 1)

    def refresh(self):
        self.fill()
        self._fill_charts()

    # ------------------------------------------------------------- نمودارهای بخش
    def _fill_charts(self):
        from ..domain import chartdata as CD
        self.charts.clear()
        try:
            charts = CD.module_charts(self.ctx.repo.db, self.schema.key)
        except Exception:
            charts = []
        for d in charts[:3]:
            card = ChartCard(d.get('title') or '')
            card.setMinimumHeight(210)
            card.set_data(d)
            self.charts.body_layout.addWidget(card, 1)
        self.charts.set_visible_cards(bool(charts))

    def _rows(self):
        return RC.search(self.ctx.repo.db, self.schema, self.search.text(), self.status.currentData() if self.status else '')

    def fill(self, *_):
        db = self.ctx.repo.db
        items = self._rows()
        self.table.setUpdatesEnabled(False)   # بهینه‌سازی سرعت (بازخورد ۲ نسخه ۸٫۵)
        try:
            self.table.setRowCount(len(items))
            for i, r in enumerate(items):
                flag = flag_of(self.schema, r)
                vals = [RC.cell_text(db, self.schema, f, r) for f in self.cols] + [flag]
                for j, v in enumerate(vals):
                    cell = QTableWidgetItem(v)
                    if j == 0:
                        cell.setData(Qt.ItemDataRole.UserRole, str(r.get('id')))
                    if flag:
                        cell.setBackground(QBrush(WARN_BG))
                    self.table.setItem(i, j, cell)
        finally:
            self.table.setUpdatesEnabled(True)
        self.count.setText('تعداد: %s' % fa(len(items)))

    def _open_item(self, item):
        first = self.table.item(item.row(), 0)
        rid = first.data(Qt.ItemDataRole.UserRole) if first else None
        if rid is not None:
            self.open_record(rid)

    def open_record(self, rid):
        self.ctx.repo.pull()
        r = find(self.ctx.repo.db.get(self.schema.key), rid)
        if r is None:
            warn(self, 'این مورد دیگر وجود ندارد؛ فهرست به‌روز شد.')
            self.fill()
            return
        self.edit(r)

    def edit(self, record):
        if record is None:
            self.ctx.repo.pull()
        d = RecordDialog(self.ctx, self.schema, record, self)
        if d.exec():
            self.refresh()          # جدول + نمودارهای بالای بخش هر دو تازه می‌شوند (رفع عدم به‌روزرسانی نمودارها)

    def new_purchase(self):
        """خرید کالا و تجهیزات: با یک اقدام، سند هزینه در امور مالی و مال در بخش اموال ثبت می‌شود."""
        from .purchase_dialog import PurchaseDialog
        d = PurchaseDialog(self.ctx, self)
        if d.exec() and d.saved:
            self.refresh()

    def export_xlsx(self):
        db = self.ctx.repo.db
        items = self._rows()
        heads = [f.label for f in self.cols if True] + ['هشدار']
        rows = [[RC.cell_text(db, self.schema, f, r) for f in self.cols] + [flag_of(self.schema, r)] for r in items]
        data = build_xlsx([(self.schema.title, heads, rows)])
        save_bytes(self, data, '%s-%s.xlsx' % (self.schema.title, today().replace('/', '-')), 'Excel (*.xlsx)')

    def bank_stmt(self):
        """پنجره‌ی صورتحساب بانکی و مغایرت‌گیری (فقط بخش امور مالی)."""
        from .bankstmt_dialog import BankStatementDialog
        BankStatementDialog(self.ctx, self).exec()
        self.refresh()

    def new_journal(self):
        """بخش ۱۰ سند الزامات: تهیه سند جاری از بخش امور مالی."""
        from ..domain.schemas import SCHEMAS
        self.ctx.repo.pull()
        d = RecordDialog(self.ctx, SCHEMAS['J'], None, self)
        if d.exec():
            self.refresh()

    def print_journal_range(self):
        """بخش ۱۰ سند الزامات: سند هزینه‌ی جمعی بازه‌ی تاریخ (با جمع به عدد و حروف و امضاها)."""
        from ..domain import journal as JR
        from ..domain.jalali import norm as _norm, today as _today
        from . import pdf_output
        from .jdate import JalaliDateEdit
        from .qt import QDialog, QVBoxLayout as _QV, QHBoxLayout as _QH, QLabel as _QLabel
        dlg = QDialog(self)
        dlg.setWindowTitle('بازه‌ی سند جاری')
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        fit_dialog(dlg, 380, 150)
        v = _QV(dlg)
        g = FlowGrid()
        d1 = JalaliDateEdit(_today())
        d2 = JalaliDateEdit(_today())
        g.add_field('از تاریخ', d1, 150)
        g.add_field('تا تاریخ', d2, 150)
        v.addWidget(g)
        h = _QH()
        h.addWidget(button('چاپ / PDF', on_click=dlg.accept))
        h.addWidget(button('انصراف', 'secondary', dlg.reject))
        v.addLayout(h)
        if not dlg.exec():
            return
        a, b = _norm(d1.value()), _norm(d2.value())
        if a and b and a > b:
            a, b = b, a
        db = self.ctx.repo.db
        rows = [x for x in db.get('J') or []
                if (not a or _norm(str(x.get('date') or '')) >= a) and (not b or _norm(str(x.get('date') or '')) <= b)]
        if not rows:
            info(self, 'در این بازه سند جاری ثبت نشده است.')
            return
        rows.sort(key=lambda x: str(x.get('date') or ''))
        html = JR.doc_html(db, rows, d_from=a, d_to=b)
        pdf_output.preview_or_pdf(self, html, name='سند-جاری-بازه')

    def projects_credit_report(self):
        """بخش ۱۴–۶ سند الزامات: گزارش پروژه‌های عمرانی و اعتبار موردنیاز هر سال (چاپ/PDF + اکسل)."""
        from ..domain import budget as BG
        from . import pdf_output
        db = self.ctx.repo.db
        heads, rows, total = BG.projects_credit_report(db)
        if not rows:
            info(self, 'برنامه‌ی «پروژه عمرانی» ثبت نشده است؛ برای مشاهده گزارش، نوع برنامه را پروژه عمرانی ثبت کنید.')
            return
        body = ''.join('<tr>%s</tr>' % ''.join('<td>%s</td>' % (fmt(v) if isinstance(v, float) else fa(v) if isinstance(v, int) else str(v)) for v in r) for r in rows)
        html = """<!doctype html><html dir="rtl"><head><meta charset="utf-8"><style>
body{font-family:Tahoma,'Noto Naskh Arabic',sans-serif;font-size:10pt;}
h2{text-align:center;} table{width:100%%;border-collapse:collapse;font-size:9.5pt;}
th,td{border:1pt solid #555;padding:3px 5px;text-align:center;} th{background:#eceff4;}
.tot{font-weight:bold;background:#f6f7f9;}
</style></head><body><h2>گزارش پروژه‌های عمرانی برنامه‌های سال آتی — اعتبار موردنیاز هر سال</h2>
<table><tr>%s</tr>%s</table>
<div class="tot" style="margin-top:8px;padding:6px 9px;border:1pt solid #444;">
جمع برآورد کل: %s ریال · اعتبار مصوب سال‌های قبل: %s ریال · عملکرد سال‌های قبل: %s ریال ·
پیش‌بینی اعتبار سال بعد: %s ریال</div>
<p style="text-align:center">این گزارش از بخش «برنامه‌های سال آتی» (اطلاعات پروژه عمرانی و جدول سالانه هر پروژه) ساخته می‌شود.</p>
</body></html>""" % (''.join('<th>%s</th>' % fa(h) for h in heads), body,
                     fmt(total['est']), fmt(total['prev_c']), fmt(total['prev_p']), fmt(total['next']))
        pdf_output.preview_or_pdf(self, html, name='گزارش-پروژه‌ها-و-اعتبار')
        from ..services.xlsx_export import build_xlsx
        from .helpers import save_bytes
        data = build_xlsx([('پروژه‌های عمرانی', heads, [[fmt(v) if isinstance(v, float) else v for v in r] for r in rows]),
                           ('جمع کل', ['شرح', 'مبلغ (ریال)'],
                            [['برآورد کل', fmt(total['est'])], ['اعتبار مصوب سال‌های قبل', fmt(total['prev_c'])],
                             ['عملکرد سال‌های قبل', fmt(total['prev_p'])], ['پیش‌بینی اعتبار سال بعد', fmt(total['next'])]])])
        save_bytes(self, data, 'گزارش-پروژه‌ها-و-اعتبار.xlsx', 'Excel (*.xlsx)')

    def lm_dialog(self):
        """ماده ۱۴ اصلاحات ۸٫۰: پنجره‌ی مرخصی و ماموریت پرسنل + چاپ ۴ فرم رسمی پیوست کاربر."""
        from .lm_dialog import LMDialog
        LMDialog(self.ctx, self.schema, parent=self).exec()

    def geo_bank(self):
        """بانک خیابان‌ها، کوچه‌ها و پلاک‌ها: مدیریت درختی + استخراج از بانک اهالی (ماده ۱۸)."""
        from .geo_dialog import GeoBankDialog
        from .qt import QDialog
        d = QDialog(self)
        d.setWindowTitle('بانک خیابان‌ها، کوچه‌ها و پلاک‌ها')
        d.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        d.resize(860, 560)
        lay = QVBoxLayout(d)
        lay.addWidget(GeoBankDialog(self.ctx, d))
        d.exec()

    def quick_econ(self):
        """بازبینی سریع وضعیت اقتصادی خانوارها: همه‌ی خانوارها با تغییر وضعیت در همان جدول."""
        from .household_quick import HouseholdQuickDialog
        HouseholdQuickDialog(self.ctx, self).exec()
        self.refresh()
