# -*- coding: utf-8 -*-
"""بخش بودجه دهیاری (نسخه ۷٫۶): همه‌ی کارهای بودجه از تنظیمات به این بخش منتقل شده است.

سربرگ‌ها:
  * سرفصل‌ها و مبالغ — درخت سرفصل کل/تفضیلی مطابق بخشنامه بودجه ۱۴۰۵ + مبلغ مصوب هر سرفصل
  * قوانین بخشنامه — قوانین کلیدی بخشنامه بودجه سال ۱۴۰۵ + کنترل خودکار بودجه‌ی جاری
  * پیش‌بینی سال آتی — ضرایب رشد (پرسنلی ۳۰٪، جاری، درآمد) برای «گزارش‌ها ← پیش‌بینی بودجه سال آتی»
"""
from ..domain import budget as BG
from ..domain.textutil import en, fa, fmt, num
from .helpers import button, confirm, hint, info, warn
from .qt import (QAbstractItemView, QBrush, QColor, QComboBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QTabWidget, QTableWidget, QTableWidgetItem,
                 QVBoxLayout, QWidget, Qt)
from .widgets import FlowGrid, MoneyEdit, SectionBox


class BudgetEditor(SectionBox):
    """ویرایش درختی سرفصل‌های بودجه با کدینگ رسمی سامانه بودجه (نسخه ۷٫۸ — ماده ۱۹):
    * کاربر فقط مبلغ سرفصل‌های تفضیلیِ آخر (برگ) را وارد می‌کند؛ پیش‌فرض همه صفر است.
    * ستون «جمع خودکار» برای هر سرفصل کل/بالاتر = جمع مبالغ زیرمجموعه‌ی آن (غیرقابل ویرایش).
    * ورود از Excel و خروجی Excel با همان ساختار (کد، عنوان، نوع، مبلغ).
    * ذخیره با دکمه «ذخیره» و همچنین خودکار هنگام ترک بخش بودجه."""

    def __init__(self, ctx, parent=None):
        super().__init__('سرفصل‌های بودجه دهیاری (کدینگ رسمی سامانه بودجه — سرفصل کل و تفضیلی)', 'list', parent=parent)
        self.ctx = ctx
        self.body.addWidget(hint('ساختار پیش‌فرض، کدینگ رسمی سامانه بودجه سازمان شهرداری‌ها و دهیاری‌های کشور است '
                                 '(درآمدها ۱۰۰۰۰، هزینه‌های جاری ۱۰۰۰۰۰، تملک دارایی‌های سرمایه‌ای ۲۰۰۰۰۰ و ...؛ '
                                 'مثل ۱۰۰۰۰ درآمدها ← ۱۱۰۰۰ درآمدهای ناشی از عوارض عمومی ← ۱۱۱۰۰ مالیات بر ارزش افزوده ← '
                                 '۱۱۱۱۰ عوارض بر کالا و خدمات و ۱۱۱۲۰ عوارض آلایندگی). '
                                 'مبلغ را فقط در سرفصل تفضیلیِ آخر وارد کنید؛ مبالغ سطوح بالاتر خودکار جمع می‌شوند.'))
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(['کد', 'عنوان سرفصل', 'نوع', 'مبلغ مصوب تفضیلی (ریال)', 'جمع خودکار زیرمجموعه',
                                              'اجراشده امسال (اسناد و فیش‌ها)', 'توضیح'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 90)
        self.table.setColumnWidth(2, 80)
        self.table.setMinimumHeight(420)
        self.body.addWidget(self.table, 1)
        # خلاصه‌ی اجرای بودجه (نسخه ۸٫۲ — محوریت بودجه): مصوب / اجراشده / مانده در یک نگاه
        self.summary = QLabel('')
        self.summary.setObjectName('hint')
        self.summary.setWordWrap(True)
        self.body.addWidget(self.summary)
        row = QHBoxLayout()
        row.addWidget(button('ذخیره', on_click=lambda: self.save()))
        row.addWidget(button('+ سرفصل جدید', 'secondary', self.add))
        row.addWidget(button('ویرایش سرفصل انتخاب‌شده', 'secondary', self.edit_item, 'edit'))
        row.addWidget(button('حذف سرفصل انتخاب‌شده', 'danger', self.remove))
        row.addWidget(button('ورود از Excel', 'secondary', self.import_xlsx, 'upload'))
        row.addWidget(button('خروجی Excel', 'secondary', self.export_xlsx, 'download'))
        row.addWidget(button('بازنشانی به کدینگ رسمی', 'secondary', self.reset_default, 'refresh'))
        row.addStretch(1)
        self.body.addLayout(row)
        self.load()

    # -------------------------------------------------- پنجره‌ی مستقل تعریف/ویرایش سرفصل (بخش ۷–۲)
    def _selected_record(self):
        r = self.table.currentRow()
        if r < 0:
            warn(self, 'ابتدا یک سرفصل را از فهرست انتخاب کنید.')
            return None
        c0 = self.table.item(r, 0)
        rid = str(c0.data(Qt.ItemDataRole.UserRole) or '') if c0 else ''
        rec = BG.by_id(self.ctx.repo.db, rid)
        if rec is None:
            code = en(c0.text() if c0 else '').strip()
            rec = BG.by_code(self.ctx.repo.db, code)
        return rec

    def add(self):
        repo = self.ctx.repo
        repo.pull()
        from .budget_item_dialog import BudgetItemDialog
        d = BudgetItemDialog(repo.db, None, self)
        if d.exec():
            items = BG.items(repo.db)
            items.append(d.record())
            BG.save_items(repo.db, items)
            repo.save()
            self.load()
            info(self, 'سرفصل تازه ذخیره شد.')

    def edit_item(self):
        repo = self.ctx.repo
        repo.pull()
        rec = self._selected_record()
        if rec is None:
            return
        from .budget_item_dialog import BudgetItemDialog
        d = BudgetItemDialog(repo.db, rec, self)
        if d.exec():
            items = [x if str(x.get('id')) == str(rec.get('id')) else x for x in BG.items(repo.db)]
            for i, x in enumerate(items):
                if str(x.get('id')) == str(rec.get('id')):
                    items[i] = d.record(rec)
                    break
            BG.save_items(repo.db, items)
            repo.save()
            self.load()
            info(self, 'سرفصل ویرایش شد.')

    # -------------------------------------------------- نمایش
    def load(self):
        repo = self.ctx.repo
        repo.pull()
        items = BG.ordered_rows(repo.db)
        roll = BG.rollup_amounts(repo.db)
        # ماده ۹ اصلاحات ۸٫۰: مبلغ اجراشده‌ی هر سرفصل از اسناد مالی و فیش‌های حقوق (خودکار)
        try:
            actuals = BG.actuals_by_code(repo.db)
        except Exception:
            actuals = {}
        self.table.setRowCount(len(items))
        for i, it in enumerate(items):
            code = str(it.get('code') or '')
            leaf = BG.is_leaf(repo.db, it)
            depth = 0
            c = en(code).strip()
            # عمق = تعداد صفرهای انتهایی کمتر از سرفصل کل (فقط برای تورفتگی نمایشی)
            depth = max(0, len(c.rstrip('0')) - 1)
            c0 = QTableWidgetItem(fa(code))
            c0.setData(Qt.ItemDataRole.UserRole, str(it.get('id') or ''))
            c0.setData(Qt.ItemDataRole.UserRole + 1, leaf)
            self.table.setItem(i, 0, c0)
            title = QTableWidgetItem(('  ' * depth) + ('▪ ' if not leaf else '· ') + str(it.get('title') or ''))
            self.table.setItem(i, 1, title)
            # بخش ۷–۱ سند الزامات: فیلد «نوع» در فهرست غیرقابل تغییر است (چرخ ماوس مقدار را عوض نمی‌کند)؛
            # تغییر نوع فقط از پنجره‌ی مستقل ویرایش سرفصل انجام می‌شود.
            kind_it = QTableWidgetItem(str(it.get('kind') or BG.EXPENSE))
            kind_it.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            kind_it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(i, 2, kind_it)
            # ماده ۱۱ اصلاحات ۷٫۹: مبالغ با جداسازی هزارگان نمایش و ورود می‌شوند (قاعده کلی مبالغ)
            amt = MoneyEdit(MoneyEdit.digits_fmt(it.get('amount')))
            if not leaf:
                amt.setReadOnly(True)
                amt.setPlaceholderText('— جمع خودکار —')
                amt.setToolTip('مبلغ فقط در سرفصل تفضیلیِ آخر (برگ) وارد می‌شود؛ این سرفصل خودکار جمع می‌شود.')
            else:
                amt.textChanged.connect(lambda *_: self._live_rollup())
            self.table.setCellWidget(i, 3, amt)
            total = roll.get(code, 0.0)
            tw = QTableWidgetItem(fmt(total) if total else ('—' if not leaf else '۰'))
            tw.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            f_ = tw.font()
            f_.setBold(bool(total) and not leaf)
            tw.setFont(f_)
            self.table.setItem(i, 4, tw)
            aw = QTableWidgetItem(fmt(actuals.get(code, 0.0)) if actuals.get(code) else '—')
            aw.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            aw.setForeground(QBrush(QColor('#1a7d43')))
            aw.setToolTip('جمع اسناد مالی و فیش‌های حقوق ثبت‌شده‌ی امسال برای این کد سرفصل (خودکار — ماده ۹)')
            self.table.setItem(i, 5, aw)
            self.table.setItem(i, 6, QTableWidgetItem(it.get('note') or ''))
            if not leaf:
                for col in (0, 1):
                    it_ = self.table.item(i, col)
                    if it_:
                        f2_ = it_.font()
                        f2_.setBold(True)
                        it_.setFont(f2_)
        self._fill_summary(roll, actuals)

    def _fill_summary(self, roll, actuals):
        """خلاصه‌ی بودجه‌محور: مصوب، اجراشده، مانده و درصد مصرف — فقط سرفصل‌های تفضیلی (برگ) تا دوبار شمرده نشود."""
        repo = self.ctx.repo
        inc_b = inc_a = exp_b = exp_a = 0.0
        for it in BG.items(repo.db):
            if not BG.is_leaf(repo.db, it):
                continue
            code = str(it.get('code') or '')
            kind = str(it.get('kind') or BG.EXPENSE)
            total = roll.get(code, 0.0)
            act = actuals.get(code, 0.0)
            if kind == BG.INCOME:
                inc_b += total
                inc_a += act
            else:
                exp_b += total
                exp_a += act
        pct = ('٪' + str(int(round(exp_a / exp_b * 100))) if exp_b else '—')
        self.summary.setText('═══ خلاصه اجرای بودجه (نسخه ۸٫۲) ═══\n'
                             'درآمد — مصوب: %s ریال · محقق‌شده: %s ریال · مانده: %s ریال\n'
                             'هزینه — مصوب: %s ریال · اجراشده: %s ریال · مانده اعتبار: %s ریال · درصد مصرف: %s\n'
                             'هر سند مالی، خرید و گردش تنخواه باید سرفصل بودجه داشته باشد؛ سرفصل‌ها در فرم‌ها هوشمندانه پیشنهاد می‌شوند.'
                             % (fmt(inc_b), fmt(inc_a), fmt(inc_b - inc_a),
                                fmt(exp_b), fmt(exp_a), fmt(exp_b - exp_a), pct))

    def _read_rows(self):
        out = []
        import time
        for i in range(self.table.rowCount()):
            code_it = self.table.item(i, 0)
            code = en(code_it.text() if code_it else '').strip()
            old_id = str(code_it.data(Qt.ItemDataRole.UserRole) or '') if code_it else ''
            title_it = self.table.item(i, 1)
            title = en(title_it.text() if title_it else '').replace('▪ ', '').replace('· ', '').strip()
            kind_it = self.table.item(i, 2)
            kind = kind_it.text() if kind_it else BG.EXPENSE
            amt_w = self.table.cellWidget(i, 3)
            amt = num(amt_w.value() if amt_w else '')
            note_it = self.table.item(i, 6)
            note = note_it.text() if note_it else ''
            if not title.strip() or not code:
                continue
            out.append({'id': old_id or int(time.time() * 1000 + i), 'code': en(code), 'title': title.strip(),
                        'kind': kind, 'amount': amt, 'note': note, 'parent': BG.parent_of(code)})
        return out

    def _live_rollup(self):
        """به‌روزرسانی زنده‌ی ستون «جمع خودکار زیرمجموعه» با تغییر مبالغ برگ‌ها (ماده ۱۹)."""
        try:
            rows = self._read_rows()
            roll = BG.rollup_amounts({'cfg': {'budget_items': rows}})
        except Exception:
            return
        for i in range(self.table.rowCount()):
            code_it = self.table.item(i, 0)
            code = en(code_it.text() if code_it else '').strip()
            leaf = code_it.data(Qt.ItemDataRole.UserRole + 1) if code_it else True
            total = roll.get(code, 0.0)
            tw = self.table.item(i, 4)
            if tw is not None:
                tw.setText(fmt(total) if total else ('—' if not leaf else '۰'))

    # -------------------------------------------------- ذخیره
    def save(self, silent=False):
        repo = self.ctx.repo
        repo.pull()
        rows = self._read_rows()
        BG.save_items(repo.db, rows)
        repo.save()
        self.load()
        if not silent:
            info(self, 'سرفصل‌های بودجه ذخیره شد (%s سرفصل).' % fa(len(rows)))

    def flush_save(self):
        """ذخیره‌ی بی‌صدا هنگام ترک بخش بودجه — مبالغ فراموش نمی‌شوند (ماده ۱۹)."""
        try:
            self.save(silent=True)
        except Exception:
            pass

    def remove(self):
        """بخش ۷–۳ سند الزامات: سرفصل دارای ارتباط مالی/عملیاتی یا زیرمجموعه بدون کنترل وابستگی حذف نمی‌شود."""
        repo = self.ctx.repo
        repo.pull()
        rec = self._selected_record()
        if rec is None:
            return
        code = str(rec.get('code') or '')
        kids = BG.children_count(repo.db, code)
        if kids:
            warn(self, 'این سرفصل %s زیرمجموعه دارد؛ ابتدا زیرمجموعه‌ها را حذف یا جابه‌جا کنید.' % fa(kids))
            return
        used = BG.usage_count(repo.db, code)
        if used:
            warn(self, 'حذف ممکن نیست: این سرفصل با %s سند/گردش/برنامه مرتبط است (اسناد مالی، تنخواه، برنامه‌ها یا پروژه‌ها).\n'
                       'برای حفظ اطلاعات مالی، سرفصل باقی می‌ماند؛ مبلغ آن را می‌توانید صفر کنید.' % fa(used))
            return
        if not confirm(self, 'سرفصل «%s %s» حذف شود؟' % (code, rec.get('title') or ''), 'حذف', 'انصراف'):
            return
        items = [x for x in BG.items(repo.db) if str(x.get('id')) != str(rec.get('id'))]
        BG.save_items(repo.db, items)
        repo.save()
        self.load()

    def reset_default(self):
        if not confirm(self, 'همه‌ی سرفصل‌ها با کدینگ رسمی سامانه بودجه جایگزین شود؟\n'
                             'مبالغ سرفصل‌های هم‌کد/هم‌عنوان حفظ می‌شوند؛ نسخه‌ی قبلی هم در بایگانی تنظیمات می‌ماند.', 'بازنشانی', 'انصراف'):
            return
        repo = self.ctx.repo
        repo.pull()
        BG.reset_to_default(repo.db)
        repo.save()
        self.load()
        info(self, 'سرفصل‌ها به کدینگ رسمی سامانه بودجه بازنشانی شد (%s سرفصل).' % fa(len(BG.items(repo.db))))

    # -------------------------------------------------- Excel (ماده ۱۹)
    def export_xlsx(self):
        from .helpers import save_bytes
        from ..services.xlsx_export import build_xlsx
        rows = self._read_rows()
        roll = BG.rollup_amounts({'cfg': {'budget_items': rows}})
        data = [[fa(x['code']), x['title'], x['kind'], num(x['amount']) or '', roll.get(x['code'], 0.0) or '', x['note']] for x in rows]
        save_bytes(self, build_xlsx([('سرفصل‌های بودجه', BG.XLSX_HEADS + ['جمع خودکار زیرمجموعه'], data)]),
                   'سرفصل‌های-بودجه.xlsx', 'Excel (*.xlsx)')

    def import_xlsx(self):
        from .helpers import pick_open, info as _info
        path = pick_open(self, 'انتخاب فایل Excel سرفصل‌های بودجه', 'Excel (*.xlsx *.xlsm)')
        if not path:
            return
        try:
            import openpyxl
            wb = openpyxl.load_workbook(path, data_only=True)
            ws = wb.active
            rows = [list(r) for r in ws.iter_rows(values_only=True) if any(v is not None for v in r)]
        except Exception as e:  # noqa: BLE001
            warn(self, 'خواندن فایل ناموفق بود: %s' % e)
            return
        if rows and any(str(v or '').strip() in ('کد', 'کد سرفصل') for v in rows[0]):
            rows = rows[1:]      # سرستون‌ها حذف می‌شوند
        repo = self.ctx.repo
        repo.pull()
        try:
            items, n = BG.import_rows(rows)
        except ValueError as e:
            warn(self, str(e))
            return
        if not confirm(self, '%s سرفصل از فایل خوانده شد؛ جایگزین سرفصل‌های فعلی شود؟' % fa(n), 'ورود از Excel', 'انصراف'):
            return
        BG.save_items(repo.db, items)
        repo.db.setdefault('cfg', {})['budget_ver'] = BG.BUDGET_VER
        repo.save()
        self.load()
        _info(self, 'ورود از Excel انجام شد (%s سرفصل).' % fa(len(items)))


class RulesBox(SectionBox):
    """قوانین کلیدی بخشنامه بودجه سال ۱۴۰۵ + کنترل خودکار بودجه‌ی مصوب جاری."""

    def __init__(self, ctx, parent=None):
        super().__init__('قوانین بخشنامه بودجه سال ۱۴۰۵ دهیاری‌ها', 'check', parent=parent)
        self.ctx = ctx
        self.body.addWidget(hint('این قوانین از بخشنامه بودجه سال ۱۴۰۵ دهیاری‌های کشور (معاونت توسعه مدیریت و منابع، '
                                 'آبان ۱۴۰۴) استخراج شده‌اند. هنگام تنظیم بودجه و ثبت اسناد مالی به آن‌ها توجه کنید؛ '
                                 '«بررسی خودکار» پایین همین کادر، وضعیت فعلی بودجه‌ی شما را با قوانین مقایسه می‌کند.'))
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(['مستند قانون', 'متن قانون'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 220)
        self.table.setMinimumHeight(300)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.body.addWidget(self.table, 1)
        self.checks = QLabel('')
        self.checks.setWordWrap(True)
        self.checks.setObjectName('hint')
        self.body.addWidget(self.checks)
        row = QHBoxLayout()
        row.addWidget(button('بررسی خودکار بودجه با قوانین', 'secondary', self.run_check, 'check'))
        row.addStretch(1)
        self.body.addLayout(row)
        self.load()
        self.run_check()

    def load(self):
        self.table.setRowCount(len(BG.RULES))
        for i, (src, text) in enumerate(BG.RULES):
            self.table.setItem(i, 0, QTableWidgetItem(fa(src)))
            self.table.setItem(i, 1, QTableWidgetItem(fa(text)))

    def run_check(self):
        try:
            warns = BG.check_budget(self.ctx.repo.db)
        except Exception:  # noqa: BLE001
            warns = []
        if warns:
            self.checks.setStyleSheet('color:#a03020;')
            self.checks.setText('نتیجه‌ی کنترل خودکار:\n· ' + '\n· '.join(fa(w) for w in warns))
        else:
            self.checks.setStyleSheet('color:#1a7d43;')
            self.checks.setText('نتیجه‌ی کنترل خودکار: مشکلی بر اساس قوانین بخشنامه دیده نشد.')


class ForecastBox(SectionBox):
    """پیش‌بینی بودجه سال آتی — فعال و کامل (ماده ۶): ضرایب رشد + جدول پیش‌بینی زنده + چاپ و Excel.
    هزینه‌ی پرسنلی از فیش‌ها، سایر هزینه‌های جاری از اسناد مالی امسال، برنامه‌های شورا و درآمدها."""

    def __init__(self, ctx, parent=None):
        super().__init__('پیش‌بینی بودجه سال آتی — ضرایب رشد و جدول پیش‌بینی', 'chart', parent=parent)
        self.ctx = ctx
        self.body.addWidget(hint('ماده ۵ اصلاحات ۸٫۰: پیش‌بینی برای «همه‌ی سرفصل‌های بودجه» اعمال می‌شود — هر سرفصل تفضیلیِ آخر '
                                 '(برگ) یک سطر دارد. مبنای هر سرفصل = هزینه/درآمد واقعی ثبت‌شده‌ی امسال همان کد (اسناد مالی و فیش‌ها)؛ '
                                 'سرفصل بی‌هزینه، مبلغ مصوب خودش را با رشد به سال آتی می‌برد؛ برنامه‌های شورا هم روی کد خودشان اضافه می‌شود. '
                                 'ضرایب را ذخیره کنید و جدول پایین به‌روز می‌شود.'))
        g = FlowGrid()
        self.personnel = MoneyEdit()
        self.current = MoneyEdit()
        self.income = MoneyEdit()
        g.add_field('رشد هزینه پرسنلی (درصد؛ مثلاً ۳۰)', self.personnel, 200)
        g.add_field('رشد سایر هزینه‌های جاری (درصد)', self.current, 200)
        g.add_field('رشد درآمدها (درصد)', self.income, 160)
        self.body.addWidget(g)
        row = QHBoxLayout()
        row.addWidget(button('ذخیره ضرایب و نمایش پیش‌بینی', 'secondary', self.save, 'refresh'))
        row.addWidget(button('چاپ / PDF پیش‌بینی', 'secondary', self.print_forecast, 'printer'))
        row.addWidget(button('خروجی Excel', 'secondary', self.to_xlsx, 'download'))
        row.addStretch(1)
        self.body.addLayout(row)
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(['سرفصل / شرح', 'سال جاری (ریال)', 'پیشنهاد سال آتی (ریال)'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumHeight(300)
        self.body.addWidget(self.table, 1)
        self.note = QLabel('')
        self.note.setObjectName('hint')
        self.note.setWordWrap(True)
        self.body.addWidget(self.note)
        self.load()

    def load(self):
        p = BG.forecast_cfg(self.ctx.repo.db)
        self.personnel.setValue(fa(p['personnel_pct']))
        self.current.setValue(fa(p['current_pct']))
        self.income.setValue(fa(p['income_pct']))
        self._fill_table()

    def _forecast(self):
        from ..domain.jalali import today as _today
        y = _today()[:4]
        try:
            return BG.forecast(self.ctx.repo.db, y)
        except Exception:
            return BG.forecast(self.ctx.repo.db)

    def _fill_table(self, f=None):
        from ..domain.textutil import fmt
        f = f or self._forecast()
        rows = [[t, fmt(b) if b else '—', fmt(p)] for _c, t, b, p in f['rows']]
        rows.append(['جمع هزینه‌ها', fmt(f['total_base']), fmt(f['total_prop'])])
        rows.append(['درآمدهای پیش‌بینی‌شده', fmt(f['income_base']) if f['income_base'] else '—', fmt(f['income_prop'])])
        rows.append(['مانده (درآمد − هزینه)', '—', fmt(f['balance'])])
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, v in enumerate(r):
                it = QTableWidgetItem(str(v))
                if i >= len(rows) - 3:
                    f_ = it.font()
                    f_.setBold(True)
                    it.setFont(f_)
                self.table.setItem(i, j, it)
        self.note.setText('پیش‌بینی برای سال %s بر مبنای واقعی سال %s · تعداد پرسنل فعال: %s نفر'
                          % (fa(f['year']), fa(f['base_year']), fa(f['personnel_count'])))

    def save(self):
        try:
            data = {'personnel_pct': num(en(self.personnel.value())), 'current_pct': num(en(self.current.value())),
                    'income_pct': num(en(self.income.value()))}
        except ValueError:
            warn(self, 'ضرایب باید عدد باشند.')
            return
        repo = self.ctx.repo
        repo.pull()
        BG.save_forecast_cfg(repo.db, data)
        repo.save()
        self._fill_table()
        info(self, 'ضرایب پیش‌بینی بودجه ذخیره شد و جدول پیش‌بینی به‌روز شد.')

    def print_forecast(self):
        from . import pdf_output
        from .reports_page import _forecast_html
        f = self._forecast()
        notes = ['پیش‌بینی برای سال %s بر مبنای واقعی سال %s · تعداد پرسنل فعال: %s نفر' %
                 (fa(f['year']), fa(f['base_year']), fa(f['personnel_count']))]
        html = _forecast_html(f, notes, db=self.ctx.repo.db)
        pdf_output.preview_or_pdf(self, html, name='پیش‌بینی-بودجه')

    def to_xlsx(self):
        from ..domain.textutil import fmt
        from ..services.xlsx_export import build_xlsx
        from .helpers import save_bytes
        from ..domain.jalali import today
        f = self._forecast()
        heads = ['سرفصل / شرح', 'هزینه سال جاری (ریال)', 'پیشنهاد سال آتی (ریال)']
        rows = [[t, fmt(b) if b else '', fmt(p)] for _c, t, b, p in f['rows']]
        rows.append(['جمع هزینه‌ها', fmt(f['total_base']), fmt(f['total_prop'])])
        rows.append(['درآمدهای پیش‌بینی‌شده', fmt(f['income_base']) if f['income_base'] else '', fmt(f['income_prop'])])
        rows.append(['مانده پیش‌بینی‌شده', '', fmt(f['balance'])])
        data = build_xlsx([('پیش‌بینی بودجه سال %s' % fa(f['year']), heads, rows)])
        save_bytes(self, data, 'پیش‌بینی-بودجه-%s.xlsx' % f['year'], 'Excel (*.xlsx)')


class BudgetPage(QWidget):
    """بخش بودجه — داخل گروه «مالی و عمرانی»."""

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        root = QVBoxLayout(self)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)
        self.editor = BudgetEditor(ctx)
        self.rules = RulesBox(ctx)
        self.forecast = ForecastBox(ctx)
        self.tabs.addTab(self.editor, 'سرفصل‌ها و مبالغ مصوب')
        self.tabs.addTab(self.rules, 'قوانین بخشنامه بودجه')
        self.tabs.addTab(self.forecast, 'پیش‌بینی سال آتی')

    def refresh(self):
        self.editor.load()
        self.rules.load()
        self.rules.run_check()
        self.forecast.load()

    def save(self):
        self.editor.save()

    def flush_save(self):
        """ذخیره‌ی خودکار مبالغ بودجه هنگام ترک بخش (ماده ۱۹ — دیگر مبالغ فراموش نمی‌شوند)."""
        self.editor.flush_save()
