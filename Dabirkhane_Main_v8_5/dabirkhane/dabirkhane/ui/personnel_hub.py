# -*- coding: utf-8 -*-
"""بخش حضور و غیاب هاب پرسنل — نسخه ۸٫۴ (بازطراحی مطابق مشخصات فنی نهایی کاربر):
۱) نمای اصلی فقط یک «کارت/ردیف خلاصه‌ی روز» دارد: تعداد حاضرین + نام‌های تأخیر، غیبت، ماموریت و مرخصی؛
   کلیک روی کارت/ردیف خلاصه = باز شدن مودال ویرایش همان روز (دو مسیر: کارت خلاصه و کارت «حاضران امروز» داشبورد).
۲) مودال ویرایش: دکمه‌ی «همه حاضر» غیبت و تأخیر را ریست و مرخصی/ماموریتِ امروز را از داده‌های
   تأییدشده pre-fill می‌کند؛ جلوی هر پرسنل ۴ چک‌باکس: غیبت، تأخیر (با کادر مدت ساعت:دقیقه)،
   مرخصی و ماموریت (هر دو از داده‌های امروز پیش‌فرض می‌گیرند و «همه حاضر» آن‌ها را حفظ می‌کند).
۳) منطق «امروز»: بازه‌ی مرخصی/ماموریت چندروزه که تاریخ جاری در آن باشد، امروز محسوب می‌شود.
۴) خروجی تحلیل‌شده: برگه تحلیل ماهانه با گروه ستون per پرسنل (کد - نام) و ۵ زیرستون
   (حاضر، غایب، مرخصی، ماموریت، تأخیر)، ردیف‌ها = روزهای ماه و ردیف آخر = جمع — هم Excel و هم PDF.
کاربرگ‌ها در همان بانک db['AT'] ذخیره می‌شوند و داده‌های نسخه‌های قبل دست‌نخورده می‌مانند."""
from ..domain import attendance as ATD
from ..domain import payroll as PAY
from ..domain.dbmodel import find          # رفع NameError در ویرایش/حذف مرخصی (بخش ۱۷ سند الزامات)
from ..domain.jalali import today
from ..domain.textutil import en, fa
from .helpers import button, hint, info, warn
from .jdate import JalaliDateEdit
from .lm_dialog import LMDialog
from .payroll_page import PayrollPage, PersonnelPage
from .qt import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox, QTableWidget, QTableWidgetItem,
                 QTabWidget, QVBoxLayout, QWidget, Qt)
from .widgets import FlowGrid, SectionBox


AT_STATUS = ATD.AT_STATUS
_hm_to_minutes = ATD.hm_to_minutes
_minutes_to_hm = ATD.minutes_to_hm
LEAVE_TYPES = ['استحقاقی', 'استعلاجی', 'بدون حقوق']
MATRIX_COLS = ('present', 'absent', 'leave', 'mission', 'late')
MATRIX_COL_FA = {'present': 'حاضر', 'absent': 'غایب', 'leave': 'مرخصی', 'mission': 'ماموریت', 'late': 'تأخیر'}


def _person_label(p):
    return ' '.join(x for x in (str(p.get('name') or ''), str(p.get('family') or '')) if x.strip()) or 'بدون نام'


class AttendanceTab(QWidget):
    """حضور و غیاب — بازطراحی (بازخورد ۸٫۴):
    نمای اصلی = کارت خلاصه‌ی روز (تعداد حاضرین + نام‌های تأخیر/غیبت/ماموریت/مرخصی)؛
    کلیک روی کارت = مودال ویرایش روز با ۴ چک‌باکس per پرسنل؛ دکمه‌ی «همه حاضر» طبق مشخصات فنی؛
    خروجی تحلیل ماهانه با ساختار گروه ستون per پرسنل — Excel و PDF."""

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        root = QVBoxLayout(self)
        # ---- نمای اصلی: تاریخ + کارت/ردیف خلاصه (کلیک = مودال ویرایش)
        box = SectionBox('نمای خلاصه‌ی حضور و غیاب (کلیک روی کارت خلاصه = باز شدن مودال ویرایش)', 'clipboard')
        g = FlowGrid()
        self.date = JalaliDateEdit(today())
        self.date.editingFinished.connect(self.load_day)
        self.date.committed.connect(self.load_day)
        g.add_field('تاریخ روز', self.date, 170)
        box.body.addWidget(g)
        brow = QHBoxLayout()
        brow.addWidget(button('برو به امروز', 'secondary', self._go_today, 'calendar'))
        brow.addWidget(button('ویرایش این روز (مودال)', 'primary', self.open_day_sheet, 'edit'))
        brow.addWidget(button('همه حاضر و باز کردن مودال', 'secondary', self._all_present_modal, 'users'))
        brow.addWidget(button('برگه تحلیل ماه (Excel و PDF)', 'secondary', self.open_report, 'list'))
        brow.addWidget(button('حذف این روز', 'danger', self._clear_day, 'trash'))
        brow.addStretch(1)
        box.body.addLayout(brow)
        box.body.addWidget(hint('مبنای مرخصی/ماموریت، تاریخ روزِ کادر تاریخ است؛ بازه‌ی چندروزه‌ای که این تاریخ در آن باشد '
                                'امروز محسوب می‌شود و در مودال به‌طور خودکار تیک می‌خورد.'))
        # کارت/ردیف خلاصه (بازخورد: به‌جای ردیف per پرسنل فقط یک ردیف خلاصه)
        self.sum_card = QLabel('')
        self.sum_card.setWordWrap(True)
        self.sum_card.setObjectName('hint')
        self.sum_card.setStyleSheet('QLabel{background:#f2f8ff;border:1px solid #b9d4f0;border-radius:8px;padding:10px;}'
                                    'QLabel:hover{background:#e8f2fe;}')
        self.sum_card.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sum_card.mousePressEvent = lambda ev: self.open_day_sheet()
        box.body.addWidget(self.sum_card)
        root.addWidget(box)
        root.addStretch(1)
        self.load_day()

    # ------------------------------------------------------------ داده
    def _staff(self):
        db = self.ctx.repo.db
        rows = [p for p in db.get('PS') or []
                if not p.get('end_date') and str(p.get('active') or '1') in ('1', 'True', 'true')]
        rows.sort(key=_person_label)
        return rows

    def load_day(self, *_):
        """به‌روزرسانی کارت خلاصه‌ی روز انتخابی از داده‌های ذخیره‌شده + داده‌های تأییدشده‌ی امروز."""
        self.ctx.repo.pull()
        d = str(self.date.value())
        rows = ATD.day_rows(self.ctx.repo.db, d)
        s = ATD.day_summary(self.ctx.repo.db, d)
        self.sum_card.setText(
            '<b>خلاصه‌ی روز %s</b> — برای ویرایش کلیک کنید<br/>'
            '<b>تعداد حاضرین:</b> %s نفر &nbsp;&nbsp;|&nbsp;&nbsp; '
            '<b>تاخیر:</b> %s &nbsp;&nbsp;|&nbsp;&nbsp; <b>غیبت:</b> %s<br/>'
            '<b>ماموریت:</b> %s &nbsp;&nbsp;|&nbsp;&nbsp; <b>مرخصی:</b> %s' % (
                fa(d), fa(len([r for r in rows if str(r.get('status')) in ATD.PRESENT_LIKE])),
                '، '.join(s['late']) or '—', '، '.join(s['absent']) or '—',
                '، '.join(s['mission']) or '—', '، '.join(s['leave']) or '—'))

    def _go_today(self):
        self.date.setText(fa(str(today())))
        self.load_day()

    def open_day_sheet(self, d=None):
        """مودال ویرایش روز — از دو مسیر باز می‌شود: کلیک روی کارت خلاصه و کارت «حاضران امروز» داشبورد."""
        if d:
            self.date.setText(fa(str(d)))
        dlg = DaySheetDialog(self.ctx, str(self.date.value()), parent=self)
        dlg.exec()
        self.load_day()

    def _all_present_modal(self):
        """«همه حاضر» + مودال: غیبت و تأخیر ریست و مرخصی/ماموریت امروز pre-fill می‌شود."""
        dlg = DaySheetDialog(self.ctx, str(self.date.value()), parent=self, all_present=True)
        dlg.exec()
        self.load_day()

    def _clear_day(self):
        d = str(self.date.value())
        if QMessageBox.question(self, 'پاک‌کردن روز', 'همه‌ی رکوردهای حضور و غیاب تاریخ «%s» حذف شود؟' % fa(d)) != \
                QMessageBox.StandardButton.Yes:
            return
        self.ctx.repo.pull()
        db = self.ctx.repo.db
        db['AT'] = [r for r in db.get('AT') or [] if str(r.get('date') or '') != d]
        self.ctx.repo.save()
        self.load_day()

    def open_report(self):
        AttendanceReportDialog(self.ctx, self).exec()

    def flush_save(self):
        """سازگاری: دیگر کاربرگ همیشه‌باز نداریم؛ ذخیره از مودال انجام می‌شود."""
        pass

    def refresh(self):
        self.load_day()


class DaySheetDialog(QDialog):
    """مودال ویرایش حضور و غیاب یک روز (بازخورد ۸٫۴ — مشخصات فنی نهایی):
    «همه حاضر»: غیبت و تأخیر را ریست می‌کند؛ مرخصی/ماموریت امروز (بازه‌ی شامل تاریخ روز) را
    pre-fill می‌کند — پیش‌فرض‌گیری مستقل از «همه حاضر» است و پس از کلیک هم حفظ می‌شود.
    هر پرسنل: ۴ چک‌باکس غیبت / تأخیر (با کادر مدت ساعت:دقیقه) / مرخصی / ماموریت."""

    def __init__(self, ctx, d, parent=None, all_present=False):
        super().__init__(parent)
        self.ctx, self.d = ctx, str(d)
        self.setWindowTitle('کاربرگ حضور و غیاب — %s' % fa(self.d))
        self.resize(900, 640)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        root = QVBoxLayout(self)
        root.addWidget(hint('«همه حاضر»: غیبت و تأخیر ریست می‌شود؛ مرخصی و ماموریت امروز از داده‌های تأییدشده تیک می‌خورد '
                            '(پیش‌فرض‌گیری مرخصی/ماموریت مستقل از «همه حاضر» است و بعد از کلیک هم حفظ می‌شود). '
                            'با تیک «تأخیر»، کادر مدت (ساعت:دقیقه) ظاهر می‌شود.'))
        brow = QHBoxLayout()
        brow.addWidget(button('همه حاضر', 'primary', self._all_present, 'users'))
        brow.addWidget(button('ذخیره کاربرگ', on_click=self._save))
        brow.addWidget(button('بستن', 'secondary', self.reject))
        brow.addStretch(1)
        root.addLayout(brow)
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(['پرسنل (کد — نام)', 'سمت', 'غیبت', 'تأخیر', 'مدت تأخیر (ساعت:دقیقه)',
                                              'مرخصی', 'ماموریت', 'ورود / خروج'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        root.addWidget(self.table, 1)
        self.status_lab = QLabel('')
        self.status_lab.setObjectName('hint')
        root.addWidget(self.status_lab)
        self._load()
        if all_present:
            self._all_present()

    # ------------------------------------------------------------ ساخت مودال
    def _staff(self):
        db = self.ctx.repo.db
        rows = [p for p in db.get('PS') or []
                if not p.get('end_date') and str(p.get('active') or '1') in ('1', 'True', 'true')]
        rows.sort(key=_person_label)
        return rows

    def _saved(self, db, pid):
        for r in db.get('AT') or []:
            if str(r.get('date') or '') == self.d and str(r.get('person')) == str(pid):
                return r
        return None

    def _load(self):
        self.ctx.repo.pull()
        db = self.ctx.repo.db
        staff = self._staff()
        self.table.setRowCount(len(staff))
        self._rows = []
        for i, p in enumerate(staff):
            rec = self._saved(db, p.get('id')) or {}
            st = str(rec.get('status') or '')
            # pre-fill مرخصی/ماموریت از داده‌های تأییدشده‌ی «امروز» (بازه‌ی شامل تاریخ روز) — مستقل از ذخیره‌شده
            ap_st, ap_row = ATD.approved_for_day(db, p, self.d)
            if not st and ap_st:
                st = ap_st
            code = str(p.get('code') or '')
            head = QTableWidgetItem(('%s — %s' % (fa(code), _person_label(p))) if code else _person_label(p))
            head.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.table.setItem(i, 0, head)
            pos = QTableWidgetItem(str(p.get('position') or ''))
            pos.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.table.setItem(i, 1, pos)
            cb_abs = QCheckBox()
            cb_late = QCheckBox()
            cb_leave = QCheckBox()
            cb_mission = QCheckBox()
            # پیش‌فرض‌گیری مرخصی/ماموریت از داده‌های امروز (قاعده ۴ مشخصات فنی)
            if ap_st == 'ماموریت':
                cb_mission.setChecked(True)
            elif ap_st and str(ap_st).startswith('مرخصی'):
                cb_leave.setChecked(True)
            # اگر کاربرگ ذخیره‌شده دارد، همان ملاک است (مقدار ذخیره‌شده بر پیش‌فرض ارجح است)
            if st == 'غیبت غیرموجه':
                cb_abs.setChecked(True)
            elif st == 'تأخیر':
                cb_late.setChecked(True)
            elif st == 'ماموریت':
                cb_mission.setChecked(True)
            elif st and str(st).startswith('مرخصی'):
                cb_leave.setChecked(True)
            try:
                lm = int(en(str(rec.get('late_minutes') or '')).replace(',', '') or 0)
            except ValueError:
                lm = 0
            late_e = QLineEdit(_minutes_to_hm(lm))
            late_e.setPlaceholderText('مثلاً ۰:۴۵')
            self.table.setCellWidget(i, 2, cb_abs)
            self.table.setCellWidget(i, 3, cb_late)
            self.table.setCellWidget(i, 4, late_e)
            self.table.setCellWidget(i, 5, cb_leave)
            self.table.setCellWidget(i, 6, cb_mission)
            io_e = QLineEdit('%s / %s' % (str(rec.get('in_time') or ''), str(rec.get('out_time') or '')) if (rec.get('in_time') or rec.get('out_time')) else '')
            io_e.setPlaceholderText('ورود / خروج (اختیاری)')
            self.table.setCellWidget(i, 7, io_e)
            self._rows.append({'person': p, 'cb_abs': cb_abs, 'cb_late': cb_late, 'late_e': late_e,
                               'cb_leave': cb_leave, 'cb_mission': cb_mission, 'io_e': io_e})
            cb_late.toggled.connect(lambda on, w=late_e: w.setEnabled(on))
            late_e.setEnabled(cb_late.isChecked())
        self._status()

    def _all_present(self):
        """دکمه‌ی «همه حاضر»: غیبت و تأخیر ریست؛ مرخصی/ماموریت امروز pre-fill/حفظ (مشخصات فنی ۳)."""
        db = self.ctx.repo.db
        for row in self._rows:
            p = row['person']
            # مرخصی/ماموریت امروز از داده‌ها pre-fill می‌شود — مستقل از وضعیت قبلی و از «همه حاضر»
            ap_st, _ap_row = ATD.approved_for_day(db, p, self.d)
            row['cb_abs'].setChecked(False)           # غیبت ریست
            row['cb_late'].setChecked(False)          # تأخیر ریست
            row['late_e'].setText('')
            row['late_e'].setEnabled(False)
            if ap_st == 'ماموریت':
                row['cb_mission'].setChecked(True)
                row['cb_leave'].setChecked(False)
            elif ap_st and str(ap_st).startswith('مرخصی'):
                row['cb_leave'].setChecked(True)
                row['cb_mission'].setChecked(False)
            else:
                row['cb_leave'].setChecked(False)
                row['cb_mission'].setChecked(False)
        self._status()

    def _status_of_row(self, row):
        """وضعیت نهایی هر نفر برای ذخیره در بانک AT — اولویت: غیبت > ماموریت > مرخصی > تأخیر > حاضر."""
        if row['cb_abs'].isChecked():
            return 'غیبت غیرموجه', ''
        if row['cb_mission'].isChecked():
            return 'ماموریت', ''
        if row['cb_leave'].isChecked():
            # نوع مرخصیِ تأییدشده حفظ می‌شود (استحقاقی/استعلاجی/بدون حقوق)؛ در غیر آن استحقاقی
            ap_st, _r = ATD.approved_for_day(self.ctx.repo.db, row['person'], self.d)
            if ap_st and str(ap_st).startswith('مرخصی'):
                return ap_st, ''
            return 'مرخصی استحقاقی', ''
        if row['cb_late'].isChecked():
            mins = _hm_to_minutes(row['late_e'].text()) or 0
            return 'تأخیر', mins
        return 'حاضر', ''

    def _status(self):
        counts = {}
        for row in self._rows:
            st, _ = self._status_of_row(row)
            counts[st] = counts.get(st, 0) + 1
        self.status_lab.setText('جمع روز: ' + ' · '.join('%s: %s' % (k, fa(v)) for k, v in counts.items()))

    def _save(self):
        rows_out = []
        for row in self._rows:
            st, mins = self._status_of_row(row)
            io = str(row['io_e'].text() or '').strip()
            in_t, out_t = '', ''
            if '/' in io:
                in_t, out_t = (io.split('/', 1)[0].strip(), io.split('/', 1)[1].strip())
            else:
                in_t = io
            rows_out.append({'date': self.d, 'person': str(row['person'].get('id')), 'status': st,
                             'in_time': in_t, 'out_time': out_t,
                             'late_minutes': str(int(mins)) if mins else '', 'notes': ''})
        if not rows_out:
            warn(self, 'پرسنل فعالی برای ثبت حضور نیست.')
            return
        self.ctx.repo.pull()
        db = self.ctx.repo.db
        keep = [r for r in db.get('AT') or [] if str(r.get('date') or '') != self.d]
        keep.extend(rows_out)
        db['AT'] = keep
        self.ctx.repo.save()
        info(self, 'حضور و غیاب «%s» برای %s نفر ذخیره شد.' % (fa(self.d), fa(len(rows_out))))
        self.accept()


class AttendanceReportDialog(QDialog):
    """گزارش تحلیلی حضور و غیاب + «برگه تحلیل ماه» با ساختار گروه ستون per پرسنل:
    هر پرسنل ۵ زیرستون (حاضر، غایب، مرخصی، ماموریت، تأخیر)؛ ردیف‌ها روزهای ماه؛ ردیف آخر جمع؛
    خروجی هر دو فرمت Excel و PDF الزامی است (مشخصات فنی ۴، ۶ و ۸)."""

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle('برگه تحلیل حضور و غیاب')
        self.resize(980, 640)
        root = QVBoxLayout(self)
        g = FlowGrid()
        self.kind = QComboBox()
        self.kind.addItem('برگه تحلیل ماه (گروه ستون per پرسنل)', 'matrix')
        self.kind.addItem('عملکرد پرسنل (ماهانه)', 'monthly')
        self.kind.addItem('عملکرد پرسنل (سالانه)', 'yearly')
        self.month = JalaliDateEdit(today())
        self.year = QLineEdit(fa(str(today())[:4]))
        g.add_field('نوع گزارش', self.kind, 300)
        g.add_field('ماه برگه (برای برگه تحلیل)', self.month, 150)
        g.add_field('سال (برای عملکرد سالانه)', self.year, 110)
        root.addWidget(g)
        row = QHBoxLayout()
        row.addWidget(button('نمایش', 'primary', self.refresh))
        row.addWidget(button('خروجی Excel', 'secondary', self.to_xlsx, 'download'))
        row.addWidget(button('چاپ / PDF', 'secondary', self.print_report, 'printer'))
        row.addStretch(1)
        root.addLayout(row)
        root.addWidget(hint('برگه تحلیل ماه: ردیف‌ها روزهای ماه (۱ تا پایان ماه)، هر پرسنل یک گروه ستون با عنوان '
                            '«کد پرسنلی - نام پرسنل» شامل ۵ زیرستون حاضر | غایب | مرخصی | ماموریت | تأخیر؛ '
                            'حاضر = *؛ غایب/مرخصی/ماموریت = 1؛ تأخیر = مدت به دقیقه؛ ردیف آخر جمع است.'))
        self.table = QTableWidget(0, 0)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        from .qt import QAbstractItemView
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        root.addWidget(self.table, 1)
        self._data = None
        self.refresh()

    def refresh(self):
        from ..domain.jalali import norm as _norm
        k = self.kind.currentData()
        m = _norm(self.month.value()) if str(self.month.value()).strip() else str(today())
        y = en(self.year.text()).strip() or str(today())[:4]
        if k == 'matrix':
            self._build_matrix(m[:4], m[5:7])
            self._title = 'برگه تحلیل حضور و غیاب — ماه %s سال %s' % (fa(m[5:7]), fa(m[:4]))
            self._mode = 'matrix'
        elif k == 'monthly':
            self._heads, self._rows = ATD.report_rows(self.ctx.repo.db, m[:4], int(m[5:7]) if m else None)
            self._show_rows('عملکرد ماهانه حضور و غیاب — %s' % fa(m))
            self._mode = 'plain'
        else:
            self._heads, self._rows = ATD.report_rows(self.ctx.repo.db, y)
            self._show_rows('عملکرد سالانه حضور و غیاب — سال %s' % fa(y))
            self._mode = 'plain'

    def _show_rows(self, title):
        self._title = title
        self.table.clearSpans()
        self.table.setColumnCount(len(self._heads))
        self.table.setHorizontalHeaderLabels(self._heads)
        self.table.setRowCount(len(self._rows))
        for i, r in enumerate(self._rows):
            for j, v in enumerate(r):
                self.table.setItem(i, j, QTableWidgetItem(fa(v) if isinstance(v, int) else str(v)))

    def _build_matrix(self, y, m):
        """برگه تحلیل ماه: سرستون دوم niveau (گروه per پرسنل + ۵ زیرستون)."""
        staff, nd, grid, totals = ATD.monthly_matrix(self.ctx.repo.db, en(y), en(m))
        self._matrix = (staff, nd, grid, totals, en(y), en(m))
        self.table.clearSpans()
        ncol = 1 + len(staff) * 5
        self.table.setColumnCount(ncol)
        self.table.setRowCount(nd + 1)
        # ردیف سرگروه
        for pi, p in enumerate(staff):
            col = 1 + pi * 5
            title = ('%s - %s' % (str(p.get('code') or '—'), p['name']))
            gh = QTableWidgetItem(title)
            self.table.setItem(0, col, gh)
            self.table.setSpan(0, col, 1, 5)
        it0 = QTableWidgetItem('پرسنل / ایام ماه')
        self.table.setItem(0, 0, it0)
        self.table.setSpan(0, 0, 2, 1)          # عنوان سطرها دو ردیف سرستون را می‌پوشاند
        # ردیف زیرستون‌ها
        for pi in range(len(staff)):
            for ci, key in enumerate(MATRIX_COLS):
                self.table.setItem(1, 1 + pi * 5 + ci, QTableWidgetItem(MATRIX_COL_FA[key]))
        # ردیف‌های روزها
        for di in range(nd):
            self.table.setItem(2 + di, 0, QTableWidgetItem(fa(di + 1)))
            for pi in range(len(staff)):
                c = grid[di][pi]
                vals = [c['present'], ('1' if c['absent'] else ''), ('1' if c['leave'] else ''),
                        ('1' if c['mission'] else ''), (str(c['late']) if c['late'] else '')]
                for ci, v in enumerate(vals):
                    self.table.setItem(2 + di, 1 + pi * 5 + ci, QTableWidgetItem(str(v)))
        # ردیف جمع (آخرین ردیف)
        last = nd + 1
        self.table.setItem(last, 0, QTableWidgetItem('جمع'))
        for pi, t in enumerate(totals):
            vals = [fa(t['present']) if t['present'] else '', fa(t['absent']) if t['absent'] else '',
                    fa(t['leave']) if t['leave'] else '', fa(t['mission']) if t['mission'] else '',
                    fa(t['late']) if t['late'] else '']
            for ci, v in enumerate(vals):
                self.table.setItem(last, 1 + pi * 5 + ci, QTableWidgetItem(str(v)))
        if not staff:
            self.table.setRowCount(1)
            self.table.setItem(0, 0, QTableWidgetItem('پرسنل فعالی برای برگه تحلیل ثبت نشده است.'))

    def print_report(self):
        from . import pdf_output
        if getattr(self, '_mode', '') == 'matrix' and getattr(self, '_matrix', None):
            html = self._matrix_html()
        else:
            rows = ['<tr>%s</tr>' % ''.join('<td>%s</td>' % fa(v) for v in r) for r in self._rows]
            html = """<!doctype html><html dir="rtl"><head><meta charset="utf-8"><style>
body{font-family:Tahoma,'Noto Naskh Arabic',sans-serif;font-size:10pt;}
h2{text-align:center;} table{width:100%%;border-collapse:collapse;font-size:9.5pt;}
th,td{border:1pt solid #555;padding:3px 5px;text-align:center;} th{background:#eceff4;}
</style></head><body><h2>%s</h2><table><tr>%s</tr>%s</table>
</body></html>""" % (fa(self._title), ''.join('<th>%s</th>' % fa(h) for h in self._heads), ''.join(rows))
        pdf_output.preview_or_pdf(self, html, name='برگه-تحلیل-حضور-و-غیاب')

    def _matrix_html(self):
        staff, nd, grid, totals, y, m = self._matrix
        # سرستون دو ردیفی: گروه پرسنل (colspan=۵) + زیرستون‌ها
        g1 = ['<th rowspan="2">پرسنل / ایام ماه</th>']
        g2 = []
        for p in staff:
            g1.append('<th colspan="5">%s - %s</th>' % (fa(str(p.get('code') or '—')), fa(p['name'])))
            for key in MATRIX_COLS:
                g2.append('<th>%s</th>' % MATRIX_COL_FA[key])
        rows = []
        for di in range(nd):
            tds = ['<td>%s</td>' % fa(di + 1)]
            for pi in range(len(staff)):
                c = grid[di][pi]
                tds += ['<td>%s</td>' % (c['present'] or ''),
                        '<td>%s</td>' % ('1' if c['absent'] else ''),
                        '<td>%s</td>' % ('1' if c['leave'] else ''),
                        '<td>%s</td>' % ('1' if c['mission'] else ''),
                        '<td>%s</td>' % (fa(c['late']) if c['late'] else '')]
            rows.append('<tr>%s</tr>' % ''.join(tds))
        tds = ['<td><b>جمع</b></td>']
        for t in totals:
            tds += ['<td><b>%s</b></td>' % (fa(t['present']) if t['present'] else ''),
                    '<td><b>%s</b></td>' % (fa(t['absent']) if t['absent'] else ''),
                    '<td><b>%s</b></td>' % (fa(t['leave']) if t['leave'] else ''),
                    '<td><b>%s</b></td>' % (fa(t['mission']) if t['mission'] else ''),
                    '<td><b>%s</b></td>' % (fa(t['late']) if t['late'] else '')]
        rows.append('<tr>%s</tr>' % ''.join(tds))
        return """<!doctype html><html dir="rtl"><head><meta charset="utf-8"><style>
@page { size: A4 landscape; margin: 10mm 8mm; }
body{font-family:Tahoma,'Noto Naskh Arabic',sans-serif;font-size:8.5pt;}
h2{text-align:center;} table{width:100%%;border-collapse:collapse;font-size:8pt;}
th,td{border:0.8pt solid #555;padding:2px 3px;text-align:center;} th{background:#eceff4;}
tr:last-child td{background:#f6f7f9;}
</style></head><body><h2>%s</h2>
<table><tr>%s</tr><tr>%s</tr>%s</table>
<p style="text-align:center">حاضر = * · غایب/مرخصی/ماموریت = 1 · تأخیر = مدت به دقیقه — ردیف آخر جمع است.</p>
</body></html>""" % (fa(self._title), ''.join(g1), ''.join(g2), ''.join(rows))

    def to_xlsx(self):
        from ..services.xlsx_export import build_xlsx
        from .helpers import save_bytes
        if getattr(self, '_mode', '') == 'matrix' and getattr(self, '_matrix', None):
            staff, nd, grid, totals, y, m = self._matrix
            heads = ['روز']
            for p in staff:
                for key in MATRIX_COLS:
                    heads.append('%s - %s\n%s' % (str(p.get('code') or '—'), p['name'], MATRIX_COL_FA[key]))
            rows = []
            for di in range(nd):
                out = [di + 1]
                for pi in range(len(staff)):
                    c = grid[di][pi]
                    out += [c['present'] or '', 1 if c['absent'] else '', 1 if c['leave'] else '',
                            1 if c['mission'] else '', c['late'] or '']
                rows.append(out)
            tot = ['جمع']
            for t in totals:
                tot += [t['present'], t['absent'], t['leave'], t['mission'], t['late']]
            rows.append(tot)
            data = build_xlsx([(self._title, heads, rows)])
        else:
            data = build_xlsx([(self._title, self._heads, [list(r) for r in self._rows])])
        save_bytes(self, data, 'برگه-تحلیل-حضور-و-غیاب.xlsx', 'Excel (*.xlsx)')


class LeaveTab(QWidget):
    """مرخصی و ماموریت همه‌ی پرسنل در یک جدول + مانده مرخصی (بازخورد ۶ و ۸) + مرخصی ساعتی (بازخورد ۹)
    + چاپ فرم‌های رسمی (ماده ۱۴ اصلاحات ۸٫۰)."""

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        root = QVBoxLayout(self)
        box = SectionBox('مرخصی و ماموریت پرسنل', 'calendar')
        brow = QHBoxLayout()
        brow.addWidget(button('+ ثبت مرخصی / ماموریت', 'primary', self.add_entry, 'plus'))
        brow.addWidget(button('مرخصی ساعتی', 'secondary', lambda: self.add_entry(hourly=True), 'clock'))
        brow.addWidget(button('فرم‌های رسمی (چاپ)', 'secondary', self.open_forms, 'printer'))
        brow.addWidget(button('ویرایش مورد انتخاب‌شده', 'secondary', self.edit_entry, 'edit'))
        brow.addWidget(button('حذف مورد انتخاب‌شده', 'danger', self.del_entry, 'trash'))
        brow.addStretch(1)
        box.body.addLayout(brow)
        box.body.addWidget(hint('مانده مرخصی استحقاقی = ۲٫۵ روز در ماه خدمت (سالانه ۳۰ روز). مرخصی ساعتی به معادل روز '
                                '(ساعت ÷ ساعت کاری روزانه) در مانده و فیش حقوقی لحاظ می‌شود. دابل‌کلیک روی هر سطر = ویرایش.'))
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(['پرسنل', 'سمت', 'نوع', 'از', 'تا', 'مدت', 'مانده مرخصی (مستحق · مصرف · باقیمانده)'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView_select())
        self.table.setAlternatingRowColors(True)
        self.table.itemDoubleClicked.connect(lambda *_: self.edit_entry())
        box.body.addWidget(self.table, 1)
        root.addWidget(box, 1)

    # ------------------------------------------------------------ ابزار
    def _people(self):
        return list(self.ctx.repo.db.get('PS') or [])

    def _person(self, pid):
        return find(self.ctx.repo.db.get('PS'), pid)

    def _balance_text(self, person):
        bal = PAY.leave_balance(person, daily_hours=PAY.params(self.ctx.repo.db).get('daily_hours'))
        return '%s · %s · %s' % (fa(bal['earned']), fa(bal['taken']), fa(bal['remaining']))

    def _entry_rows(self):
        """همه‌ی ردیف‌های مرخصی/ماموریت: (person, skey, index)."""
        out = []
        for p in self._people():
            for skey in ('leaves', 'missions'):
                for i, _r in enumerate(p.get(skey) or []):
                    out.append((p, skey, i))
        return out

    def fill(self):
        self.table.setRowCount(0)
        rows = self._entry_rows()
        self.table.setRowCount(len(rows))
        for i, (p, skey, idx) in enumerate(rows):
            r = (p.get(skey) or [])[idx]
            if skey == 'leaves':
                kind = str(r.get('type') or 'مرخصی')
                h = str(r.get('hours') or '').strip()
                dur = ('%s ساعت' % fa(h.replace('٫', '.'))) if h else ((str(r.get('days') or '') + ' روز') if r.get('days') else 'خودکار')
                if h:
                    kind += ' (ساعتی)'
            else:
                kind = 'ماموریت — ' + str(r.get('request') or '')
                dur = ((str(r.get('days') or '') + ' روز') if r.get('days') else 'خودکار')
            vals = [_person_label(p), str(p.get('position') or ''), kind, str(r.get('from') or ''),
                    str(r.get('to') or '') or ('ساعتی' if skey == 'leaves' and h else '—'), dur, self._balance_text(p)]
            for j, v in enumerate(vals):
                it = QTableWidgetItem(str(v))
                it.setData(Qt.ItemDataRole.UserRole, (str(p.get('id')), skey, idx))
                self.table.setItem(i, j, it)

    # ------------------------------------------------------------ ثبت
    def add_entry(self, hourly=False):
        from .leave_entry import LeaveEntryDialog
        self.ctx.repo.pull()
        dlg = LeaveEntryDialog(self.ctx, hourly=hourly, parent=self)
        if dlg.exec():
            self.ctx.repo.save()
            self.fill()

    def edit_entry(self):
        r = self.table.currentRow()
        if r < 0:
            warn(self, 'یک سطر را انتخاب کنید.')
            return
        data = self.table.item(r, 0).data(Qt.ItemDataRole.UserRole)
        pid, skey, idx = data
        person = self._person(pid)
        if not person or idx >= len(person.get(skey) or []):
            warn(self, 'مورد پیدا نشد؛ فهرست را به‌روز کنید.')
            return
        from .leave_entry import LeaveEntryDialog
        self.ctx.repo.pull()
        dlg = LeaveEntryDialog(self.ctx, person=person, skey=skey, row=dict(person[skey][idx]), parent=self)
        if dlg.exec():
            self.ctx.repo.save()
            self.fill()

    def del_entry(self):
        r = self.table.currentRow()
        if r < 0:
            warn(self, 'یک سطر را انتخاب کنید.')
            return
        data = self.table.item(r, 0).data(Qt.ItemDataRole.UserRole)
        pid, skey, idx = data
        person = self._person(pid)
        if not person or idx >= len(person.get(skey) or []):
            return
        from .helpers import confirm
        if not confirm(self, 'این مورد حذف شود؟'):
            return
        self.ctx.repo.pull()
        person = self._person(pid) or person
        if idx < len(person.get(skey) or []):
            del person[skey][idx]
            self.ctx.repo.save()
        self.fill()

    def open_forms(self):
        r = self.table.currentRow()
        pid = ''
        if r >= 0:
            data = self.table.item(r, 0).data(Qt.ItemDataRole.UserRole)
            pid = data[0] if data else ''
        from ..domain.schemas import SCHEMAS
        LMDialog(self.ctx, SCHEMAS['PS'], person_id=pid, parent=self).exec()
        self.fill()

    def refresh(self):
        self.fill()


def QAbstractItemView_select():
    from .qt import QAbstractItemView
    return QAbstractItemView.SelectionBehavior.SelectRows


class PersonnelHub(QWidget):
    """صفحه‌ی یکپارچه‌ی پرسنل با سربرگ‌های مجزا (بازخورد ۷). کلیدهای قدیمی attendance/payroll هم
    به همین صفحه می‌آیند و سربرگ درست انتخاب می‌شود."""

    ORDER = (('personnel', 'فهرست پرسنل', 'users'),
             ('attendance', 'حضور و غیاب', 'clipboard'),
             ('leaves', 'مرخصی و ماموریت', 'calendar'),
             ('payroll', 'حقوق و دستمزد', 'wallet'))

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self._pages = {}
        # ---- بازخورد ۴ (نسخه ۸٫۵): سربرگ‌های هاب بر اساس دسترسی سفارشی کاربر دهیاری کنترل می‌شوند؛
        # با کلید «حضور و غیاب پرسنل» فقط فهرست + حضور و غیاب + مرخصی دیده می‌شود و حقوق و دستمزد خیر.
        user = getattr(self.ctx.repo, 'user', None) or {}
        role = user.get('role')
        perms = user.get('perms')

        def granted(*keys):
            if role == 'dehyar':
                return True
            return perms is not None and any(k in (perms or []) for k in keys)

        show = {'personnel': granted('personnel', 'attendance', 'payroll'),
                'attendance': granted('personnel', 'attendance'),
                'leaves': granted('personnel', 'attendance'),
                'payroll': granted('personnel', 'payroll')}
        if not any(show.values()):
            show['attendance'] = True          # حداقل یک سربرگ باید باشد (مقصد go('attendance'))
        for key, label, _ic in self.ORDER:
            if not show.get(key):
                continue
            if key == 'personnel':
                page = PersonnelPage(ctx)
            elif key == 'attendance':
                page = AttendanceTab(ctx)
            elif key == 'leaves':
                page = LeaveTab(ctx)
            else:
                page = PayrollPage(ctx)
            self._pages[key] = page
            self.tabs.addTab(page, label)
        root.addWidget(self.tabs, 1)

    # ---- سازگاری با main_window
    def select_sub(self, key):
        key = {'personnel': 'personnel', 'attendance': 'attendance', 'payroll': 'payroll',
               'leaves': 'leaves', 'PS': 'personnel', 'AT': 'attendance', 'PY': 'payroll'}.get(key, 'personnel')
        i = self.tabs.indexOf(self._pages.get(key))
        if i >= 0:
            self.tabs.setCurrentIndex(i)
        self.refresh()

    def refresh(self):
        for p in self._pages.values():
            try:
                p.refresh()
            except Exception:
                pass

    def flush_save(self):
        """سازگاری نسخه‌های قبل: ذخیره از مودال کاربرگ انجام می‌شود."""
        pass

    def open_record(self, id_):
        """باز کردن مستقیم یک رکورد از جستجوی سراسری: سربرگ درست (پرسنل/حقوق) انتخاب می‌شود؛
        اگر سربرگ حقوق برای این کاربر پنهان باشد (بازخورد ۴)، به سربرگ پرسنل برمی‌گردد."""
        db = self.ctx.repo.db
        hit_payroll = any(str(x.get('id')) == str(id_) for x in db.get('PY') or [])
        pg_key = 'payroll' if hit_payroll else 'personnel'
        pg = self._pages.get(pg_key)
        if pg is None:
            pg = self._pages.get('personnel') or next(iter(self._pages.values()), None)
        if pg is not None:
            self.tabs.setCurrentWidget(pg)
        if pg is not None and hasattr(pg, 'open_record'):
            try:
                pg.open_record(id_)
            except Exception:
                pass

    def edit(self, *_a, **_kw):
        self.tabs.setCurrentIndex(0)
        pg = self._pages.get('personnel')
        if pg is not None and hasattr(pg, 'edit'):
            try:
                pg.edit(None)
            except TypeError:
                pg.edit()
