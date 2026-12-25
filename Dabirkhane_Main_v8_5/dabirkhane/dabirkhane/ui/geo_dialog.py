# -*- coding: utf-8 -*-
"""بانک خیابان‌ها، کوچه‌ها و پلاک‌ها (ماده ۱۸ نسخه ۷٫۷ + ماده ۴ اصلاحات ۸٫۰).

ساختار مجموعه/زیرمجموعه‌ای مثل کدهای بودجه: **روستا ← خیابان ← کوچه ← پلاک (+ خانوار)**.
صفحه‌ی بانک حالا مرور آبشاری دارد: روستا انتخاب می‌شود → خیابان‌های همان روستا در لیست زیر
نمایش داده می‌شود → با انتخاب خیابان فقط کوچه‌های همان خیابان می‌آید → با انتخاب کوچه
پلاک‌های همان کوچه به‌همراه خانوارها/مالک نمایش داده می‌شود.
ثبت جدید هم آبشاری است (خیابان تازه زیر روستای انتخابی، کوچه تازه زیر خیابان انتخابی، ...).
"""
from ..domain import geos as GEO
from ..importers import parse_geo_import
from .helpers import button, confirm, hint, icon_button, info, pick_open, warn
from .qt import (QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QPushButton, QScrollArea,
                 QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, Qt)
from .widgets import FlowGrid, FlowLayout, SectionBox


class GeoBankDialog(QWidget):
    """پنجره‌ی مدیریت بانک خیابان‌ها/کوچه‌ها/پلاک‌ها (داخل سربرگ بانک املاک)."""

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self._syncing = False
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        box = SectionBox('بانک خیابان‌ها، کوچه‌ها و پلاک‌ها (روستا ← خیابان ← کوچه ← پلاک)', 'pin')
        box.body.addWidget(hint('منطق مجموعه/زیرمجموعه مثل کدهای بودجه است: با انتخاب روستا، فقط خیابان‌های همان روستا؛ '
                                'با انتخاب خیابان، فقط کوچه‌های همان خیابان؛ با انتخاب کوچه، پلاک‌ها و خانوارهای همان کوچه. '
                                'هر نام تازه در فرم‌ها هم به همین بانک اضافه می‌شود و ثبت تکراری بی‌مورد نمی‌سازد.'))

        # ---------------- مرور آبشاری
        cascade = QHBoxLayout()
        cv = QVBoxLayout()
        cv.addWidget(QLabel('روستا:'))
        self.village = QComboBox()
        self.village.setEditable(True)
        self.village.currentIndexChanged.connect(self.fill_streets)
        self.village.lineEdit().editingFinished.connect(self.fill_streets)
        cv.addWidget(self.village)
        cascade.addLayout(cv)

        cv2 = QVBoxLayout()
        cv2.addWidget(QLabel('خیابان‌ها:'))
        self.st_list = QComboBox()
        self.st_list.currentIndexChanged.connect(self.fill_alleys)
        cv2.addWidget(self.st_list)
        cascade.addLayout(cv2)

        cv3 = QVBoxLayout()
        cv3.addWidget(QLabel('کوچه‌های همین خیابان:'))
        self.al_list = QComboBox()
        self.al_list.currentIndexChanged.connect(self.fill_plaks)
        cv3.addWidget(self.al_list)
        cascade.addLayout(cv3)
        box.body.addLayout(cascade)
        box.body.addWidget(hint('خیابان‌هایی که کوچه ندارند: پلاک‌هایشان مستقیم زیر خیابان ثبت می‌شود و با انتخاب خیابان، همین‌جا در جدول پایین دیده می‌شود.'))

        self.plk_tbl = QTableWidget(0, 4)
        self.plk_tbl.setHorizontalHeaderLabels(['پلاک', 'مالک / متعلق به', 'کد خانوار', 'کد پلاک'])
        self.plk_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.plk_tbl.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.plk_tbl.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.plk_tbl.setAlternatingRowColors(True)
        self.plk_tbl.setMinimumHeight(220)
        box.body.addWidget(self.plk_tbl)
        self.count = QLabel('')
        self.count.setObjectName('hint')
        box.body.addWidget(self.count)

        # ---------------- ثبت جدید آبشاری
        add = FlowGrid()
        self.kind = QComboBox()
        for k, t in GEO.KINDS.items():
            self.kind.addItem(t, k)
        self.kind.currentIndexChanged.connect(self._kind_changed)
        self.name = QLineEdit()
        self.name.setPlaceholderText('مثلاً امام خمینی / کوچه ۳ / پلاک ۱۲')
        self.owner_edit = QLineEdit()
        self.owner_edit.setPlaceholderText('مالک / متعلق به (اختیاری — برای پلاک)')
        add.add_field('نوع', self.kind, 130)
        add.add_field('نام', self.name, 240)
        add.add_field('مالک / متعلق به', self.owner_edit, 240)
        box.body.addWidget(add)
        # دکمه‌ها با چیدمان جریانی تا پنجره هرگز عریض‌تر از صفحه نشود (بازخورد کاربر)
        flow = FlowLayout(hspacing=6, vspacing=6)
        flow.addWidget(button('+ افزودن به بانک', on_click=self.add_one))
        flow.addWidget(button('ویرایش / تغییر نام مورد انتخاب‌شده', 'secondary', self.rename_one, 'edit'))
        flow.addWidget(button('حذف خیابان انتخابی', 'danger', lambda: self.delete_level('street'), 'trash'))
        flow.addWidget(button('حذف کوچه انتخابی', 'danger', lambda: self.delete_level('alley'), 'trash'))
        flow.addWidget(button('حذف پلاک انتخاب‌شده', 'danger', self.delete_plak, 'trash'))
        flow.addWidget(button('پاکسازی تکراری‌ها', 'secondary', self.merge_dups, 'refresh'))
        flow.addWidget(button('حذف کامل بانک معابر', 'danger', self.wipe_bank, 'trash'))
        flow.addWidget(button('استخراج از بانک اهالی', 'secondary', self.extract_residents, 'users'))
        flow.addWidget(button('وارد کردن از اکسل', 'secondary', self.import_excel, 'file'))
        flow.addWidget(button('به‌روزرسانی فهرست', 'secondary', self.fill, 'refresh'))
        box.body.addLayout(flow)
        root.addWidget(box)
        box.body.addWidget(hint('پیوندها شناسه‌ای‌اند (نسخه ۸٫۱): تغییر نام خیابان/کوچه، فرزندانش را نمی‌شکند و بانک‌های هم‌نام دو روستا با هم قاطی نمی‌شوند.'))
        self.fill()

    # ------------------------------------------------------------ مرور آبشاری
    def fill(self, *_):
        self.ctx.repo.pull()
        GEO.ensure_codes(self.ctx.repo.db)
        GEO.ensure_villages(self.ctx.repo.db)
        cur_v = self.village.currentText() if self.village.count() else ''
        self._syncing = True
        self.village.clear()
        items = GEO.villages(self.ctx.repo.db)
        default = GEO.village_name(self.ctx.repo.db)
        if default and default not in items:
            items.insert(0, default)
        for v in items:
            self.village.addItem(v)
        if cur_v:
            i = self.village.findText(cur_v)
            self.village.setCurrentIndex(max(i, 0))
        elif items:
            self.village.setCurrentIndex(0)
        self._syncing = False
        self.fill_streets()

    def _village(self):
        return self.village.currentText().strip() if self.village.count() else ''

    def fill_streets(self, *_):
        if self._syncing:
            return
        self._syncing = True
        db = self.ctx.repo.db
        v = self._village()
        self.st_list.clear()
        for s in GEO.streets(db, village=v):
            self.st_list.addItem(str(s.get('name') or ''), str(s.get('id') or ''))
        self._syncing = False
        self.fill_alleys()

    def fill_alleys(self, *_):
        if self._syncing:
            return
        self._syncing = True
        db = self.ctx.repo.db
        self.al_list.clear()
        street = self.st_list.currentText().strip()
        sid = str(self.st_list.currentData() or '') if self.st_list.count() else ''
        # بخش ۵ سند الزامات: بعد از انتخاب هر خیابان، گزینه‌ی «— ریشه —» در فیلد کوچه می‌آید تا
        # پلاک‌های ثبت‌شده‌ی مستقیم زیر ریشه‌ی همان خیابان (بدون کوچه) هم نمایش داده شوند.
        if street:
            self.al_list.addItem('— ریشه —', sid or street)
        alleys = GEO.alleys_of(db, street) if street else []
        if street and not alleys:
            # خیابان بدون کوچه: فقط ریشه؛ جدول پایین پلاک‌های مستقیم خیابان را نشان می‌دهد
            self.al_list.setItemText(0, '— ریشه (این خیابان کوچه ندارد) —')
        else:
            for a in alleys:
                self.al_list.addItem(str(a.get('name') or ''), str(a.get('id') or ''))
        self._syncing = False
        self.fill_plaks()

    def fill_plaks(self, *_):
        if self._syncing:
            return
        db = self.ctx.repo.db
        from ..domain.textutil import fa
        street = self.st_list.currentText().strip()
        alley = self.al_list.currentText().strip()
        street_id = str(self.st_list.currentData() or '') if self.st_list.count() else ''
        alley_id = str(self.al_list.currentData() or '') if self.al_list.count() else ''
        # انتخاب «— ریشه —» یا خیابان بدون کوچه → پلاک‌های مستقیم زیر خیابان (بخش ۵ سند الزامات)
        if alley and (alley_id in ('',) or alley.startswith('— ریشه') or alley.startswith('— این خیابان')):
            plaks = GEO.plates_of_street(db, street_id or street)
        elif alley and not alley.startswith('—'):
            plaks = GEO.plates_of(db, alley_id or alley)
        elif street:
            plaks = GEO.plates_of_street(db, street_id or street)
        else:
            plaks = []
        rows = []
        for p_ in plaks:
            rows.append([fa(str(p_.get('name') or '')), fa(str(p_.get('label') or '')),
                         fa(str(p_.get('hh') or '')), fa(str(p_.get('code') or ''))])
        self.plk_tbl.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, v in enumerate(r):
                self.plk_tbl.setItem(i, j, QTableWidgetItem(v))
        ns = len(GEO.streets(db, village=self._village()))
        na = len(GEO.alleys_of(db, street)) if street else 0
        at_root = bool(alley) and (alley.startswith('— ریشه') or alley.startswith('— این خیابان') or not alley_id)
        if alley and not at_root:
            scope = 'کوچه «%s»: %s پلاک' % (fa(alley), fa(len(rows)))
        elif alley and alley.startswith('— ریشه ('):
            scope = ('ریشه‌ی خیابان «%s» (بدون کوچه): %s پلاک مستقیم زیر خیابان' % (fa(street), fa(len(rows)))) if rows \
                else 'ریشه‌ی خیابان «%s»: پلاکی ثبت نشده' % fa(street)
        elif alley:
            scope = ('ریشه‌ی خیابان «%s»: %s پلاک مستقیم زیر خیابان' % (fa(street), fa(len(rows)))) if rows \
                else 'ریشه‌ی خیابان «%s»: پلاکی در ریشه ثبت نشده' % fa(street)
        elif street:
            scope = ('خیابان «%s»: %s پلاک' % (fa(street), fa(len(rows)))) if rows \
                else 'خیابان «%s»: پلاکی ثبت نشده' % fa(street)
        else:
            scope = 'پلاکی نمایش داده نمی‌شود'
        self.count.setText('روستا «%s»: %s خیابان · خیابان «%s»: %s کوچه · %s — '
                           'کدها خودکار و ترتیبی‌اند (کد خیابان در بانک، کد کوچه داخل خیابان).' %
                           (fa(self._village() or '—'), fa(ns), fa(street or '—'), fa(na), scope))

    def _kind_changed(self, *_):
        """راهنمای ثبت آبشاری: نام والد از انتخاب‌های بالای فرم می‌آید (ماده ۴)."""
        k = self.kind.currentData()
        if k == 'street':
            self.name.setPlaceholderText('نام خیابان — زیر روستای «%s»' % self._village())
        elif k == 'alley':
            self.name.setPlaceholderText('نام کوچه — زیر خیابان «%s»' % self.st_list.currentText())
        elif k == 'plak':
            p_name = self.al_list.currentText().strip()
            if not p_name or p_name.startswith('—'):
                p_name = self.st_list.currentText().strip()
            self.name.setPlaceholderText('شماره پلاک — زیر «%s»' % p_name)

    # ------------------------------------------------------------ ثبت و ویرایش
    def _selected_id(self, kind):
        """شناسه رکورد انتخاب‌شده از مرور آبشاری (خیابان یا کوچه)."""
        src = self.st_list if kind == 'street' else self.al_list
        return str(src.currentData() or '') if src.count() else ''

    def rename_one(self):
        """تغییر نام/کد مورد انتخاب‌شده: اولویت پلاک جدول، بعد کوچه، بعد خیابان (اصلاح GE-5)."""
        from .qt import QInputDialog
        r = self.plk_tbl.currentRow()
        db = self.ctx.repo.db
        rec = None
        if r >= 0 and self.al_list.currentData():
            aid = str(self.al_list.currentData())
            nm = self.plk_tbl.item(r, 0).text() if self.plk_tbl.item(r, 0) else ''
            rec = next((x for x in GEO.items(db) if x.get('kind') == 'plak' and str(x.get('pid') or '') == aid and
                        GEO._norm_loose(x.get('name')) == GEO._norm_loose(nm)), None)
        if rec is None and self.al_list.currentData():
            rec = next((x for x in GEO.items(db) if x.get('kind') == 'alley' and str(x.get('id')) == str(self.al_list.currentData())), None)
        if rec is None and self.st_list.currentData():
            rec = next((x for x in GEO.items(db) if x.get('kind') == 'street' and str(x.get('id')) == str(self.st_list.currentData())), None)
        if rec is None:
            warn(self, 'ابتدا از مرور آبشاری یک خیابان یا کوچه را انتخاب کنید (یا پلاکی در جدول).')
            return
        title = {'street': 'خیابان', 'alley': 'کوچه', 'plak': 'پلاک'}.get(rec.get('kind'), '')
        new_name, ok = QInputDialog.getText(self, 'ویرایش %s' % title,
                                            'نام تازه‌ی %s:' % title, text=str(rec.get('name') or ''))
        if not ok:
            return
        new_code, ok2 = QInputDialog.getText(self, 'کد %s (اختیاری)' % title, 'کد تازه (خالی = بدون تغییر):', text=str(rec.get('code') or ''))
        if not ok2:
            return
        self.ctx.repo.pull()
        db = self.ctx.repo.db
        cur = next((x for x in GEO.items(db) if str(x.get('id')) == str(rec.get('id'))), None)
        if cur is None:
            warn(self, 'رکورد پیدا نشد.')
            return
        if not GEO.rename(db, cur['id'], new_name, new_code if ok2 else None):
            warn(self, 'تغییر نام ممکن نشد (نام تازه در همان دامنه تکراری است یا خالی است).')
            return
        self.ctx.repo.save()
        self.fill()
        info(self, '«%s» به «%s» تغییر کرد؛ فرزندان و پیوندها سالم ماندند.' % (fa_(rec.get('name')), fa_(new_name)))

    def add_one(self):
        kind = self.kind.currentData()
        name = self.name.text().strip()
        if not name:
            warn(self, 'نام را وارد کنید.')
            return
        parent = ''
        village = ''
        if kind == 'street':
            village = self._village()
        elif kind == 'alley':
            parent = self.st_list.currentText().strip()
            if not parent:
                warn(self, 'ابتدا از مرور بالای فرم یک خیابان انتخاب کنید تا کوچه تازه زیر همان ثبت شود.')
                return
        elif kind == 'plak':
            parent = self.al_list.currentText().strip()
            if not parent:
                # خیابان بدون کوچه: پلاک مستقیم زیر خیابان ثبت می‌شود (بازخورد کاربر)
                parent = str(self.st_list.currentData() or '') or self.st_list.currentText().strip()
                if not parent:
                    warn(self, 'ابتدا از مرور بالای فرم یک خیابان یا کوچه انتخاب کنید تا پلاک زیر همان ثبت شود.')
                    return
        self.ctx.repo.pull()
        parent = parent  # noqa: F841 (خوانا نگه داشته می‌شود)
        if kind == 'alley':
            parent = str(self.st_list.currentData() or '') or self.st_list.currentText().strip()
        elif kind == 'plak':
            parent = str(self.al_list.currentData() or '') or self.al_list.currentText().strip()
        GEO.add(self.ctx.repo.db, kind, name, parent=parent, label=self.owner_edit.text().strip(), village=village)
        self.ctx.repo.save()
        self.name.clear()
        self.owner_edit.clear()
        self.fill()

    def merge_dups(self):
        """ماده ۹ اصلاحات ۷٫۹: ادغام تکراری‌های بی‌مورد نسخه‌های قبل + بازسازی کدها."""
        if not confirm(self, 'تکراری‌های بی‌مورد بانک معابر ادغام شود؟ (ثبت‌های هم‌نام یکی می‌شوند و کدها بازسازی می‌شود)'):
            return
        self.ctx.repo.pull()
        changed, total = GEO.purge_legacy(self.ctx.repo.db)
        self.ctx.repo.save()
        self.fill()
        info(self, 'پاکسازی انجام شد: %s مورد ادغام شد؛ اکنون %s موجودیت در بانک است.' % (fa_(changed), fa_(total)))

    def wipe_bank(self):
        """حذف کامل بانک معابر با دو بار تایید."""
        if not confirm(self, 'تمام خیابان‌ها، کوچه‌ها و پلاک‌های بانک حذف شود؟\n'
                            'لیست نادرست نسخه‌های قبل پاک می‌شود؛ هر مقدار تازه در فرم‌های پروانه/املاک/اهالی '
                            'دوباره به‌طور خودکار به این بانک اضافه می‌شود.', 'حذف کامل', 'انصراف'):
            return
        if not confirm(self, 'این کار بازگشت‌پذیر نیست؛ نسخه‌ی پشتیبان خودکار امروز در پوشه‌ی data/backup هست. ادامه می‌دهید؟',
                       'بله، حذف شود', 'انصراف'):
            return
        self.ctx.repo.pull()
        n = GEO.wipe_all(self.ctx.repo.db)
        self.ctx.repo.save()
        self.fill()
        info(self, '%s رکورد از بانک معابر حذف شد؛ بانک از صفر شروع می‌شود.' % fa_(n))

    def delete_plak(self):
        """حذف پلاک انتخاب‌شده در جدول (با شناسه — GE-5)."""
        alley = self.al_list.currentText().strip()
        r = self.plk_tbl.currentRow()
        if r >= 0 and self.al_list.currentData():
            name = self.plk_tbl.item(r, 0).text() if self.plk_tbl.item(r, 0) else ''
            if not confirm(self, 'پلاک «%s» حذف شود؟' % name):
                return
            self.ctx.repo.pull()
            aid = str(self.al_list.currentData())
            rec = next((x for x in GEO.items(self.ctx.repo.db)
                        if x.get('kind') == 'plak' and str(x.get('pid') or '') == aid and
                        GEO._norm_loose(x.get('name')) == GEO._norm_loose(name)), None)
            if rec:
                GEO.delete(self.ctx.repo.db, rec.get('id'))
                self.ctx.repo.save()
                self.fill()
            return
        warn(self, 'برای حذف پلاک، ابتدا کوچه را انتخاب و پلاک را در جدول انتخاب کنید.')

    def delete_level(self, kind):
        """حذف خیابان/کوچه انتخاب‌شده از مرور آبشاری با همه‌ی زیرمجموعه‌های واقعی (اصلاح GE-5)."""
        rid = self._selected_id(kind)
        if not rid:
            warn(self, 'ابتدا از مرور آبشاری بالای فرم یک %s انتخاب کنید.' % ('خیابان' if kind == 'street' else 'کوچه'))
            return
        rec = next((x for x in GEO.items(self.ctx.repo.db) if str(x.get('id')) == rid), None)
        if rec is None:
            warn(self, 'رکورد پیدا نشد؛ فهرست را به‌روز کنید.')
            return
        if not confirm(self, '«%s» با همه‌ی زیرمجموعه‌ها حذف شود؟ (این کار بازگشت‌پذیر نیست)' % (rec.get('name') or '')):
            return
        self.ctx.repo.pull()
        n = GEO.delete(self.ctx.repo.db, rid)
        self.ctx.repo.save()
        self.fill()
        info(self, '%s رکورد حذف شد.' % fa_(n))

    def extract_residents(self):
        """استخراج یک‌جای خیابان/کوچه/پلاک از نشانی همه‌ی اهالی: «پلاک – مالک» ثبت می‌شود."""
        if not confirm(self, 'نام خیابان‌ها، کوچه‌ها و پلاک‌ها از نشانی همه‌ی اهالی استخراج و به بانک اضافه شود؟'):
            return
        self.ctx.repo.pull()
        checked, fresh = GEO.extract_from_residents(self.ctx.repo.db)
        self.ctx.repo.save()
        self.fill()
        info(self, 'استخراج انجام شد: %s فرد بررسی شد و %s مورد تازه به بانک اضافه شد.' % (fa_(checked), fa_(fresh)))

    def import_excel(self):
        """ورود بانک معابر از فایل Excel/CSV (بازخورد کاربر): ستون‌های روستا، خیابان، کوچه،
        پلاک، مالک/متعلق به و کد خانوار؛ سطر بدون کوچه = پلاک زیر ریشه‌ی خیابان."""
        path = pick_open(self, 'انتخاب فایل Excel معابر', 'Excel/CSV (*.xlsx *.csv)')
        if not path:
            return
        try:
            with open(path, 'rb') as f:
                rows = parse_geo_import(f.read())
        except Exception as e:  # noqa: BLE001
            warn(self, 'خواندن فایل ناموفق بود: %s' % e)
            return
        if not confirm(self, '%s سطر آماده ورود است. خیابان‌ها، کوچه‌ها و پلاک‌های تازه به بانک اضافه شوند؟' % fa_(len(rows))):
            return
        self.ctx.repo.pull()
        db = self.ctx.repo.db
        added = 0
        for r in rows:
            try:
                before = len(GEO.items(db))
                GEO.add_path(db, street=r.get('street') or '', alley=r.get('alley') or '', plak=r.get('plak') or '',
                             label=r.get('label') or '', hh=r.get('hh') or '', village=r.get('village') or '')
                added += len(GEO.items(db)) - before
            except Exception:  # noqa: BLE001 — سطر خراب کل ورود را نمی‌شکند
                continue
        self.ctx.repo.save()
        self.fill()
        info(self, 'ورود از اکسل انجام شد: %s مورد تازه به بانک معابر اضافه شد.' % fa_(added))


def fa_(v):
    from ..domain.textutil import fa
    return fa(v)
