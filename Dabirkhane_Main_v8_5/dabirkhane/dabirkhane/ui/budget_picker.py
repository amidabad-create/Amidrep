# -*- coding: utf-8 -*-
"""انتخابگر درختی سرفصل بودجه (ماده ۱۴ اصلاحات ۷٫۹) — نسخه ۸٫۳ (بخش‌های ۷ و ۸ سند الزامات):

* جستجوی سرفصل با کد یا عنوان: با تایپ، نتایج منطبق در Completer نمایش داده می‌شود؛
* ورود کد کامل با تطبیق دقیق → انتخاب خودکار سرفصل و فراخوانی on_auto (انتقال کرسر به فیلد بعدی)؛
* فیلتر قطعی بر اساس فرم فراخواننده و نوع عملیات: set_kind('درآمد'/'هزینه') فقط سرفصل‌های همان نوع
  را می‌پذیرد و پیشنهاد هوشمند نمی‌تواند این فیلتر را نقض کند؛
* در صورت وجود چند نتیجه، فهرست انتخاب (Completer) و درخت کامل هم به‌صورت دستی در دسترس است.
مقدار انتخابی، همان متن استاندارد «کد عنوان» است که در سند ذخیره می‌شود (کد، شناسه‌ی پایدار سرفصل است).
"""
from ..domain import budget as BG
from ..domain.textutil import en, fa
from .qt import (QCompleter, QDialog, QHBoxLayout, QLabel, QLineEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget, Qt)
from .helpers import button, hint, warn
from .widgets import FlowGrid


class BudgetTreeDialog(QDialog):
    """پنجره‌ی درخت سرفصل بودجه (کل → جز) با جستجو و ورود مستقیم کد تفضیلی."""

    def __init__(self, db, kind=None, current='', parent=None):
        super().__init__(parent)
        self.db = db
        self.kind = kind
        self.selected = ''
        self.setWindowTitle('انتخاب سرفصل بودجه (درخت کل به جز)')
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.resize(680, 560)
        root = QVBoxLayout(self)
        root.addWidget(hint('سرفصل را از درخت باز کنید و سرفصل تفضیلیِ آخر (برگ) را انتخاب کنید؛ '
                            'یا کد تفضیلی را در کادر پایین تایپ و Enter بزنید.' +
                            (' فقط سرفصل‌های «%s» نمایش داده می‌شود.' % kind if kind else '')))
        self.search = QLineEdit()
        self.search.setPlaceholderText('جستجو در عنوان یا کد…')
        self.search.textChanged.connect(self._filter)
        root.addWidget(self.search)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(['سرفصل (کد — عنوان)', 'نوع', 'مبلغ مصوب'])
        self.tree.setColumnWidth(0, 380)
        self.tree.setColumnWidth(1, 70)
        self.tree.itemDoubleClicked.connect(lambda *_: self._pick())
        root.addWidget(self.tree, 1)
        g = FlowGrid()
        self.code = QLineEdit()
        self.code.setPlaceholderText('کد تفضیلی، مثلاً ۱۱۱۱۰')
        g.add_field('ورود مستقیم کد تفضیلی', self.code, 200)
        root.addWidget(g)
        row = QHBoxLayout()
        row.addWidget(button('انتخاب', on_click=self._pick))
        row.addWidget(button('یافتن کد', 'secondary', self._pick_code))
        row.addWidget(button('انصراف', 'secondary', self.reject))
        row.addStretch(1)
        root.addLayout(row)
        self._fill(current)

    def _add_item(self, it, parent_w):
        code = str(it.get('code') or '')
        leaf = BG.is_leaf(self.db, it)
        txt = '%s — %s%s' % (fa(code), it.get('title') or '', ('' if leaf else '  ◄ کل'))
        w = QTreeWidgetItem([txt, it.get('kind') or '', fa(int(it.get('amount') or 0)) if leaf else '—'])
        w.setData(0, Qt.ItemDataRole.UserRole, BG.label(it))
        w.setData(0, Qt.ItemDataRole.UserRole + 1, code)
        if not leaf:
            f = w.font(0)
            f.setBold(True)
            w.setFont(0, f)
            # بازخورد: سرفصل‌های «کل» (غیر تفضیلی) قابل انتخاب نیستند — فقط باز شدن برای دیدن زیرمجموعه‌ها
            w.setFlags(w.flags() & ~Qt.ItemFlag.ItemIsSelectable)
        if parent_w is None:
            self.tree.addTopLevelItem(w)
        else:
            parent_w.addChild(w)
        return w

    def _fill(self, current=''):
        self.tree.clear()
        items = BG.items(self.db)
        by_parent = {}
        for x in items:
            by_parent.setdefault(str(x.get('parent') or ''), []).append(x)
        order = lambda lst: sorted(lst, key=lambda x: en(str(x.get('code') or '')))

        def has_kind(code):
            for y in by_parent.get(code, []):
                c = str(y.get('code') or '')
                if y.get('kind') == self.kind or has_kind(c):
                    return True
            return False

        def add_children(parent_w, parent_code=''):
            for x in order(by_parent.get(parent_code, [])):
                code = str(x.get('code') or '')
                kids = by_parent.get(code, [])
                if self.kind and x.get('kind') != self.kind and not has_kind(code):
                    continue
                w = self._add_item(x, parent_w)
                if kids:
                    add_children(w, code)
                if current and BG.label(x) == current:
                    self.tree.setCurrentItem(w)

        add_children(None)
        self.tree.expandAll()

    def _filter(self, t):
        t = en(t).strip().lower()
        def walk(w):
            hit = t in en(w.text(0)).lower() if t else True
            kid_hit = False
            for i in range(w.childCount()):
                kid_hit = walk(w.child(i)) or kid_hit
            w.setHidden(bool(t) and not (hit or kid_hit))
            if t and hit:
                w.setExpanded(True)
            return hit or kid_hit
        for i in range(self.tree.topLevelItemCount()):
            walk(self.tree.topLevelItem(i))

    def _pick_code(self):
        code = en(self.code.text()).strip()
        if not code:
            return self._pick()
        it = BG.by_code(self.db, code)
        if it is None:
            warn(self, 'سرفصلی با کد «%s» در درخت بودجه نیست.' % fa(code))
            return
        if self.kind and it.get('kind') != self.kind:
            warn(self, 'کد «%s» از نوع «%s» است و با نوع این سند نمی‌خواند.' % (fa(code), it.get('kind') or ''))
            return
        self.selected = BG.label(it)
        self.accept()

    def _pick(self):
        w = self.tree.currentItem()
        if w is None:
            self.selected = ''
            self.reject()
            return
        # بازخورد: سرفصل «کل» قابل انتخاب نیست؛ فقط سرفصل تفضیلیِ آخر (برگ)
        it = BG.by_code(self.db, str(w.data(0, Qt.ItemDataRole.UserRole + 1) or ''))
        if it is not None and not BG.is_leaf(self.db, it):
            warn(self, 'سرفصل «کل» قابل انتخاب نیست؛ یک سرفصل تفضیلیِ آخر (برگ) را انتخاب کنید.')
            return
        self.selected = str(w.data(0, Qt.ItemDataRole.UserRole) or '')
        self.accept()


class BudgetPicker(QLineEdit):
    """کادر «سرفصل بودجه» — بخش ۸ سند الزامات:
    * تایپ کد یا عنوان → فهرست نتایج منطبق (Completer)؛
    * کد کامل و تطبیق دقیق → انتخاب خودکار و انتقال کرسر (on_auto)؛
    * دکمه‌ی درخت برای فراخوانی دستی درخت کامل؛
    * فیلتر قطعی نوع (درآمد/هزینه) با set_kind — انتخاب خارج از فیلتر مجاز نیست."""

    def __init__(self, db, value='', kind=None, parent=None):
        super().__init__(parent)
        self.db, self.kind = db, kind
        self.on_auto = None          # بعد از انتخاب خودکار با کد کامل صدا زده می‌شود (کرسر به فیلد بعدی)
        self.setText(str(value or ''))
        self.setPlaceholderText('کد تفضیلی بودجه یا بخشی از عنوان… (کد کامل = انتخاب خودکار)')
        self.setReadOnly(False)
        self._btn = button('درخت', 'secondary', self._open)
        self._btn.setMaximumWidth(64)
        self._comp = None
        self._fill_completer()
        self.editingFinished.connect(self._finish)

    def set_kind(self, kind):
        """فیلتر قطعی نوع سرفصل (بخش ۸ سند الزامات: نوع فرم ← نوع عملیات)."""
        if str(kind or '') != str(self.kind or ''):
            self.kind = kind
            self._fill_completer()

    def _allowed(self, code):
        """آیا این کد با فیلتر نوع سازگار است؟ kind خالی یعنی بدون فیلتر."""
        if not self.kind:
            return True
        it = BG.by_code(self.db, code)
        return it is not None and str(it.get('kind') or '') == str(self.kind)

    def _fill_completer(self):
        labs = BG.labels(self.db, kind=self.kind)
        comp = QCompleter(labs, self)
        comp.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        comp.setFilterMode(Qt.MatchFlag.MatchContains)
        self.setCompleter(comp)
        self._comp = comp

    def widget(self):
        """خود کادر + دکمه درخت در یک قاب (برای FlowGrid.add_field)."""
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addWidget(self, 1)
        lay.addWidget(self._btn)
        w._budget_picker = self      # برای read_widget
        return w

    def _open(self):
        d = BudgetTreeDialog(self.db, kind=self.kind, current=self.text(), parent=self)
        if d.exec() and d.selected:
            self.setText(d.selected)

    def _finish(self):
        """پایان ویرایش: کد کامل منطبق = انتخاب خودکار + انتقال کرسر (بخش ۸–۳ سند الزامات).
        بازخورد: سرفصل «کل» (غیر تفضیلی) انتخاب نمی‌شود."""
        t = en(self.text()).strip()
        if not t:
            return
        digits = ''.join(c for c in t.split(' ')[0] if c.isdigit())
        if digits and digits == t.replace(' ', '') and self._allowed(digits):
            it = BG.by_code(self.db, digits)
            if it is not None:
                if not BG.is_leaf(self.db, it):
                    warn(self, 'سرفصل «کل» قابل انتخاب نیست؛ کد سرفصل تفضیلیِ آخر (برگ) را وارد کنید.')
                    return
                lab = BG.label(it)
                if lab != self.text():
                    self.setText(lab)
                if self.on_auto:
                    try:
                        self.on_auto()
                    except Exception:  # noqa: BLE001
                        pass
                return
        self.resolve()

    def resolve(self):
        """کد تایپ‌شده را به عنوان استاندارد تبدیل می‌کند؛ اگر نبود متن را برمی‌گرداند.
        فیلتر قطعی نوع نقض نمی‌شود و سرفصل «کل» هم انتخاب نمی‌شود (بازخورد)."""
        t = en(self.text()).strip()
        if not t:
            return ''
        digits = ''.join(c for c in t.split(' ')[0] if c.isdigit())
        if digits:
            it = BG.by_code(self.db, digits)
            if it is not None and self._allowed(digits) and BG.is_leaf(self.db, it):
                lab = BG.label(it)
                self.setText(lab)
                return lab
        lab = BG.label_for(self.db, t)
        if lab:
            it = BG.by_code(self.db, str(lab).split(' ')[0])
            if it is not None and self._allowed(str(lab).split(' ')[0]) and BG.is_leaf(self.db, it):
                self.setText(lab)
                return lab
        return self.text().strip()
