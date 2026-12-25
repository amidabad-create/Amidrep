# -*- coding: utf-8 -*-
"""پنجره‌ی «خرید کالا و تجهیزات»: با یک ثبت، هم سند هزینه در امور مالی ساخته می‌شود و هم مال در بخش اموال.

نسخه ۷٫۶ — ماده ۱۸ فهرست اصلاحات؛ مطابق بند ۲۵ بخشنامه بودجه ۱۴۰۵ (ثبت اموال منقول بالای ۳۰ میلیون ریال).
"""
from ..domain import budget as BG
from ..domain import purchase as PC
from ..domain.jalali import today
from ..domain.textutil import fa
from .helpers import button, hint, warn
from .jdate import JalaliDateEdit
from .qt import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLineEdit, QVBoxLayout, QWidget, Qt)
from .widgets import FlowGrid, MoneyEdit, SectionBox

FN_EXPENSE_FALLBACK = 'اداری و دفتری'


class PurchaseDialog(QDialog):
    """ثبت همزمان خرید: سند هزینه (امور مالی) + مال (اموال و تأسیسات)."""

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.saved = False
        self.setWindowTitle('خرید کالا و تجهیزات — ثبت همزمان هزینه و اموال')
        self.resize(680, 560)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        root = QVBoxLayout(self)
        box = SectionBox('مشخصات خرید کالا', 'box', parent=self)
        box.body.addWidget(hint('با ذخیره‌ی این پنجره دو رکورد هم‌زمان ساخته می‌شود: '
                                '«سند هزینه» در امور مالی و «مال جدید» در اموال و تأسیسات (با پیوند به شماره سند). '
                                'طبق بند ۲۵ بخشنامه بودجه ۱۴۰۵، اموال منقول بالای ۳۰٬۰۰۰٬۰۰۰ ریال باید در اموال ثبت شود.'))
        g = FlowGrid()
        self.name = QLineEdit()
        self.amount = MoneyEdit()
        self.date = JalaliDateEdit(today())
        db = ctx.repo.db
        # ماده ۱۴ اصلاحات ۷٫۹: سرفصل هزینه درختی از کل به جز (فقط هزینه‌ها) یا کد تفضیلی مستقیم
        from .budget_picker import BudgetPicker
        self.category = BudgetPicker(db, kind=BG.EXPENSE)
        self.party = QLineEdit('فروشنده کالا')
        self.method = QComboBox()
        self.method.addItems(['نقد', 'کارت / پوز', 'حواله / واریز', 'چک', 'سایر'])
        self.asset_kind = QComboBox()
        self.asset_kind.addItems(['اموال و تجهیزات', 'تأسیسات'])
        self.location = QLineEdit()
        self.custodian = QLineEdit()
        self.serial = QLineEdit()
        self.doc_no = QLineEdit()
        g.add_field('نام کالا / تجهیزات *', self.name, 220)
        g.add_field('مبلغ خرید (ریال) *', self.amount, 180)
        g.add_field('تاریخ خرید *', self.date, 140)
        g.add_field('سرفصل بودجه (درخت کل به جز یا کد تفضیلی)', self.category.widget(), 330)
        g.add_field('فروشنده / طرف حساب', self.party, 180)
        g.add_field('روش پرداخت', self.method, 140)
        g.add_field('نوع در اموال', self.asset_kind, 170)
        g.add_field('محل استقرار', self.location, 170)
        g.add_field('مسئول نگهداری', self.custodian, 170)
        g.add_field('شماره سریال', self.serial, 170)
        g.add_field('شماره سند / فاکتور', self.doc_no, 160)
        box.body.addWidget(g)
        # نسخه ۸٫۲ (بازخورد ۳): پیشنهاد هوشمند سرفصل بودجه بر اساس نام کالا و فروشنده
        try:
            from .budget_suggest import BudgetSuggest
            host, self._sug = BudgetSuggest.row(db, combo_target=self.category, kind=BG.EXPENSE)
            box.body.addWidget(host)
            self.name.textChanged.connect(lambda: self._sug.update_for(self.name.text() + ' ' + self.party.text()))
            self.party.textChanged.connect(lambda: self._sug.update_for(self.name.text() + ' ' + self.party.text()))
        except Exception:
            self._sug = None
        root.addWidget(box, 1)
        row = QHBoxLayout()
        row.addWidget(button('ذخیره (هزینه + اموال)', on_click=self._save))
        row.addWidget(button('انصراف', 'secondary', self.reject))
        row.addStretch(1)
        root.addLayout(row)

    def _save(self):
        try:
            data = {'name': self.name.text().strip(), 'amount': self.amount.value(),
                    'date': self.date.value(), 'category': self.category.resolve(),
                    'party': self.party.text().strip(), 'method': self.method.currentText(),
                    'asset_kind': self.asset_kind.currentText(), 'location': self.location.text().strip(),
                    'custodian': self.custodian.text().strip(), 'serial': self.serial.text().strip(),
                    'doc_no': self.doc_no.text().strip()}
        except Exception as e:  # noqa: BLE001
            warn(self, str(e))
            return
        repo = self.ctx.repo
        repo.pull()
        try:
            fn, asset = PC.create_purchase(repo.db, data, repo.user)
        except ValueError as e:
            warn(self, str(e))
            return
        repo.save()
        self.saved = True
        from .helpers import info
        info(self, 'ثبت شد:\n· سند مالی «%s» به مبلغ %s ریال در امور مالی\n· مال «%s» در اموال و تأسیسات'
             % (fa(fn.get('no') or ''), fa(self.amount.text()), data['name']))
        self.accept()
