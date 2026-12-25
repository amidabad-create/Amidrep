"""صورتحساب بانکی: بارگذاری اکسل صورتحساب، ویرایش ردیف‌ها، سرفصل‌گذاری و مغایرت‌گیری با اسناد مالی."""
import os

from ..domain import bankstmt as BS
from ..domain import schemas as SC
from ..domain.jalali import today
from ..domain.textutil import en, fa
from ..services.xlsx_export import build_xlsx
from ..services.xlsx_import import parse_table
from .helpers import button, confirm, fit_dialog, hint, pick_open, save_bytes, warn
from .jdate import JalaliDateEdit
from .qt import (QAbstractItemView, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QTableWidget,
                 QTableWidgetItem, QVBoxLayout, QWidget)
from .widgets import FlowGrid, MoneyEdit, SectionBox


def _accounts(db):
    cfg = db.get('cfg') or {}
    out = []
    for kind, label in (('dehyari', 'دهیاری'), ('council', 'شورا')):
        for a in (cfg.get('accounts') or {}).get(kind) or []:
            out.append('%s — %s (%s)' % (label, a.get('bank') or 'بانک', a.get('no') or 'بدون شماره'))
    return out


class RowDialog(QDialog):
    """ویرایش یک ردیف صورتحساب: تاریخ، زمان، شرح، مبلغ، بستانکار، بدهکار، سرفصل."""

    def __init__(self, db, row, parent=None):
        super().__init__(parent)
        self.setWindowTitle('ویرایش ردیف صورتحساب بانکی')
        fit_dialog(self, 700, 520)
        self.work = dict(row)
        root = QVBoxLayout(self)
        g = FlowGrid()
        self.date = JalaliDateEdit(str(row.get('date') or ''))
        self.time = QLineEdit(fa(row.get('time') or ''))
        self.desc = QLineEdit(str(row.get('desc') or ''))
        self.desc.setPlaceholderText('اگر واریز بدون شرح است، شرح و سرفصل را اینجا مشخص کنید')
        self.credit = MoneyEdit(BS.amount_txt(row.get('credit')) if row.get('credit') else '')
        self.debit = MoneyEdit(BS.amount_txt(row.get('debit')) if row.get('debit') else '')
        self.cat = QComboBox()
        self.cat.addItem('')
        # ماده ۹ اصلاحات ۸٫۰: دسته‌ها از درخت بودجه (کد عنوان) — برگه‌های ساخته‌شده به بودجه می‌چسبند
        try:
            from ..domain import budget as _BG
            cats = _BG.choice_labels(db) or (SC.INCOME_CATS + SC.EXPENSE_CATS)
        except Exception:
            cats = SC.INCOME_CATS + SC.EXPENSE_CATS
        self.cat.addItems(cats)
        if row.get('category') and self.cat.findText(str(row['category'])) < 0:
            self.cat.addItem(str(row['category']))
        self.cat.setCurrentText(str(row.get('category') or ''))
        self.note = QLineEdit(str(row.get('note') or ''))
        self.acc = QComboBox()
        self.acc.addItems([''] + _accounts(db))
        self.acc.setCurrentText(str(row.get('account') or ''))
        for label, w in [('تاریخ', self.date), ('زمان (ساعت:دقیقه)', self.time), ('شرح', self.desc),
                         ('بستانکار / واریز (ریال)', self.credit), ('بدهکار / برداشت (ریال)', self.debit),
                         ('سرفصل درآمد / هزینه', self.cat), ('حساب', self.acc), ('توضیحات', self.note)]:
            g.add_field(label, w)
        root.addWidget(g)
        row_l = QHBoxLayout()
        row_l.addWidget(button('ذخیره', on_click=self._save))
        row_l.addWidget(button('انصراف', 'secondary', self.reject))
        root.addLayout(row_l)

    def _save(self):
        t = en(self.time.text()).replace(':', '')[:4]
        self.work.update(date=self.date.value(), time=fa('%02d:%02d' % (int(t[:2] or 0) % 24, int(t[2:4] or 0) % 60)) if t else '',
                         desc=self.desc.text().strip(), credit=self.credit.value(), debit=self.debit.value(),
                         category=self.cat.currentText().strip(), note=self.note.text().strip(), account=self.acc.currentText())
        self.accept()


class MatchDialog(QDialog):
    """انتخاب سند مالی برای تطبیق دستی یک ردیف صورتحساب."""

    def __init__(self, db, rec, parent=None):
        super().__init__(parent)
        self.setWindowTitle('تطبیق دستی با سند مالی')
        fit_dialog(self, 760, 480)
        self.fn_id = ''
        root = QVBoxLayout(self)
        amt = BS.net(rec)
        root.addWidget(hint('اسناد مالی با مبلغ نزدیک به %s ریال فهرست شده‌اند؛ سند درست را انتخاب کنید.' % fa('{:,.0f}'.format(abs(amt)))))
        cands = [x for x in db.get('FN') or [] if abs(BS._fn_amount(x) - abs(amt)) <= 1]
        near = [(BS._days(BS._bs_date(rec), BS._fn_date(x)), x) for x in cands]
        near.sort(key=lambda t: t[0])
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(['شماره', 'تاریخ', 'نوع / سرفصل', 'مبلغ (ریال)'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._ids = []
        rows = [x for _g, x in near] + [x for x in db.get('FN') or [] if x not in cands]
        for x in rows:
            i = self.table.rowCount()
            self.table.setRowCount(i + 1)
            vals = [fa(x.get('no') or ''), fa(x.get('date') or ''), ' '.join(filter(None, [x.get('kind'), x.get('category')])),
                    fa('{:,.0f}'.format(BS._fn_amount(x)))]
            for j, v in enumerate(vals):
                self.table.setItem(i, j, QTableWidgetItem(str(v)))
            self._ids.append(x.get('id'))
        root.addWidget(self.table, 1)
        row = QHBoxLayout()
        row.addWidget(button('تطبیق', on_click=self._ok))
        row.addWidget(button('انصراف', 'secondary', self.reject))
        root.addLayout(row)

    def _ok(self):
        i = self.table.currentRow()
        if not (0 <= i < len(self._ids)):
            warn(self, 'یک سند مالی را از فهرست انتخاب کنید.')
            return
        self.fn_id = str(self._ids[i])
        self.accept()


class BankStatementDialog(QDialog):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle('صورتحساب بانک و مغایرت‌گیری')
        fit_dialog(self, 1060, 700)
        root = QVBoxLayout(self)
        box = SectionBox('بارگذاری صورتحساب بانکی (Excel)', 'upload')
        box.body.addWidget(hint('ستون‌های فایل: تاریخ، زمان، شرح، مبلغ، بستانکار، بدهکار (نام‌های دیگر مثل واریز/برداشت هم پذیرفته می‌شود). '
                                'پس از ورود، هر ردیف قابل ویرایش است؛ برای واریز بدون شرح، شرح و سرفصل درآمد را مشخص و سپس مغایرت‌گیری کنید.'))
        row = QHBoxLayout()
        row.addWidget(button('دریافت فایل نمونه (Excel)', 'secondary', self.sample, 'download'))
        row.addWidget(button('بارگذاری فایل صورتحساب', on_click=self.import_file))
        row.addWidget(button('افزودن ردیف دستی', 'secondary', self.add_row))
        row.addStretch(1)
        box.body.addLayout(row)
        root.addWidget(box)

        box2 = SectionBox('مغایرت‌گیری با اسناد مالی', 'check')
        row = QHBoxLayout()
        self.acc_filter = QComboBox()
        self.acc_filter.addItem('همه حساب‌ها', '')
        for a in _accounts(self.ctx.repo.db):
            self.acc_filter.addItem(a, a)
        self.acc_filter.currentIndexChanged.connect(self.fill)
        self.st_filter = QComboBox()
        self.st_filter.addItem('همه وضعیت‌ها', '')
        for s in BS.STATUSES:
            self.st_filter.addItem(s, s)
        self.st_filter.currentIndexChanged.connect(self.fill)
        row.addWidget(self.acc_filter, 1)
        row.addWidget(self.st_filter)
        row.addWidget(button('تطبیق خودکار', 'secondary', self.auto_match, 'check'))
        row.addWidget(button('تطبیق دستی', 'secondary', self.manual_match))
        row.addWidget(button('قطع تطبیق', 'secondary', self.unmatch_row))
        row.addWidget(button('تبدیل مغایرت به سند مالی', on_click=self.convert_row))
        box2.body.addLayout(row)
        self.summary = QLabel('')
        self.summary.setObjectName('hint')
        box2.body.addWidget(self.summary)
        root.addWidget(box2)

        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(['تاریخ', 'زمان', 'شرح', 'بستانکار', 'بدهکار', 'سرفصل', 'وضعیت تطبیق', 'حساب'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.itemDoubleClicked.connect(lambda _it: self.edit_row())
        root.addWidget(self.table, 1)
        brow = QHBoxLayout()
        brow.addWidget(button('ویرایش ردیف انتخاب‌شده', 'secondary', self.edit_row, 'edit'))
        brow.addWidget(button('حذف ردیف', 'danger', self.del_row, 'trash'))
        brow.addWidget(button('خروجی Excel', 'secondary', self.export_xlsx, 'download'))
        brow.addStretch(1)
        root.addLayout(brow)
        self._ids = []
        self.fill()

    # ---------------------------------------------------------------- داده
    def _rows(self):
        db = self.ctx.repo.db
        acc, st = self.acc_filter.currentData(), self.st_filter.currentData()
        out = []
        for r in reversed(db.get('BS') or []):
            if acc and str(r.get('account') or '') != str(acc):
                continue
            if st and str(r.get('status') or '') != st:
                continue
            out.append(r)
        return out

    def fill(self, *_):
        self.ctx.repo.pull()
        rows = self._rows()
        t = BS.totals(rows)
        self.summary.setText('جمع بستانکار: %s ریال · جمع بدهکار: %s ریال · خالص: %s ریال · تعداد: %s · تطبیق‌شده: %s · مغایرت: %s'
                             % (BS.amount_txt(t['credit']), BS.amount_txt(t['debit']), BS.amount_txt(t['net']),
                                fa(t['count']), fa(t['matched']), fa(t['unmatched'])))
        self.table.setRowCount(len(rows))
        self._ids = []
        for i, r in enumerate(rows):
            fn = next((x for x in self.ctx.repo.db.get('FN') or [] if str(x.get('id')) == str(r.get('match_id'))), None)
            status = str(r.get('status') or '')
            if fn:
                status = 'تطبیق با سند %s' % fa(fn.get('no') or '')
            elif r.get('status') == 'مغایرت':
                status = 'مغایرت'
            vals = [fa(r.get('date') or ''), fa(r.get('time') or ''), str(r.get('desc') or ''),
                    BS.amount_txt(r.get('credit')) if r.get('credit') else '', BS.amount_txt(r.get('debit')) if r.get('debit') else '',
                    str(r.get('category') or ''), status, str(r.get('account') or '')]
            self._ids.append(r.get('id'))
            for j, v in enumerate(vals):
                self.table.setItem(i, j, QTableWidgetItem(str(v)))

    def _selected(self):
        i = self.table.currentRow()
        if not (0 <= i < len(self._ids)):
            warn(self, 'ابتدا یک ردیف را از فهرست انتخاب کنید.')
            return None
        return next((x for x in self.ctx.repo.db.get('BS') or [] if str(x.get('id')) == str(self._ids[i])), None)

    # ---------------------------------------------------------------- عملیات
    def sample(self):
        rows = [['تاریخ', 'زمان', 'شرح', 'مبلغ', 'بستانکار', 'بدهکار'],
                [today(), '10:25', 'واریز عوارض ساخت‌وساز پلاک ۱۲', '150,000,000', '150,000,000', ''],
                [today(), '14:02', 'برداشت بابت خرید ملزومات', '4,500,000', '', '4,500,000']]
        save_bytes(self, build_xlsx([('صورتحساب بانک', rows[0], rows[1:])]),
                   'نمونه-صورتحساب-بانک.xlsx', 'Excel (*.xlsx)')

    def import_file(self):
        path = pick_open(self, 'انتخاب فایل Excel صورتحساب بانک', 'Excel/CSV (*.xlsx *.csv)')
        if not path:
            return
        try:
            with open(path, 'rb') as f:
                matrix = parse_table(f.read())
        except (ValueError, OSError) as e:
            warn(self, str(e))
            return
        acc = self.acc_filter.currentData() or ''
        rows, msgs = BS.from_matrix(matrix, account=acc)
        if not rows:
            warn(self, 'ردیف معتبری در فایل پیدا نشد.\n' + '\n'.join(msgs))
            return
        db = self.ctx.repo.db
        for rec in rows:
            r = BS.make(account=rec['account'], date=rec['date'], time=rec['time'], desc=rec['desc'],
                        credit=rec['credit'], debit=rec['debit'], category=rec['category'], ref=rec.get('ref'))
            r['status'] = 'مغایرت'
            r['by'] = self.ctx.repo.user.get('name', '')
            db.setdefault('BS', []).append(r)
        self.ctx.repo.save()
        self.fill()
        info_txt = '%s ردیف وارد شد.' % fa(len(rows))
        if msgs:
            info_txt += '\n' + '\n'.join(msgs[:6])
        from .helpers import info
        info(self, info_txt)

    def add_row(self):
        d = RowDialog(self.ctx.repo.db, {'date': today()})
        if d.exec():
            db = self.ctx.repo.db
            r = BS.make(account=d.work.get('account'), date=d.work.get('date'), time=d.work.get('time'),
                        desc=d.work.get('desc'), credit=d.work.get('credit'), debit=d.work.get('debit'),
                        category=d.work.get('category'), note=d.work.get('note'))
            r['status'] = 'مغایرت'
            r['by'] = self.ctx.repo.user.get('name', '')
            db.setdefault('BS', []).append(r)
            self.ctx.repo.save()
            self.fill()

    def edit_row(self):
        rec = self._selected()
        if rec is None:
            return
        d = RowDialog(self.ctx.repo.db, rec, self)
        if d.exec():
            rec.update(date=d.work.get('date'), time=d.work.get('time'), desc=d.work.get('desc'),
                       credit=d.work.get('credit'), debit=d.work.get('debit'),
                       category=d.work.get('category'), note=d.work.get('note'), account=d.work.get('account'))
            self.ctx.repo.save()
            self.fill()

    def del_row(self):
        rec = self._selected()
        if rec is None:
            return
        if not confirm(self, 'این ردیف حذف شود؟'):
            return
        db = self.ctx.repo.db
        db['BS'] = [x for x in db.get('BS') or [] if x is not rec and str(x.get('id')) != str(rec.get('id'))]
        self.ctx.repo.save()
        self.fill()

    def auto_match(self):
        self.ctx.repo.pull()
        rows = self._rows()
        n = BS.auto_match(self.ctx.repo.db, rows)
        if n:
            self.ctx.repo.save()
        self.fill()
        from .helpers import info
        info(self, '%s ردیف با اسناد مالی تطبیق داده شد.' % fa(n) if n else 'تطبیق خودکاری انجام نشد؛ مبلغ‌ها یا تاریخ‌ها با اسناد مالی هم‌خوانی ندارند.')

    def manual_match(self):
        rec = self._selected()
        if rec is None:
            return
        if rec.get('status') == 'تطبیق شده':
            warn(self, 'این ردیف قبلاً تطبیق داده شده است؛ ابتدا «قطع تطبیق» را بزنید.')
            return
        d = MatchDialog(self.ctx.repo.db, rec, self)
        if d.exec():
            try:
                BS.match_with(self.ctx.repo.db, rec, d.fn_id)
            except ValueError as e:
                warn(self, str(e))
                return
            rec['status'] = 'تطبیق شده'
            self.ctx.repo.save()
            self.fill()

    def unmatch_row(self):
        rec = self._selected()
        if rec is None:
            return
        BS.unmatch(rec)
        rec['status'] = 'مغایرت'
        self.ctx.repo.save()
        self.fill()

    def convert_row(self):
        rec = self._selected()
        if rec is None:
            return
        if rec.get('status') == 'تطبیق شده':
            warn(self, 'این ردیف تطبیق داده شده است. برای تبدیل، ابتدا تطبیق را قطع کنید.')
            return
        if not str(rec.get('desc') or '').strip():
            warn(self, 'ابتدا شرح ردیف را با «ویرایش ردیف» مشخص کنید (مبلغ بدون شرح قابل تبدیل به سند نیست).')
            return
        try:
            r = BS.convert_to_fn(self.ctx.repo.db, rec, self.ctx.repo.user)
        except ValueError as e:
            warn(self, str(e))
            return
        self.ctx.repo.save()
        self.fill()
        from .helpers import info
        info(self, 'سند مالی %s ساخته و تطبیق داده شد.' % fa(r.get('no') or ''))

    def export_xlsx(self):
        rows = self._rows()
        heads = ['تاریخ', 'زمان', 'شرح', 'بستانکار', 'بدهکار', 'سرفصل', 'وضعیت تطبیق', 'حساب']
        body = []
        for r in rows:
            body.append([fa(r.get('date') or ''), fa(r.get('time') or ''), r.get('desc') or '',
                         float(r.get('credit') or 0), float(r.get('debit') or 0),
                         r.get('category') or '', r.get('status') or '', r.get('account') or ''])
        t = BS.totals(rows)
        body.append(['جمع', '', '', t['credit'], t['debit'], '', ''])
        save_bytes(self, build_xlsx([('صورتحساب بانک', heads, body,
                                      ['خالص (بستانکار − بدهکار): %s ریال' % BS.amount_txt(t['net'])])]),
                   'صورتحساب-بانک-%s.xlsx' % today().replace('/', '-'), 'Excel (*.xlsx)')
