# -*- coding: utf-8 -*-
"""پنجره‌ی پیش‌نمایش فیش حقوقی داخل برنامه (نه مرورگر): نمایش، چاپ، ذخیره PDF و ذخیره Word.

نسخه ۷٫۶: فیش‌ها به‌جای باز شدن در مرورگر، در همین پنجره نمایش داده می‌شوند و از همین‌جا
قابل چاپ (پیش‌نمایش چاپگر)، ذخیره PDF و ذخیره Word (با قالب Word کاربر در «نمونه‌ها») هستند.
"""
import re

from ..domain import payroll as PAY
from .helpers import button, fit_dialog, html_browser, info, save_docx, save_bytes, warn
from .pdf_output import html_to_pdf_bytes, preview_html
from .qt import (QDialog, QHBoxLayout, QTextBrowser, QVBoxLayout, Qt)
from .widgets import SectionBox


class SlipPreviewDialog(QDialog):
    """پیش‌نمایش یک یا چند فیش حقوقی در پنجره‌ی جداگانه با امکان چاپ و ذخیره."""

    def __init__(self, ctx, entries, parent=None, title='فیش حقوقی', html=None):
        super().__init__(parent)
        self.ctx, self.entries = ctx, list(entries or [])
        self._preset_html = html
        self.repo = ctx.repo
        self.db = self.repo.db
        self.setWindowTitle(title)
        fit_dialog(self, 860, 900)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        root = QVBoxLayout(self)
        box = SectionBox(title, 'card', parent=self)
        self.browser = html_browser()
        self.browser.setOpenExternalLinks(False)
        self.browser.setMinimumHeight(430)
        box.body.addWidget(self.browser, 1)
        root.addWidget(box, 1)
        self._html = None
        row = QHBoxLayout()
        row.addWidget(button('چاپ / PDF (پیش‌نمایش چاپگر)', 'primary', self.print_slips, 'printer'))
        row.addWidget(button('ذخیره PDF', 'secondary', self.save_pdf, 'download'))
        row.addWidget(button('ذخیره Word', 'secondary', self.save_word, 'file'))
        row.addWidget(button('بستن', 'secondary', self.reject))
        row.addStretch(1)
        root.addLayout(row)
        self._render()

    # ------------------------------------------------------------------ ساخت محتوا
    def _render(self):
        from ..domain import fish_tpl as FT
        if self._preset_html:
            self._html = self._preset_html
            self.browser.setHtml(self._html)
            return
        bodies = []
        for e in self.entries:
            V, items, per = PAY.slip_vars(self.db, e)
            if not V:
                continue
            tpl = FT.fish_template(self.db)['html']
            body = FT.render_fish(V, items['earn'], items['ded'], tpl)
            # قالب ممکن است سند کامل باشد؛ فقط بدنه لازم است
            m = re.search(r'<body[^>]*>([\s\S]*?)</body>', body, re.I)
            bodies.append(m.group(1) if m else body)
        if not bodies:
            self.browser.setHtml('<p style="color:#a00">فیشی برای نمایش پیدا نشد؛ ابتدا رکورد حقوق را ذخیره کنید.</p>')
            self._html = None
            return
        page = FT.slips_page(bodies)
        # دکمه‌ی چاپ داخل HTML در پنجره معنی ندارد؛ حذف می‌شود
        self._html = page.replace('<div class="noprint" style="text-align:center;margin:8px"><button onclick="window.print()">چاپ / ذخیره PDF</button></div>', '')
        self.browser.setHtml(self._html)

    # ------------------------------------------------------------------ عملیات
    def print_slips(self):
        if not self._html:
            warn(self, 'فیشی برای چاپ وجود ندارد.')
            return
        if not preview_html(self, self._html):
            info(self, 'ماژول چاپ در این سیستم در دسترس نیست؛ از «ذخیره PDF» استفاده کنید.')

    def save_pdf(self):
        if not self._html:
            warn(self, 'فیشی برای ذخیره وجود ندارد.')
            return
        try:
            data = html_to_pdf_bytes(self._html)   # ماده ۲۱: HTML آماده مستقیم به PDF
        except Exception as e:  # noqa: BLE001
            warn(self, 'ساخت PDF ناموفق بود: %s' % e)
            return
        ym = str(self.entries[0].get('month') or '').replace('/', '-') if self.entries else ''
        save_bytes(self, data, 'فیش-حقوق-%s.pdf' % ym, 'PDF (*.pdf)')

    def save_word(self):
        if not self.entries:
            warn(self, 'فیشی برای ذخیره وجود ندارد.')
            return
        tid = PAY.slip_tpl(self.db)
        if not tid:
            warn(self, 'هنوز قالب Word فیش حقوقی تعریف نشده است.\n\nدر بخش «نمونه‌ها» دکمه‌ی «+ قالب فیش حقوقی» را بزنید و فایل Word خودتان را بارگذاری کنید؛ '
                       'یا ابتدا «دریافت قالب Word نمونه فیش حقوقی» را بگیرید، همان را ویرایش و بارگذاری کنید.\n\n'
                       'راه دیگر: از تنظیمات ← قالب و کاغذ ← «قالب Word فیش حقوقی» همین قالب را انتخاب کنید.')
            return
        spec = PAY.slips_docs_spec(self.db, self.entries, tid)
        if not spec['docs']:
            warn(self, 'پرسنل این فیش‌ها پیدا نشد.')
            return
        self.repo.pull()
        ym = str(self.entries[0].get('month') or '').replace('/', '-')
        if len(self.entries) > 1:
            save_docx(self, 'فیش-حقوق-%s.docx' % ym, spec)
        else:
            save_docx(self, spec['docs'][0]['name'], spec)
