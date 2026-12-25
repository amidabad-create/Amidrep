# -*- coding: utf-8 -*-
"""فرم ساده‌ی ثبت مرخصی/ماموریت — نسخه ۸٫۲ (بازخورد ۸ و ۹):
یک پنجره‌ی کوچک با چند فیلد؛ حالت «مرخصی ساعتی» فقط تاریخ + از ساعت + تا ساعت می‌گیرد و
مدت به‌طور خودکار به ساعت (و معادل روز) تبدیل می‌شود و در رکورد پرسنل ذخیره می‌شود.
"""
from ..domain import payroll as PAY
from ..domain.dbmodel import find
from ..domain.jalali import today
from ..domain.textutil import fa
from .jdate import JalaliDateEdit, TimeEdit
from .qt import (QCheckBox, QComboBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout,
                 QWidget, Qt)
from .widgets import SearchCombo, SectionBox

MISSION_REQUESTS = ('صدور حکم ماموریت', 'تمدید ماموریت')


def _num(v):
    t = ''.join(c if (c.isdigit() or c == '٫' or c == '.') else '' for c in str(v or '').replace('٫', '.'))
    try:
        return float(t.replace('٫', '.')) if t else 0.0
    except ValueError:
        return 0.0


def _hhmm_to_float(s):
    """«۰۸:۳۰» → 8.5"""
    s = str(s or '').strip().replace('٫', ':').replace('.', ':')
    if ':' in s:
        a, b = s.split(':', 1)
        try:
            return int(a) + int(b) / 60.0
        except (ValueError, TypeError):
            return 0.0
    try:
        return float(s) if s else 0.0
    except ValueError:
        return 0.0


def _fa_float(v):
    s = ('%.2f' % float(v)).rstrip('0').rstrip('.')
    return fa(s.replace('.', '٫'))


class LeaveEntryDialog(QDialog):
    """ثبت سریع مرخصی روزانه/ساعتی یا ماموریت برای یک پرسنل."""

    def __init__(self, ctx, person=None, skey=None, row=None, hourly=False, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.db = ctx.repo.db
        self.person = person
        self.skey = skey
        self.row = row
        self.hourly = hourly or (row is not None and str(row.get('hours') or '').strip() != '' and skey == 'leaves')
        self.setWindowTitle('ثبت مرخصی ساعتی' if (self.hourly and self.skey != 'missions') else 'ثبت مرخصی / ماموریت')
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setMinimumWidth(560)
        root = QVBoxLayout(self)

        pick = SectionBox('پرسنل', 'users')
        self.picker = SearchCombo('جستجو و انتخاب پرسنل…')
        for p in self.db.get('PS') or []:
            lbl = ' '.join(x for x in (p.get('name'), p.get('family')) if x)
            self.picker.addItem(lbl or 'بدون نام', str(p.get('id')))
        if person is not None:
            self.picker.set_id(str(person.get('id')))
        pick.body.addWidget(self.picker)
        root.addWidget(pick)

        typ = SectionBox('نوع درخواست', 'calendar')
        g = QGridLayout()
        g.setHorizontalSpacing(10)
        g.setVerticalSpacing(6)
        self.kind = QComboBox()
        self.kind.addItem('مرخصی', 'leaves')
        self.kind.addItem('ماموریت', 'missions')
        if skey:
            self.kind.setCurrentIndex(0 if skey == 'leaves' else 1)
        self.kind.currentIndexChanged.connect(self._kind_changed)
        g.addWidget(QLabel('نوع:'), 0, 0)
        g.addWidget(self.kind, 0, 1)

        self.leave_type = QComboBox()
        self.leave_type.addItems(['استحقاقی', 'استعلاجی', 'بدون حقوق'])
        g.addWidget(QLabel('نوع مرخصی:'), 0, 2)
        g.addWidget(self.leave_type, 0, 3)

        self.mission_req = QComboBox()
        self.mission_req.addItems(list(MISSION_REQUESTS))
        g.addWidget(QLabel('درخواست:'), 0, 2)
        g.addWidget(self.mission_req, 0, 3)
        g.addWidget(QLabel(''), 0, 4)

        self.subject = QLineEdit()
        self.subject.setPlaceholderText('موضوع ماموریت')
        g.addWidget(QLabel('موضوع (ماموریت):'), 1, 0)
        g.addWidget(self.subject, 1, 1)

        self.from_date = JalaliDateEdit(str((row or {}).get('from') or today()))
        self.to_date = JalaliDateEdit(str((row or {}).get('to') or (row or {}).get('from') or today()))
        g.addWidget(QLabel('از تاریخ:'), 2, 0)
        g.addWidget(self.from_date, 2, 1)
        g.addWidget(QLabel('تا تاریخ:'), 2, 2)
        g.addWidget(self.to_date, 2, 3)
        typ.body.addLayout(g)

        # ---- بخش مرخصی ساعتی
        hrow = QHBoxLayout()
        self.hourly_cb = QCheckBox('مرخصی ساعتی است')
        self.hourly_cb.setChecked(self.hourly)
        self.hourly_cb.stateChanged.connect(self._hourly_toggled)
        hrow.addWidget(self.hourly_cb)
        hrow.addStretch(1)
        typ.body.addLayout(hrow)
        self.hgrid = QGridLayout()
        self.from_time = TimeEdit(str((row or {}).get('from_time') or '08:00'))
        self.to_time = TimeEdit(str((row or {}).get('to_time') or '12:00'))
        self.hours_edit = QLineEdit(str((row or {}).get('hours') or ''))
        self.hours_edit.setPlaceholderText('خودکار از ساعت‌ها (مثل ۳٫۵)')
        self.hgrid.addWidget(QLabel('از ساعت:'), 0, 0)
        self.hgrid.addWidget(self.from_time, 0, 1)
        self.hgrid.addWidget(QLabel('تا ساعت:'), 0, 2)
        self.hgrid.addWidget(self.to_time, 0, 3)
        self.hgrid.addWidget(QLabel('مدت (ساعت):'), 0, 4)
        self.hgrid.addWidget(self.hours_edit, 0, 5)
        typ.body.addLayout(self.hgrid)
        self.note_lab = QLabel('')
        self.note_lab.setObjectName('hint')
        typ.body.addWidget(self.note_lab)
        self.from_time.textChanged.connect(self._calc_hours)
        self.to_time.textChanged.connect(self._calc_hours)
        self.from_date.editingFinished.connect(self._hourly_sync)
        root.addWidget(typ)

        note = SectionBox('توضیح (اختیاری)', 'edit')
        self.note = QLineEdit(str((row or {}).get('note') or ''))
        note.body.addWidget(self.note)
        root.addWidget(note)

        brow = QHBoxLayout()
        ok = QPushButton('ذخیره')
        ok.clicked.connect(self._save)
        cancel = QPushButton('انصراف')
        cancel.clicked.connect(self.reject)
        brow.addWidget(ok)
        brow.addWidget(cancel)
        brow.addStretch(1)
        root.addLayout(brow)

        self._kind_changed()
        self._hourly_toggled()
        self._calc_hours()

    # ------------------------------------------------------------ رفتار
    def _kind_changed(self, *_):
        mission = self.kind.currentData() == 'missions'
        self.leave_type.setVisible(not mission)
        self.mission_req.setVisible(mission)
        self.subject.setVisible(mission)
        self.hourly_cb.setVisible(not mission)
        if mission:
            self.hourly_cb.setChecked(False)
            self.hgrid.setVisible(False)
        else:
            self.hgrid.setVisible(self.hourly_cb.isChecked())

    def _hourly_toggled(self, *_):
        on = self.hourly_cb.isChecked() and self.kind.currentData() == 'leaves'
        self.hgrid.setVisible(on)
        self.to_date.setEnabled(not on)
        if on:
            self.to_date.setText(fa(self.from_date.value()))
        self._calc_hours()

    def _hourly_sync(self, *_):
        """در مرخصی ساعتی، «تا تاریخ» همان «از تاریخ» است."""
        if self.hourly_cb.isChecked():
            self.to_date.setText(fa(self.from_date.value()))
            self._calc_hours()

    def _calc_hours(self, *_):
        if not self.hourly_cb.isChecked():
            self.note_lab.setText('')
            return
        h = _num(self.hours_edit.text())
        if h <= 0:
            a, b = _hhmm_to_float(self.from_time.value()), _hhmm_to_float(self.to_time.value())
            h = max(0.0, b - a)
        eq = PAY.leave_hours_to_days(h, PAY.params(self.db).get('daily_hours'))
        self.note_lab.setText('مدت: %s ساعت = معادل %s روز از مانده مرخصی (ساعت کاری روزانه طبق تنظیمات حقوق).'
                              % (_fa_float(h), _fa_float(eq)))

    # ------------------------------------------------------------ ذخیره
    def _save(self):
        pid = self.picker.currentData() if hasattr(self.picker, 'currentData') else ''
        person = find(self.db.get('PS'), pid)
        if person is None:
            from .helpers import warn
            warn(self, 'ابتدا پرسنل را انتخاب کنید.')
            return
        skey = 'missions' if self.kind.currentData() == 'missions' else 'leaves'
        row = dict(self.row or {})
        if skey == 'leaves':
            row['type'] = self.leave_type.currentText()
            row['from'] = str(self.from_date.value())
            row.pop('request', None)
            row.pop('subject', None)
            if self.hourly_cb.isChecked():
                h = _num(self.hours_edit.text())
                if h <= 0:
                    a, b = _hhmm_to_float(self.from_time.value()), _hhmm_to_float(self.to_time.value())
                    h = max(0.0, b - a)
                if h <= 0:
                    from .helpers import warn
                    warn(self, 'مدت مرخصی ساعتی مشخص نیست (از ساعت/تا ساعت یا مدت را پر کنید).')
                    return
                row['hours'] = str(h).replace('.0', '') if float(h).is_integer() else str(h)
                row['from_time'] = str(self.from_time.value())
                row['to_time'] = str(self.to_time.value())
                row['to'] = row['from']            # ساعتی = همان روز
                row['days'] = ''                   # معادل روز خودکار در موتور حقوق حساب می‌شود
            else:
                row['hours'] = ''
                row['from_time'] = row['to_time'] = ''
                row['to'] = str(self.to_date.value())
                row['days'] = row.get('days') or ''
        else:
            row['request'] = self.mission_req.currentText()
            row['subject'] = self.subject.text().strip() or 'ماموریت'
            row['from'] = str(self.from_date.value())
            row['to'] = str(self.to_date.value())
            row['days'] = row.get('days') or ''
        row['note'] = self.note.text().strip()
        person.setdefault(skey, [])
        if self.row is not None and self.skey == skey and self._row_index() >= 0:
            person[skey][self._row_index()] = row
        else:
            person[skey].append(row)
        self.accept()

    def _row_index(self):
        person = self.person
        if person is None or self.row is None:
            return -1
        rows = person.get(self.skey or '') or []
        for i, r in enumerate(rows):
            if r is self.row:
                return i
        for i, r in enumerate(rows):
            if (str(r.get('from') or ''), str(r.get('to') or ''), str(r.get('type') or '')) == \
                    (str(self.row.get('from') or ''), str(self.row.get('to') or ''), str(self.row.get('type') or '')):
                return i
        return -1
