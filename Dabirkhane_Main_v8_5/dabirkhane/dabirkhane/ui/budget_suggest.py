# -*- coding: utf-8 -*-
"""ویجت پیشنهاد هوشمند سرفصل بودجه — نسخه ۸٫۲ (بازخورد ۳، محوریت بودجه) + نسخه ۸٫۳ (بخش ۸ سند الزامات):
با هر تغییر در شرح/طرف حساب/نوع سند، سرفصل‌های مناسب درخت بودجه پیشنهاد می‌شوند و
با انتخاب هر گزینه، کادر سرفصل همان فرم خودکار پر می‌شود.
بخش ۸ سند الزامات: ترتیب اولویت فیلتر = نوع فرم فراخواننده ← نوع عملیات ← طبقه‌بندی ← پیشنهاد هوشمند؛
پیشنهاد هوشمند هرگز فیلترهای قطعی (نوع درآمد/هزینه) را نقض نمی‌کند — همیشه با همان فیلتر پرس‌وجو می‌شود.
"""
from ..domain import budget as BG
from .qt import QComboBox, QHBoxLayout, Qt
from .helpers import button, hint
from .budget_picker import BudgetTreeDialog


class BudgetSuggest(QComboBox):
    """کمبوی پیشنهاد سرفصل بودجه؛ update_for(text) فهرست را تازه می‌کند."""

    def __init__(self, db, kind=None, on_pick=None, parent=None):
        super().__init__(parent)
        self.db, self.kind, self._on_pick = db, kind, on_pick
        self._reset()
        self.currentIndexChanged.connect(self._pick)
        self._last = ''

    def _reset(self):
        self.blockSignals(True)
        self.clear()
        self.addItem('پیشنهاد سرفصل بودجه… (از روی شرح و نوع سند)', '')
        self.blockSignals(False)

    def set_kind(self, kind):
        """فیلتر قطعی نوع (درآمد/هزینه) — پیشنهادها فقط از همان نوع هستند."""
        if str(kind or '') != str(self.kind or ''):
            self.kind = kind if kind else None
            self._last = None          # فهرست پیشنهاد با فیلتر تازه بازسازی می‌شود

    def update_for(self, text, force=False):
        t = str(text or '').strip()
        if not force and t == self._last:
            return
        self._last = t
        self.blockSignals(True)
        self.clear()
        self.addItem('پیشنهاد سرفصل بودجه…', '')
        try:
            for lab, _score in BG.suggest(self.db, text, kind=self.kind):
                self.addItem(lab, lab)
        except Exception:
            pass
        self.blockSignals(False)

    def _pick(self, *_):
        lab = self.currentData()
        if lab and self._on_pick:
            try:
                self._on_pick(lab)
            except Exception:
                pass

    @staticmethod
    def row(db, combo_target=None, kind=None, parent=None):
        """یک ردیف کامل: پیشنهاد + دکمه‌ی درخت بودجه؛ برمی‌گرداند (ویجت ردیف، کمبو پیشنهاد)."""
        from .qt import QWidget as _QW
        sug = BudgetSuggest(db, kind=kind)

        def pick(lab):
            if combo_target is None:
                return
            if hasattr(combo_target, 'setText'):
                combo_target.setText(lab)
            elif hasattr(combo_target, 'setCurrentText'):
                combo_target.setCurrentText(lab)

        sug._on_pick = pick
        host = _QW()
        lay = QHBoxLayout(host)
        lay.setContentsMargins(0, 0, 0, 0)

        def open_tree():
            d = BudgetTreeDialog(db, kind=kind, parent=host)
            if d.exec() and d.selected:
                pick(d.selected)

        lay.addWidget(sug, 1)
        lay.addWidget(button('درخت بودجه', 'secondary', open_tree, 'chart'))
        return host, sug
