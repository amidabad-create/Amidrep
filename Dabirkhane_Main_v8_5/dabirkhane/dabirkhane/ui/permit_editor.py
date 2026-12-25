"""ویرایشگر پرونده‌ی پروانه ساخت: کادرهای دسته‌بندی‌شده، طبقات، عوارض، کروکی و اسناد — گروه‌بندی با تقدم و تأخر ورود اطلاعات."""
import re
import copy

from ..domain import fieldgroups as FG
from ..domain import permit as PM
from ..domain.permit_validation import validate_permit
from ..domain import residents as R
from ..domain.dbmodel import find
from ..domain.seeds import OPT, REQ, ROLES
from ..domain.textutil import en, fa, fmt, fnum
from ..domain.variables import COORD_RE, OWNER_FIELD_RE
from ..backends import files
from .helpers import (button, clear_layout, confirm, hint, icon_button, image_file_to_jpeg, info, pick_open, save_bytes,
                      save_docx, warn)
from .jdate import JalaliDateEdit
from .qt import (QAbstractItemView, QCheckBox, QCompleter, QComboBox, QDialog, QFrame, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                 QPixmap, QScrollArea, QTableWidget, QTableWidgetItem, QTimer, QToolButton, QVBoxLayout, QWidget, Qt)
from .residents_page import ask_register_resident, pick_resident
from .widgets import AutoHeightTextEdit, FlowGrid, SectionBox, matrix_widget
from .map_dialog import MapDialog

DEP_PARENTS = {v[0] for v in PM.DEP.values()}
AREA_KEYS = {'مساحت مجاز ساخت', 'مساحت مجاز', 'مساحت اشغال زمین', 'سطح مجاز اشغال'}
OWNER_KEYS = ('نام مالک', 'نام پدر', 'کد ملی')
FLOOR_W = {'name': 118, 'h': 78, 'use': 150, 'area': 90, 'units': 80}

# -------------------------------------------------------------------------------- پرونده‌محور و مرحله‌ای (بخش ۴ سند الزامات)
# هفت مرحله‌ی پرونده‌ی پروانه ساخت؛ همه‌ی مراحل به شناسه‌ی یکتای پرونده (p['id']) وصل‌اند و
# مشخصات مالک/ملک فقط یک‌بار ثبت و در همه‌ی فرم‌ها فراخوانی می‌شود.
PERMIT_STAGES = [
    ('request', '۱ — درخواست و استعلام', 'mail', 'مشخصات مالک و ملک، نوع درخواست، فرم ۱ و ۲، سوابق استعلام‌ها و مدارک این مرحله'),
    ('commit', '۲ — تعهدات و گواهی‌ها', 'check', 'فرم‌های ۳ تا ۷ — ثبت تعهدات و گواهی‌ها + مشخصات مهندسین هر فرم'),
    ('issue', '۳ — صدور پروانه', 'file', 'پروانه ساختمان، شماره و تاریخ صدور، طبقات و محاسبه عوارض، اقساط عوارض'),
    ('extend', '۴ — تمدید و اصلاح', 'calendar', 'اصلاحات و تمدیدهای پروانه؛ سوابق نسخه‌های قبلی در آرشیو PDF محفوظ است'),
    ('build', '۵ — مراحل ساخت', 'tool', 'فرم‌های ۸ تا ۱۳ — کنترل مراحل اجرای ساختمان'),
    ('violation', '۶ — تخلفات', 'warn', 'فرم‌های ۱۴ تا ۱۶ — ثبت تخلف، توضیحات و سوابق رسیدگی'),
    ('finish', '۷ — پایان ساخت', 'shield', 'گواهی پایان ساخت و عدم خلاف + مشخصات نهایی ساختمان'),
]
REQ_KINDS = ['نوسازی', 'حصارکشی', 'تعمیرات', 'سایر']
STAGE_NAMES = dict((k, '۱' if k == 'request' else '۲' if k == 'commit' else '۳' if k == 'issue' else '۴' if k == 'extend'
                    else '۵' if k == 'build' else '۶' if k == 'violation' else '۷') for k, _l, _i, _d in PERMIT_STAGES)


def _stage_of_form(oname):
    """مرحله‌ی هر فرم بر اساس شماره‌ی استاندارد آن (فرم ۱ تا ۱۶، پروانه ۷٫۱، اصلاح/تمدید ۷٫۲ تا ۷٫۴،
    عدم خلاف ۷٫۵ و پایان ساخت ۱۷)."""
    if oname in (1, 2):
        return 'request'
    if 3 <= oname < 7:
        return 'commit'
    if oname == 7:
        return 'commit'
    if oname == 7.1:
        return 'issue'
    if oname in (7.2, 7.3, 7.4):
        return 'extend'
    if 7.5 < oname <= 13:
        return 'build'
    if oname in (14, 15, 16):
        return 'violation'
    if oname in (7.5, 17):
        return 'finish'
    return 'request'


class PermitEditor(QWidget):
    def __init__(self, ctx, on_close):
        super().__init__()
        self.ctx, self.on_close = ctx, on_close
        self.p = None
        self.fields = {}
        self.collapsed = set()
        self.stage_key = 'request'
        self.title_manual = False
        outer = QVBoxLayout(self)
        # ---- نوار مراحل پرونده (بخش ۴): هفت مرحله؛ دکمه‌های مستقل «مالک/استعلام‌ها/...» از صفحه اصلی حذف شد
        from .qt import QScrollArea as _QS
        self.stage_bar = _QS()
        self.stage_bar.setWidgetResizable(True)
        self.stage_bar.setFrameShape(QFrame.Shape.NoFrame)
        self.stage_bar.setFixedHeight(64)
        self.stage_host = QWidget()
        self.stage_lay = QHBoxLayout(self.stage_host)
        self.stage_lay.setContentsMargins(2, 4, 2, 4)
        self.stage_lay.setSpacing(6)
        self.stage_btns = {}
        for key, label, ic, _desc in PERMIT_STAGES:
            b = button(label, 'secondary', lambda k=key: self._show_stage(k))
            b.setMinimumWidth(150)
            self.stage_btns[key] = b
            self.stage_lay.addWidget(b)
        self.stage_lay.addStretch(1)
        self.stage_bar.setWidget(self.stage_host)
        outer.addWidget(self.stage_bar)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        host = QWidget()
        self.scroll.setWidget(host)
        self.host = QVBoxLayout(host)
        top = FlowGrid()
        self.title_edit = QLineEdit()
        self.title_edit.textChanged.connect(self._title_changed)
        top.add_field('عنوان پرونده (خودکار: نوع درخواست + نام مالک — قابل اصلاح)', self.title_edit, 380)
        self.host.addWidget(top)
        self.sections = QVBoxLayout()
        self.host.addLayout(self.sections)
        self.host.addStretch(1)
        outer.addWidget(self.scroll, 1)
        row = QHBoxLayout()
        row.addWidget(button('ذخیره پرونده', on_click=self.save))
        row.addWidget(button('خروجی Word همه فرم‌ها', 'secondary', self.export))
        row.addWidget(button('انتخاب از بانک املاک', 'secondary', self.pick_property, 'home'))
        row.addWidget(button('ثبت/به‌روزرسانی ملک در بانک املاک', 'secondary', self.save_property, 'pin'))
        row.addWidget(button('آرشیو PDFها', 'secondary', self.show_archive, 'file'))
        self.del_btn = button('حذف پرونده', 'danger', self.delete)
        row.addWidget(self.del_btn)
        row.addWidget(button('بازگشت', 'secondary', self.back))
        row.addStretch(1)
        outer.addLayout(row)
        self._saved = None          # اصلاح PM-1: اسنپ‌شات آخرین ذخیره برای تشخیص تغییرات ذخیره‌نشده

    # ---------------------------------------------------------------- عنوان خودکار پرونده (بخش ۴)
    def _title_changed(self, t):
        if self.p is None:
            return
        self.p['title'] = t
        self.title_manual = bool(t.strip())

    def _auto_title(self):
        """نام پرونده = نوع درخواست + نام مالک (مثل «نوسازی علی سرداری»)؛ تا وقتی کاربر عنوان را
        دستی اصلاح نکرده، با تغییر مالک/نوع درخواست به‌روز می‌شود."""
        if self.p is None or self.title_manual:
            return
        v = self.p.get('vals') or {}
        kind = str(v.get('نوع درخواست') or '').strip()
        owner = str(v.get('نام مالک') or v.get('نام متقاضی') or '').strip()
        auto = ' '.join(x for x in (kind, owner) if x)
        if auto:
            self.title_edit.blockSignals(True)
            self.title_edit.setText(auto)
            self.title_edit.blockSignals(False)
            self.p['title'] = auto

    # ---------------------------------------------------------------- نوار مراحل و وضعیت هر مرحله
    def _stage_state(self, key):
        st = (self.p or {}).get('stages') or {}
        return str((st.get(key) or {}).get('state') or '')

    def _set_stage_state(self, key, state):
        self.p.setdefault('stages', {})[key] = {'state': state}

    def _auto_stage_state(self, key):
        """وضعیت پیشنهادی مرحله: شروع‌نشده / در دست اقدام / تکمیل‌شده (اگر کاربر مقدار دستی نگذاشته)."""
        if self._stage_state(key) in ('شروع‌نشده', 'در دست اقدام', 'تکمیل‌شده'):
            return self._stage_state(key)
        db, p = self.db, self.p
        chosen = [PM.order_name((PM.pk(db, k) or {}).get('n') or '') for k in p['tids']]
        stage_orders = [(k, PM.order_name((PM.pk(db, k) or {}).get('n') or '')) for k, _l in PM.form_choices(db)
                        if _stage_of_form(PM.order_name((PM.pk(db, k) or {}).get('n') or '')) == key]
        if not stage_orders:
            return 'شروع‌نشده'
        on = sum(1 for k, _o in stage_orders if k in p['tids'])
        if on == 0:
            return 'شروع‌نشده'
        if on >= len(stage_orders):
            return 'تکمیل‌شده'
        return 'در دست اقدام'

    def _build_stage_bar(self):
        # خطای «Internal C++ object (QPushButton) already deleted» (بازخورد پروانه ساخت):
        # clear_layout دکمه‌های ماندگار نوار مراحل را با setParent(None)+deleteLater نابود می‌کرد؛
        # پس از هر بازسازی (مثلاً انتخاب شخص از بانک اهالی) کلیک روی مراحل به خطا می‌رسید.
        # اکنون فقط از چیدمان خارج می‌شوند و همان دکمه‌ها دوباره چیده می‌شوند.
        while self.stage_lay.count():
            item = self.stage_lay.takeAt(0)
            if item.widget() is not None:
                item.widget().setParent(None)
        for key, label, _ic, _desc in PERMIT_STAGES:
            state = self._auto_stage_state(key)
            dot = {'شروع‌نشده': '○', 'در دست اقدام': '◐', 'تکمیل‌شده': '●'}.get(state, '○')
            b = self.stage_btns[key]
            b.setText('%s %s' % (dot, label))
            cur = key == self.stage_key
            b.setProperty('kind', 'primary' if cur else 'secondary')
            b.style().unpolish(b)
            b.style().polish(b)
            self.stage_lay.addWidget(b)
        self.stage_lay.addStretch(1)

    def _show_stage(self, key):
        """مراجعه به مراحل قبلی مجاز است (بخش ۴–۵)؛ مرحله‌ی فعلی برای باز شدن بعدی ذخیره می‌شود (بخش ۴–۴)."""
        self.stage_key = key
        self.rebuild()
        self.scroll.verticalScrollBar().setValue(0)

    def _goto_stage(self, key):
        """سازگاری: کلیدهای قدیمی ناوبری به مرحله‌ی مربوط می‌روند (نام تکراری _jump_to حذف شد)."""
        m = {'owner': 'request', 'inquiries': 'request', 'forms': 'request', 'floors': 'issue', 'pays': 'issue', 'docs': 'request'}
        self._show_stage(m.get(key, self.stage_key))

    @property
    def db(self):
        return self.ctx.repo.db

    def back(self):
        """بازگشت با حفاظ تغییرات ذخیره‌نشده (اصلاح PM-1)."""
        if self._is_dirty():
            from .qt import QDialog
            d = QDialog(self)
            d.setWindowTitle('تغییرات ذخیره‌نشده')
            d.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
            from .helpers import fit_dialog
            fit_dialog(d, 460, 170)
            v = QVBoxLayout(d)
            v.addWidget(hint('در این پرونده تغییرات ذخیره‌نشده وجود دارد. چه کاری انجام شود؟'))
            r = QHBoxLayout()
            b1 = button('ذخیره و بازگشت', on_click=lambda: d.done(1))
            b2 = button('بدون ذخیره بازگشت', 'danger', lambda: d.done(2))
            b3 = button('ادامه‌ی ویرایش', 'secondary', lambda: d.done(0))
            r.addWidget(b1); r.addWidget(b2); r.addWidget(b3)
            v.addLayout(r)
            choice = d.exec()
            if choice == 0:
                return
            if choice == 1:
                self.save()
                return
        self.on_close()

    # ---------------------------------------------------------------- حفاظ تغییرات (PM-1)
    def _collect_current(self):
        """وضعیت فعلی پرونده: اقساطِ جدول هم جمع می‌شود (اصلاح PM-2)."""
        if hasattr(self, 'pays_table') and self.pays_table is not None:
            try:
                self.p['pays'] = self._collect_pays()
            except Exception:  # noqa: BLE001
                pass
        return self.p

    def _snapshot(self):
        import json as _json
        p = dict(self._collect_current())
        p.pop('_save_info', None)
        try:
            return _json.dumps(p, sort_keys=True, ensure_ascii=False, default=str)
        except Exception:  # noqa: BLE001
            return ''

    def _is_dirty(self):
        if self.p is None or self._saved is None:
            return False
        return self._snapshot() != self._saved

    def _jump_to(self, key):
        target = self.nav_targets.get(key)
        if target is not None:
            self.scroll.ensureWidgetVisible(target, 8, 8)

    @property
    def db(self):
        return self.ctx.repo.db

    def load(self, id_=None):
        self.ctx.repo.pull()
        existing = find(self.db['P'], id_) if id_ else None
        self.p = copy.deepcopy(existing) if existing else PM.new_permit(self.db)
        # بازخورد ۶ (نسخه ۸٫۵): مشخصات مهندسین هنگام باز شدن پرونده از بانک مهندسین بازخوانی می‌شود
        try:
            PM.apply_engineer_fields(self.p, self.db)
        except Exception:
            pass
        # ماده ۸ اصلاحات ۸٫۰: عوارضِ محاسبه‌شده با فرمول قدیمی (قبل از درصدی شدن ضریب B) هنگام
        # باز شدن پرونده بی‌صدا از نو محاسبه می‌شود تا عدد اشتباه صدبرابری دیده نشود.
        try:
            if PM.ensure_fee_current(self.p, self.db):
                self.ctx.repo.save()
        except Exception:
            pass
        # ماده ۱۷-پ (c): با ورود به صفحه‌ی ایجاد/ویرایش پروانه، همه‌ی فرم‌ها به‌صورت پیش‌فرض جمع‌شده باشند
        self.collapsed = set(str(k) for k in self.p.get('tids', []))
        # بخش ۴–۴ سند الزامات: با ورود مجدد به پرونده، آخرین مرحله و وضعیت صحیح نمایش داده شود
        last = str(self.p.get('last_stage') or '')
        self.stage_key = last if any(last == k for k, _l, _i, _d in PERMIT_STAGES) else 'request'
        # اگر پرونده عنوان دستی داشته باشد، عنوان خودکار بازنویسی نمی‌شود (قابل اصلاح بودن عنوان)
        self.title_manual = bool(str(self.p.get('title') or '').strip())
        self.title_edit.blockSignals(True)
        self.title_edit.setText(self.p.get('title') or '')
        self.title_edit.blockSignals(False)
        self.del_btn.setVisible(bool(existing))
        self.rebuild()
        self._saved = self._snapshot()      # اصلاح PM-1: مبنای تشخیص تغییرات
        self.scroll.verticalScrollBar().setValue(0)

    # ------------------------------------------------------------ ساخت صفحه
    # فرم‌هایی که «شماره و تاریخ نامه وارده» اختصاصی می‌گیرند (ماده ۱۷-h و ۱۷-m)
    LETTER_FORM_ORDERS = (5, 6, 7, 9, 10, 11, 12)

    def rebuild(self):
        """بازسازی صفحه — فقط محتوای مرحله‌ی فعلی پرونده (پرونده‌محور و مرحله‌ای — بخش ۴ سند الزامات)."""
        sb = self.scroll.verticalScrollBar()
        pos = sb.value()
        db, p = self.db, self.p
        if p is None:
            return
        self._collect_current()          # اصلاح PM-2: اقساطِ جدول پیش از بازسازی جمع می‌شود تا ردیفی پاک نشود
        PM.set_end_date(p, db)
        PM.recalc(p)
        clear_layout(self.sections)
        self.fields = {}
        self.nav_targets = {}
        self._build_stage_bar()
        stage = self.stage_key

        all_vars = PM.field_list(p, db)
        pool = PM.all_form_vars(db)
        role_fields = {k for fs in ROLES.values() for k in fs}
        has_law = p['vals'].get('__وکیل') == '1'
        has_deed = str(p['vals'].get('__سند رسمی') or '').strip() == '1'
        owner = [k for k in pool if OWNER_FIELD_RE.search(k) and k not in role_fields and (has_law or k not in PM.LAW)
                 and (has_deed or k not in PM.DEED_FIELDS)]
        # تقدم و تأخر ورود اطلاعات: هویت مالک اول، تماس و نشانی بعد
        _owner_rank = [('نام مالک', 0), ('نام متقاضی', 0), ('نام پدر', 1), ('کد ملی|کارت ملی', 2), ('شماره شناسنامه|شماره شناسنا', 3),
                       ('محل صدور', 4), ('تاریخ تولد', 5), ('شغل', 6), ('تلفن|موبایل|همراه', 7), ('نشانی|آدرس', 8)]

        def _orank(k):
            for i, (pat, _rank) in enumerate(_owner_rank):
                if re.search(pat, k):
                    return i
            return 90
        owner = sorted(owner, key=_orank)
        engineer_vars = [k for k in all_vars if k in role_fields]
        used = owner + engineer_vars
        has_floors = PM.has_token(p, db, '@floors')
        choices = PM.form_choices(db)
        permit_form_on = any(PM.order_name((PM.pk(db, k) or {}).get('n') or '') == 7.1 for k in p['tids'])
        role_placed = set()
        eng_placed = []   # فیلدهای مهندس که زیر فرم‌های ۵/۶/۷ چیده شده‌اند (ماده ۲ اصلاحات ۷٫۹)

        # --- سربرگ مرحله + وضعیت مرحله (بخش ۴–۸)
        _slbl, _sic, _sdesc = next((l, ic, d) for k, l, ic, d in PERMIT_STAGES if k == stage)
        shead = SectionBox(_slbl, _sic)
        shead.body.addWidget(hint(_sdesc))
        srow = QHBoxLayout()
        srow.addWidget(QLabel('وضعیت این مرحله:'))
        scombo = QComboBox()
        scombo.addItems(['شروع‌نشده', 'در دست اقدام', 'تکمیل‌شده'])
        scombo.setCurrentText(self._auto_stage_state(stage))
        scombo.setMaximumWidth(180)
        scombo.currentTextChanged.connect(lambda s, k=stage: self._set_stage_state(k, s))
        srow.addWidget(scombo)
        srow.addStretch(1)
        shead.body.addLayout(srow)
        self.sections.addWidget(shead)

        if stage == 'request':
            # --- نوع درخواست (بخش ۴–مرحله اول): نام پرونده از ترکیب «نوع درخواست + نام مالک» ساخته می‌شود
            kbox = SectionBox('نوع درخواست ساخت‌وساز', 'home', nested=True)
            kg = FlowGrid()
            rk = QComboBox()
            rk.addItems(REQ_KINDS)
            cur_kind = str(p['vals'].get('نوع درخواست') or '').strip()
            if cur_kind and rk.findText(cur_kind) >= 0:
                rk.setCurrentText(cur_kind)
            rk.currentTextChanged.connect(self._set_req_kind)
            kg.add_field('نوع درخواست (نوسازی، حصارکشی و سایر)', rk, 220)
            kbox.body.addWidget(kg)
            self.sections.addWidget(kbox)
            # --- مشخصات مالک (فقط همین‌جا یک‌بار ثبت می‌شود و در همه‌ی فرم‌ها فراخوانی می‌شود — بخش ۴–۲)
            box = SectionBox('مشخصات مالک پرونده', 'user')
            checks = QHBoxLayout()
            law = QCheckBox('مالک وکیل دارد')
            law.setChecked(has_law)
            law.toggled.connect(self._toggle_law)
            deed = QCheckBox('ملک سند رسمی دارد')
            deed.setChecked(has_deed)
            deed.setToolTip('پیش‌فرض غیرفعال است؛ تا وقتی تیک نخورده، اطلاعات سند (پلاک ثبتی، قطعه، اصلی و فرعی و ...) '
                            'در هیچ فرمی پرسیده نمی‌شود (ماده ۱۷-د)')
            deed.toggled.connect(self._toggle_deed)
            checks.addWidget(law)
            checks.addWidget(deed)
            checks.addStretch(1)
            cw = QWidget()
            checks.setContentsMargins(0, 0, 0, 0)
            cw.setLayout(checks)
            box.body.addWidget(cw)
            box.body.addWidget(self._grid(owner))
            self.sections.addWidget(box)
            self.nav_targets['owner'] = box
            self._attach_resident_lookup()
            # --- استعلام‌ها و ملاحظات پرونده (مرحله اول)
            inquiry_box = self._inquiries_ui()
            self.sections.addWidget(inquiry_box)
            self.nav_targets['inquiries'] = inquiry_box

        # --- فرم‌های همین مرحله
        fbox = SectionBox('فرم‌های این مرحله', 'clipboard')
        gl = fbox.body
        stage_choices = [(k, l) for k, l in choices
                         if _stage_of_form(PM.order_name((PM.pk(db, k) or {}).get('n') or '')) == stage]
        if not choices:
            gl.addWidget(hint('فرمی با دسته «پروانه ساخت» در بخش «نمونه‌ها» ثبت نشده.'))
        elif not stage_choices:
            gl.addWidget(hint('برای این مرحله فرمی تعریف نشده است.'))
        for key, label in stage_choices:
            tpl = PM.pk(db, key)
            oname = PM.order_name(tpl['n'])
            on = key in p['tids']
            fresh = []
            if on:
                fvars = [v for v in PM.form_vars(db, key) if v in all_vars and v not in used
                         and not OWNER_FIELD_RE.search(v) and not PM.editor_hide(p, v, db)]
                if permit_form_on and oname != 7.1:
                    # فیلدهای پروانه زیر فرم پروانه ساختمان پرسیده می‌شوند، نه زیر فرم ۷ و بعد (ماده ۱۷-h)
                    fvars = [v for v in fvars if v not in PM.PERMIT_OWNED]
                # فیلدهای مهندس مربوط به هر فرم، زیر همان فرم می‌آیند (ماده ۱۷-h؛ ماده ۲ اصلاحات ۷٫۹)
                for role, fo in PM.ROLE_FORM_ORDER.items():
                    if oname == fo and role not in role_placed:
                        rvars = [k for k in ROLES.get(role) if k in engineer_vars and k not in eng_placed]
                        if rvars:
                            fresh += rvars
                            eng_placed += rvars
                            role_placed.add(role)
                fresh += [v for v in fvars if v not in fresh]
                used += [v for v in fresh if v not in used]
            head = QHBoxLayout()
            arrow = QToolButton()
            arrow.setAutoRaise(True)
            arrow.setFixedWidth(26)
            if on and fresh:
                arrow.setArrowType(Qt.ArrowType.LeftArrow if key in self.collapsed else Qt.ArrowType.DownArrow)
                arrow.clicked.connect(lambda _=False, k=key: self._toggle_collapse(k))
            else:
                arrow.setEnabled(False)
                arrow.setArrowType(Qt.ArrowType.NoArrow)
            head.addWidget(arrow)
            cb = QCheckBox(label if len(label) <= 72 else label[:70] + '…')
            cb.setToolTip(label)
            cb.setChecked(on)
            cb.toggled.connect(lambda checked, k=key: self._toggle_form(k, checked))
            head.addWidget(cb, 1)
            if on:
                # شماره و تاریخ خودکار فرم — متن غیرقابل تغییر کنار نام فرم (ماده ۱۱ اصلاحات ۷٫۸)
                _st = PM.stamp_label(p, key)
                if _st:
                    _sl = QLabel(_st)
                    _sl.setObjectName('hint')
                    _sl.setToolTip('شماره و تاریخ این فرم به‌صورت خودکار اختصاص یافته و غیرقابل تغییر است (ماده ۱۱).')
                    head.addWidget(_sl)
                head.addWidget(button('چاپ / خروجی Word', 'secondary', lambda k=key: self.export_one(k)))
                if str(key)[0] == 't':
                    head.addWidget(button('PDF کامل (آرشیو)', 'secondary', lambda k=key: self.export_pdf_full(k), 'file'))
                    head.addWidget(button('چاپ فشرده', 'secondary', lambda k=key: self.print_compact(k), 'printer'))
            if 'استعلام' in label or 'فرم ۱' in label or 'فرم 1' in label:
                head.addWidget(button('کروکی ملک (فرم ۱)', 'secondary', lambda: self._open_map('approx'), 'map'))
            elif 'پروانه ساختمان' in label or 'پروانه ساخت' in label:
                head.addWidget(button('نمایش کروکی دقیق', 'secondary', lambda: self._open_map('exact'), 'map'))
            hw = QWidget()
            head.setContentsMargins(0, 0, 0, 0)
            hw.setLayout(head)
            gl.addWidget(hw)
            if on and fresh and key not in self.collapsed:
                gl.addWidget(self._form_groups(fresh, key))
            elif on and fresh and key in self.collapsed and oname in self.LETTER_FORM_ORDERS:
                gl.addWidget(self._letter_row(key))
            elif on and fresh and key in self.collapsed:
                pass
            if on and '@floors2' in tpl.get('txt', ''):
                gl.addWidget(self._floors2_box())
        # عوارض و طبقات: در مرحله‌ی صدور پروانه (بخش ۴–مرحله سوم)
        if stage == 'issue' and has_floors:
            self._add_floors_and_fee(gl)
        self.sections.addWidget(fbox)
        self.nav_targets['forms'] = fbox

        # --- کادر تخلفات: در مرحله‌ی تخلفات (بخش ۴–مرحله ششم)
        if stage == 'violation' and any(_stage_of_form(PM.order_name((PM.pk(db, k) or {}).get('n') or '')) == 'violation'
                                        for k in p['tids']):
            self.sections.addWidget(self._violations_ui())

        # --- مهندسینِ بدون فرم اختصاصی: در مرحله‌ی تعهدات و گواهی‌ها
        if stage == 'commit':
            rest_roles = [r for r in ROLES if r not in role_placed]
            rest_vars = [k for k in engineer_vars if k not in eng_placed]
            if rest_vars and rest_roles:
                ebox = SectionBox('مهندسین پرونده', 'tool')
                for role in rest_roles:
                    items = [k for k in ROLES[role] if k in rest_vars]
                    if not items:
                        continue
                    sub = SectionBox('مهندس ' + role, 'user', nested=True)
                    engs = [e for e in db['E'] if role in (e.get('roles') or [])]
                    # بازخورد ۶: مهندسِ منتخبِ فعلی حتی اگر نقش در بانک نداشته باشد در فهرست می‌ماند
                    cur_id = (p.get('eng') or {}).get(role)
                    if cur_id and not any(str(e.get('id')) == str(cur_id) for e in engs):
                        ce = PM.find(db['E'], cur_id)
                        if ce is not None:
                            engs = [ce] + engs
                    if engs:
                        combo = QComboBox()
                        combo.addItem('— انتخاب از فهرست مهندسین —', '')
                        for e in engs:
                            combo.addItem(e['n'], e['id'])
                        combo.setCurrentIndex(max(combo.findData((p.get('eng') or {}).get(role) or ''), 0))
                        combo.setMaximumWidth(320)
                        combo.activated.connect(lambda _i, r=role, c=combo: self._choose_engineer(r, c.currentData()))
                        sub.body.addWidget(combo)
                    sub.body.addWidget(self._grid(items))
                    ebox.body.addWidget(sub)
                self.sections.addWidget(ebox)
                self.nav_targets['engineers'] = ebox

        # --- اقساط عوارض: مرحله‌ی صدور پروانه
        if stage == 'issue':
            pays_box = self._pays_ui()
            self.sections.addWidget(pays_box)
            self.nav_targets['pays'] = pays_box

        # --- گواهی پایان کار: مرحله‌ی پایان ساخت (ماده ۱۷-پ)
        if stage == 'finish' and any(PM.order_name((PM.pk(db, k) or {}).get('n') or '') == 17 for k in p['tids']):
            self.sections.addWidget(self._end_work_ui())

        # --- پیوست‌های همین مرحله (بخش ۴–۷: ثبت پیوست در هر مرحله)
        self._docs_stage = stage
        docs_box = self._docs_ui(stage)
        self.sections.addWidget(docs_box)
        self.nav_targets['docs'] = docs_box
        # مرور خیابان/کوچه/پلاک از بانک خیابان‌ها و معابر (ماده ۱ اصلاحات ۷٫۸)
        try:
            self._attach_geo_lookup()
        except Exception:
            pass
        QTimer.singleShot(0, lambda: sb.setValue(pos))

    def _set_req_kind(self, t):
        """ثبت نوع درخواست و به‌روزرسانی خودکار عنوان پرونده (بخش ۴)."""
        if self.p is None:
            return
        self.p['vals']['نوع درخواست'] = str(t or '')
        self._auto_title()

    def _add_floors_and_fee(self, layout):
        """کادر فشرده‌ی طبقات و عوارض (ماده ۱۷-ای): خلاصه‌ی یک‌خطی طبقات + جمع کل عوارض؛
        جزئیات با دکمه در پنجره‌ی جداگانه باز می‌شود."""
        box = SectionBox('مشخصات طبقات، کاربری‌ها و محاسبه عوارض زیربنا', 'layers', nested=True)
        sm = PM.floors_summary(self.p, 'fl')
        lab = QLabel(sm if sm else 'طبقات ثبت نشده است؛ با دکمه «مشخصات طبقات» جدول طبقات را تکمیل کنید.')
        lab.setWordWrap(True)
        box.body.addWidget(lab)
        fee = self.p.get('fee')
        if fee:
            flab = QLabel('عوارض قابل پرداخت: %s %s' % (fmt(fee.get('pay') or 0), (fee.get('snap') or {}).get('unit') or 'ریال'))
            flab.setObjectName('title')
            box.body.addWidget(flab)
        row = QHBoxLayout()
        row.addWidget(button('مشخصات طبقات', 'secondary', self._edit_floors, 'layers'))
        if fee:
            row.addWidget(button('جزئیات محاسبه عوارض', 'secondary', self._fee_details, 'card'))
            row.addWidget(button('برگه محاسبه (Word)', 'secondary', self._fee_doc, 'file'))
        else:
            row.addWidget(button('محاسبه عوارض', 'secondary', self._fee_ask, 'card'))
        row.addStretch(1)
        box.body.addLayout(row)
        layout.addWidget(box)
        self.nav_targets['floors'] = box

    def _edit_floors(self):
        """ویرایش طبقات و کاربری‌ها در پنجره‌ی جداگانه؛ نتیجه به‌صورت متن یک‌خطی در فرم می‌آید (ماده ۱۷-ای).
        ماده ۳ اصلاحات ۷٫۹: با «+» یا حذف کاربری، همان پنجره بازسازی می‌شود تا تغییر فوراً دیده شود
        (قبلاً فقط صفحه‌ی پشت پنجره به‌روز می‌شد و دکمهٔ «+» بی‌اثر به نظر می‌رسید)."""
        from .qt import QDialog
        from .helpers import fit_dialog
        dlg = QDialog(self)
        dlg.setWindowTitle('مشخصات طبقات و کاربری‌ها')
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        fit_dialog(dlg, 760, 560)
        root = QVBoxLayout(dlg)
        host = QVBoxLayout()
        host.setContentsMargins(0, 0, 0, 0)
        root.addLayout(host, 1)

        def refresh_dlg():
            from .helpers import clear_layout
            clear_layout(host)
            host.addWidget(self._floors_ui('fl', 'جدول طبقات و کاربری‌ها', refresh=refresh_dlg))

        refresh_dlg()
        r = QHBoxLayout()
        r.addWidget(button('ثبت', on_click=dlg.accept))
        r.addWidget(button('انصراف', 'secondary', dlg.reject))
        r.addStretch(1)
        root.addLayout(r)
        dlg.exec()
        self.rebuild()

    def _floors2_box(self):
        """طبقات پس از اصلاحات با همان سبک دکمه و پنجره‌ی بخش پروانه ساختمان (ماده ۱۷-ج)."""
        box = SectionBox('طبقات پس از اصلاحات و تغییرات', 'layers', nested=True)
        sm = PM.floors_summary(self.p, 'fl2')
        lab = QLabel(sm if sm else 'طبقات پس از اصلاحات ثبت نشده است.')
        lab.setWordWrap(True)
        box.body.addWidget(lab)
        row = QHBoxLayout()
        row.addWidget(button('مشخصات طبقات پس از اصلاحات', 'secondary', lambda: self._edit_floors2(), 'layers'))
        row.addStretch(1)
        box.body.addLayout(row)
        return box

    def _edit_floors2(self):
        from .qt import QDialog
        from .helpers import fit_dialog
        dlg = QDialog(self)
        dlg.setWindowTitle('طبقات پس از اصلاحات و تغییرات')
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        fit_dialog(dlg, 760, 560)
        root = QVBoxLayout(dlg)
        host = QVBoxLayout()
        host.setContentsMargins(0, 0, 0, 0)
        root.addLayout(host, 1)

        def refresh_dlg():
            from .helpers import clear_layout
            clear_layout(host)
            host.addWidget(self._floors_ui('fl2', 'جدول طبقات پس از اصلاحات', refresh=refresh_dlg))

        refresh_dlg()
        r = QHBoxLayout()
        r.addWidget(button('ثبت', on_click=dlg.accept))
        r.addWidget(button('انصراف', 'secondary', dlg.reject))
        r.addStretch(1)
        root.addLayout(r)
        dlg.exec()
        self.rebuild()

    def _fee_ask(self):
        """دریافت عرض معبر با کادر کوچک و دکمه‌های فارسی (ماده ۱۴ اصلاحات) و محاسبه عوارض."""
        dlg = QDialog(self)
        dlg.setWindowTitle('محاسبه عوارض — عرض معبر')
        v = QVBoxLayout(dlg)
        v.addWidget(hint('عرض معبر مقابل ملک را به متر وارد کنید (مثلاً ۱۰ یا ۱۰٫۵):'))
        w = QLineEdit()
        w.setPlaceholderText('عرض معبر (متر)')
        v.addWidget(w)
        row = QHBoxLayout()
        ok_b = button('محاسبه', 'primary', lambda: dlg.accept())
        cancel_b = button('انصراف', 'secondary', lambda: dlg.reject())
        row.addStretch(1)
        row.addWidget(ok_b)
        row.addWidget(cancel_b)
        v.addLayout(row)
        w.setFocus()
        if dlg.exec() and w.text().strip():
            self.fee_w = QLineEdit(w.text())
            self._fee_do()

    def _fee_details(self):
        """جزئیات مبسوط و زیبای محاسبه عوارض در پنجره‌ی برنامه (ماده ۱۷-ای)."""
        from .qt import QDialog, QTextBrowser
        from .helpers import fit_dialog
        F = self.p.get('fee')
        if not F:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle('جزئیات محاسبه عوارض زیربنا')
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        fit_dialog(dlg, 640, 560)
        lay = QVBoxLayout(dlg)
        from .helpers import html_browser as _html_browser
        br = _html_browser()
        unit = (F.get('snap') or {}).get('unit') or 'ریال'
        rows = ''.join('<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>' %
                       (fa(r['fl']), fa(r['use']), fnum(r['area']), fa(r['b']), fmt(r['amt'])) for r in F['rows'])
        br.setHtml(
            '<div style="font-family:Vazirmatn,Tahoma;direction:rtl">'
            '<h2 style="color:#0f6a35">محاسبه عوارض زیربنا</h2>'
            '<p>محاسبه‌شده در %s با اعداد سال %s · عرض معبر: %s متر (%s٪ اثر عرض معبر)</p>'
            '<table border="1" cellpadding="6" cellspacing="0" style="border-collapse:collapse;width:100%%">'
            '<tr style="background:#e7f3e2"><th>طبقه</th><th>کاربری</th><th>مساحت (م²)</th><th>ضریب B</th><th>عوارض (%s)</th></tr>%s'
            '<tr style="font-weight:bold;background:#f4f9f0"><td colspan="4">جمع عوارض اعیان</td><td>%s</td></tr>'
            '<tr><td colspan="4">اثر عرض معبر (%s٪)</td><td>%s</td></tr>'
            '<tr style="font-weight:bold;background:#e7f3e2"><td colspan="4">عوارض قابل پرداخت</td><td>%s %s</td></tr></table>'
            '<p style="color:#555">عوارض هر ردیف = ضریب B × مساحت اعیان × قیمت مؤثر (قیمت منطقه‌ای × ضریب کاهش هیئت وزیران)</p></div>'
            % (fa(F.get('date') or ''), fa((F.get('snap') or {}).get('year') or ''), fnum(F.get('w')), fa(F.get('pct')), unit,
               rows, fmt(F.get('total')), fa(F.get('pct')), fmt(F.get('eff')), fmt(F.get('pay')), fa(unit)))
        lay.addWidget(br)
        r = QHBoxLayout()
        r.addWidget(button('بستن', 'secondary', dlg.reject))
        r.addStretch(1)
        lay.addLayout(r)
        dlg.exec()

    # ------------------------------------------------------------ استعلام‌ها و ملاحظات
    def _inquiries_ui(self):
        box = SectionBox('استعلام‌ها و ملاحظات پرونده', 'clipboard', nested=True)
        box.body.addWidget(hint('پاسخ هر استعلام را جداگانه ثبت کنید. فقط استعلامی که وضعیت «دریافت شده» دارد، به‌صورت خودکار در متن ملاحظات خروجی Word درج می‌شود.'))
        for i, item in enumerate(self.p.get('inquiries') or []):
            parts = [item.get('kind') or 'استعلام', item.get('authority') or 'مرجع نامشخص', item.get('status') or 'در انتظار']
            if item.get('number'):
                parts.append('شماره ' + str(item['number']))
            if item.get('date'):
                parts.append('تاریخ ' + str(item['date']))
            row = QHBoxLayout()
            row.addWidget(QLabel(' | '.join(parts)), 1)
            row.addWidget(icon_button('trash', 'حذف این استعلام', 'danger', lambda ix=i: self._inquiry_del(ix)))
            wrap = QWidget()
            wrap.setLayout(row)
            box.body.addWidget(wrap)

        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        box.body.addWidget(line)
        self.inq_kind = QComboBox()
        self.inq_kind.addItems(['استعلام بنیاد مسکن', 'استعلام جهاد کشاورزی', 'استعلام منابع طبیعی', 'استعلام آب و فاضلاب', 'استعلام برق', 'استعلام گاز', 'استعلام سایر مراجع'])
        self.inq_authority = QLineEdit()
        self.inq_authority.setPlaceholderText('مثلاً بنیاد مسکن انقلاب اسلامی شهرستان ابهر')
        self.inq_status = QComboBox()
        self.inq_status.addItems(['در انتظار پاسخ', 'دریافت شده', 'عدم نیاز', 'رد شده'])
        self.inq_number = QLineEdit()
        self.inq_number.setPlaceholderText('شماره نامه پاسخ')
        self.inq_date = JalaliDateEdit('')
        grid = FlowGrid()
        grid.add_field('نوع استعلام', self.inq_kind, 210)
        grid.add_field('مرجع پاسخ‌دهنده', self.inq_authority, 300)
        grid.add_field('وضعیت', self.inq_status, 150)
        grid.add_field('شماره پاسخ', self.inq_number, 160)
        grid.add_field('تاریخ پاسخ', self.inq_date, 150)
        box.body.addWidget(grid)
        box.body.addWidget(button('ثبت استعلام در پرونده', 'secondary', self._inquiry_add, 'plus'))

        self.notes_edit = AutoHeightTextEdit(self.p.get('notes') or '', min_lines=2, max_lines=5)
        self.notes_edit.setPlaceholderText('ملاحظات تکمیلی و شرایط اختصاصی پرونده...')
        self.notes_edit.textChanged.connect(lambda: self.p.__setitem__('notes', self.notes_edit.toPlainText()))
        box.body.addWidget(QLabel('ملاحظات تکمیلی'))
        box.body.addWidget(self.notes_edit)
        return box

    def _inquiry_add(self):
        authority = self.inq_authority.text().strip()
        if not authority:
            authority = {'استعلام بنیاد مسکن': 'بنیاد مسکن انقلاب اسلامی شهرستان ابهر'}.get(self.inq_kind.currentText(), '')
        item = {'kind': self.inq_kind.currentText(), 'authority': authority,
                'status': self.inq_status.currentText(), 'number': self.inq_number.text().strip(),
                'date': self.inq_date.text().strip()}
        if item['status'] == 'دریافت شده' and (not item['number'] or not item['date']):
            if not confirm(self, 'شماره یا تاریخ پاسخ وارد نشده است. استعلام با همین اطلاعات ثبت شود؟'):
                return
        self.p.setdefault('inquiries', []).append(item)
        self.rebuild()

    def _inquiry_del(self, index):
        if 0 <= index < len(self.p.get('inquiries') or []):
            self.p['inquiries'].pop(index)
            self.rebuild()

    def _preflight(self, required_names=None):
        result = validate_permit(self.p, self.db, required_names)
        if result['errors']:
            warn(self, 'لطفاً خطاهای زیر را اصلاح کنید:\n\n' + '\n'.join('• ' + x for x in result['errors']))
            return False
        if result['warnings']:
            return confirm(self, 'موارد زیر نیاز به بررسی دارند:\n\n' + '\n'.join('• ' + x for x in result['warnings']) + '\n\nبا همین وضعیت ادامه داده شود؟')
        return True

    # ------------------------------------------------------------ فیلدها
    NO_STAR = {'پلاک ثبتی'}   # ضروری اما بدون ستاره (ماده ۱۷-ه)

    def _grid(self, names):
        if not names:
            return hint('اطلاعات این بخش نیاز نیست.')
        grid = FlowGrid()
        for n in names:
            grid.add_field(n, self._var_widget(n), required=(n in REQ and n not in self.NO_STAR))
        return grid

    def _letter_row(self, key):
        """ردیف «شماره و تاریخ نامه وارده» اختصاصی هر فرم (ماده ۱۷-h): p['fm'][key]."""
        fm = self.p.setdefault('fm', {}).setdefault(str(key), {})
        box = SectionBox('شماره و تاریخ نامه وارده این فرم', 'mail', nested=True)
        g = FlowGrid()
        no_w = QLineEdit(fa(fm.get('شماره ثبت') or self.p['vals'].get('شماره ثبت') or ''))
        dt_w = JalaliDateEdit(fm.get('تاریخ') or self.p['vals'].get('تاریخ') or '')

        def put():
            fm['شماره ثبت'] = en(no_w.text()).strip()
            fm['تاریخ'] = en(dt_w.value()).strip()
        no_w.textChanged.connect(lambda *_: put())
        dt_w.textChanged.connect(lambda *_: put())
        g.add_field('شماره نامه وارده', no_w, 170)
        g.add_field('تاریخ نامه وارده', dt_w, 160)
        box.body.addWidget(g)
        return box

    def _violations_ui(self):
        """کادر گزینه‌های تخلف (ماده ۱۷-ن): گزینه انتخابی در خروجی فرم ۱۴ و ۱۵ اعمال می‌شود."""
        box = SectionBox('نوع تخلف (در اخطاریه و گزارش تخلف درج می‌شود)', 'shield', nested=True)
        row = QHBoxLayout()
        sel = [str(x) for x in (self.p.get('violations') or [])]
        boxes = []
        for opt in PM.VIOLATION_OPTIONS:
            cb = QCheckBox(opt)
            cb.setChecked(opt in sel)
            cb.toggled.connect(lambda on, o=opt: self._set_violation(o, on))
            row.addWidget(cb)
            boxes.append(cb)
        row.addStretch(1)
        w = QWidget()
        row.setContentsMargins(0, 0, 0, 0)
        w.setLayout(row)
        box.body.addWidget(w)
        return box

    def _set_violation(self, opt, on):
        sel = [x for x in (self.p.get('violations') or []) if x != opt]
        if on:
            sel.append(opt)
        self.p['violations'] = sel

    def _end_work_ui(self):
        """صدور گواهی پایان کار با تیک: شماره و تاریخ گواهی پایان ساخت خودکار (ماده ۱۷-پ)."""
        box = SectionBox('صدور گواهی پایان کار', 'check', nested=True)
        v = self.p['vals']
        cb = QCheckBox('پایان کار صادر شد (تخصیص خودکار شماره و تاریخ گواهی پایان ساخت)')
        cb.setChecked(str(v.get('__پایان کار') or '').strip() == '1')

        def tick(on):
            self.p['vals']['__پایان کار'] = '1' if on else ''
            changed = PM.assign_end_work(self.db, self.p) if on else []
            if changed:
                self.rebuild()
        cb.toggled.connect(tick)
        box.body.addWidget(cb)
        g = FlowGrid()
        for n in ('شماره گواهی پایان ساخت', 'تاریخ گواهی پایان ساخت'):
            if n in self.fields:
                g.add_field(n, self.fields[n], 160)
        if g.flow.count():
            box.body.addWidget(g)
        return box

    def _toggle_deed(self, on):
        """تیک «ملک سند رسمی دارد»: بدون تیک، فیلدهای سند در هیچ فرمی نمایش داده نمی‌شوند (ماده ۱۷-د)."""
        self.p['vals']['__سند رسمی'] = '1' if on else ''
        self.rebuild()

    def _form_groups(self, names, key=None):
        """فیلدهای یک فرم را در کادرهای موضوعی (ابعاد زمین، مختصات، مساحت‌ها ...) می‌چیند؛
        سطرهای اجباری ماده ۱۷ اول (می‌توانند از چند دسته عبور کنند) + ماتریس ابعاد فرم ۱ افقی."""
        holder = QWidget()
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(24, 0, 0, 0)
        # ردیف شماره و تاریخ نامه وارده اختصاصی این فرم (ماده ۱۷-h)
        try:
            oname = PM.order_name((PM.pk(self.db, key) or {}).get('n') or '') if key else None
        except Exception:
            oname = None
        if key and oname in self.LETTER_FORM_ORDERS:
            hl.addWidget(self._letter_row(key))
        # (ماده ۱ اصلاحات ۷٫۹) دکمهٔ «محاسبه ابعاد از مختصات کروکی» حذف شد —
        # ابعاد و مساحت خودکار با «ذخیره در پرونده» کروکی فرم ۱ محاسبه و قرار می‌گیرند.
        # سطرهای اجباری در سطح کل فرم (ماده ۱۷): مساحت + تاریخ‌ها + شماره‌ها و ...
        rows, rest_names = FG.forced_rows(list(names))
        for row_names in rows:
            hl.addWidget(self._row_widget(row_names))
        # ماده ۷ اصلاحات ۷٫۹: زیر «گواهی پایان ساخت» گروه‌بندی‌های اضافه نمی‌آید؛
        # بقیهٔ فیلدها در یک کادر ساده نمایش داده می‌شوند.
        if oname == 17:
            if rest_names:
                hl.addWidget(self._grid(rest_names))
            return holder
        for g in FG.field_groups(rest_names):
            sub = SectionBox(g['title'], g['icon'], nested=True)
            if g['key'] == 'dims':
                rows_, cols, cell = FG.dims_matrix(g['names'])
                types_ = sorted({t for (_d, t) in cell})
                # فقط «ابعاد» چهارجهته (فرم ۴ و ...): شمال و جنوب یک سطر، شرق و غرب یک سطر (ماده ۱۷-چ)
                if types_ == ['ابعاد']:
                    sub.body.addWidget(self._dims_pairs(cell))
                    rest = [n for n in g['names'] if n not in cell.values()]
                    if rest:
                        sub.body.addWidget(self._grid(rest))
                else:
                    # ابعاد افقی: هر نوع در یک سطر با هر چهار جهت (ماده ۱۷-خ)
                    trows, tcols, tcell = FG.dims_matrix_transposed(g['names'])
                    sub.body.addWidget(matrix_widget(trows, tcols,
                                                     lambda r, c: self._var_widget(tcell[(r, c)]) if (r, c) in tcell else None,
                                                     cell_width=112))
                    rest = [n for n in g['names'] if n not in tcell.values()]
                    if rest:
                        sub.body.addWidget(self._grid(rest))
            elif g['key'] == 'coords':
                rows_, cols, cell = FG.coords_matrix(g['names'])
                sub.body.addWidget(matrix_widget(rows_, cols,
                                                 lambda r, c: self._var_widget(cell[(r, c)]) if (r, c) in cell else None,
                                                 cell_width=150))
                sub.body.addWidget(self._coords_label(cell))
            else:
                sub.body.addWidget(self._grid(g['names']))
            hl.addWidget(sub)
        return holder

    def _row_widget(self, names):
        """چیدمان یک‌سطری چند فیلد (ماده ۱۷)."""
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        for n in names:
            cell = QWidget()
            cl = QVBoxLayout(cell)
            cl.setContentsMargins(0, 0, 0, 0)
            cl.setSpacing(2)
            lab = QLabel(n + ('' if n in self.NO_STAR else (' *' if n in REQ else '')))
            lab.setObjectName('hint')
            lab.setWordWrap(True)
            cl.addWidget(lab)
            cl.addWidget(self._var_widget(n))
            lay.addWidget(cell, 0, Qt.AlignmentFlag.AlignTop)
        lay.addStretch(1)
        return w

    def _dims_pairs(self, cell):
        """ابعاد زمین در دو سطر: شمال و جنوب در سطر اول، شرق و غرب در سطر دوم (ماده ۱۷-چ)."""
        from .qt import QGridLayout
        w = QWidget()
        g = QGridLayout(w)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(4)
        for row, dirs in enumerate((('شمال', 'جنوب'), ('شرق', 'غرب'))):
            for col, d in enumerate(dirs):
                name = cell.get((d, 'ابعاد'))
                if not name:
                    continue
                box = QWidget()
                bl = QVBoxLayout(box)
                bl.setContentsMargins(0, 0, 0, 0)
                bl.setSpacing(2)
                lab = QLabel(name)
                lab.setObjectName('hint')
                bl.addWidget(lab)
                wdg = self._var_widget(name)
                wdg.setFixedWidth(120)
                bl.addWidget(wdg)
                g.addWidget(box, row, col)
        g.setColumnStretch(len(dirs) + 1, 1)
        return w

    def _coords_label(self, cell):
        """نمایش یک‌خطی مختصات زمین به شکل درخواستی ماده ۱۷-ای:
        «نقطه ۱، x، y، نقطه ۲، x، y، ...، ملک، x، y» — با هر تغییر، به‌روز می‌شود."""
        self._coords_names = set(cell.values())
        self._coords_lab = QLabel('')
        self._coords_lab.setObjectName('hint')
        self._coords_lab.setWordWrap(True)
        self._update_coords_label()
        return self._coords_lab

    def _update_coords_label(self, *_):
        names = getattr(self, '_coords_names', set()) or set()
        vals = self.p['vals']

        def g(k):
            return str(vals.get(k) or '').strip() if k in names else ''
        parts = []
        for i in (1, 2, 3, 4):
            xk, yk = 'X نقطه %s' % fa(i), 'Y نقطه %s' % fa(i)
            x, y = g(xk), g(yk)
            if x or y:
                parts.append('نقطه %s، %s، %s' % (fa(i), x or '—', y or '—'))
        x, y = g('X نقطه موقعیت ملک'), g('Y نقطه موقعیت ملک')
        if x or y:
            parts.append('ملک، %s، %s' % (x or '—', y or '—'))
        self._coords_lab.setText('مختصات زمین: ' + (' ، '.join(parts) if parts else '—'))

    def _var_widget(self, name):
        vals = self.p['vals']
        if name in OPT:
            w = QComboBox()
            w.addItem('')
            w.addItems(OPT[name])
            w.setCurrentText(vals.get(name) or '')
            w.currentTextChanged.connect(lambda t, n=name: self._set(n, t))
            if name in DEP_PARENTS:
                w.activated.connect(lambda _i: self.rebuild())
        elif name.startswith('عضو شورا'):
            w = QComboBox()
            w.addItem('')
            for m in self.db['cfg'].get('members') or []:
                if m.get('n'):
                    w.addItem(m['n'])
            w.setCurrentText(vals.get(name) or '')
            w.currentTextChanged.connect(lambda t, n=name: self._set(n, t))
        elif 'تاریخ' in name:
            w = JalaliDateEdit(vals.get(name) or '')
            w.textChanged.connect(lambda t, n=name: self._set(n, t))
            if name in ('تاریخ صدور پروانه', 'تاریخ'):
                w.committed.connect(self.rebuild)
        else:
            w = QLineEdit(str(vals.get(name) or ''))
            w.textChanged.connect(lambda t, n=name: self._set(n, t))
        narrow = FG.NARROW_FIELDS.get(name)
        if narrow:
            w.setFixedWidth(narrow)     # کادر «طول» فقط گنجایش سه رقم دارد (ماده ۱۷-ه)
        if name == 'موضوع ب ۱ تخلف':
            # ماده ۱۰ اصلاحات ۷٫۸: کادر «موضوع ب-۱» فقط با انتخاب عقب‌نشینی در موضوع ب فعال می‌شود
            w.setEnabled('عقب‌نشینی' in str(vals.get('موضوع ب تخلف') or ''))
            w.setToolTip('این کادر فقط وقتی در «موضوع ب تخلف» عقب‌نشینی نوشته شود فعال می‌شود (ماده ۱۰).')
        if COORD_RE.match(name):
            w.textChanged.connect(self._update_coords_label)   # به‌روزرسانی زنده‌ی خط مختصات
        self.fields[name] = w
        return w

    def _set(self, name, text):
        self.p['vals'][name] = text
        changed = PM.recalc(self.p)
        if name in AREA_KEYS:
            self.p.setdefault('_autoCalc', {}).pop(name, None)
        if name == 'موضوع ب تخلف':
            # ماده ۱۰: کادر «موضوع ب-۱» فقط با عقب‌نشینی ظاهر (فعال) می‌شود
            w1 = self.fields.get('موضوع ب ۱ تخلف')
            if w1 is not None:
                w1.setEnabled('عقب‌نشینی' in str(text or ''))
        for k in changed:
            w = self.fields.get(k)
            if w is not None and k != name and hasattr(w, 'setText'):
                w.blockSignals(True)
                w.setText(self.p['vals'][k])
                w.blockSignals(False)
        if name in ('نام مالک', 'نام متقاضی', 'کد ملی'):
            self.p['_residentConfirmed'] = False
        if name in ('نام مالک', 'نام متقاضی', 'نوع درخواست'):
            # بخش ۴ سند الزامات: نام پرونده از ترکیب «نوع درخواست + نام مالک» خودکار ساخته می‌شود
            try:
                self._auto_title()
            except Exception:
                pass

    def _toggle_law(self, on):
        self.p['vals']['__وکیل'] = '1' if on else ''
        self.rebuild()

    def _toggle_collapse(self, key):
        if key in self.collapsed:
            self.collapsed.discard(key)
        else:
            self.collapsed.add(key)
        self.rebuild()

    def _toggle_form(self, key, on):
        tids = self.p['tids']
        if on and key not in tids:
            tids.append(key)
            # ماده ۱۱ اصلاحات ۷٫۸: به‌محض تیک‌دار شدن، شماره و تاریخ صادره فرم اختصاص می‌یابد
            try:
                PM.stamp_forms(self.p, self.db)
            except Exception:
                pass
        if not on and key in tids:
            tids.remove(key)
        self.rebuild()

    # ------------------------------------------------------------ بانک اهالی
    def _attach_geo_lookup(self):
        """ماده ۱ اصلاحات ۷٫۸: خیابان، کوچه و پلاک از بانک خیابان‌ها و معابر مرور می‌شوند؛
        کوچه بر اساس خیابان تایپ‌شده و پلاک بر اساس کوچه فیلتر می‌شود."""
        from ..domain import geos as GEO
        db = self.db
        st = self.fields.get('خیابان')
        al = self.fields.get('کوچه')
        pl = self.fields.get('پلاک ساختمانی')

        def set_model(w, names):
            if isinstance(w, QLineEdit) and names:
                c = QCompleter(sorted(set(names)), w)
                c.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
                c.setFilterMode(Qt.MatchFlag.MatchContains)
                w.setCompleter(c)

        set_model(st, GEO.names_for(db, 'street'))

        def upd_alley():
            set_model(al, GEO.names_for(db, 'alley', st.text() if isinstance(st, QLineEdit) else ''))

        def upd_plak():
            set_model(pl, GEO.names_for(db, 'plak', al.text() if isinstance(al, QLineEdit) else ''))

        upd_alley()
        upd_plak()
        if isinstance(st, QLineEdit):
            st.textEdited.connect(lambda *_: upd_alley())
        if isinstance(al, QLineEdit):
            al.textEdited.connect(lambda *_: upd_plak())

    def _check_plate_owner(self):
        """ماده ۱۵ اصلاحات: اگر پلاک قبلاً به کس دیگر تعلق گرفته، با تایید کاربر مالک جایگزین می‌شود."""
        from ..domain import geos as GEO
        v = self.p['vals']
        plak = str(v.get('پلاک ساختمانی') or '').strip()
        if not plak:
            return
        nid = str(v.get('کد ملی') or '').strip()
        owner = str(v.get('نام مالک') or v.get('نام متقاضی') or '').strip()
        c = GEO.plate_owner_conflict(self.db, plak, nid=nid, owner=owner,
                                     alley=str(v.get('کوچه') or ''), street=str(v.get('خیابان') or ''))
        if not c:
            return
        rec, prev = c
        if confirm(self, 'پلاک «%s» متعلق به %s است؛ با ذخیره این پرونده، مالک پلاک به «%s» تغییر می‌کند. تأیید می‌کنید؟' %
                   (plak, prev, owner or 'مالک جدید'), 'تغییر مالک پلاک', 'انصراف'):
            GEO.set_plate_owner(self.db, plak, owner=owner, nid=nid, alley=str(v.get('کوچه') or ''), street=str(v.get('خیابان') or ''))

    # ------------------------------------------------------------ بانک اهالی
    def _attach_resident_lookup(self):
        name = self.fields.get('نام مالک') or self.fields.get('نام متقاضی')
        nid = self.fields.get('کد ملی')
        names = [R.full_name(r) for r in self.db['H'] if R.full_name(r)]
        if isinstance(name, QLineEdit):
            comp = QCompleter(names, name)
            comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            comp.setFilterMode(Qt.MatchFlag.MatchContains)
            name.setCompleter(comp)
            name.editingFinished.connect(lambda: self._lookup(name.text(), None))
            self._add_resident_pick_action(name)
        if isinstance(nid, QLineEdit):
            nid.editingFinished.connect(lambda: self._lookup(None, nid.text()))
            self._add_resident_pick_action(nid)

    def _add_resident_pick_action(self, edit):
        """دکمه‌ی «انتخاب از بانک اهالی» درون کادر متن: با کلیک، دیالوگ انتخاب با مشخصات کامل باز می‌شود."""
        try:
            from .icons import icon as svg_icon
            ic = svg_icon('users')
        except Exception:
            ic = None
        act = edit.addAction(ic, QLineEdit.ActionPosition.TrailingPosition) if ic is not None else None
        edit.setToolTip('نوشتن نام = انتخاب خودکار از بانک اهالی؛ دکمه‌ی سمت چپ کادر = انتخاب از بانک اهالی با دیدن مشخصات کامل')
        if act is not None:
            act.triggered.connect(lambda: self._pick_resident(edit))
        else:
            # اگر آیکون در دسترس نبود، انتخاب با کلید F4 هم ممکن است
            edit._res_pick_slot = lambda: self._pick_resident(edit)

    def _pick_resident(self, edit):
        r = pick_resident(self.db, self, preselect=(edit.text() or '').strip())
        if r:
            self._apply_resident(r)

    def _lookup(self, name, nid):
        """انتخاب خودکار؛ در صورت تشابه اسمی (بیش از یک فرد) دیالوگ انتخاب با مشخصات کامل باز می‌شود."""
        cand = R.find_all(self.db, nid) if nid else []
        cand = cand or (R.find_all(self.db, name) if name else [])
        if not cand:
            return
        if len(cand) == 1:
            self._apply_resident(cand[0])
            return
        r = pick_resident(self.db, self, preselect=name or nid or '', title='چند نفر با این نام/کد ملی پیدا شد')
        if r:
            self._apply_resident(r)

    def _apply_resident(self, r):
        v = self.p['vals']
        for k, val in R.to_values(r).items():
            if val and (k in self.fields or k in OWNER_KEYS or k in v):
                v[k] = val
        # بازسازی باید «خارج از جریان سیگنالِ ویجت جاری» انجام شود؛ بازسازیِ درون رخ‌دادِ همان
        # کادر، ویجتِ فرستنده را نابود می‌کرد و خطای shiboken می‌داد (بازخورد پروانه ساخت).
        QTimer.singleShot(0, self._safe_rebuild)

    def _safe_rebuild(self):
        try:
            self.rebuild()
        except RuntimeError:  # noqa: BLE001 — ویجتِ در حال نابودی دیگر نباید رابط را بخواباند
            pass

    def _choose_engineer(self, role, eid):
        PM.choose_engineer(self.p, self.db, role, eid)
        QTimer.singleShot(0, self._safe_rebuild)

    # ------------------------------------------------------------ طبقات (فشرده)
    def _floors_ui(self, g, heading, refresh=None):
        """refresh: بازسازی همان پنجره پس از افزودن/حذف کاربری (ماده ۳ اصلاحات ۷٫۹)؛
        اگر داده نشود (وب/آزمون)، رفتار قبلی حفظ می‌شود."""
        PM.fl_norm(self.p, g)
        box = SectionBox(heading, 'layers', nested=True)
        hdr = QHBoxLayout()
        for text, key in (('طبقه', 'name'), ('ارتفاع (م)', 'h'), ('کاربری', 'use'), ('مساحت (م²)', 'area'), ('تعداد واحد', 'units')):
            lab = QLabel(text)
            lab.setObjectName('hint')
            lab.setFixedWidth(FLOOR_W[key])
            hdr.addWidget(lab)
        hdr.addStretch(1)
        hw = QWidget()
        hdr.setContentsMargins(0, 0, 0, 0)
        hw.setLayout(hdr)
        box.body.addWidget(hw)
        for i, name in enumerate(PM.FN):
            r = PM.floor_row(self.p, g, i)
            if not r['rows']:
                r['rows'].append({'use': '', 'area': '', 'units': ''})
            line = QFrame()
            ll = QHBoxLayout(line)
            ll.setContentsMargins(0, 2, 0, 2)
            lab = QLabel(name)
            lab.setFixedWidth(FLOOR_W['name'])
            lab.setWordWrap(True)
            h = QLineEdit(str(r.get('h') or ''))
            h.setFixedWidth(FLOOR_W['h'])
            h.textChanged.connect(lambda t, rr=r: self._floor_set(rr, 'h', t))
            ll.addWidget(lab, 0, Qt.AlignmentFlag.AlignTop)
            ll.addWidget(h, 0, Qt.AlignmentFlag.AlignTop)
            rows_w = QWidget()
            rl = QVBoxLayout(rows_w)
            rl.setContentsMargins(0, 0, 0, 0)
            rl.setSpacing(4)
            for j, x in enumerate(r['rows']):
                row = QHBoxLayout()
                use = QComboBox()
                use.addItem('')
                use.addItems(PM.FU)
                use.setCurrentText(x.get('use') or '')
                use.setFixedWidth(FLOOR_W['use'])
                use.currentTextChanged.connect(lambda t, xx=x: self._floor_set(xx, 'use', t))
                area = QLineEdit(str(x.get('area') or ''))
                area.setFixedWidth(FLOOR_W['area'])
                area.textChanged.connect(lambda t, xx=x: self._floor_set(xx, 'area', t))
                units = QLineEdit(str(x.get('units') or ''))
                units.setFixedWidth(FLOOR_W['units'])
                units.textChanged.connect(lambda t, xx=x: self._floor_set(xx, 'units', t))
                row.addWidget(use)
                row.addWidget(area)
                row.addWidget(units)
                if len(r['rows']) > 1:
                    row.addWidget(icon_button('trash', 'حذف این کاربری', 'danger',
                                              lambda rr=r, jj=j: self._floor_del(rr, jj, refresh), 28))
                row.addStretch(1)
                rl.addLayout(row)
            ll.addWidget(rows_w, 0, Qt.AlignmentFlag.AlignTop)
            ll.addWidget(icon_button('plus', 'افزودن کاربری دیگر برای این طبقه', 'secondary',
                                     lambda rr=r: self._floor_add(rr, refresh), 28),
                         0, Qt.AlignmentFlag.AlignTop)
            ll.addStretch(1)
            box.body.addWidget(line)
        return box

    def _floor_set(self, d, key, text):
        d[key] = text
        PM.recalc(self.p)

    def _floor_add(self, r, refresh=None):
        r['rows'].append({'use': '', 'area': '', 'units': ''})
        if refresh is not None:
            refresh()
        else:
            self.rebuild()

    def _floor_del(self, r, j, refresh=None):
        r['rows'].pop(j)
        if refresh is not None:
            refresh()
        else:
            self.rebuild()

    # ------------------------------------------------------------ نقشه پرونده
    def _open_map(self, mode='approx'):
        dlg = MapDialog(self.ctx, self.p, self, mode=mode)
        dlg.exec()
        self.rebuild()
        if mode == 'approx':
            # ماده ۱ اصلاحات ۷٫۹: با «ذخیره در پرونده» ابعاد داخل همان پنجره محاسبه شده‌اند؛
            # اگر پنجره بدون ذخیره بسته شده ولی گوشه‌ها هست، اینجا هم خودکار جای‌گذاری می‌شود.
            try:
                from ..domain.croq_geo import sides_from_map
                s = sides_from_map(self.p, self.db['cfg'])
                if s:
                    for k, v in s.items():
                        val = fmt(v) if k == 'مساحت زمین' else fnum(v)
                        w = self.fields.get(k)
                        if hasattr(w, 'setText'):
                            w.blockSignals(True)
                            w.setText(val)
                            w.blockSignals(False)
                        self.p['vals'][k] = val
            except Exception:
                pass

    # ------------------------------------------------------------ عوارض
    def _fee_do(self):
        if not PM.floors_total(self.p, 'fl'):
            warn(self, 'ابتدا جدول طبقات را تکمیل کنید.')
            return
        if not self.fee_w.text().strip():
            warn(self, 'عرض معبر را وارد کنید.')
            return
        self.p['fee'] = PM.fee_calc(self.p, self.db, self.fee_w.text())
        self.rebuild()

    def _fee_doc(self):
        name, spec = PM.fee_doc_spec(self.db, self.p)
        save_docx(self, name, spec)

    # ------------------------------------------------------------ پرداخت عوارض (اقساط)
    def _pays_ui(self):
        from ..domain.schemas import PAY_WAYS, PAY_STATUS
        box = SectionBox('پرداخت عوارض (اقساط) — نحوه پرداخت، چک و رسید واریزی', 'card')
        box.body.addWidget(hint('هر قسط یا پرداخت عوارض این پرونده را اینجا ثبت کنید: مبلغ، سررسید/تاریخ، نحوه‌ی پرداخت، '
                                'شماره چک یا شماره رسید واریزی و وضعیت. اقساط «در انتظار پرداخت» یک روز قبل و همان روز سررسید '
                                '(و هر روز تا پرداخت‌شدن) در پیام‌های سیستمی و یادآورها نمایش داده می‌شوند.'))
        self.pays_table = QTableWidget(0, 8)
        self.pays_table.setHorizontalHeaderLabels(['مبلغ (ریال)', 'سررسید / تاریخ', 'نحوه پرداخت', 'شماره چک', 'بانک چک', 'شماره رسید واریزی', 'تاریخ پرداخت', 'وضعیت'])
        self.pays_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.pays_table.setMinimumHeight(320)
        box.body.addWidget(self.pays_table, 1)
        for pay in self.p.get('pays') or []:
            self._pay_add_row(pay)
        tot = PM.pays_totals(self.p)
        box.body.addWidget(QLabel('جمع عوارض قابل پرداخت: %s · پرداخت‌شده: %s · باقی‌مانده: %s' %
                                  (fmt(tot['total']), fmt(tot['paid']), fmt(tot['remaining']))))
        r = QHBoxLayout()
        r.addWidget(button('+ افزودن قسط / پرداخت', 'secondary', self._pay_add))
        r.addWidget(button('تولید خودکار اقساط', 'secondary', self._pay_plan, 'calendar'))
        r.addWidget(button('حذف ردیف انتخاب‌شده', 'danger', self._pay_del))
        r.addStretch(1)
        box.body.addLayout(r)
        return box

    def _pay_plan(self):
        """تولید خودکار اقساط (ماده ۱): تعداد، مبلغ قسط اول، اولین سررسید، شماره چک اول و
        نحوه پرداخت (ماهانه در روز معیّن یا فصلی) ثبت می‌شود و سایر اقساط با شماره چک سریالی
        ساخته می‌شوند؛ همه‌ی سطرها پس از تولید قابل ویرایش‌اند."""
        from .qt import QComboBox, QDialog, QLineEdit
        from ..domain import installments as INS
        tot = PM.pays_totals(self.p)
        dlg = QDialog(self)
        dlg.setWindowTitle('تولید خودکار اقساط عوارض')
        dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        from .helpers import fit_dialog
        fit_dialog(dlg, 560, 480)
        root = QVBoxLayout(dlg)
        grid = FlowGrid()
        total_w = QLineEdit(fa(int(tot['total'])) if tot['total'] else '')
        total_w.setPlaceholderText('مثلاً ۱۰٬۰۰۰٬۰۰۰')
        count_w = QLineEdit('')
        first_w = QLineEdit('')
        first_due = JalaliDateEdit(self.p['vals'].get('تاریخ') or '')
        check_w = QLineEdit('')
        mode_w = QComboBox()
        mode_w.addItem('ماهانه در روز معیّن هر ماه', 'monthly')
        mode_w.addItem('فصلی (هر سه ماه)', 'quarterly')
        day_w = QLineEdit('28')
        grid.add_field('جمع عوارض قابل پرداخت (ریال)', total_w, 150)
        grid.add_field('تعداد اقساط', count_w, 110)
        grid.add_field('مبلغ اولین قسط (ریال)', first_w, 150)
        grid.add_field('اولین سررسید', first_due, 150)
        grid.add_field('شماره چک اولین سررسید', check_w, 150)
        grid.add_field('نحوه پرداخت', mode_w, 220)
        grid.add_field('روز ماهانه (مثلاً ۲۸)', day_w, 140)
        root.addWidget(grid)
        preview = AutoHeightTextEdit('', min_lines=3, max_lines=9)
        preview.setObjectName('hint')
        root.addWidget(preview)

        def upd(*_):
            try:
                preview.setPlainText(INS.summary_text(total_w.text(), count_w.text(), first_w.text(),
                                                      first_due.value(), mode_w.currentData(), day_w.text()))
            except Exception:
                preview.setPlainText('مقادیر را کامل کنید تا پیش‌نمایش اقساط ساخته شود.')
        for w in (total_w, count_w, first_w, check_w, day_w):
            w.textChanged.connect(upd)
        mode_w.currentIndexChanged.connect(upd)
        first_due.committed.connect(upd)
        upd()
        row = QHBoxLayout()
        row.addWidget(button('تولید اقساط', on_click=dlg.accept))
        row.addWidget(button('انصراف', 'secondary', dlg.reject))
        row.addStretch(1)
        root.addLayout(row)
        if not dlg.exec():
            return
        try:
            rows = INS.plan(total_w.text(), count_w.text(), first_w.text(), first_due.value(),
                            mode_w.currentData(), day_w.text(), check_w.text())
        except Exception as e:
            warn(self, 'تولید اقساط ممکن نشد: %s' % e)
            return
        if not rows:
            warn(self, 'برای تولید اقساط، تعداد و مبلغ قسط اول را وارد کنید.')
            return
        self.p.setdefault('pays', []).extend(rows)
        self.rebuild()

    def _pay_add_row(self, pay=None):
        from ..domain.schemas import PAY_WAYS, PAY_STATUS
        pay = pay or {}
        i = self.pays_table.rowCount()
        self.pays_table.insertRow(i)
        cells = [QLineEdit(str(pay.get('amount') or '')), QLineEdit(str(pay.get('due') or ''))]
        way = QComboBox()
        way.addItems([''] + PAY_WAYS)
        way.setCurrentText(str(pay.get('way') or ''))
        cells += [way, QLineEdit(str(pay.get('check_no') or '')), QLineEdit(str(pay.get('check_bank') or '')),
                  QLineEdit(str(pay.get('receipt_no') or '')), QLineEdit(str(pay.get('pay_date') or ''))]
        st = QComboBox()
        st.addItems(PAY_STATUS)
        st.setCurrentText(str(pay.get('status') or PAY_STATUS[0]))
        for j, w in enumerate(cells):
            self.pays_table.setCellWidget(i, j, w)
        self.pays_table.setCellWidget(i, 7, st)

    def _pay_add(self):
        self._pay_add_row({})

    def _pay_del(self):
        r = self.pays_table.currentRow()
        if 0 <= r < self.pays_table.rowCount():
            self.pays_table.removeRow(r)

    def _collect_pays(self):
        from ..domain.schemas import PAY_STATUS
        out = []
        for i in range(self.pays_table.rowCount()):
            vals = []
            for j in range(8):
                w = self.pays_table.cellWidget(i, j)
                v = w.currentText() if isinstance(w, QComboBox) else (w.text() if w else '')
                vals.append(str(v or '').strip())
            amount = vals[0].strip()
            if not amount:
                continue
            out.append({'amount': en(amount).replace(',', ''), 'due': en(vals[1]), 'way': vals[2],
                        'check_no': en(vals[3]), 'check_bank': vals[4], 'receipt_no': en(vals[5]),
                        'pay_date': en(vals[6]), 'status': vals[7] or PAY_STATUS[0]})
        return out

    # ------------------------------------------------------------ اسناد پرونده
    def _docs_ui(self, stage=''):
        """پیوست‌های همین مرحله (بخش ۴–۷)؛ اسناد قدیمی بدون مرحله در مرحله‌ی درخواست نمایش داده می‌شوند."""
        box = SectionBox('مدارک و پیوست‌های این مرحله', 'clip')
        stg = STAGE_NAMES.get(stage, '')
        box.body.addWidget(hint('تصویر سند را انتخاب کنید و برای آن عنوان بنویسید؛ هر سند به همین پرونده (شناسه یکتا) '
                                'و مرحله‌ی فعلی («%s») ثبت می‌شود. اسناد مراحل دیگر با رفتن به آن مرحله دیده می‌شوند.' % stg))
        shown = 0
        for i, d in enumerate(self.p.get('docs') or []):
            d_stage = str(d.get('stage') or '')
            if d_stage and d_stage != str(stage or ''):
                continue
            if not d_stage and stage != 'request':
                continue          # سند بدون مرحله فقط در مرحله‌ی درخواست دیده می‌شود تا تکراری به نظر نرسد
            shown += 1
            row = QHBoxLayout()
            thumb = QLabel()
            pm = QPixmap(files.image_path(d['img']))
            if not pm.isNull():
                thumb.setPixmap(pm.scaledToHeight(48, Qt.TransformationMode.SmoothTransformation))
            row.addWidget(thumb)
            row.addWidget(QLabel('%s\n%s%s' % (d.get('name', ''), d.get('fileName') or '',
                                               ('\nمرحله: %s' % STAGE_NAMES.get(d_stage, d_stage)) if d_stage else '')), 1)
            row.addWidget(button('باز کردن', 'secondary', lambda dd=d: self._doc_open(dd)))
            row.addWidget(icon_button('trash', 'حذف سند', 'danger', lambda ii=i: self._doc_del(ii)))
            w = QWidget()
            row.setContentsMargins(0, 0, 0, 0)
            w.setLayout(row)
            box.body.addWidget(w)
        if not shown:
            box.body.addWidget(hint('برای این مرحله سندی ثبت نشده است.'))
        r2 = QHBoxLayout()
        r2.addWidget(button('+ افزودن سند به این مرحله', 'secondary', self._doc_add))
        r2.addStretch(1)
        box.body.addLayout(r2)
        return box

    def _doc_add(self):
        # پنجرهٔ فارسی با دکمه‌های «ادامه» و «انصراف» (ماده ۱۴ — بدون دکمهٔ انگلیسی)
        dlg = QDialog(self)
        dlg.setWindowTitle('افزودن سند پرونده')
        v = QVBoxLayout(dlg)
        v.addWidget(hint('نام مدرک (مثلاً سند مالکیت، نقشه، فیش واریزی):'))
        e = QLineEdit()
        v.addWidget(e)
        row = QHBoxLayout()
        row.addStretch(1)
        from .qt import QPushButton
        okb = QPushButton('ادامه')
        okb.setDefault(True)
        okb.clicked.connect(dlg.accept)
        okb.setObjectName('primary')
        nob = QPushButton('انصراف')
        nob.clicked.connect(dlg.reject)
        row.addWidget(okb)
        row.addWidget(nob)
        v.addLayout(row)
        e.setFocus()
        if not (dlg.exec() and e.text().strip()):
            return
        name = e.text()
        path = pick_open(self, 'انتخاب تصویر مدرک', 'تصویر (*.jpg *.jpeg *.png *.bmp *.webp)')
        if not path:
            return
        try:
            res = files.save_image(image_file_to_jpeg(path, 1800, 88))
        except Exception as e:
            warn(self, 'بارگذاری سند ناموفق بود: %s' % e)
            return
        self.p.setdefault('docs', []).append({'name': name.strip(), 'fileName': path.replace('\\', '/').split('/')[-1], 'img': res['id'],
                                              'stage': str(getattr(self, '_docs_stage', '') or 'request')})
        self.rebuild()

    def _doc_open(self, d):
        from .qt import QDesktopServices, QUrl
        QDesktopServices.openUrl(QUrl.fromLocalFile(files.image_path(d['img'])))

    def _doc_del(self, i):
        if confirm(self, 'این سند از پرونده حذف شود؟'):
            d = self.p['docs'].pop(i)
            files.delete_image(d.get('img'))
            self.rebuild()

    def save(self):
        p, db = self.p, self.db
        if not self._preflight(PM.missing_required(p, db)):
            return
        v = p['vals']
        nm, nid = v.get('نام مالک') or v.get('نام متقاضی'), v.get('کد ملی')
        rr = R.find_resident(db, nid) if nid else None
        update_resident = None                      # PM-6: پیش‌فرض فقط تطبیق مطمئنِ کد ملی
        if (nm or nid) and not rr and not p.get('_residentConfirmed'):
            p['_residentConfirmed'] = True
            r = ask_register_resident(self.ctx.repo, self, R.from_values(v),
                                      'مالک پرونده در بانک اهالی پیدا نشد. مشخصات کامل او را ثبت می‌کنید؟')
            if r:
                self._apply_resident(r)
        elif rr is None and nm and not p.get('_nameMatchConfirmed'):
            # PM-6: تطبیق نامی به‌تنهایی بی‌پرسش انجام نمی‌شود؛ تأیید کاربر گرفته می‌شود
            p['_nameMatchConfirmed'] = True
            rr_name = R.find_resident(db, nm)
            if rr_name is not None:
                update_resident = confirm(self, 'فردی با نام «%s» در بانک اهالی هست (کد ملی %s).\n'
                                                'مشخصات پرونده جایگزین اطلاعات او شود؟\n\n'
                                                '(اگر «نه» بگویید، بانک اهالی دست‌نخورده می‌ماند)'
                                          % (nm, fa(rr_name.get('nid') or '—')), 'به‌روزرسانی', 'نه، دست نخورد')
        # اصلاح PM-11: هشدار پرونده تکراری با تأیید کاربر
        dups = PM.duplicate_warnings(self.db, p)
        if dups and not p.get('_dupConfirmed'):
            p['_dupConfirmed'] = True
            if not confirm(self, 'هشدار پرونده تکراری:\n\n' + '\n'.join(dups[:4]) +
                           '\n\nبا این وجود ذخیره شود؟', 'ذخیره با وجود تکرار', 'بازگشت'):
                return
        self._collect_current()
        # بخش ۴–۴ سند الزامات: آخرین مرحله‌ی پرونده برای باز شدن بعدی ذخیره می‌شود
        self.p['last_stage'] = self.stage_key
        try:
            self._check_plate_owner()             # ماده ۱۵: تعارض مالکیت پلاک با تایید کاربر
        except Exception:  # noqa: BLE001
            pass
        PM.save_permit(self.ctx.repo, p, update_resident=update_resident)
        self._saved = self._snapshot()
        self.on_close()

    def delete(self):
        if self.p.get('id') and confirm(self, 'این پرونده به «حذف شده‌ها» منتقل شود؟ (بازگرداندن از تنظیمات ← حذف شده‌ها ممکن است)'):
            PM.delete_permit(self.ctx.repo, self.p['id'])
            self.on_close()

    def export_one(self, key):
        p, db = self.p, self.db
        if not self._preflight(PM.missing_required(p, db, [key])):
            return
        PM.apply_engineer_fields(p, db)
        PM.sync_engineers(p, db)
        # اصلاح PM-7: چاپ/خروجی دیگر کل پایگاه را ذخیره نمی‌کند؛ فقط خروجی ساخته می‌شود
        name, spec = PM.export_spec(p, db, only=key)
        save_docx(self, name, spec)

    # ------------------------------------------------------------ بانک املاک و آرشیو
    def pick_property(self):
        from ..domain import properties as PRP
        from ..domain.records import link_title
        from .qt import QDialog
        from .widgets import SearchCombo
        props = self.db.get('PR') or []
        if not props:
            info(self, 'هنوز ملکی در «بانک املاک» ثبت نشده است.')
            return
        d = QDialog(self)
        d.setWindowTitle('انتخاب ملک از بانک املاک')
        d.resize(560, 140)
        lay = QVBoxLayout(d)
        combo = SearchCombo('جستجوی ملک بر اساس مالک، پلاک، کوچه...')
        for pr in props:
            combo.addItem(link_title(self.db, 'PR', pr['id']), pr['id'])
        combo.setCurrentIndex(-1)
        lay.addWidget(combo)
        row = QHBoxLayout()
        row.addWidget(button('انتخاب', on_click=d.accept))
        row.addWidget(button('انصراف', 'secondary', d.reject))
        lay.addLayout(row)
        if not d.exec():
            return
        i = combo.findText(combo.currentText())
        prop = find(props, combo.itemData(i)) if i >= 0 else None
        if not prop:
            warn(self, 'ملکی انتخاب نشد.')
            return
        PRP.apply_to_permit(self.p, self.db, prop)
        self.rebuild()
        info(self, 'مشخصات ملک و مالک در پرونده درج شد. فیلدهای دارای مقدار قبلی که در ملک خالی بود دست‌نخورده ماندند.')

    def save_property(self):
        from ..domain import properties as PRP
        self.ctx.repo.pull()
        prop, created = PRP.from_permit(self.p, self.ctx.repo.db)
        self.ctx.repo.save()
        info(self, ('ملک جدید در بانک املاک ثبت شد (%s).' if created else 'ملک متصل به این پرونده به‌روز شد (%s).') % (prop.get('code') or ''))

    def show_archive(self):
        from .attach_widget import open_attachment
        from .qt import QDialog, QHeaderView, QTableWidget, QTableWidgetItem
        arch = list(reversed(self.p.get('archive') or []))
        d = QDialog(self)
        d.setWindowTitle('آرشیو PDF پرونده')
        d.resize(760, 380)
        lay = QVBoxLayout(d)
        t = QTableWidget(len(arch), 5)
        t.setHorizontalHeaderLabels(['فرم', 'نسخه', 'تاریخ', 'ثبت‌کننده', 'فایل'])
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for i, a in enumerate(arch):
            for j, v in enumerate([a.get('form'), fa(a.get('version')), fa(a.get('date')), a.get('by'), a.get('name')]):
                t.setItem(i, j, QTableWidgetItem(str(v or '')))
        t.itemDoubleClicked.connect(lambda it: open_attachment(d, arch[it.row()]))
        lay.addWidget(t, 1)
        lay.addWidget(hint('برای باز کردن هر نسخه روی آن دوبار کلیک کنید. با هر «PDF کامل» یک نسخه‌ی تازه اضافه می‌شود و نسخه‌های قبلی حفظ می‌ماند.'))
        d.exec()

    # ------------------------------------------------------------ PDF کامل (آرشیو) و چاپ فشرده
    def _prepare_output(self, key):
        p, db = self.p, self.db
        if not self._preflight(PM.missing_required(p, db, [key])):
            return None
        PM.apply_engineer_fields(p, db)
        PM.sync_engineers(p, db)
        return p, db

    def export_pdf_full(self, key):
        """نسخه‌ی کامل فرم را PDF می‌کند، با نسخه‌ی تازه در آرشیو دیجیتال همین پرونده نگه می‌دارد و نسخه‌ی ذخیره‌شده را هم می‌دهد."""
        from . import pdf_output
        from ..domain.jalali import today
        ctx = self._prepare_output(key)
        if not ctx:
            return
        p, db = ctx
        try:
            title, text, _ = PM.form_dsl(p, db, key, compact=False)
            data = pdf_output.to_pdf_bytes(text)
        except Exception as e:
            warn(self, 'ساخت PDF کامل ناموفق بود: %s' % e)
            return
        if not p.get('id'):
            if not confirm(self, 'پرونده هنوز ذخیره نشده است؛ برای نگه‌داری در آرشیو دیجیتال باید ذخیره شود. پرونده ذخیره و PDF بایگانی شود؟', 'ذخیره و بایگانی', 'فقط ذخیره PDF'):
                save_bytes(self, data, PM.archive_name(p, title, 1), 'PDF (*.pdf)')
                return
            PM.save_permit(self.ctx.repo, p)
        try:
            from ..backends import current
            att = current().save_attachment(data, PM.archive_name(p, title, PM.next_version(p, title)))
        except Exception as e:
            warn(self, 'بایگانی PDF در پرونده ناموفق بود (%s). فایل را دستی ذخیره کنید.' % e)
            save_bytes(self, data, PM.archive_name(p, title, 1), 'PDF (*.pdf)')
            return
        entry = PM.add_archive_version(p, att, title, self.ctx.repo.user['name'], today())
        self.ctx.repo.save()
        info(self, 'PDF کامل با نام «%s» (نسخه %s) در آرشیو پرونده ذخیره شد. نسخه‌های قبلی هم نگه‌داری می‌شوند.' % (entry['name'], fa(entry['version'])))
        save_bytes(self, data, entry['name'], 'PDF (*.pdf)')

    def print_compact(self, key):
        """نسخه‌ی فشرده: فقط اطلاعات تکمیل‌شده، فقط گزینه‌ی انتخاب‌شده، فاصله‌ی کم، قلم خوانا."""
        from . import pdf_output
        ctx = self._prepare_output(key)
        if not ctx:
            return
        p, db = ctx
        try:
            title, text, _ = PM.form_dsl(p, db, key, compact=True)
            if not pdf_output.preview_and_print(self, text):
                data = pdf_output.to_pdf_bytes(text, margin_mm=10)
                save_bytes(self, data, PM.archive_name(p, title + '-فشرده', 1), 'PDF (*.pdf)')
        except Exception as e:
            warn(self, 'ساخت نسخه‌ی فشرده ناموفق بود: %s' % e)

    def export(self):
        p, db = self.p, self.db
        if not p['tids']:
            warn(self, 'حداقل یک فرم انتخاب کنید.')
            return
        if not self._preflight(PM.missing_required(p, db)):
            return
        PM.apply_engineer_fields(p, db)
        PM.sync_engineers(p, db)
        # اصلاح PM-7: خروجی کلی هم ذخیره‌ی پایگاه انجام نمی‌دهد
        name, spec = PM.export_spec(p, db)
        save_docx(self, name, spec)
