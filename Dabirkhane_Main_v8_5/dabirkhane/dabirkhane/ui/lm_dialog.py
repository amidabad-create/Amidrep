# -*- coding: utf-8 -*-
"""پنجره‌ی مرخصی و ماموریت پرسنل (ماده ۱۴ اصلاحات ۸٫۰):
ثبت مرخصی/ماموریت هر پرسنل و چاپ «فرم‌های رسمی» کارکنان و دهیار (۴ فرم پیوست کاربر)
با چاپ/PDF و ذخیره‌ی Word — همان موتور فرم‌های پروانه."""
from ..domain import lm_forms as LM
from ..domain.dbmodel import find
from ..domain.textutil import fa
from .module_page import SubRowDialog, link_items
from .helpers import button, confirm, fit_dialog, hint, info, save_docx, warn
from .pdf_output import preview_html
from .qt import (QAbstractItemView, QDialog, QHBoxLayout, QHeaderView, QLabel, QPlainTextEdit, QTableWidget, QTableWidgetItem,
                 Qt, QVBoxLayout)
from .widgets import SearchCombo, SectionBox

FORMS = [
    ('leave_staff', 'فرم مرخصی روزانه کارکنان دهیاری'),
    ('mission_staff', 'فرم ماموریت روزانه کارکنان دهیاری'),
    ('leave_dehyar', 'فرم درخواست مرخصی روزانه دهیار'),
    ('mission_dehyar', 'فرم ماموریت روزانه دهیار'),
]


def _dsl_html(dsl):
    """متن DSL فرم → HTML برای پیش‌نمایش/چاپ (موتور رسمی فرم‌های پروانه)."""
    from ..docx.html_form import render_html
    html, _imgs = render_html(dsl)
    return html


class LMDialog(QDialog):
    """مدیریت مرخصی/ماموریت یک پرسنل + چاپ فرم‌های رسمی."""

    def __init__(self, ctx, schema, person_id='', parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.schema = schema
        self.repo = ctx.repo
        self.db = self.repo.db
        self.setWindowTitle('مرخصی و ماموریت پرسنل — فرم‌های رسمی')
        fit_dialog(self, 940, 720)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        root = QVBoxLayout(self)
        box = SectionBox('انتخاب پرسنل', 'users')
        self.picker = SearchCombo('جستجو و انتخاب پرسنل…')
        for title, rid in link_items(self.db, 'PS'):
            self.picker.addItem(title, rid)
        if person_id:
            self.picker.set_id(person_id)
        self.picker.currentIndexChanged.connect(self.refresh)
        box.body.addWidget(self.picker)
        # مانده مرخصی (بازخورد کاربر — مورد ۶)
        self.bal_lab = QLabel('')
        self.bal_lab.setObjectName('hint')
        box.body.addWidget(self.bal_lab)
        root.addWidget(box)

        self.tables = {}
        for skey, title in (('leaves', 'مرخصی‌ها'), ('missions', 'ماموریت‌ها')):
            tb = SectionBox(title, 'calendar')
            tbl = QTableWidget(0, 5)
            tbl.setHorizontalHeaderLabels(['نوع / درخواست', 'از تاریخ', 'تا تاریخ', 'مدت (روز)', 'توضیح'])
            tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            tbl.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            tbl.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            tbl.setAlternatingRowColors(True)
            tbl.setMinimumHeight(160)
            tb.body.addWidget(tbl, 1)
            brow = QHBoxLayout()
            brow.addWidget(button('+ افزودن ردیف', 'secondary', lambda _=False, k=skey: self.add_row(k), 'plus'))
            brow.addWidget(button('ویرایش ردیف انتخاب‌شده', 'secondary', lambda _=False, k=skey: self.edit_row(k), 'edit'))
            brow.addWidget(button('حذف ردیف انتخاب‌شده', 'danger', lambda _=False, k=skey: self.del_row(k), 'trash'))
            brow.addStretch(1)
            tb.body.addLayout(brow)
            root.addWidget(tb)
            self.tables[skey] = tbl

        pbox = SectionBox('چاپ فرم‌های رسمی (طبق نمونه‌های پیوست)', 'printer')
        pbox.body.addWidget(hint('ابتدا ردیف مرخصی/ماموریت موردنظر را در جدول انتخاب کنید، سپس فرم را چاپ کنید. '
                                 'فرم‌های «دهیار» با موافقت شورا و تایید بخشدار و در ۴ نسخه چاپ می‌شوند؛ فرم‌های کارکنان در ۲ نسخه.'))
        pr = QHBoxLayout()
        for key, label in FORMS:
            pr.addWidget(button(label, 'secondary', lambda _=False, k=key: self.print_form(k), 'printer'))
        pr.addStretch(1)
        pbox.body.addLayout(pr)
        pr2 = QHBoxLayout()
        pr2.addWidget(button('ذخیره Word فرم مرخصی/ماموریت انتخاب‌شده', 'secondary', self.save_word, 'file'))
        pr2.addWidget(button('بستن', 'secondary', self.reject))
        pr2.addStretch(1)
        pbox.body.addLayout(pr2)
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.preview.setMinimumHeight(150)
        pbox.body.addWidget(self.preview)
        root.addWidget(pbox, 1)
        self.refresh()

    # ------------------------------------------------------------ ابزار
    def _person(self):
        rid = self.picker.current_id() if hasattr(self.picker, 'current_id') else self.picker.currentData()
        return find(self.db.get('PS') or [], rid)

    def _current_row(self, skey):
        tbl = self.tables[skey]
        r = tbl.currentRow()
        it = tbl.item(r, 0) if r >= 0 else None
        data = it.data(Qt.ItemDataRole.UserRole) if it else None
        return data if data is not None else None

    def _sub_def(self, skey):
        return next(s for s in self.schema.subs if s.key == skey)

    def refresh(self, *_):
        person = self._person()
        # نمایش مانده مرخصی استحقاقی (مورد ۶)
        if person:
            try:
                from ..domain import payroll as PAY
                bal = PAY.leave_balance(person, daily_hours=PAY.params(self.repo.db).get('daily_hours'))
                self.bal_lab.setText('مانده مرخصی استحقاقی «%s»: %s روز (مستحق %s · مصرف‌شده %s) — مرخصی ساعتی هم به معادل روز شمرده می‌شود.'
                                     % ((person.get('name') or '') + ' ' + (person.get('family') or ''),
                                        fa(bal['remaining']), fa(bal['earned']), fa(bal['taken'])))
            except Exception:
                self.bal_lab.setText('')
        else:
            self.bal_lab.setText('برای دیدن مانده مرخصی، پرسنل را انتخاب کنید.')
        rows_map = {'leaves': (person or {}).get('leaves') or [], 'missions': (person or {}).get('missions') or []}
        for skey, tbl in self.tables.items():
            rows = rows_map.get(skey) or []
            tbl.setRowCount(len(rows))
            for i, row in enumerate(rows):
                if skey == 'leaves':
                    h = str(row.get('hours') or '').replace('٫', '.').strip()
                    first = (str(row.get('type') or '') + (' (ساعتی: %s ساعت)' % fa(h) if h else ''))
                else:
                    first = row.get('request') or ''
                vals = [str(first), str(row.get('from') or ''), str(row.get('to') or ''),
                        str(row.get('days') or ('%s ساعت' % fa(row.get('hours')) if row.get('hours') else 'خودکار')), str(row.get('note') or '')]
                for j, v in enumerate(vals):
                    it = QTableWidgetItem(v)
                    if j == 0:
                        it.setData(Qt.ItemDataRole.UserRole, i)
                    tbl.setItem(i, j, it)

    # ------------------------------------------------------------ ثبت
    def add_row(self, skey):
        person = self._person()
        if not person:
            warn(self, 'ابتدا پرسنل را انتخاب کنید.')
            return
        sub = self._sub_def(skey)
        dlg = SubRowDialog(self.db, sub, {}, self)
        if not dlg.exec():
            return
        person.setdefault(skey, []).append(dict(dlg.row))
        self._save()
        self.refresh()

    def edit_row(self, skey):
        person = self._person()
        idx = self._current_row(skey)
        if not person or idx is None or idx >= len(person.get(skey) or []):
            warn(self, 'ابتدا یک ردیف را انتخاب کنید.')
            return
        sub = self._sub_def(skey)
        dlg = SubRowDialog(self.db, sub, dict(person[skey][idx]), self)
        if not dlg.exec():
            return
        person[skey][idx] = dict(dlg.row)
        self._save()
        self.refresh()

    def del_row(self, skey):
        person = self._person()
        idx = self._current_row(skey)
        if not person or idx is None or idx >= len(person.get(skey) or []):
            warn(self, 'ابتدا یک ردیف را انتخاب کنید.')
            return
        if not confirm(self, 'این ردیف حذف شود؟'):
            return
        del person[skey][idx]
        self._save()
        self.refresh()

    def _save(self):
        self.repo.save()

    # ------------------------------------------------------------ چاپ
    def _selected_row(self, need_kind):
        skey = 'leaves' if need_kind == 'leave' else 'missions'
        idx = self._current_row(skey)
        person = self._person()
        if not person or idx is None or idx >= len(person.get(skey) or []):
            warn(self, 'ابتدا ردیف مربوطه را در جدول انتخاب کنید.')
            return None, None
        return person, person.get(skey)[idx]

    def print_form(self, kind):
        need = 'leave' if kind.startswith('leave') else 'mission'
        person, row = self._selected_row(need)
        if row is None:
            return
        # نسخه ۸٫۲ (بازخورد ۱۱): اگر قالب Word پیش‌فرض این فرم بارگذاری شده، همان چاپ می‌شود
        from ..domain import templates as TP
        tid = TP.default_tpl(self.db, 'leave' if need == 'leave' else 'mission')
        if tid:
            name, spec = LM.doc_spec(self.db, kind, person, row, tid)
            save_docx(self, name, spec)
            info(self, 'با قالب Word پیش‌فرض ذخیره شد. برای چاپ با فرم داخلی، در «نمونه‌ها» پیش‌فرض را بردارید.')
            return
        try:
            dsl = LM.output(self.db, kind, person, row, mode='dsl')
        except ValueError as e:
            warn(self, str(e))
            return
        self.preview.setPlainText(dsl[:350] + ('\n…' if len(dsl) > 350 else ''))
        html = _dsl_html(dsl)
        from .pdf_output import preview_or_pdf
        preview_or_pdf(self, html, name='فرم-' + ('مرخصی' if need == 'leave' else 'ماموریت'))

    def save_word(self):
        person = self._person()
        if not person:
            warn(self, 'ابتدا پرسنل را انتخاب کنید.')
            return
        skey = 'leaves' if self.tables['leaves'].currentRow() >= 0 else 'missions'
        idx = self._current_row(skey)
        if idx is None or idx >= len(person.get(skey) or []):
            warn(self, 'ابتدا یک ردیف را انتخاب کنید.')
            return
        row = person[skey][idx]
        kind = 'leave_staff' if skey == 'leaves' else 'mission_staff'
        from ..domain import templates as TP
        tid = TP.default_tpl(self.db, 'leave' if skey == 'leaves' else 'mission')
        if tid:
            _name, spec = LM.doc_spec(self.db, kind, person, row, tid)
        else:
            spec = LM.output(self.db, kind, person, row, mode='docx')
        name = 'فرم-%s-%s.docx' % ('مرخصی' if skey == 'leaves' else 'ماموریت', person.get('name') or 'پرسنل')
        save_docx(self, name, spec)
        info(self, 'فایل Word فرم ذخیره شد.')
