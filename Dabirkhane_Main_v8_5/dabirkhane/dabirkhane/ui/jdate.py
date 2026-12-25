"""ورودی تاریخ شمسی با ماسک و تقویم انتخاب تاریخ."""
import re

from ..domain.jalali import MONTHS, WEEKDAYS, days_in_month, mask_date, mask_time, norm_time, today, weekday_index
from ..domain.textutil import en, fa
from .qt import (QAbstractSpinBox, QAction, QComboBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                 QSpinBox, Qt, QVBoxLayout, Signal)


class JalaliCalendarDialog(QDialog):
    def __init__(self, current='', parent=None):
        super().__init__(parent)
        self.setWindowTitle('انتخاب تاریخ')
        self.result_text = None
        m = re.match(r'(\d{3,4})/(\d{1,2})/(\d{1,2})', en(current or ''))
        t = [int(x) for x in today().split('/')]
        self.sel = tuple(int(x) for x in m.groups()) if m else (0, 0, 0)
        self.cy, self.cm = (self.sel[0], self.sel[1]) if m else (t[0], t[1])
        self.today_t = tuple(t)

        root = QVBoxLayout(self)
        top = QHBoxLayout()
        self.prev_b, self.next_b = QPushButton('‹'), QPushButton('›')
        self.prev_y, self.next_y = QPushButton('«'), QPushButton('»')
        for b in (self.prev_b, self.next_b, self.prev_y, self.next_y):
            b.setProperty('kind', 'secondary')
            b.setFixedSize(34, 34)
            b.setStyleSheet('padding: 0px; min-width: 0px; font-size: 14pt;')
        self.prev_b.setToolTip('ماه قبل')
        self.next_b.setToolTip('ماه بعد')
        self.prev_y.setToolTip('سال قبل')
        self.next_y.setToolTip('سال بعد')
        self.month = QComboBox()
        self.month.addItems(MONTHS)
        self.month.setMinimumWidth(120)
        # سال بدون فلش‌های بالا/پایین (که بزرگ بودند و عدد را می‌پوشاندند)؛ جابجایی سال با دکمه‌های « و »
        self.year = QSpinBox()
        self.year.setRange(1200, 1699)
        self.year.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self.year.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.year.setMinimumWidth(100)
        self.year.setStyleSheet('padding: 2px 6px; font-weight: bold;')
        top.addWidget(self.prev_y)
        top.addWidget(self.year)
        top.addWidget(self.next_y)
        top.addSpacing(10)
        top.addWidget(self.prev_b)
        top.addWidget(self.month, 1)
        top.addWidget(self.next_b)
        root.addLayout(top)
        self.grid = QGridLayout()
        root.addLayout(self.grid)
        bottom = QHBoxLayout()
        for text, fn in (('امروز', self._today), ('پاک کردن', self._clear), ('بستن', self.reject)):
            b = QPushButton(text)
            if text != 'امروز':
                b.setProperty('kind', 'secondary')
            b.clicked.connect(fn)
            bottom.addWidget(b)
        root.addLayout(bottom)
        self.prev_b.clicked.connect(lambda: self._step(-1))
        self.next_b.clicked.connect(lambda: self._step(1))
        self.prev_y.clicked.connect(lambda: self._set(max(1200, self.cy - 1), self.cm))
        self.next_y.clicked.connect(lambda: self._set(min(1699, self.cy + 1), self.cm))
        self.month.activated.connect(lambda i: self._set(self.cy, i + 1))
        self.year.valueChanged.connect(lambda v: self._set(v, self.cm))
        self._draw()

    def _set(self, y, m):
        self.cy, self.cm = y, m
        self._draw()

    def _step(self, d):
        m, y = self.cm + d, self.cy
        if m < 1:
            m, y = 12, y - 1
        elif m > 12:
            m, y = 1, y + 1
        self._set(y, m)

    def _draw(self):
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w:
                w.setParent(None)
                w.deleteLater()
        self.month.blockSignals(True)
        self.year.blockSignals(True)
        self.month.setCurrentIndex(self.cm - 1)
        self.year.setValue(self.cy)
        self.month.blockSignals(False)
        self.year.blockSignals(False)
        for i, w in enumerate(WEEKDAYS):
            lab = QLabel(w)
            lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.grid.addWidget(lab, 0, i)
        wd, n = weekday_index(self.cy, self.cm, 1), days_in_month(self.cy, self.cm)
        for d in range(1, n + 1):
            pos = wd + d - 1
            b = QPushButton(fa(d))
            b.setFixedSize(46, 36)
            is_sel = (self.cy, self.cm, d) == self.sel
            if not is_sel:
                b.setProperty('kind', 'secondary')
            # padding پیش‌فرض دکمه‌ها (۱۶ پیکسل از هر طرف) جا را برای ارقام دورقمی می‌گرفت
            style = 'padding: 0px; min-width: 0px;'
            if (self.cy, self.cm, d) == self.today_t and not is_sel:
                style += ' border: 2px solid #c47f1f;'
            b.setStyleSheet(style)
            b.clicked.connect(lambda _=False, dd=d: self._pick(dd))
            self.grid.addWidget(b, 1 + pos // 7, pos % 7)

    def _pick(self, d):
        self.result_text = fa('%d/%02d/%02d' % (self.cy, self.cm, d))
        self.accept()

    def _today(self):
        self.result_text = fa(today())
        self.accept()

    def _clear(self):
        self.result_text = ''
        self.accept()


class JalaliDateEdit(QLineEdit):
    """فیلد تاریخ: تایپ با ماسک ۱۴۰۰/۰۱/۰۱، یا دکمه/دابل‌کلیک برای تقویم."""

    committed = Signal()  # پایان ویرایش (خروج از فیلد یا انتخاب از تقویم)

    def __init__(self, text='', parent=None):
        super().__init__(parent)
        self.setPlaceholderText('۱۴۰۰/۰۱/۰۱')
        self.setMaxLength(10)
        self.setText(fa(text))
        self.textEdited.connect(self._mask)
        self.editingFinished.connect(self.committed.emit)
        act = QAction('📅', self)
        act.triggered.connect(self.open_calendar)
        self.addAction(act, QLineEdit.ActionPosition.TrailingPosition)

    def _mask(self, t):
        m = fa(mask_date(t))
        if m != t:
            self.blockSignals(True)
            self.setText(m)
            self.blockSignals(False)
            self.textChanged.emit(m)

    def mouseDoubleClickEvent(self, e):
        self.open_calendar()

    def open_calendar(self):
        dlg = JalaliCalendarDialog(self.text(), self)
        if dlg.exec() and dlg.result_text is not None:
            self.setText(dlg.result_text)
            self.textEdited.emit(dlg.result_text)
            self.committed.emit()

    def value(self):
        """مقدار با ارقام انگلیسی برای ذخیره."""
        return en(self.text()).strip()


class TimeEdit(QLineEdit):
    """ورودی ساعت: دو رقم ساعت، دونقطه (خودکار) و دو رقم دقیقه؛ مثلاً با تایپ ۱۴۳۰ می‌شود ۱۴:۳۰."""

    committed = Signal()

    def __init__(self, text='', parent=None):
        super().__init__(parent)
        self.setPlaceholderText('۱۴:۳۰')
        self.setMaxLength(5)
        self.setMinimumWidth(90)
        self.setText(fa(mask_time(text)))
        self.textEdited.connect(self._mask)
        self.editingFinished.connect(self._finish)

    def _mask(self, t):
        m = fa(mask_time(t))
        if m != t:
            self.blockSignals(True)
            self.setText(m)
            self.blockSignals(False)
            self.textChanged.emit(m)

    def _finish(self):
        """هنگام خروج از کادر، ورودی ناقص (مثل ۹:۵) به ۰۹:۰۵ کامل می‌شود."""
        n = norm_time(self.text())
        if n:
            self.setText(fa(n))
        self.committed.emit()

    def value(self):
        """مقدار با ارقام انگلیسی؛ ورودی نامعتبر همان‌طور که هست (اعتبارسنجی هنگام ذخیره)."""
        raw = en(self.text()).strip()
        return norm_time(raw) or raw
