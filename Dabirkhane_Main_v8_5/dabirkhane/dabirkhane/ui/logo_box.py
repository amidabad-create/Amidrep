# -*- coding: utf-8 -*-
"""جعبه‌ی بارگذاری لوگوی دهیاری (ماده ۱۵ اصلاحات ۸٫۰):
لوگو یک‌بار در تنظیمات بارگذاری می‌شود و در هدر وب، هدر برنامه، سربرگ خروجی‌های HTML
و با مارکر «لوگو» در فرم‌ها و قالب‌های Word استفاده می‌شود."""
from ..domain import brand as BR
from .settings_extra import ImagePick
from .helpers import hint
from .qt import QHBoxLayout
from .widgets import SectionBox


class LogoBox(SectionBox):
    """تنظیم لوگو در «تنظیمات»."""

    def __init__(self, ctx, parent=None):
        super().__init__('لوگوی دهیاری (هدر سایت + مارکر «لوگو» در فرم‌ها)', 'image', parent=parent)
        self.ctx = ctx
        self.body.addWidget(hint('تصویر لوگو را انتخاب کنید؛ همان لوگو در هدر وب‌سایت، هدر برنامه، سربرگ خروجی‌های HTML '
                                 'و در قالب‌ها با مارکر {{لوگو}} (Word) یا @logo (متن فرم‌ها) درج می‌شود.'))
        self.pick = ImagePick(BR.logo_iid(ctx.repo.db))
        row = QHBoxLayout()
        row.addWidget(self.pick, 1)
        self.body.addLayout(row)

    def load(self, db=None):
        self.pick.image_id = BR.logo_iid(db if db is not None else self.ctx.repo.db)
        self.pick._show()

    def save_to(self, db):
        BR.set_logo(db, self.pick.image_id)
