# -*- coding: utf-8 -*-
"""بخش «انتشار پیام» — نسخه ۸٫۳ (بخش ۱۵ سند الزامات):
* ارسال هم‌زمان متن و تصویر به کانال‌های انتخابی (تلگرام، ایتا، روبیکا، بله) — عملکرد اصلی حفظ شده است؛
* به درخواست کاربر، این قسمت‌ها از رابط کاربری حذف شد: «گروه‌های هدف»، «صف ارسال گروه‌ها»،
  «سابقه انتشار» و «وضعیت تحویل» — ارسال پیام بدون هیچ اختلالی کار می‌کند و
  داده‌های قبلی این بخش‌ها (SG/SQ/SH) در پایگاه‌داده دست‌نخورده باقی می‌ماند (بخش ۱۸).
توکن‌ها در «تنظیمات ← پیام‌رسان‌ها» ثبت می‌شوند (فقط مدیر — اصلاح SM-5).
"""
from ..domain import social as SO
from .qt import (QCheckBox, QFileDialog, QHBoxLayout, QLabel, QPlainTextEdit, QVBoxLayout, QWidget)
from .helpers import button, hint, info, warn
from .widgets import SectionBox


class SocialPage(QWidget):
    """صفحه انتشار پیام در کانال‌های پیام‌رسان — ساده و متمرکز (بخش ۱۵ سند الزامات)."""

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.image_bytes = None
        self.image_name = ''
        root = QVBoxLayout(self)

        # ---------------- تنظیمات: فقط راهنما (توکن و مقصد در تنظیمات ثبت می‌شود)
        box = SectionBox('ربات‌های پیام‌رسان', 'settings')
        cfg = SO.cfg_social(ctx.repo.db)
        missing = [lbl for k, lbl in SO.CHANNELS if not str(cfg['tokens'].get(k) or '').strip()]
        if missing:
            box.body.addWidget(hint('توکن ربات‌ها و شناسه کانال و پروکسی در «تنظیمات ← پیام‌رسان‌ها» ثبت می‌شود. '
                                    'هنوز توکن این‌ها تنظیم نشده: ' + '، '.join(missing)))
        else:
            box.body.addWidget(hint('توکن ربات‌ها و شناسه کانال و پروکسی در «تنظیمات ← پیام‌رسان‌ها» ثبت شده است. '
                                    'برای تغییر به همان بخش بروید.'))
        root.addWidget(box)

        # ---------------- متن پیام و کانال‌ها (عملکرد اصلی)
        box2 = SectionBox('متن و تصویر پیام کانال‌ها', 'mail')
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText('متن پیام را اینجا بنویسید… (هم‌زمان به کانال‌های انتخابی ارسال می‌شود)')
        self.text.setMinimumHeight(140)
        box2.body.addWidget(self.text)
        crow = QHBoxLayout()
        self.channel_checks = {}
        for key, label in SO.CHANNELS:
            cb = QCheckBox(label)
            cb.setChecked(key in cfg['channels'] or not cfg['channels'])
            self.channel_checks[key] = cb
            crow.addWidget(cb)
        crow.addStretch(1)
        box2.body.addLayout(crow)
        irow = QHBoxLayout()
        self.img_lab = QLabel('تصویر پیوست: انتخاب نشده (به تلگرام و بله با sendPhoto و به ایتا با sendFile می‌رود)')
        self.img_lab.setObjectName('hint')
        irow.addWidget(self.img_lab, 1)
        irow.addWidget(button('انتخاب تصویر', 'secondary', self.pick_image, 'image'))
        irow.addWidget(button('حذف تصویر', 'secondary', self.clear_image, 'trash'))
        box2.body.addLayout(irow)
        srow = QHBoxLayout()
        self.send_btn = button('ارسال هم‌زمان به کانال‌های انتخابی', 'primary', self.send_now, 'megaphone')
        srow.addWidget(self.send_btn)
        srow.addStretch(1)
        box2.body.addLayout(srow)
        self.result = QLabel('')
        self.result.setWordWrap(True)
        self.result.setObjectName('hint')
        box2.body.addWidget(self.result)
        root.addWidget(box2)
        root.addStretch(1)

    # ------------------------------------------------------------ refresh
    def refresh(self):
        """هیچ فهرستی برای تازه‌سازی نیست (بخش‌های حذف‌شده از رابط) — فقط وضعیت توکن‌ها ثابت است."""
        pass

    # ------------------------------------------------------------ ارسال کانال‌ها
    def _save_channels(self):
        repo = self.ctx.repo
        repo.pull()
        cfg = SO.cfg_social(repo.db)
        cfg['channels'] = [k for k, cb in self.channel_checks.items() if cb.isChecked()]
        SO.save_cfg(repo.db, cfg)
        repo.save()

    def pick_image(self):
        path, _f = QFileDialog.getOpenFileName(self, 'انتخاب تصویر پیام', '', 'تصویر (*.jpg *.jpeg *.png)')
        if not path:
            return
        try:
            with open(path, 'rb') as f:
                self.image_bytes = f.read()
            self.image_name = path.replace('\\', '/').split('/')[-1]
            self.img_lab.setText('تصویر پیوست: %s' % self.image_name)
        except OSError as e:
            warn(self, 'خواندن تصویر ناموفق بود: %s' % e)

    def clear_image(self):
        self.image_bytes, self.image_name = None, ''
        self.img_lab.setText('تصویر پیوست: انتخاب نشده')

    def send_now(self):
        text = self.text.toPlainText().strip()
        if not text and not self.image_bytes:
            warn(self, 'متن پیام را بنویسید (یا تصویری انتخاب کنید).')
            return
        kinds = [k for k, cb in self.channel_checks.items() if cb.isChecked()]
        if not kinds:
            warn(self, 'حداقل یک پیام‌رسان را انتخاب کنید.')
            return
        self._save_channels()
        repo = self.ctx.repo
        repo.pull()
        res = SO.send_all(repo.db, text, image_bytes=self.image_bytes, image_name=self.image_name or 'image.jpg', kinds=kinds)
        SO.save_history(repo.db, text, res, image_name=self.image_name, audience='کانال‌ها',
                        user=(repo.user or {}).get('name', ''))
        repo.save()
        label = dict(SO.CHANNELS)
        lines = ['%s: %s' % (label.get(k, k), ('✅ ' if ok else '⛔ ') + msg) for k, (ok, msg) in res.items()]
        self.result.setText('\n'.join(lines))
        if all(ok for ok, _m in res.values()):
            info(self, 'پیام به همه‌ی کانال‌های انتخابی ارسال شد.')
        else:
            warn(self, 'برخی کانال‌ها ارسال نشدند؛ جزئیات زیر پیام آمده است.')
