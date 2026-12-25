"""ویجت‌های مشترک: چیدمان جریانی فیلدها، لیست جستجوپذیر، لیست شماره‌دار."""
import re

from .icons import icon
from .qt import (QComboBox, QCompleter, QFrame, QGridLayout, QHBoxLayout, QLabel, QLayout, QLineEdit, QPlainTextEdit,
                 QRect, QSize, Qt, QVBoxLayout, QWidget)


# ---------------------------------------------------------------- چیدمان جریانی (راست‌به‌چپ)
class FlowLayout(QLayout):
    """فیلدها را به ترتیب از راست می‌چیند و هر جا جا نشد به ردیف بعد می‌رود.
    ویجتی که property «flowWide» داشته باشد یک ردیف کامل می‌گیرد.
    نسخه ۷٫۷: فاصله‌ی خطوط کمتر شده (ماده ۱۷-ب)."""

    def __init__(self, parent=None, hspacing=6, vspacing=2):
        super().__init__(parent)
        self._items = []
        self._h, self._v = hspacing, vspacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        return Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._layout(QRect(0, 0, width, 0), True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._layout(rect, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QSize()
        for it in self._items:
            size = size.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _layout(self, rect, test):
        m = self.contentsMargins()
        eff = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        width = max(eff.width(), 1)
        used, y, line_h = 0, eff.y(), 0
        for it in self._items:
            w = it.widget()
            wide = bool(w is not None and w.property('flowWide'))
            hint = it.sizeHint()
            iw = width if wide else min(hint.width(), width)
            ih = it.heightForWidth(iw) if it.hasHeightForWidth() else hint.height()
            if ih < 0:
                ih = hint.height()
            if used > 0 and (wide or used + iw > width):
                y += line_h + self._v
                used, line_h = 0, 0
            if not test:
                right = eff.x() + width - used
                it.setGeometry(QRect(right - iw, y, iw, ih))
            used += iw + self._h
            line_h = max(line_h, ih)
            if wide:
                y += line_h + self._v
                used, line_h = 0, 0
        return y + line_h - rect.y() + m.bottom()


def field_width(name, widget=None):
    """عرض مناسب فیلد بر اساس نوع و طول معمول ورودی؛ None یعنی یک ردیف کامل."""
    if isinstance(widget, QComboBox):
        longest = max((len(widget.itemText(i)) for i in range(widget.count())), default=6)
        return max(110, min(300, longest * 10 + 52))
    if 'تاریخ' in name:
        return 130
    if re.search('نشانی|توضیحات|ملاحظات|شرح|آدرس', name):
        return None
    if re.search('نام|خانوادگی|پدر', name):
        return 180
    if re.search(r'شماره|کد|پلاک|مساحت|طول|عرض|ابعاد|درصد|تعداد|طبقه|ارتفاع|فیش|^[XY] |مدت|تراکم|پایه|اشتغال|بلوک', name):
        return 118
    return 160


class FlowGrid(QWidget):
    """مجموعه‌ای از فیلدهای برچسب‌دار با عرض متناسب که در هر ردیف هر چند تا جا شد قرار می‌گیرند."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.flow = FlowLayout(self)

    def add_field(self, label, widget, width='auto', required=False):
        if width == 'auto':
            width = field_width(label, widget)
        cell = QWidget()
        lay = QVBoxLayout(cell)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(1)
        lab = QLabel(label + (' *' if required else ''))
        lab.setObjectName('hint')
        lab.setWordWrap(True)
        lay.addWidget(lab)
        lay.addWidget(widget)
        if width is None:
            cell.setProperty('flowWide', True)
        else:
            cell.setFixedWidth(width)
        self.flow.addWidget(cell)
        return cell

    def clear(self):
        while self.flow.count():
            item = self.flow.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()


# ---------------------------------------------------------------- نوار جمع‌شدنی برای نمودارهای هر بخش
class ChartPanel(QFrame):
    """پنل نمودارهای بالای هر بخش: با کلیک روی نوار (یا فلش) جمع و باز می‌شود."""

    def __init__(self, title='نمودارهای این بخش', vertical=False, parent=None):
        super().__init__(parent)
        self.setObjectName('card')
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self._open = True
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 6, 10, 10)
        root.setSpacing(6)
        head = QFrame()
        head.setCursor(Qt.CursorShape.PointingHandCursor)
        head.setStyleSheet('QFrame{background:#e3effc;border-radius:8px;}')
        hl = QHBoxLayout(head)
        hl.setContentsMargins(10, 6, 10, 6)
        self.arrow = QLabel('▾')
        self.arrow.setStyleSheet('font-size:13pt;font-weight:bold;color:#1e5aa8;border:0;background:transparent;')
        hl.addWidget(self.arrow)
        t = QLabel(title)
        t.setStyleSheet('font-weight:bold;color:#1e5aa8;border:0;background:transparent;')
        hl.addWidget(t)
        sub = QLabel('برای جمع یا باز کردن نمودارها کلیک کنید')
        sub.setStyleSheet('font-size:8.5pt;color:#5b7290;border:0;background:transparent;')
        hl.addWidget(sub)
        hl.addStretch(1)
        self._head = head
        root.addWidget(head)
        self.body_layout = QHBoxLayout() if not vertical else QVBoxLayout()
        self.body_layout.setSpacing(10)
        self.body = QWidget()
        self.body.setLayout(self.body_layout)
        root.addWidget(self.body)
        self._title = title
        head.mousePressEvent = self._head_click
        self.arrow.mousePressEvent = self._head_click
        t.mousePressEvent = self._head_click

    def _head_click(self, *_):
        self.toggle()

    def is_open(self):
        return self._open

    def set_open(self, on):
        self._open = bool(on)
        self.body.setVisible(self._open)
        self.arrow.setText('▾' if self._open else '▸')

    def toggle(self):
        self.set_open(not self._open)

    def clear(self):
        for _ in range(self.body_layout.count()):
            it = self.body_layout.takeAt(0)
            w = it.widget() if it is not None else None
            if w is not None:
                w.setParent(None)
                w.deleteLater()

    def set_visible_cards(self, visible):
        """نموداری نیست → کل پنل مخفی می‌شود."""
        self.setVisible(bool(visible))


# ---------------------------------------------------------------- لیست کشویی با جستجو
class SearchCombo(QComboBox):
    """کامبوباکس قابل تایپ: با نوشتن بخشی از نام یا کد ملی، فهرست فیلتر می‌شود."""

    def __init__(self, placeholder='جستجو...', parent=None):
        super().__init__(parent)
        self.setEditable(True)
        self.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.setLineEdit(QLineEdit())
        self.lineEdit().setPlaceholderText(placeholder)
        comp = QCompleter(self.model(), self)
        comp.setFilterMode(Qt.MatchFlag.MatchContains)
        comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        comp.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
        self.setCompleter(comp)


# ---------------------------------------------------------------- کادر دسته‌بندی با عنوان و آیکون (سمت راست)
class SectionBox(QFrame):
    """جایگزین QGroupBox: عنوان همیشه سمت راست و همراه آیکون. محتوا را در ‎.body‎ اضافه کنید."""

    def __init__(self, title='', icon_name=None, nested=False, parent=None):
        super().__init__(parent)
        self.setObjectName('section')
        self.setProperty('nested', 'true' if nested else 'false')
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 4, 10, 6)
        outer.setSpacing(4)
        head = QHBoxLayout()
        head.setSpacing(6)
        ic = icon(icon_name) if icon_name else None
        if ic is not None:
            lab = QLabel()
            lab.setPixmap(ic.pixmap(20, 20))
            head.addWidget(lab)
        self.title_label = QLabel(title)
        self.title_label.setObjectName('sectionTitle')
        head.addWidget(self.title_label)
        head.addStretch(1)
        self.head = head
        outer.addLayout(head)
        self.body = QVBoxLayout()
        self.body.setSpacing(3)
        outer.addLayout(self.body)


# ---------------------------------------------------------------- کادر متن با ارتفاع خودکار
class AutoHeightTextEdit(QPlainTextEdit):
    """از یک خط شروع می‌کند و با اضافه شدن سطرها (تا سقف max_lines) بلندتر می‌شود.
    بازخورد: در همه‌ی فیلدهای چندخطی (شرح سند، شرح اقدام، توضیحات و ...) کلید Tab به‌جای درج
    نویسه‌ی جداشده، کرسر را به فیلد بعدی فرم می‌برد (Shift+Tab فیلد قبلی)."""

    def __init__(self, text='', min_lines=1, max_lines=6, parent=None):
        super().__init__(text, parent)
        self._min, self._max = min_lines, max_lines
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.document().contentsChanged.connect(self._fit)
        self._fit()

    def _fit(self):
        lines = max(self._min, min(self._max, self.document().blockCount()))
        self.setFixedHeight(lines * self.fontMetrics().lineSpacing() + 2 * self.frameWidth() + 8)

    def keyPressEvent(self, ev):
        try:
            if ev.key() == Qt.Key.Key_Tab and ev.modifiers() & ~Qt.KeyboardModifier.ShiftModifier == Qt.KeyboardModifier.NoModifier:
                self.focusNextChild()
                return
            if ev.key() == Qt.Key.Key_Backtab:
                self.focusPreviousChild()
                return
        except Exception:
            pass
        super().keyPressEvent(ev)


# ---------------------------------------------------------------- جدول ماتریسی (مثلاً جهت‌ها × ابعاد)
def matrix_widget(row_titles, col_titles, cell, cell_width=118):
    """cell(row_title, col_title) ویجت ورودی یا None برمی‌گرداند."""
    w = QWidget()
    g = QGridLayout(w)
    g.setContentsMargins(0, 0, 0, 0)
    g.setHorizontalSpacing(8)
    g.setVerticalSpacing(4)
    for j, c in enumerate(col_titles):
        lab = QLabel(c)
        lab.setObjectName('hint')
        lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lab.setWordWrap(True)
        lab.setFixedWidth(cell_width)
        g.addWidget(lab, 0, j + 1)
    for i, r in enumerate(row_titles):
        g.addWidget(QLabel(r), i + 1, 0)
        for j, c in enumerate(col_titles):
            wd = cell(r, c)
            if wd is not None:
                wd.setFixedWidth(cell_width)
                g.addWidget(wd, i + 1, j + 1)
    g.setColumnStretch(len(col_titles) + 1, 1)
    return w


class MoneyEdit(QLineEdit):
    """ورودی مبلغ: هنگام تایپ به هزارگان تقسیم می‌شود (۱٬۲۵۰٬۰۰۰) و مقدار خام با value() خوانده می‌شود."""

    def __init__(self, text='', parent=None):
        super().__init__(parent)
        self.textEdited.connect(self._reformat)
        self.setValue(text)

    @staticmethod
    def _digits(t):
        from ..domain.textutil import en
        return ''.join(c for c in en(str(t or '')) if c.isdigit())

    @staticmethod
    def digits_fmt(v):
        """(ماده ۱۱ اصلاحات ۷٫۹) متن آماده با جداسازی هزارگان برای مقدار خام؛ برای ورودی‌های مبلغ."""
        from ..domain.textutil import fa
        digits = MoneyEdit._digits(v)
        if not digits:
            return ''
        return fa('{:,}'.format(int(digits)).replace(',', '٬'))

    def _format(self, digits):
        from ..domain.textutil import fa
        if not digits:
            return ''
        n = int(digits)
        return fa('{:,}'.format(n).replace(',', '٬'))

    def _reformat(self, text):
        cur = self.cursorPosition()
        left = len(self._digits(text[:cur]))
        digits = self._digits(text)
        new = self._format(digits)
        if new == text:
            return
        self.blockSignals(True)
        self.setText(new)
        pos, seen = len(new), 0
        if left == 0:
            pos = 0
        else:
            for i, ch in enumerate(new):
                if ch.isdigit() or ch in '۰۱۲۳۴۵۶۷۸۹':
                    seen += 1
                    if seen == left:
                        pos = i + 1
                        break
        self.setCursorPosition(pos)
        self.blockSignals(False)
        self.textChanged.emit(new)

    def setValue(self, v):
        self.setText(self._format(self._digits(v)))

    def value(self):
        return self._digits(self.text())
