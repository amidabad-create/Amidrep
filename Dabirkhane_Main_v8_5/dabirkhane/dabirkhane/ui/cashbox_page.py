# -*- coding: utf-8 -*-
"""بخش تنخواه‌گردان — نسخه ۸٫۳ (بخش ۹ سند الزامات):

* گزینه‌ی «شارژ تنخواه» از پنجره‌ی سند مالی و از فرم گردش حذف شد؛
* دکمه‌ی مستقل «شارژ تنخواه» در همین بخش: گردش شارژ + سند حسابداری خودکار (postings.charge_cashbox)؛
* انواع گردش کامل: هزینه پرداخت‌شده، خرید شخصی، برگشت وجه به خزانه، ثبت بدهی، پرداخت بدهی؛
* گزارش کامل گردش تنخواه: موجودی اول دوره، شارژ، هزینه‌های پرداخت‌شده، خریدهای شخصی، بدهی به اشخاص،
  پرداخت بدهی‌ها، برگشت وجه و موجودی پایان دوره — با بازه‌ی زمانی، تفکیک هر تنخواه‌گردان،
  گردش تفصیلی، خروجی چاپ/PDF و اکسل.

مبالغ بر اساس واحد ثبت تنخواه (تنظیمات ← مالی) هستند؛ گزارش‌های اصلی مالی به ریال نرمال می‌شوند."""
from ..domain import finance as F
from ..domain import postings as PS
from ..domain import journal as JR
from ..domain.jalali import today
from ..domain.textutil import en, fa, fmt, num
from .helpers import button, confirm, info, warn, hint
from .qt import (QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QTableWidget, QTableWidgetItem, QHeaderView,
                 QAbstractItemView, QVBoxLayout, QWidget, Qt)
from .jdate import JalaliDateEdit
from .charts import ChartCard
from .widgets import MoneyEdit, FlowGrid, SearchCombo, SectionBox, ChartPanel

KIND_FA = {'fund': 'شارژ تنخواه', 'expense': 'هزینه پرداخت‌شده', 'personal': 'خرید شخصی',
           'debt': 'بدهی به اشخاص', 'debt_pay': 'پرداخت بدهی', 'return': 'برگشت وجه به خزانه'}


def _party_rows(db):
    """فهرست طرف‌های حساب (PT): (عنوان نمایشی، شناسه)."""
    out = []
    for p in db.get('PT') or []:
        t = ' — '.join(x for x in (p.get('name') or '', p.get('shop') or '') if x) or 'بدون نام'
        out.append((t, str(p.get('id'))))
    return sorted(out, key=lambda x: x[0])


def _party_title(db, party_id):
    for t, pid in _party_rows(db):
        if pid == str(party_id or ''):
            return t
    return str(party_id or '')


class TxDialog(QDialog):
    """ثبت/ویرایش گردش تنخواه — بازخورد ۱ (نسخه ۸٫۵): گردش‌های ثبت‌شده در تنخواه قابل ویرایش‌اند.
    حالت ویرایش با پاس‌دادن tx فعال می‌شود؛ اگر گردش تسویه شده باشد یا عضو سندِ تسویه‌شده باشد، فقط خواندنی است.
    اگر گردش عضو سند باشد، وضعیت «ثبت در سند ...» حفظ می‌شود و فقط مشخصات گردش ویرایش می‌شود."""

    def __init__(self, parent=None, kind='', tx=None):
        from ..domain import finance_report as FRX
        super().__init__(parent)
        self.ctx = parent.ctx if parent is not None and hasattr(parent, 'ctx') else None
        self.db = self.ctx.repo.db if self.ctx is not None else {}
        self._tx = tx if isinstance(tx, dict) else None
        self.setWindowTitle('ویرایش گردش تنخواه' if self._tx is not None else 'ثبت گردش تنخواه')
        self.resize(600, 470)
        root = QVBoxLayout(self)
        g = FlowGrid()
        self.kind = QComboBox()
        for lbl, val in (('هزینه', 'expense'), ('خرید شخصی (از پول شخصی تنخواه‌گردان)', 'personal'),
                         ('برگشت وجه به خزانه', 'return'), ('ثبت بدهی به اشخاص', 'debt'), ('پرداخت بدهی', 'debt_pay')):
            self.kind.addItem(lbl, val)
        if kind:
            i = self.kind.findData(kind)
            if i >= 0:
                self.kind.setCurrentIndex(i)
        try:
            self._unit = FRX.cashbox_unit(self.db) if self.ctx is not None else 'تومان'
        except Exception:
            self._unit = 'تومان'
        self.amount = MoneyEdit()
        self.amount.setPlaceholderText('مبلغ به %s' % self._unit)
        self.desc = QLineEdit()
        self.cat = QComboBox()
        self.cat.setEditable(True)
        self.cat.addItems(['عمومی', 'خرید ملزومات', 'حمل‌ونقل', 'تعمیرات', 'پذیرایی', 'خدمات', 'سایر'])
        self.date = JalaliDateEdit(today())
        # بخش ۱۱ سند الزامات: طرف حساب از بانک طرف‌های حساب (PT)
        self.party = SearchCombo('جستجو و انتخاب از بانک طرف‌های حساب...')
        self.party.addItem('', '')
        for t, pid in _party_rows(self.db):
            self.party.addItem(t, pid)
        self.doc = QComboBox()
        self.doc.addItems(['دارای فاکتور', 'دارای رسید', 'فاقد مدرک'])
        self.note = QLineEdit()
        g.add_field('نوع گردش', self.kind, 260)
        g.add_field('مبلغ (%s)' % self._unit, self.amount, 170)
        g.add_field('شرح', self.desc, 300)
        g.add_field('دسته هزینه / سرفصل بودجه', self.cat, 220)
        g.add_field('تاریخ', self.date, 150)
        g.add_field('طرف حساب (فرد/فروشگاه)', self.party, 260)
        g.add_field('وضعیت مدرک', self.doc, 150)
        g.add_field('توضیحات', self.note, 240)
        root.addWidget(g)
        # پیشنهاد هوشمند سرفصل بودجه + درخت بودجه (نسخه ۸٫۲؛ فیلتر هزینه)
        try:
            from .budget_suggest import BudgetSuggest
            host, self._sug = BudgetSuggest.row(self.db, combo_target=self.cat, kind='هزینه')
            g.add_field('پیشنهاد سرفصل بودجه (هوشمند)', host, None)
            self.desc.textChanged.connect(lambda: self._sug.update_for(self.desc.text()))
        except Exception:
            self._sug = None
        root.addWidget(hint('«شارژ تنخواه» از فرم گردش حذف شده است؛ شارژ با دکمه‌ی مستقل «شارژ تنخواه» انجام می‌شود '
                            'و سند حسابداری خودکار می‌سازد. خرید شخصی و بدهی روی موجودی نقد اثر ندارد و بدهی طرف حساب را بالا می‌برد.'))
        row = QHBoxLayout()
        self.save_btn = button('ثبت' if self._tx is None else 'ذخیره تغییرات', on_click=self.save)
        row.addWidget(self.save_btn)
        row.addWidget(button('انصراف', 'secondary', self.reject))
        row.addStretch(1)
        root.addLayout(row)
        if self._tx is not None:
            self._prefill()

    # ---------- حالت ویرایش (بازخورد ۱)
    def _prefill(self):
        tx = self._tx
        i = self.kind.findData(str(tx.get('kind') or ''))
        if i >= 0:
            self.kind.setCurrentIndex(i)
        self.amount.setValue(str(tx.get('amount') or ''))
        self.desc.setText(str(tx.get('description') or ''))
        ci = self.cat.findText(str(tx.get('category') or ''))
        if ci >= 0:
            self.cat.setCurrentIndex(ci)
        else:
            self.cat.setCurrentText(str(tx.get('category') or ''))
        try:
            self.date.setText(fa(str(tx.get('date') or today())))
        except Exception:
            self.date.setText(str(tx.get('date') or today()))
        pi = self.party.findData(str(tx.get('party_id') or ''))
        if pi >= 0:
            self.party.setCurrentIndex(pi)
        elif tx.get('payee'):
            self.party.setCurrentText(str(tx.get('payee') or ''))
        di = self.doc.findText(str(tx.get('document_status') or ''))
        if di >= 0:
            self.doc.setCurrentIndex(di)
        self.note.setText(str(tx.get('note') or ''))
        self._locked = self._is_locked()
        if self._locked:
            for w in (self.kind, self.amount, self.desc, self.cat, self.date, self.party, self.note):
                w.setEnabled(False)
            self.doc.setEnabled(False)
            self.save_btn.setEnabled(False)
            self.setWindowTitle('مشاهده گردش (تسویه شده — قابل ویرایش نیست)')

    def _is_locked(self):
        """گردش تسویه‌شده (عضو سندِ تسویه‌شده) قابل ویرایش نیست."""
        tx = self._tx or {}
        if str(tx.get('settled') or '') in ('1', 'True', 'true'):
            return True
        doc = JR.find_doc(self.db, tx.get('doc_id')) if tx.get('doc_id') else None
        return doc is not None and str(doc.get('status') or '') == 'تسویه شده'

    def save(self):
        args = (self.kind.currentData(), self.amount.value(), self.desc.text(), self.date.value(),
                self.cat.currentText(), self.party.currentText().strip() or '',
                self.doc.currentText(), self.note.text(),
                str(self.party.currentData() or ''))
        try:
            fresh = F.new_tx(args[0], args[1], args[2], args[3], args[4], args[5], args[6], args[7], party_id=args[8])
        except Exception as e:
            warn(self, str(e))
            return
        if self._tx is None:
            self.tx = fresh
        else:
            # ویرایش درجا: شناسه و وضعیت چرخه سند (ثبت در تنخواه / ثبت در سند ...) حفظ می‌شود
            tx = self._tx
            keep = str(tx.get('document_status') or '')
            lifecycle = keep == 'ثبت در تنخواه' or str(keep).startswith('ثبت در سند')
            for k in ('kind', 'amount', 'description', 'date', 'category', 'payee', 'note', 'party_id'):
                tx[k] = fresh[k]
            if not lifecycle:
                tx['document_status'] = fresh['document_status']
            self.tx = tx
        self.accept()


class ChargeDialog(QDialog):
    """شارژ تنخواه (بخش ۹–۲ و ۹–۳ سند الزامات): با یک اقدام، گردش شارژ + سند حسابداری خودکار."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ctx = parent.ctx if parent is not None and hasattr(parent, 'ctx') else None
        self.db = self.ctx.repo.db if self.ctx is not None else {}
        self.setWindowTitle('شارژ تنخواه')
        self.resize(560, 300)
        root = QVBoxLayout(self)
        g = FlowGrid()
        self.amount = MoneyEdit()
        self.date = JalaliDateEdit(today())
        self.source = QComboBox()
        self.source.addItems(['بانک', 'صندوق', 'حواله واریز'])
        self.holder = SearchCombo('جستجو و انتخاب تنخواه‌گردان از بانک طرف‌های حساب...')
        self.holder.addItem('', '')
        for t, pid in _party_rows(self.db):
            self.holder.addItem(t, pid)
        g.add_field('مبلغ شارژ (ریال)', self.amount, 180)
        g.add_field('تاریخ', self.date, 150)
        g.add_field('منبع تأمین', self.source, 160)
        g.add_field('تنخواه‌گردان (از بانک طرف‌های حساب)', self.holder, 280)
        root.addWidget(g)
        root.addWidget(hint('سند حسابداری مرتبط به‌صورت خودکار ساخته می‌شود (انتقال داخلی — درآمد/هزینه نیست و '
                            'در اجرای بودجه شمرده نمی‌شود) و با گردش تنخواه پیوند داده می‌شود.'))
        row = QHBoxLayout()
        row.addWidget(button('ثبت شارژ', on_click=self._ok))
        row.addWidget(button('انصراف', 'secondary', self.reject))
        row.addStretch(1)
        root.addLayout(row)

    def _ok(self):
        amt = num(self.amount.value())
        if amt <= 0:
            warn(self, 'مبلغ شارژ را وارد کنید.')
            return
        self.ctx.repo.pull()
        db = self.ctx.repo.db
        holder = self.holder.currentText().strip()
        pid = str(self.holder.currentData() or '')
        tx, fn_id = PS.charge_cashbox(db, amt, self.date.value(), self.source.currentText(),
                                      holder=holder, holder_party_id=pid,
                                      user=(self.ctx.repo.user or {}).get('name', ''))
        self.ctx.repo.save()
        self.tx = tx
        info(self, 'شارژ تنخواه ثبت شد؛ سند حسابداری مرتبط به‌صورت خودکار در امور مالی ساخته شد و با این گردش پیوند داده شد.')
        self.accept()


class TurnoverReportDialog(QDialog):
    """گزارش کامل گردش تنخواه (بخش ۹–۴ و ۹–۵ سند الزامات) با چاپ/PDF و اکسل."""

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle('گزارش گردش تنخواه')
        self.resize(880, 640)
        from ..domain import finance_report as FRX
        self._unit = FRX.cashbox_unit(ctx.repo.db)
        root = QVBoxLayout(self)
        g = FlowGrid()
        self.d1 = JalaliDateEdit('')
        self.d2 = JalaliDateEdit(today())
        self.person = QComboBox()
        self.person.addItem('همه‌ی تنخواه‌گردان‌ها', '')
        for t, pid in _party_rows(ctx.repo.db):
            self.person.addItem(t, pid)
        g.add_field('از تاریخ (خالی = ابتدا)', self.d1, 150)
        g.add_field('تا تاریخ', self.d2, 150)
        g.add_field('تنخواه‌گردان', self.person, 260)
        root.addWidget(g)
        row = QHBoxLayout()
        row.addWidget(button('نمایش گزارش', 'primary', self.refresh))
        row.addWidget(button('چاپ / PDF', 'secondary', self.print_report, 'printer'))
        row.addWidget(button('خروجی Excel', 'secondary', self.to_xlsx, 'download'))
        row.addStretch(1)
        root.addLayout(row)
        self.summary = QLabel('')
        self.summary.setObjectName('hint')
        self.summary.setWordWrap(True)
        root.addWidget(self.summary)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(['نوع گردش', 'تاریخ', 'شرح', 'طرف حساب', 'دسته / سرفصل', 'مبلغ', 'مدرک'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        root.addWidget(self.table, 1)
        root.addWidget(hint('سطرهای «خرید شخصی» و «بدهی به اشخاص» موجودی نقد را تغییر نمی‌دهند ولی بدهی دهیاری به آن شخص را ثبت می‌کنند؛ '
                            '«پرداخت بدهی» و «برگشت وجه به خزانه» از موجودی نقد کم می‌شوند.'))
        self.refresh()

    def _period(self):
        from ..domain.jalali import norm as _norm
        a = _norm(self.d1.value()) if str(self.d1.value()).strip() else ''
        b = _norm(self.d2.value()) if str(self.d2.value()).strip() else ''
        if a and b and a > b:
            a, b = b, a
        return a, b

    def refresh(self):
        db = self.ctx.repo.db
        a, b = self._period()
        t = F.turnover(db.get('T') or [], d_from=a, d_to=b, person_id=str(self.person.currentData() or ''))
        self._t = t
        self._ab = (a, b)
        u = self._unit
        self.summary.setText('═══ گردش تنخواه %s ═══\n'
                             'موجودی اول دوره: %s %s\n'
                             'شارژ تنخواه: + %s  ·  هزینه‌های پرداخت‌شده: − %s\n'
                             'خریدهای شخصی: %s  ·  بدهی به اشخاص: %s  ·  پرداخت بدهی‌ها: − %s  ·  برگشت وجه به خزانه: − %s\n'
                             'موجودی پایان دوره: %s %s  ·  مانده بدهی به اشخاص: %s %s' %
                             (fa('%s تا %s' % (a or 'ابتدا', b or 'امروز')), fa(f'{t["opening"]:,}'), u,
                              fa(f'{t["fund"]:,}'), fa(f'{t["expense"]:,}'), fa(f'{t["personal"]:,}'),
                              fa(f'{t["debt"]:,}'), fa(f'{t["debt_pay"]:,}'), fa(f'{t["return"]:,}'),
                              fa(f'{t["closing"]:,}'), u, fa(f'{t["debt_balance"]:,}'), u))
        rows = sorted(t['rows'], key=lambda x: (str(x.get('date') or ''), str(x.get('id') or '')))
        self.table.setRowCount(len(rows))
        for i, x in enumerate(rows):
            vals = [KIND_FA.get(x.get('kind'), x.get('kind') or '—'), fa(x.get('date')), x.get('description', ''),
                    _party_title(db, x.get('party_id')) or x.get('payee', ''), x.get('category', ''),
                    fa(f'{int(x.get("amount", 0)):,}'), x.get('document_status', '')]
            for j, v in enumerate(vals):
                self.table.setItem(i, j, QTableWidgetItem(str(v)))

    def _lines(self):
        t = getattr(self, '_t', None) or F.turnover(self.ctx.repo.db.get('T') or [])
        u = self._unit
        return [('موجودی اول دوره', t['opening']), ('شارژ تنخواه', t['fund']), ('هزینه‌های پرداخت‌شده', -t['expense']),
                ('خریدهای شخصی', t['personal']), ('بدهی به اشخاص', t['debt']), ('پرداخت بدهی‌ها', -t['debt_pay']),
                ('برگشت وجه به خزانه', -t['return']), ('موجودی پایان دوره', t['closing']),
                ('مانده بدهی به اشخاص', t['debt_balance'])], t

    def print_report(self):
        from . import pdf_output
        lines, t = self._lines()
        u = self._unit          # رفع خطای «NameError: name 'u' is not defined» در چاپ گردش تنخواه
        a, b = getattr(self, '_ab', ('', ''))
        who = self.person.currentText() if hasattr(self, 'person') else ''
        html = """<!doctype html><html dir="rtl"><head><meta charset="utf-8"><style>
body{font-family:Tahoma,'Noto Naskh Arabic',sans-serif;font-size:10.5pt;}
h2{text-align:center;} table{width:100%%;border-collapse:collapse;font-size:10pt;}
th,td{border:1pt solid #555;padding:4px 6px;text-align:center;} th{background:#eceff4;}
td.lbl{text-align:right;} .bold{font-weight:bold;background:#f6f7f9;}
</style></head><body><h2>گزارش گردش تنخواه%s</h2>
<p style="text-align:center">بازه: %s تا %s — واحد: %s</p>
<table><tr><th>شرح</th><th>مبلغ (%s)</th></tr>%s</table>
<p>تعداد گردش‌های بازه: %s</p></body></html>""" % (
            (' — %s' % who) if who else '', fa(a or 'ابتدا'), fa(b or 'امروز'), fa(u), fa(u),
            ''.join('<tr%s><td class="lbl">%s</td><td>%s</td></tr>' %
                    (' class="bold"' if 'پایان دوره' in lbl or 'بدهی به اشخاص' in lbl and 'مانده' in lbl else '',
                     fa(lbl), fa(f'{v:,}')) for lbl, v in lines),
            fa(len(t.get('rows') or [])))
        pdf_output.preview_or_pdf(self, html, name='گزارش-گردش-تنخواه')

    def to_xlsx(self):
        from ..services.xlsx_export import build_xlsx
        from .helpers import save_bytes
        lines, t = self._lines()
        heads = ['نوع گردش', 'تاریخ', 'شرح', 'طرف حساب', 'دسته / سرفصل', 'مبلغ', 'مدرک']
        db = self.ctx.repo.db
        rows = [[KIND_FA.get(x.get('kind'), x.get('kind') or ''), fa(x.get('date')), x.get('description', ''),
                 _party_title(db, x.get('party_id')) or x.get('payee', ''), x.get('category', ''),
                 int(x.get('amount', 0)), x.get('document_status', '')] for x in sorted(
                t.get('rows') or [], key=lambda x: (str(x.get('date') or ''), str(x.get('id') or '')))]
        summary_rows = [[lbl, int(v)] for lbl, v in self._lines()[0]]
        data = build_xlsx([('خلاصه گردش', ['شرح', 'مبلغ'], summary_rows),
                           ('گردش تفصیلی', heads, rows)])
        save_bytes(self, data, 'گزارش-گردش-تنخواه.xlsx', 'Excel (*.xlsx)')


class DocDialog(QDialog):
    """بخش ۱۱ سند الزامات — سند هزینه (یک بخش با تنخواه‌گردان):
    گردش‌ها از تنخواه انتخاب می‌شوند و وضعیتشان از «ثبت در تنخواه» به «ثبت در سند شماره ...»
    تغییر می‌کند؛ سپس سند بسته می‌شود («ثبت شده») و پس از خروج از حساب دهیاری «تسویه شده»
    و مبالغ گردش‌های پرداخت‌شده به‌عنوان شارژ تنخواه عودت داده می‌شود."""

    HEADS = ['نوع', 'تاریخ', 'شرح', 'طرف حساب', 'مبلغ', 'مدرک / وضعیت سند']

    def __init__(self, ctx, doc=None, parent=None):
        super().__init__(parent)
        self.ctx, self.doc = ctx, doc
        self.setWindowTitle('سند هزینه')
        self.resize(860, 620)
        root = QVBoxLayout(self)
        g = FlowGrid()
        self.no_e = QLineEdit()
        self.no_e.setReadOnly(True)
        self.date = JalaliDateEdit(today())
        self.status_l = QLabel('—')
        self.note = QLineEdit()
        g.add_field('شماره سند', self.no_e, 130)
        g.add_field('تاریخ سند', self.date, 150)
        g.add_field('وضعیت سند', self.status_l, 160)
        g.add_field('توضیح سند', self.note, 300)
        root.addWidget(g)
        root.addWidget(hint('از جدول بالا گردش‌های تنخواه را انتخاب و به سند اضافه کنید؛ وضعیت هر گردش به «ثبت در سند شماره ...» تغییر می‌کند. '
                            'پس از ارائه به امور مالی، سند را «بستن» و هنگام خروج وجه از حساب دهیاری «تسویه» کنید تا شارژ تنخواه عودت داده شود.'))
        lbl1 = QLabel('گردش‌های آزاد تنخواه (ثبت‌شده در تنخواه، عضو سند دیگر نیستند):')
        lbl1.setObjectName('hint')
        root.addWidget(lbl1)
        self.avail = QTableWidget(0, len(self.HEADS))
        self.avail.setHorizontalHeaderLabels(self.HEADS)
        self.avail.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.avail.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.avail.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.avail.setAlternatingRowColors(True)
        self.avail.setMinimumHeight(260)
        root.addWidget(self.avail, 1)
        lbl2 = QLabel('گردش‌های عضو این سند:')
        lbl2.setObjectName('hint')
        root.addWidget(lbl2)
        self.members = QTableWidget(0, len(self.HEADS))
        self.members.setHorizontalHeaderLabels(self.HEADS)
        self.members.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.members.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.members.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.members.setAlternatingRowColors(True)
        self.members.setMinimumHeight(260)
        self.members.itemDoubleClicked.connect(self._edit_member)   # بازخورد ۱: ویرایش گردشِ عضو سند
        root.addWidget(self.members, 1)
        self.total_l = QLabel('')
        self.total_l.setObjectName('hint')
        root.addWidget(self.total_l)
        from .widgets import FlowLayout
        flow = FlowLayout(hspacing=6, vspacing=6)
        flow.addWidget(button('+ افزودن گردش‌های انتخاب‌شده', on_click=self._attach_sel))
        flow.addWidget(button('حذف گردش انتخابی از سند', 'secondary', self._detach_sel, 'trash'))
        flow.addWidget(button('بستن سند (ثبت شده)', 'secondary', self._close))
        flow.addWidget(button('تسویه سند (خروج از حساب دهیاری)', 'primary', self._settle, 'check'))
        flow.addWidget(button('چاپ سند هزینه', 'secondary', self._print, 'printer'))
        flow.addWidget(button('خروجی Excel', 'secondary', self._xlsx, 'download'))
        flow.addWidget(button('خروجی Word', 'secondary', self._word, 'file'))
        flow.addWidget(button('ذخیره', on_click=self._save))
        flow.addWidget(button('بستن', 'secondary', self.reject))
        root.addLayout(flow)
        self._load()

    # ---------- بارگذاری
    def _load(self):
        db = self.ctx.repo.db
        if self.doc is None:
            self.no_e.setText(JR.next_doc_no(db))
            self.status_l.setText('پیش‌نویس (تازه)')
        else:
            self.no_e.setText(str(self.doc.get('no') or ''))
            self.date.setText(str(self.doc.get('date') or today()))
            self.note.setText(str(self.doc.get('note') or ''))
            self.status_l.setText(str(self.doc.get('status') or 'پیش‌نویس'))
        self._fill_avail()
        self._fill_members()
        ro = self.doc is not None and str(self.doc.get('status') or '') == 'تسویه شده'
        for w in (self.date, self.note):
            w.setEnabled(not ro)

    def _tx_row(self, x):
        db = self.ctx.repo.db
        return [F.KIND_FA.get(x.get('kind'), x.get('kind') or '—'), fa(x.get('date')), x.get('description', ''),
                _party_title(db, x.get('party_id')) or x.get('payee', ''), fa(f'{int(x.get("amount", 0)):,}'),
                x.get('document_status', '')]

    def _fill_avail(self):
        db = self.ctx.repo.db
        member_ids = set(str(t) for t in ((self.doc or {}).get('tx_ids') or [])) if self.doc else set()
        other_ids = set()
        for d in JR.docs(db):
            if self.doc is None or str(d.get('id')) != str(self.doc.get('id')):
                other_ids |= {str(t) for t in (d.get('tx_ids') or [])}
        rows = [x for x in (db.get('T') or [])
                if str(x.get('id')) not in member_ids and str(x.get('id')) not in other_ids
                and str(x.get('kind') or '') in ('expense', 'personal', 'debt')]
        rows = sorted(rows, key=lambda x: (str(x.get('date') or ''), str(x.get('id') or '')))
        self._avail_rows = rows
        self.avail.setRowCount(len(rows))
        for i, x in enumerate(rows):
            for j, v in enumerate(self._tx_row(x)):
                self.avail.setItem(i, j, QTableWidgetItem(str(v)))

    def _fill_members(self):
        db = self.ctx.repo.db
        txs = JR.doc_txs(db, self.doc) if self.doc else []
        self._member_rows = txs
        self.members.setRowCount(len(txs))
        for i, x in enumerate(txs):
            row = self._tx_row(x)
            row[5] = x.get('document_status', '')
            for j, v in enumerate(row):
                self.members.setItem(i, j, QTableWidgetItem(str(v)))
        total = sum(int(x.get('amount') or 0) for x in txs)
        self.total_l.setText('جمع مبلغ گردش‌های سند: %s ریال — تعداد: %s' % (fa(f'{total:,}'), fa(len(txs))))

    def _selected(self, table, rows):
        out, r = [], table.currentRow()
        if 0 <= r < len(rows):
            out.append(rows[r])
        return out

    def _attach_sel(self):
        if self.doc is None:
            self._ensure_doc()
        sel = self._selected(self.avail, getattr(self, '_avail_rows', []))
        if not sel:
            warn(self, 'ابتدا یک گردش از جدول بالا انتخاب کنید.')
            return
        self.ctx.repo.pull()
        n = JR.attach(self.ctx.repo.db, self.doc, [x.get('id') for x in sel])
        if n:
            self.ctx.repo.save()
            info(self, '%s گردش به سند %s اضافه شد و وضعیتش به «ثبت در سند %s» تغییر کرد.' % (fa(n), self.doc.get('no'), self.doc.get('no')))
        self._fill_avail()
        self._fill_members()

    def _ensure_doc(self):
        self.ctx.repo.pull()
        self.doc = JR.new_doc(self.ctx.repo.db, self.ctx.repo.user or '')
        self.no_e.setText(str(self.doc.get('no') or ''))

    def _detach_sel(self):
        if self.doc is None:
            return
        # بازخورد ۱ (نسخه ۸٫۵): ویرایش ترکیب سندِ «ثبت شده» هم مجاز است؛ فقط سندِ تسویه‌شده قفل است
        if str(self.doc.get('status') or '') == 'تسویه شده':
            warn(self, 'سندِ تسویه‌شده قابل تغییر نیست.')
            return
        db = self.ctx.repo.db
        txs = JR.doc_txs(db, self.doc)
        sel = self._selected(self.members, txs)
        if not sel:
            warn(self, 'ابتدا یک گردش از جدول «عضو سند» انتخاب کنید.')
            return
        self.ctx.repo.pull()
        JR.detach(self.ctx.repo.db, self.doc, [x.get('id') for x in sel])
        self.ctx.repo.save()
        self._fill_avail()
        self._fill_members()

    def _edit_member(self, *_):
        """بازخورد ۱: ویرایش گردشِ عضو سند با دابل‌کلیک؛ سندِ تسویه‌شده قفل است."""
        rows = getattr(self, '_member_rows', [])
        r = self.members.currentRow()
        tx = rows[r] if 0 <= r < len(rows) else None
        if tx is None:
            return
        if str(tx.get('settled') or '') in ('1', 'True', 'true') or str((self.doc or {}).get('status') or '') == 'تسویه شده':
            warn(self, 'گردشِ سندِ تسویه‌شده قابل ویرایش نیست.')
            return
        d = TxDialog(self, tx=tx)
        if d.exec():
            self.ctx.repo.save()
            self._fill_avail()
            self._fill_members()

    def _close(self):
        if self.doc is None:
            warn(self, 'ابتدا سند را ذخیره کنید.')
            return
        if not confirm(self, 'سند %s بسته شود؟ (وضعیت سند به «ثبت شده» تغییر می‌کند)' % self.doc.get('no')):
            return
        self.ctx.repo.pull()
        ok, msg = JR.close_doc(self.ctx.repo.db, self.doc)
        if ok:
            self.ctx.repo.save()
            info(self, msg)
        else:
            warn(self, msg)
        self._load()

    def _settle(self):
        if self.doc is None:
            warn(self, 'ابتدا سند را ذخیره کنید.')
            return
        if not confirm(self, 'تسویه سند %s ثبت شود؟\nمبالغ گردش‌های پرداخت‌شده به‌عنوان «شارژ تنخواه» عودت داده می‌شود و '
                             'هزینه‌های شخصی هم تعیین‌تکلیف می‌شوند.' % self.doc.get('no')):
            return
        self.ctx.repo.pull()
        ok, msg = JR.settle_doc(self.ctx.repo.db, self.doc, pay_date=today(), user=self.ctx.repo.user or '')
        if ok:
            self.ctx.repo.save()
            info(self, msg)
        else:
            warn(self, msg)
        self._load()

    def _print(self):
        if self.doc is None:
            warn(self, 'ابتدا سند را ذخیره کنید.')
            return
        self.ctx.repo.pull()
        from . import pdf_output
        html = JR.doc_cost_html(self.ctx.repo.db, self.doc)
        pdf_output.preview_or_pdf(self, html, name='سند-هزینه-%s' % str(self.doc.get('no') or '').replace('/', '-'))

    def _xlsx(self):
        from ..services.xlsx_export import build_xlsx
        from .helpers import save_bytes
        if self.doc is None:
            warn(self, 'ابتدا سند را ذخیره کنید.')
            return
        db = self.ctx.repo.db
        txs = JR.doc_txs(db, self.doc)
        heads = ['نوع گردش', 'تاریخ', 'شرح', 'طرف حساب', 'دسته/سرفصل', 'وضعیت پرداخت/شبا', 'مبلغ']
        rows = []
        for x in txs:
            paid = str(x.get('kind') or '') in ('expense', 'personal', 'fund') or str(x.get('settled') or '') in ('1', 'True', 'true')
            iban = str(x.get('iban') or '')
            rows.append([F.KIND_FA.get(x.get('kind'), x.get('kind') or ''), fa(x.get('date')), x.get('description', ''),
                         _party_title(db, x.get('party_id')) or x.get('payee', ''), x.get('category', ''),
                         'پرداخت شده' if paid else (iban or 'پرداخت نشده'), int(x.get('amount') or 0)])
        meta = [['شماره سند', str(self.doc.get('no') or '')], ['تاریخ سند', fa(self.doc.get('date') or '')],
                ['وضعیت', str(self.doc.get('status') or '')], ['جمع مبلغ', JR.doc_total(db, self.doc)]]
        save_bytes(self, build_xlsx([('مشخصات سند', ['شرح', 'مقدار'], meta), ('گردش‌های سند هزینه', heads, rows)]),
                   'سند-هزینه-%s.xlsx' % str(self.doc.get('no') or '').replace('/', '-'), 'Excel (*.xlsx)')

    def _word(self):
        if self.doc is None:
            warn(self, 'ابتدا سند را ذخیره کنید.')
            return
        self.ctx.repo.pull()
        from .helpers import save_word_html
        html = JR.doc_cost_html(self.ctx.repo.db, self.doc)
        save_word_html(self, html, 'سند-هزینه-%s' % str(self.doc.get('no') or '').replace('/', '-'))

    def _save(self):
        if self.doc is None:
            self._ensure_doc()
        self.doc['date'] = self.date.value()
        self.doc['note'] = self.note.text().strip()
        self.ctx.repo.save()
        info(self, 'سند %s ذخیره شد.' % self.doc.get('no'))
        self._load()


class CashboxPage(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        root = QVBoxLayout(self)
        from ..domain import finance_report as FRX
        self._unit = FRX.cashbox_unit(ctx.repo.db)
        # ---- نمودار دسته‌های هزینه تنخواه (جمع‌شدنی با فلش)
        self.charts = ChartPanel('نمودارهای تنخواه‌گردان')
        self.cat_chart = ChartCard('هزینه‌های تنخواه بر اساس دسته', 'chart')
        self.cat_chart.setMinimumHeight(160)
        self.charts.body_layout.addWidget(self.cat_chart, 1)
        root.addWidget(self.charts)
        box = SectionBox('تنخواه‌گردان', 'wallet')
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        box.body.addWidget(self.summary)
        box.body.addWidget(hint('این قسمت دفتر گردش تنخواه است: شارژ تنخواه با دکمه‌ی مستقل انجام می‌شود و سند حسابداری خودکار می‌سازد؛ '
                                'خرید شخصی/بدهی، حساب شخص را در تنخواه و طرف‌های حساب به‌روز می‌کند. '
                                'واحد ثبت تنخواه این دهیاری: «%s» — گزارش‌های مالی اصلی همیشه به ریال نرمال می‌شوند (در صورت ثبت به تومان، ×۱۰). '
                                'جهت تبدیل یک‌باره داده‌ها به ریال از تنظیمات ← مالی استفاده کنید.' % self._unit))
        row = QHBoxLayout()
        row.addWidget(button('+ ثبت گردش جدید', on_click=self.add))
        row.addWidget(button('ویرایش گردش انتخابی', 'secondary', self.edit_row, 'edit'))
        row.addWidget(button('شارژ تنخواه', 'primary', self.charge, 'plus'))
        row.addWidget(button('گزارش کامل گردش', 'secondary', self.report, 'list'))
        row.addWidget(button('خروجی Excel گردش', 'secondary', self.export_xlsx, 'download'))
        row.addStretch(1)
        box.body.addLayout(row)
        root.addWidget(box)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(['نوع', 'تاریخ', 'شرح', 'طرف حساب', 'دسته / سرفصل', 'مبلغ (%s)' % self._unit, 'مدرک'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.itemDoubleClicked.connect(lambda _it: self.edit_row())   # بازخورد ۱: دابل‌کلیک = ویرایش گردش
        root.addWidget(self.table, 1)
        # ---- بخش ۱۱ سند الزامات: اسناد هزینه در همان بخش تنخواه‌گردان (بازخورد کاربر)
        dbox = SectionBox('اسناد هزینه (لیست اسناد صادر شده)', 'file')
        dbox.body.addWidget(hint('سند هزینه = جمع گردش‌های تنخواه برای ارائه به امور مالی. وضعیت هر گردش از «ثبت در تنخواه» '
                                 'به «ثبت در سند شماره ...» تغییر می‌کند؛ سندِ بسته‌شده «ثبت شده» و پس از خروج وجه از حساب دهیاری '
                                 '«تسویه شده» می‌شود و مبالغ گردش‌های پرداخت‌شده به‌عنوان شارژ تنخواه عودت داده می‌شود.'))
        drow = QHBoxLayout()
        drow.addWidget(button('+ سند هزینه جدید', on_click=self.doc_new))
        drow.addWidget(button('باز کردن سند انتخابی', 'secondary', self.doc_open, 'edit'))
        drow.addWidget(button('چاپ سند بر اساس شماره', 'secondary', self.doc_print_by_no, 'printer'))
        drow.addWidget(button('خروجی Excel اسناد', 'secondary', self.doc_xlsx_all, 'download'))
        drow.addWidget(button('حذف سند پیش‌نویس', 'danger', self.doc_delete, 'trash'))
        drow.addStretch(1)
        dbox.body.addLayout(drow)
        self.doc_table = QTableWidget(0, 6)
        self.doc_table.setHorizontalHeaderLabels(['شماره سند', 'تاریخ', 'وضعیت', 'تعداد گردش', 'جمع مبلغ (ریال)', 'توضیح'])
        self.doc_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.doc_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.doc_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.doc_table.setAlternatingRowColors(True)
        self.doc_table.setMinimumHeight(240)
        self.doc_table.itemDoubleClicked.connect(lambda _it: self.doc_open())
        dbox.body.addWidget(self.doc_table, 1)
        root.addWidget(dbox)

    def refresh(self):
        from ..domain import finance_report as FRX
        self._unit = FRX.cashbox_unit(self.ctx.repo.db)
        db = self.ctx.repo.db
        rows = db.get('T', [])
        t = F.turnover(rows)
        try:
            from ..domain import chartdata as CD
            self.cat_chart.set_data(CD.cashbox_category(db))
        except Exception:
            pass
        self.summary.setText('موجودی تنخواه: %s %s     |     شارژها: %s     |     هزینه‌های پرداخت‌شده: %s %s     |     '
                             'مانده بدهی به اشخاص: %s %s' % (fa(f'{t["closing"]:,}'), self._unit, fa(f'{t["fund"]:,}'),
                                                             fa(f'{t["expense"]:,}'), self._unit,
                                                             fa(f'{t["debt_balance"]:,}'), self._unit))
        self.table.setHorizontalHeaderLabels(['نوع', 'تاریخ', 'شرح', 'طرف حساب', 'دسته / سرفصل', 'مبلغ (%s)' % self._unit, 'مدرک'])
        self._tx_rows = list(reversed(rows))       # بازخورد ۱: نگاشت ردیف ← گردش برای ویرایش
        self.table.setRowCount(len(rows))
        for i, x in enumerate(reversed(rows)):
            vals = [KIND_FA.get(x.get('kind'), x.get('kind') or '—'), fa(x.get('date')), x.get('description', ''),
                    _party_title(db, x.get('party_id')) or x.get('payee', ''), x.get('category', ''),
                    fa(f'{int(x.get("amount", 0)):,}'), x.get('document_status', '')]
            for j, v in enumerate(vals):
                self.table.setItem(i, j, QTableWidgetItem(str(v)))
        # ---- لیست اسناد هزینه (بخش ۱۱)
        docs_ = list(reversed(JR.docs(db)))
        self._doc_rows = docs_
        self.doc_table.setRowCount(len(docs_))
        for i, d in enumerate(docs_):
            vals = [str(d.get('no') or ''), fa(d.get('date') or ''), str(d.get('status') or ''),
                    fa(len(JR.doc_txs(db, d))), fa(f'{JR.doc_total(db, d):,}'), str(d.get('note') or '')]
            for j, v in enumerate(vals):
                self.doc_table.setItem(i, j, QTableWidgetItem(str(v)))

    def add(self):
        d = TxDialog(self)
        if d.exec():
            self.ctx.repo.pull()
            self.ctx.repo.db.setdefault('T', []).append(d.tx)
            self.ctx.repo.save()
            self.refresh()

    def edit_row(self):
        """بازخورد ۱ (نسخه ۸٫۵): ویرایش گردش انتخابی تنخواه — دابل‌کلیک روی ردیف هم همین کار را می‌کند.
        گردشِ تسویه‌شده فقط خواندنی است؛ شناسه و وضعیت چرخه‌ی سند حفظ می‌شود."""
        rows = getattr(self, '_tx_rows', [])
        r = self.table.currentRow()
        tx = rows[r] if 0 <= r < len(rows) else None
        if tx is None:
            warn(self, 'ابتدا یک گردش از فهرست انتخاب کنید (یا روی آن دابل‌کلیک کنید).')
            return
        self.ctx.repo.pull()
        db = self.ctx.repo.db
        tx = next((x for x in (db.get('T') or []) if str(x.get('id')) == str(tx.get('id'))), tx)
        d = TxDialog(self, tx=tx)
        if d.exec():
            self.ctx.repo.save()
            self.refresh()

    def charge(self):
        """شارژ تنخواه — بخش ۹–۲: عملیات مستقل در بخش تنخواه با سند حسابداری خودکار."""
        d = ChargeDialog(self)
        if d.exec():
            self.refresh()

    def report(self):
        TurnoverReportDialog(self.ctx, self).exec()

    def export_xlsx(self):
        from ..services.xlsx_export import build_xlsx
        from .helpers import save_bytes
        db = self.ctx.repo.db
        rows = db.get('T') or []
        heads = ['نوع', 'تاریخ', 'شرح', 'طرف حساب', 'دسته / سرفصل', 'مبلغ', 'مدرک']
        data_rows = [[KIND_FA.get(x.get('kind'), x.get('kind') or ''), fa(x.get('date')), x.get('description', ''),
                      _party_title(db, x.get('party_id')) or x.get('payee', ''), x.get('category', ''),
                      int(x.get('amount', 0)), x.get('document_status', '')] for x in rows]
        t = F.turnover(rows)
        summary = [[lbl, int(v)] for lbl, v in [('موجودی', t['closing']), ('شارژها', t['fund']),
                                                ('هزینه‌ها', t['expense']), ('خرید شخصی', t['personal']),
                                                ('بدهی به اشخاص', t['debt']), ('پرداخت بدهی‌ها', t['debt_pay']),
                                                ('برگشت وجه', t['return']), ('مانده بدهی به اشخاص', t['debt_balance'])]]
        save_bytes(self, build_xlsx([('خلاصه تنخواه', ['شرح', 'مبلغ'], summary), ('گردش تنخواه', heads, data_rows)]),
                   'تنخواه-%s.xlsx' % today().replace('/', '-'), 'Excel (*.xlsx)')

    # ---------------- اسناد هزینه (بخش ۱۱ — یک بخش با تنخواه‌گردان)
    def _sel_doc(self):
        db = self.ctx.repo.db
        r = self.doc_table.currentRow()
        if 0 <= r < len(getattr(self, '_doc_rows', [])):
            return JR.find_doc(db, self._doc_rows[r].get('id'))
        return None

    def doc_new(self):
        d = DocDialog(self.ctx, None, self)
        if d.exec():
            self.refresh()

    def doc_open(self):
        doc = self._sel_doc()
        if doc is None:
            warn(self, 'ابتدا یک سند از لیست انتخاب کنید (یا روی آن دابل‌کلیک کنید).')
            return
        d = DocDialog(self.ctx, doc, self)
        if d.exec():
            self.refresh()

    def doc_delete(self):
        doc = self._sel_doc()
        if doc is None:
            warn(self, 'ابتدا یک سند از لیست انتخاب کنید.')
            return
        if not confirm(self, 'سند پیش‌نویس %s حذف شود؟ گردش‌هایش به «ثبت در تنخواه» برمی‌گردند.' % doc.get('no')):
            return
        self.ctx.repo.pull()
        if JR.delete_doc(self.ctx.repo.db, doc):
            self.ctx.repo.save()
            self.refresh()
        else:
            warn(self, 'فقط سندِ در حالت «پیش‌نویس» قابل حذف است.')

    def doc_print_by_no(self):
        """چاپ سند هزینه بر اساس شماره سند (بازخورد کاربر)."""
        from .qt import QInputDialog
        db = self.ctx.repo.db
        docs_ = JR.docs(db)
        if not docs_:
            warn(self, 'هنوز سندی صادر نشده است.')
            return
        nos = [str(d.get('no') or '') for d in reversed(docs_)]
        no, ok = QInputDialog.getItem(self, 'چاپ سند هزینه', 'شماره سند را انتخاب کنید:', nos, 0, False)
        if not ok:
            return
        doc = next((d for d in docs_ if str(d.get('no') or '') == str(no)), None)
        if doc is None:
            warn(self, 'سند با شماره «%s» پیدا نشد.' % no)
            return
        self.ctx.repo.pull()
        from . import pdf_output
        html = JR.doc_cost_html(db, doc)
        pdf_output.preview_or_pdf(self, html, name='سند-هزینه-%s' % str(doc.get('no') or '').replace('/', '-'))

    def doc_xlsx_all(self):
        from ..services.xlsx_export import build_xlsx
        from .helpers import save_bytes
        db = self.ctx.repo.db
        heads = ['شماره سند', 'تاریخ', 'وضعیت', 'تعداد گردش', 'جمع مبلغ', 'توضیح']
        rows = []
        for d in JR.docs(db):
            rows.append([str(d.get('no') or ''), fa(d.get('date') or ''), str(d.get('status') or ''),
                         len(JR.doc_txs(db, d)), JR.doc_total(db, d), str(d.get('note') or '')])
        save_bytes(self, build_xlsx([('اسناد هزینه', heads, rows)]), 'اسناد-هزینه-%s.xlsx' % today().replace('/', '-'), 'Excel (*.xlsx)')
