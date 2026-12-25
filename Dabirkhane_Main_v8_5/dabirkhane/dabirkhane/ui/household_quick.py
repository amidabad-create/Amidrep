"""بازبینی سریع وضعیت اقتصادی خانوارها: فهرست همه‌ی خانوارها با تغییر وضعیت در همان جدول (پشت سر هم).
نسخه ۷٫۶: ستون «نشانی» برای تفکیک افراد/خانوارهای هم‌نام + درآمد با جداسازی هزارگان."""
from ..domain.schemas import ECON_LEVELS, HOUSING_KINDS
from ..domain.records import link_title
from ..domain.textutil import fa, fmt, num
from .qt import (QAbstractItemView, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QTableWidget, QTableWidgetItem,
                 QVBoxLayout, QWidget, Qt)
from .widgets import SectionBox, FlowGrid, MoneyEdit
from .helpers import button, hint


class HouseholdQuickDialog(QDialog):
    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle('وضعیت اقتصادی خانوارها — بازبینی و ویرایش سریع')
        self.resize(980, 620)
        root = QVBoxLayout(self)
        head = SectionBox('وضعیت اقتصادی خانوارها', 'home')
        head.body.addWidget(hint('برای هر خانوار، وضعیت اقتصادی، درآمد تقریبی و وضعیت حمایت را همین‌جا تغییر دهید؛ '
                                 'تغییرها با دکمه‌ی «ذخیره تغییرها» ثبت می‌شوند. جستجو بر اساس شماره خانوار، نام سرپرست یا نشانی.'))
        self.search = QLineEdit()
        self.search.setPlaceholderText('جستجو (شماره خانوار، نام سرپرست، نشانی...)')
        self.search.textChanged.connect(self.fill)
        head.body.addWidget(self.search)
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(['شماره خانوار', 'سرپرست', 'اعضا', 'نشانی', 'وضعیت اقتصادی', 'درآمد تقریبی ماهانه (ریال)', 'مسکن', 'نیازمند حمایت'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        head.body.addWidget(self.table, 1)
        self.summary = QLabel('')
        self.summary.setObjectName('hint')
        head.body.addWidget(self.summary)
        root.addWidget(head, 1)
        row = QHBoxLayout()
        row.addWidget(button('ذخیره تغییرها', on_click=self._save))
        row.addWidget(button('بستن', 'secondary', self.reject))
        row.addStretch(1)
        root.addLayout(row)
        self.fill()

    def _rows(self):
        db = self.ctx.repo.db
        q = self.search.text().strip()
        out = []
        for r in db.get('HH') or []:
            hay = ' '.join(str(x or '') for x in (r.get('no'), link_title(db, 'H', r.get('head')), r.get('address'), r.get('notes')))
            if q and q not in hay:
                continue
            out.append(r)
        return out

    def fill(self):
        db = self.ctx.repo.db
        rows = self._rows()
        self.table.setRowCount(len(rows))
        stats = {}
        for i, r in enumerate(rows):
            no = QTableWidgetItem(fa(r.get('no') or ''))
            no.setData(Qt.ItemDataRole.UserRole, str(r.get('id')))
            self.table.setItem(i, 0, no)
            self.table.setItem(i, 1, QTableWidgetItem(link_title(db, 'H', r.get('head')) or '—'))
            self.table.setItem(i, 2, QTableWidgetItem(fa(r.get('members') or '')))
            self.table.setItem(i, 3, QTableWidgetItem(str(r.get('address') or '—')))
            econ = QComboBox()
            econ.addItems(ECON_LEVELS)
            econ.setCurrentText(r.get('econ') or ECON_LEVELS[2])
            econ.currentIndexChanged.connect(lambda _=None, row=i: self._color(row))
            self.table.setCellWidget(i, 4, econ)
            inc = MoneyEdit(r.get('income') or '')
            self.table.setCellWidget(i, 5, inc)
            hk = QComboBox()
            hk.addItem('')
            hk.addItems(HOUSING_KINDS)
            hk.setCurrentText(r.get('housing_kind') or '')
            self.table.setCellWidget(i, 6, hk)
            sup = QComboBox()
            sup.addItem('', '')
            sup.addItem('بله', '1')
            sup.setCurrentIndex(1 if str(r.get('support') or '') in ('1', 'True', 'true') else 0)
            self.table.setCellWidget(i, 7, sup)
            self._color(i)
        counts = {}
        for r in db.get('HH') or []:
            counts[r.get('econ') or '—'] = counts.get(r.get('econ') or '—', 0) + 1
        self.summary.setText('تعداد خانوار: %s — ' % fa(len(db.get('HH') or [])) +
                             ' · '.join('%s: %s' % (fa(k), fa(v)) for k, v in counts.items()))

    def _color(self, row):
        w = self.table.cellWidget(row, 3)
        if not w:
            return
        colors = {'خیلی خوب': '#dcfce7', 'خوب': '#e7f3e2', 'متوسط': '#fef9c3', 'ضعیف': '#ffedd5', 'خیلی ضعیف (نیازمند حمایت)': '#fee2e2'}
        w.setStyleSheet('QComboBox{background:%s;}' % colors.get(w.currentText(), '#fff'))

    def _save(self):
        db = self.ctx.repo.db
        changed = 0
        for i in range(self.table.rowCount()):
            it = self.table.item(i, 0)
            if it is None:
                continue
            r = next((x for x in db.get('HH') or [] if str(x.get('id')) == str(it.data(Qt.ItemDataRole.UserRole))), None)
            if not r:
                continue
            econ = self.table.cellWidget(i, 4)
            inc = self.table.cellWidget(i, 5)
            hk = self.table.cellWidget(i, 6)
            sup = self.table.cellWidget(i, 7)
            if econ is None:
                continue
            v_inc = num(inc.value()) if inc else num(r.get('income'))
            v_sup = '1' if sup and sup.currentIndex() == 1 else ''
            if (r.get('econ') != econ.currentText() or num(r.get('income')) != v_inc
                    or r.get('housing_kind') != hk.currentText() or str(r.get('support') or '') != v_sup):
                r['econ'] = econ.currentText()
                r['income'] = str(int(v_inc)) if v_inc else ''
                r['housing_kind'] = hk.currentText()
                r['support'] = v_sup
                changed += 1
        if changed:
            self.ctx.repo.save()
        from .helpers import info
        info(self, '%s خانوار به‌روز شد.' % fa(changed) if changed else 'تغییری ثبت نشده است.')
        self.fill()
