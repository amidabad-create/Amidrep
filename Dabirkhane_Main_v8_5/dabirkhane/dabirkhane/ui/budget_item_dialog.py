# -*- coding: utf-8 -*-
"""پنجره‌ی مستقل تعریف/ویرایش سرفصل بودجه — بخش ۷–۲ سند الزامات.
کد، عنوان، نوع، مبلغ مصوب (فقط برای سرفصل تفضیلی) و توضیح؛ با کنترل کد تکراری و قواعد درخت."""
from ..domain import budget as BG
from ..domain.ids import new_id
from ..domain.textutil import en, num
from .helpers import button, fit_dialog, hint, warn
from .qt import QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout
from .widgets import FlowGrid, MoneyEdit


class BudgetItemDialog(QDialog):
    """تعریف سرفصل تازه یا ویرایش سرفصل موجود، در پنجره‌ی مستقل (نه ویرایش درون فهرست)."""

    def __init__(self, db, rec=None, parent=None):
        super().__init__(parent)
        self.db = db
        self.rec = dict(rec) if rec else None
        self.setWindowTitle('سرفصل جدید' if self.rec is None else 'ویرایش سرفصل')
        fit_dialog(self, 520, 320)
        root = QVBoxLayout(self)
        root.addWidget(hint('کد مطابق کدینگ بودجه (مثل ۱۱۱۱۰)؛ والد به‌صورت خودکار از کد حساب می‌شود '
                            '(۱۱۱۱۰ زیر ۱۱۱۰۰). مبلغ فقط برای سرفصل تفضیلیِ آخر (برگ) معنا دارد؛ سطوح بالاتر خودکار جمع می‌شوند.'))
        g = FlowGrid()
        self.code = QLineEdit(str((self.rec or {}).get('code') or ''))
        self.title_e = QLineEdit(str((self.rec or {}).get('title') or ''))
        self.kind = QComboBox()
        self.kind.addItem(BG.INCOME)
        self.kind.addItem(BG.EXPENSE)
        self.kind.setCurrentText(str((self.rec or {}).get('kind') or BG.EXPENSE))
        self.amount = MoneyEdit(MoneyEdit.digits_fmt((self.rec or {}).get('amount')))
        self.note = QLineEdit(str((self.rec or {}).get('note') or ''))
        g.add_field('کد سرفصل *', self.code, 150)
        g.add_field('عنوان سرفصل *', self.title_e, 300)
        g.add_field('نوع', self.kind, 130)
        g.add_field('مبلغ مصوب تفضیلی (ریال)', self.amount, 200)
        g.add_field('توضیح', self.note, 300)
        root.addWidget(g)
        self.parent_lab = QLabel('')
        self.parent_lab.setObjectName('hint')
        root.addWidget(self.parent_lab)
        self._update_parent_lab()
        self.code.textChanged.connect(self._update_parent_lab)
        row = QHBoxLayout()
        row.addWidget(button('ذخیره', on_click=self._ok))
        row.addWidget(button('انصراف', 'secondary', self.reject))
        row.addStretch(1)
        root.addLayout(row)

    def _update_parent_lab(self, *_):
        code = en(self.code.text()).strip()
        p = BG.parent_of(code)
        if p:
            pit = BG.by_code(self.db, p)
            self.parent_lab.setText('والد خودکار: %s %s' % (p, (pit or {}).get('title') or '— هنوز تعریف نشده —'))
        else:
            self.parent_lab.setText('این کد سرفصل کل است (بدون والد).')

    def record(self, base=None):
        code = en(self.code.text()).strip()
        title = self.title_e.text().strip()
        rec = dict(base or self.rec or {})
        rec.setdefault('id', str((base or {}).get('id') or new_id()))
        rec.update({'code': code, 'title': title, 'kind': self.kind.currentText(),
                    'amount': num(self.amount.value()), 'note': self.note.text().strip(),
                    'parent': BG.parent_of(code)})
        return rec

    def _ok(self):
        code = en(self.code.text()).strip()
        title = self.title_e.text().strip()
        if not code or not code.isdigit():
            warn(self, 'کد سرفصل را به شکل عددی مطابق کدینگ بودجه وارد کنید (مثل ۱۱۱۱۰).')
            return
        if not title:
            warn(self, 'عنوان سرفصل را وارد کنید.')
            return
        other = BG.by_code(self.db, code)
        if other is not None and str(other.get('id')) != str((self.rec or {}).get('id') or ''):
            warn(self, 'کد «%s» قبلاً برای سرفصل «%s» ثبت شده است.' % (code, other.get('title') or ''))
            return
        self.accept()
