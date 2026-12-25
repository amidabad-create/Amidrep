"""نامه‌ها: فهرست/جستجو و فرم ثبت نامه صادره و وارده."""
from ..domain import letters as LT
from ..domain import records as RC
from ..domain import residents as R
from ..domain.dbmodel import find
from ..domain.textutil import fa
from ..domain.variables import LETTER_HEADS, tvars
from .. import backends
from ..backends import files
from .helpers import (button, card, clear_layout, confirm, hint, image_file_to_jpeg, info, pick_open, save_docx,
                      title, warn)
from .jdate import JalaliDateEdit
from .charts import ChartCard
from .qt import (QAbstractItemView, QCheckBox, QComboBox, QHBoxLayout, QHeaderView, QLabel,
                 QLineEdit, QPixmap, QPlainTextEdit, QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, Qt)
from .residents_page import ask_register_resident
from .widgets import AutoHeightTextEdit, ChartPanel, FlowGrid, SearchCombo, SectionBox

INSERT_VARS = [('نام', 'نام'), ('نام خانوادگی', 'نام خانوادگی'), ('نام پدر', 'نام پدر'), ('شماره ملی', 'کد ملی'),
               ('شماره همراه', 'شماره همراه'), ('نشانی', 'نشانی')]


class LettersPage(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        root = QVBoxLayout(self)
        # ---- نمودار روند نامه‌ها (صادره/وارده ماهانه) — جمع‌شدنی با فلش
        self.charts_panel = ChartPanel('نمودار نامه‌ها')
        self.trend_chart = ChartCard('روند نامه‌های صادره و وارده', 'chart')
        self.trend_chart.setMinimumHeight(210)
        self.charts_panel.body_layout.addWidget(self.trend_chart)
        root.addWidget(self.charts_panel)
        self.search = QLineEdit()
        self.search.setPlaceholderText('جستجو در شماره، موضوع، گیرنده، متن...')
        self.search.textChanged.connect(self.fill)
        sbox = SectionBox('بایگانی نامه‌ها', 'mail')
        sbox.body.addWidget(self.search)
        root.addWidget(sbox)
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(['نوع', 'شماره', 'تاریخ', 'موضوع', 'گیرنده / فرستنده', 'ثبت‌کننده'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setAlternatingRowColors(True)
        self.table.cellDoubleClicked.connect(lambda r, c: self.edit())
        root.addWidget(self.table, 1)
        row = QHBoxLayout()
        row.addWidget(button('+ نامه جدید', on_click=lambda: self.ctx.go('new')))
        row.addWidget(button('ویرایش', 'secondary', self.edit))
        row.addWidget(button('خروجی Word', on_click=self.word))
        row.addWidget(button('نمایش تصویر', 'secondary', self.show_image))
        row.addStretch(1)
        root.addLayout(row)

    def refresh(self):
        self.fill()
        try:
            from ..domain import chartdata as CD
            self.trend_chart.set_data(CD.letters_month(self.ctx.repo.db))
        except Exception:
            pass

    def fill(self):
        items = LT.filter_letters(self.ctx.repo.db, self.search.text())
        self._ids = [x['id'] for x in items]
        self.table.setRowCount(len(items))
        for i, x in enumerate(items):
            vals = ['وارده' if x.get('t') == 'in' else 'صادره', fa(x.get('no')), fa(x.get('date')), x.get('sub') or '',
                    x.get('who') or '', x.get('by') or '']
            for j, v in enumerate(vals):
                self.table.setItem(i, j, QTableWidgetItem(v))

    def _current(self):
        r = self.table.currentRow()
        return self.ctx.repo.find('L', self._ids[r]) if 0 <= r < len(self._ids) else None

    def edit(self):
        x = self._current()
        if x:
            self.ctx.go('new', x['id'])

    def word(self):
        x = self._current()
        if not x:
            return
        if x.get('t') == 'in':
            warn(self, 'برای نامه وارده خروجی Word ساخته نمی‌شود.')
            return
        name, spec = LT.letter_doc_spec(self.ctx.repo.db, x)
        save_docx(self, name, spec)

    def show_image(self):
        x = self._current()
        if not x or not x.get('imageId'):
            info(self, 'برای این نامه تصویری ثبت نشده است.')
            return
        from .qt import QDesktopServices, QUrl
        QDesktopServices.openUrl(QUrl.fromLocalFile(files.image_path(x['imageId'])))


class LetterForm(QWidget):
    """فرم نامه جدید/ویرایش (تب «نامه جدید»)."""

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.edit_id = None
        self.cur_tpl = None
        self.var_edits = {}
        self.image_id = 0
        self._db_image_id = 0
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        scroll.setWidget(body)
        outer.addWidget(scroll)
        v = QVBoxLayout(body)

        # ---- نوع و تاریخ
        top = SectionBox('مشخصات نامه', 'mail')
        tg = FlowGrid()
        self.kind = QComboBox()
        self.kind.addItem('صادره', 'out')
        self.kind.addItem('وارده', 'in')
        self.kind.currentIndexChanged.connect(self._toggle_kind)
        self.date = JalaliDateEdit()
        tg.add_field('نوع نامه', self.kind, 130)
        tg.add_field('تاریخ شمسی', self.date, 150)
        top.body.addWidget(tg)
        v.addWidget(top)

        # ---- صادره
        self.out_box = SectionBox('نامه صادره', 'edit')
        og = FlowGrid()
        self.no = QLineEdit()
        self.att = QLineEdit()
        self.tpl = QComboBox()
        self.tpl.currentIndexChanged.connect(self._use_template)
        self.tpl.setMinimumWidth(240)
        self.who = AutoHeightTextEdit()
        self.who.setMinimumHeight(46)
        self.sub = QLineEdit()
        self.body = QPlainTextEdit()
        self.body.setMinimumHeight(200)
        self.local = QCheckBox('دارای متقاضی محلی')
        self.local.toggled.connect(lambda on: self.res_cell.setVisible(on))
        self.res_combo = SearchCombo('جستجوی متقاضی بر اساس نام یا کد ملی...')
        self.res_combo.currentIndexChanged.connect(self._resident_chosen)
        self.dtp = QComboBox()
        self.signer = QComboBox()
        self.lh = QComboBox()
        for k, n in LETTER_HEADS:
            self.lh.addItem(n, k)
        og.add_field('شماره (خودکار)', self.no, 150)
        og.add_field('پیوست', self.att, 260)
        og.add_field('نمونه نامه', self.tpl, 280)
        og.add_field('قالب Word (اختیاری)', self.dtp, 260)
        og.add_field('سربرگ', self.lh, 220)
        og.add_field('امضاکننده', self.signer, 300)
        self.out_box.body.addWidget(og)
        # امضا و مهر: دو تیک جدا (هر دو = لایه‌بندی: نام امضاکننده زیر، مهر وسط، امضا رو)
        srow = QHBoxLayout()
        self.sig_check = QCheckBox('امضا (تصویر امضاکننده)')
        self.sig_check.setChecked(True)
        self.stamp_check = QCheckBox('مهر (تصویر مهر)')
        self.stamp_check.setChecked(True)
        srow.addWidget(self.sig_check)
        srow.addWidget(self.stamp_check)
        srow.addStretch(1)
        self.out_box.body.addWidget(self._wrap(srow))
        self.vars_box = SectionBox('اطلاعات مورد نیاز همین نامه', 'list', nested=True)
        self.vars_grid = FlowGrid()
        self.vars_box.body.addWidget(self.vars_grid)
        self.vars_box.hide()
        self.out_box.body.addWidget(self.vars_box)
        og2 = FlowGrid()
        og2.add_field('', self.local, 200)
        self.res_cell = og2.add_field('انتخاب متقاضی از بانک اهالی', self.res_combo, 420)
        og2.add_field('گیرنده (دو خطی: نام / سمت محترم دستگاه)', self.who, None)
        self.org_combo = SearchCombo('انتخاب دستگاه یا مسئول...')
        self.org_combo.activated.connect(self._org_chosen)
        self.org_cell = og2.add_field('انتخاب گیرنده از بانک دستگاه‌ها (عنوان و سمت خودکار)', self.org_combo, 420)
        og2.add_field('موضوع', self.sub, None)
        og2.add_field('متن نامه', self.body, None)
        self.out_box.body.addWidget(og2)
        ins = QHBoxLayout()
        for label, key in INSERT_VARS:
            ins.addWidget(button(label, 'secondary', lambda k=key: self._insert_var(k)))
        ins.addStretch(1)
        self.out_box.body.addWidget(self._wrap(ins))
        v.addWidget(self.out_box)

        # ---- وارده
        self.in_box = SectionBox('نامه وارده', 'download')
        ig = FlowGrid()
        self.no_in = QLineEdit()
        self.sender = QLineEdit()
        self.subject_in = QLineEdit()
        self.preview = QLabel('هنوز تصویری ثبت نشده است.')
        self.preview.setObjectName('hint')
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setStyleSheet('QLabel#hint{background:#f2f7fd;border:1px dashed #c9d9ee;border-radius:8px;padding:6px;}')
        ig.add_field('شماره ثبت (خودکار)', self.no_in, 150)
        ig.add_field('فرستنده', self.sender, 320)
        self.org_combo_in = SearchCombo('انتخاب فرستنده از بانک دستگاه‌ها...')
        self.org_combo_in.activated.connect(self._org_in_chosen)
        self.org_cell_in = ig.add_field('انتخاب فرستنده از بانک دستگاه‌ها', self.org_combo_in, 420)
        ig.add_field('موضوع', self.subject_in, None)
        self.in_box.body.addWidget(ig)
        self.in_box.body.addWidget(self.preview)
        irow = QHBoxLayout()
        self.img_pick_btn = button('انتخاب تصویر', 'secondary', self._pick_image, 'image')
        irow.addWidget(self.img_pick_btn)
        irow.addWidget(button('اسکن با دستگاه (۱۵۰ DPI)', 'secondary', self._scan))
        irow.addWidget(button('حذف تصویر', 'secondary', self._drop_image, 'trash'))
        irow.addWidget(hint('پس از بارگذاری، تصویر قبل از ذخیره قابل حذف و جایگزینی است.'))
        irow.addStretch(1)
        self.in_box.body.addLayout(irow)
        v.addWidget(self.in_box)

        # دکمه‌های ذخیره بیرون از ناحیه‌ی اسکرول تا با تغییر اندازه پنجره گم نشوند (ماده ۳)
        btns = QHBoxLayout()
        btns.addWidget(button('ذخیره در بایگانی', on_click=lambda: self.save(False)))
        self.word_btn = button('ذخیره و خروجی Word', 'secondary', lambda: self.save(True))
        btns.addWidget(self.word_btn)
        self.del_btn = button('حذف', 'danger', self.delete)
        btns.addWidget(self.del_btn)
        btns.addWidget(button('بازگشت', 'secondary', lambda: self.ctx.go('letters')))
        btns.addStretch(1)
        outer.addLayout(btns)
        v.addStretch(1)

    @staticmethod
    def _wrap(layout):
        w = QWidget()
        w.setLayout(layout)
        layout.setContentsMargins(0, 0, 0, 0)
        return w

    # ------------------------------------------------------------ بارگذاری
    def refresh(self):
        self._fill_orgs()
        self.load(self.edit_id)

    def _fill_orgs(self):
        from ..domain import orgs as ORG
        self._org_opts = ORG.options(self.ctx.repo.db)
        for combo, cell in ((self.org_combo, self.org_cell), (self.org_combo_in, self.org_cell_in)):
            combo.clear()
            combo.addItem('', -1)
            for i, o in enumerate(self._org_opts):
                combo.addItem(o[0], i)
            cell.setVisible(bool(self._org_opts))

    def _org_in_chosen(self, index):
        i = self.org_combo_in.itemData(index)
        if isinstance(i, int) and 0 <= i < len(getattr(self, '_org_opts', [])):
            self.sender.setText(self._org_opts[i][4])

    def _org_chosen(self, index):
        i = self.org_combo.itemData(index)
        if isinstance(i, int) and 0 <= i < len(getattr(self, '_org_opts', [])):
            self.who.setPlainText(self._org_opts[i][3])

    def load(self, letter_id=None):
        db = self.ctx.repo.db
        self.edit_id = letter_id
        x = find(db['L'], letter_id) if letter_id else None
        if not x:
            self.edit_id = None
            x = LT.new_letter_defaults(db, 'out')
        incoming = x.get('t') == 'in'
        self.kind.blockSignals(True)
        self.kind.setCurrentIndex(1 if incoming else 0)
        self.kind.blockSignals(False)
        self.date.setText(fa(x.get('date')))
        self.no.setText(fa(x.get('no')) if not incoming else fa(db and LT.new_letter_defaults(db, 'out')['no']))
        self.no_in.setText(fa(x.get('no')) if incoming else fa(LT.new_letter_defaults(db, 'in')['no']))
        self.att.setText('' if incoming else x.get('att') or '')
        self._fill_signers(x.get('signer') if self.edit_id else LT.new_letter_defaults(db, 'out').get('signer'))
        self.who.setPlainText('' if incoming else x.get('who') or '')
        mode = (x.get('sig_mode') or 'both') if not incoming else 'both'
        self.sig_check.setChecked(mode in ('both', 'sig'))
        self.stamp_check.setChecked(mode in ('both', 'stamp'))
        self.sub.setText('' if incoming else x.get('sub') or '')
        self.body.setPlainText(x.get('body') or '')
        self.sender.setText(x.get('who') or '' if incoming else '')
        self.subject_in.setText(x.get('sub') or '' if incoming else '')
        self.image_id = x.get('imageId') or 0
        self._db_image_id = self.image_id          # تصویرِ ذخیره‌شده در بایگانی؛ پس از ذخیره‌ی موفق پاک می‌شود
        self._show_preview()
        # نمونه‌ها
        self.tpl.blockSignals(True)
        self.tpl.clear()
        self.tpl.addItem('— بدون نمونه —', '')
        for t in db['tpl']:
            if t.get('cat') == 'letter':
                self.tpl.addItem(t['n'], t['id'])
        self.tpl.blockSignals(False)
        self.cur_tpl = None
        self.vars_grid.clear()
        self.var_edits = {}
        self.vars_box.hide()
        # قالب Word و سربرگ
        self.dtp.clear()
        self.dtp.addItem('— قالب پیش‌فرض —', '')
        self.dtp.addItem('— بدون قالب Word —', 'none')
        for t in db['dt']:
            if t.get('cat') == 'letter':
                self.dtp.addItem(t['n'], str(t['id']))
        i = self.dtp.findData(str(x.get('dt') or '')) if not incoming else 0
        self.dtp.setCurrentIndex(max(i, 0))
        self.lh.setCurrentIndex(max(self.lh.findData(str(x.get('lh') or db['cfg'].get('lh', '1'))), 0))
        # بانک اهالی
        self.res_combo.blockSignals(True)
        self.res_combo.clear()
        self.res_combo.addItem('', 0)
        for r in db['H']:
            self.res_combo.addItem(RC.resident_label(r), r['id'])
        rid = x.get('residentId') or 0
        self.res_combo.setCurrentIndex(max(self.res_combo.findData(rid), 0))
        self.res_combo.blockSignals(False)
        self.local.setChecked(bool(x.get('localApplicant')))
        self.res_cell.setVisible(self.local.isChecked())
        self.del_btn.setVisible(bool(self.edit_id))
        self._toggle_kind()
        # بازسازی متغیرهای ذخیره‌شده
        saved = x.get('vals') or {}
        if saved and not incoming:
            names = list(saved)
            tid = next((t['id'] for t in db['tpl'] if t.get('cat') == 'letter' and set(tvars(t)) <= set(names) and tvars(t)), None)
            if tid is not None:
                self.tpl.blockSignals(True)
                self.tpl.setCurrentIndex(self.tpl.findData(tid))
                self.tpl.blockSignals(False)
                self._use_template(saved=saved, keep_text=True)

    def _fill_signers(self, current):
        """فهرست افراد دارای حق امضا؛ پیش‌فرض یا انتخاب قبلی نامه انتخاب می‌شود."""
        from ..domain import signers as SG
        self.signer.clear()
        lst = SG.items(self.ctx.repo.db)
        if not lst:
            self.signer.addItem('— امضاکننده‌ای در تنظیمات تعریف نشده (امضای متنی) —', '')
            return
        self.signer.addItem('— بدون امضا —', 'none')
        for sg in lst:
            self.signer.addItem(SG.label(sg) + ('  ★' if sg.get('default') else ''), str(sg['id']))
        idx = self.signer.findData(str(current)) if current else -1
        self.signer.setCurrentIndex(idx if idx >= 0 else max(self.signer.findData(str((SG.get(self.ctx.repo.db) or {}).get('id', ''))), 0))

    def _toggle_kind(self):
        incoming = self.kind.currentData() == 'in'
        self.out_box.setVisible(not incoming)
        self.in_box.setVisible(incoming)
        self.word_btn.setVisible(not incoming)
        if not self.edit_id:
            self.date.setText(fa(self.date.value() or LT.new_letter_defaults(self.ctx.repo.db)['date']))

    # ------------------------------------------------------------ نمونه و متغیرها
    def _use_template(self, *_args, saved=None, keep_text=False):
        saved = saved if isinstance(saved, dict) else None
        db = self.ctx.repo.db
        tid = self.tpl.currentData()
        self.cur_tpl = find(db['tpl'], tid) if tid else None
        self.vars_grid.clear()
        self.var_edits = {}
        if not self.cur_tpl:
            self.vars_box.hide()
            return
        for k in tvars(self.cur_tpl):
            e = QLineEdit((saved or {}).get(k, ''))
            e.textChanged.connect(self._update_text)
            self.var_edits[k] = e
            self.vars_grid.add_field(k, e)
        for key in ('نام مالک', 'نام متقاضی', 'نام ساکن'):
            if key in self.var_edits:
                self.var_edits[key].editingFinished.connect(self._name_finished)
                break
        for key in ('کد ملی', 'شماره ملی'):
            if key in self.var_edits:
                self.var_edits[key].editingFinished.connect(self._nid_finished)
                break
        self.vars_box.show()
        rid = self.res_combo.currentData()
        if rid:
            r = find(db['H'], rid)
            if r:
                self._fill_resident(r)
        if not keep_text:
            self._update_text()

    def _vals(self):
        values = {k: e.text().strip() for k, e in self.var_edits.items()}
        resident = find(self.ctx.repo.db['H'], self.res_combo.currentData()) if self.res_combo.currentData() else None
        if resident:
            values.update({k: v for k, v in R.to_values(resident).items() if v not in (None, '')})
        return values

    def _update_text(self):
        if not self.cur_tpl:
            return
        who, sub, body = LT.apply_template(self.cur_tpl, self._vals())
        self.who.setPlainText(who)
        self.sub.setText(sub)
        self.body.setPlainText(body)

    def _fill_resident(self, r):
        for k, val in R.to_values(r).items():
            if k in self.var_edits and val:
                self.var_edits[k].blockSignals(True)
                self.var_edits[k].setText(val)
                self.var_edits[k].blockSignals(False)
        i = self.res_combo.findData(r['id'])
        if i >= 0:
            self.res_combo.blockSignals(True)
            self.res_combo.setCurrentIndex(i)
            self.res_combo.blockSignals(False)
        self._update_text()

    def _resident_chosen(self):
        r = find(self.ctx.repo.db['H'], self.res_combo.currentData())
        if r:
            self._fill_resident(r)

    def _name_finished(self):
        v = self._vals()
        name = v.get('نام ساکن') or v.get('نام مالک') or v.get('نام متقاضی')
        r = R.find_resident(self.ctx.repo.db, name)
        if r:
            self._fill_resident(r)

    def _nid_finished(self):
        v = self._vals()
        r = R.find_resident(self.ctx.repo.db, v.get('کد ملی') or v.get('شماره ملی'))
        if r:
            self._fill_resident(r)

    def _insert_var(self, key):
        r = find(self.ctx.repo.db['H'], self.res_combo.currentData()) if self.local.isChecked() else None
        m = {'نام': (r.get('name') or R.full_name(r).split(' ')[0]) if r else '', 'نام خانوادگی': r.get('family', '') if r else '',
             'نام پدر': r.get('father', '') if r else '', 'کد ملی': r.get('nid', '') if r else '',
             'شماره همراه': r.get('mobile', '') if r else '', 'نشانی': r.get('address', '') if r else ''}
        token = m.get(key) or self._vals().get(key) or '{{%s}}' % key
        self.body.insertPlainText(token)
        self.body.setFocus()

    # ------------------------------------------------------------ تصویر وارده
    def _show_preview(self):
        self.img_pick_btn.setText('جایگزینی تصویر' if self.image_id else 'انتخاب تصویر')
        if self.image_id:
            pm = QPixmap(files.image_path(self.image_id))
            if not pm.isNull():
                self.preview.setPixmap(pm.scaledToHeight(200, Qt.TransformationMode.SmoothTransformation))
                return
        self.preview.setPixmap(QPixmap())
        self.preview.setText('هنوز تصویری ثبت نشده است.')

    def _pick_image(self):
        path = pick_open(self, 'انتخاب تصویر نامه', 'تصویر (*.jpg *.jpeg *.png *.bmp *.webp)')
        if not path:
            return
        try:
            new_id = files.save_image(image_file_to_jpeg(path))['id']
        except Exception as e:
            warn(self, 'بارگذاری تصویر نامه انجام نشد: %s' % e)
            return
        self._replace_image(new_id)

    def _scan(self):
        try:
            new_id = backends.current().scan()['id']
        except Exception as e:
            warn(self, 'اسکن انجام نشد: %s\nبرای اسکن مستقیم، درایور WIA اسکنر باید روی رایانه‌ای که اطلاعات روی آن ذخیره می‌شود (سرور) نصب باشد.' % e)
            return
        self._replace_image(new_id)

    def _replace_image(self, new_id):
        """جایگزینی تصویر نامه قبل از ذخیره؛ فایل تصویرِ همین نشست بلافاصله پاک می‌شود (ماده ۱۰)."""
        old = self.image_id
        self.image_id = new_id
        if old and str(old) != str(new_id) and str(old) != str(self._db_image_id or 0):
            try:
                files.delete_image(old)
            except Exception:
                pass
        self._show_preview()

    def _drop_image(self):
        """حذف تصویر نامه قبل از ذخیره (ماده ۱۰)."""
        if not self.image_id:
            info(self, 'تصویری برای حذف ثبت نشده است.')
            return
        if not confirm(self, 'تصویر این نامه حذف شود؟ (تا قبل از ذخیره، با «انتخاب تصویر» می‌توانید دوباره بگذارید)'):
            return
        old = self.image_id
        self.image_id = 0
        if old and str(old) != str(self._db_image_id or 0):
            try:
                files.delete_image(old)
            except Exception:
                pass
        self._show_preview()

    # ------------------------------------------------------------ ذخیره
    def _check_resident(self):
        """منطق بانک اهالی هنگام ذخیره نامه صادره. False = انصراف."""
        repo, db = self.ctx.repo, self.ctx.repo.db
        vv = self._vals()
        local = self.local.isChecked()
        pname = vv.get('نام ساکن') or vv.get('نام مالک') or vv.get('نام متقاضی')
        pnid = vv.get('کد ملی') or vv.get('شماره ملی')
        person = find(db['H'], self.res_combo.currentData()) or R.find_resident(db, pnid) or R.find_resident(db, pname)
        if person:
            self._fill_resident(person)
            return True
        if local and not pname and not pnid:
            warn(self, 'لطفاً متقاضی محلی را از بانک اهالی انتخاب کنید.')
            return False
        if pname or pnid:
            seed = R.from_values({'نام مالک': pname, 'نام پدر': vv.get('نام پدر'), 'کد ملی': pnid,
                                  'تاریخ تولد': vv.get('تاریخ تولد'), 'شماره همراه': vv.get('شماره همراه'),
                                  'کد پستی': vv.get('کد پستی'), 'نشانی': vv.get('نشانی')})
            r = ask_register_resident(repo, self, seed)
            if r:
                self._fill_resident(r)
                return True
            if local:
                info(self, 'متقاضی در بانک اهالی ثبت نشده است؛ در صورت ادامه، اطلاعات نامه به‌صورت دستی ذخیره می‌شود.')
        return True

    def save(self, with_word):
        incoming = self.kind.currentData() == 'in'
        if incoming:
            if not self.sender.text().strip() or not self.subject_in.text().strip():
                warn(self, 'فرستنده و موضوع را وارد کنید.')
                return
        elif not self.sub.text().strip():
            warn(self, 'موضوع را وارد کنید.')
            return
        if not incoming and not self._check_resident():
            return
        data = {'t': 'in' if incoming else 'out', 'date': self.date.value(),
                'no': (self.no_in if incoming else self.no).text(),
                'who': ((self.sender.text() if hasattr(self.sender, 'text') else self.sender.toPlainText()) if incoming
                        else self.who.toPlainText()).strip(),
                'sub': (self.subject_in if incoming else self.sub).text().strip(),
                'body': self.body.toPlainText(), 'att': 'تصویر نامه' if incoming and self.image_id else self.att.text().strip(),
                'imageId': self.image_id, 'lh': self.lh.currentData(), 'dt': self.dtp.currentData() or '',
                'vals': self._vals() if self.cur_tpl else None, 'localApplicant': self.local.isChecked(),
                'residentId': self.res_combo.currentData() or 0, 'signer': self.signer.currentData() or '',
                'sig_mode': 'none' if not (self.sig_check.isChecked() or self.stamp_check.isChecked())
                else ('sig' if self.sig_check.isChecked() and not self.stamp_check.isChecked()
                      else 'stamp' if self.stamp_check.isChecked() and not self.sig_check.isChecked() else 'both')}
        x, notice = LT.save_letter(self.ctx.repo, data, self.edit_id)
        if incoming and self._db_image_id and str(self._db_image_id) != str(self.image_id):
            try:                                   # تصویر قدیمیِ جایگزین‌شده/حذف‌شده از مخزن پاک می‌شود
                files.delete_image(self._db_image_id)
            except Exception:
                pass
        if notice:
            info(self, notice)
        if with_word and not incoming:
            name, spec = LT.letter_doc_spec(self.ctx.repo.db, x)
            save_docx(self, name, spec)
        self.edit_id = None
        self.ctx.go('letters')

    def delete(self):
        if self.edit_id and confirm(self, 'این نامه حذف شود؟'):
            LT.delete_letter(self.ctx.repo, self.edit_id)
            self.edit_id = None
            self.ctx.go('letters')


class _HostCtx:
    """زمینه‌ی صفحه‌های داخلی نامه‌ها: رفتن به «نامه جدید/نامه‌ها» فقط بین دو نمای همین تب جابه‌جا می‌شود."""

    def __init__(self, base, host):
        self.base, self.host = base, host
        self.repo, self.window = base.repo, base.window

    def go(self, tab, id_=None):
        if tab == 'new':
            self.host.show_form(id_)
        elif tab == 'letters':
            self.host.show_list()
        else:
            self.base.go(tab, id_)


class LettersHost(QWidget):
    """یک سربرگ برای نامه‌ها: فهرست + فرم نامه‌ی جدید/ویرایش (به‌جای دو سربرگ جدا)."""

    def __init__(self, ctx):
        super().__init__()
        from .qt import QStackedWidget
        self.ctx = ctx
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.stack = QStackedWidget()
        inner = _HostCtx(ctx, self)
        self.list = LettersPage(inner)
        self.form = LetterForm(inner)
        self.stack.addWidget(self.list)
        self.stack.addWidget(self.form)
        lay.addWidget(self.stack)

    def show_list(self):
        self.stack.setCurrentWidget(self.list)
        self.list.refresh()

    def show_form(self, letter_id=None):
        self.form.edit_id = letter_id
        self.stack.setCurrentWidget(self.form)
        self.form.refresh()

    def open_record(self, rid):
        self.show_form(rid)

    def refresh(self):
        (self.form if self.stack.currentWidget() is self.form else self.list).refresh()
