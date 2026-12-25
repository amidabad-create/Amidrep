"""تنظیمات دهیاری، عوارض، پشتیبان‌گیری و بازیابی."""
import re

from ..domain import settings_io
from ..domain import tariffs as TR
from ..domain.textutil import en, fa, num
from ..domain.variables import LETTER_HEADS, PAPER_SIZES
from .. import backends
from .helpers import button, confirm, hint, icon_button, info, pick_open, save_bytes, save_docx, warn
from .qt import (QComboBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QScrollArea, QTabWidget, QVBoxLayout,
                 QWidget)
from .widgets import FlowGrid, MoneyEdit, SectionBox
from .map_dialog import MapDialog
from .settings_budget import RecycleBinBox
from .settings_extra import AnnualPayrollBox, FiscalBox, GistBox, PayrollParamsBox, SignersEditor, SocialBox, SmsBox
from .logo_box import LogoBox

B_LABELS = ['زیرزمین/پیلوت', 'همکف', 'اول', 'دوم و بالاتر']
ACC_FIELDS = [('bank', 'بانک', 170), ('branch', 'شعبه', 170), ('no', 'شماره حساب', 190), ('shaba', 'شماره شبا', 260), ('owner', 'صاحب حساب', 190)]


class AccountsEditor(QWidget):
    """ویرایش فهرست حساب‌های بانکی دهیاری یا شورا: بانک، شعبه، شماره حساب، شبا، صاحب حساب."""

    def __init__(self, title, parent=None):
        super().__init__(parent)
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(0, 0, 0, 0)
        box = SectionBox(title, 'card')
        box.body.addWidget(hint('این حساب‌ها در فیش حقوقی (متغیر {{حساب دهیاری}}) و مغایرت‌گیری صورتحساب بانکی استفاده می‌شوند.\n'
                                'برای حساب‌های متعدد (مثلاً حساب‌های مختلف دهیاری یا شورا) چند ردیف ثبت کنید.'))
        self.holder = QVBoxLayout()
        self.holder.setSpacing(6)
        box.body.addLayout(self.holder)
        box.body.addWidget(button('+ افزودن حساب', 'secondary', lambda: self.add()))
        self.root.addWidget(box)
        self.rows = []

    def add(self, values=None):
        values = values or {}
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        edits = {}
        for key, label, w in ACC_FIELDS:
            e = QLineEdit(str(values.get(key) or ''))
            e.setPlaceholderText(label)
            e.setMaximumWidth(w)
            lay.addWidget(e)
            edits[key] = e
        lay.addWidget(icon_button('trash', 'حذف این حساب', 'danger', lambda: self._remove(row)))
        lay.addStretch(1)
        self.holder.addWidget(row)
        self.rows.append((row, edits))

    def _remove(self, row):
        self.rows = [x for x in self.rows if x[0] is not row]
        row.setParent(None)
        row.deleteLater()

    def set_rows(self, rows):
        for row, _e in self.rows:
            row.setParent(None)
            row.deleteLater()
        self.rows = []
        for r in rows or []:
            self.add(r)

    def rows_value(self):
        out = []
        for _row, e in self.rows:
            rec = {k: e[k].text().strip() for k, _l, _w in ACC_FIELDS}
            if any(rec.values()):
                out.append(rec)
        return out


class MembersEditor(QWidget):
    """فهرست اعضای شورا (نام و سمت)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.root = QVBoxLayout(self)
        self.root.setContentsMargins(0, 0, 0, 0)
        self.holder = QVBoxLayout()
        self.root.addLayout(self.holder)
        self.rows = []
        self.root.addWidget(button('+ افزودن عضو شورا', 'secondary', lambda: self.add('', '')))

    def add(self, name, role):
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        n, r = QLineEdit(name), QLineEdit(role)
        n.setPlaceholderText('نام و نام خانوادگی')
        r.setPlaceholderText('سمت (مثلاً رئیس شورا)')
        n.setMaximumWidth(280)
        r.setMaximumWidth(240)
        lay.addWidget(n)
        lay.addWidget(r)
        lay.addWidget(icon_button('trash', 'حذف عضو', 'danger', lambda: self._remove(row)))
        lay.addStretch(1)
        self.holder.addWidget(row)
        self.rows.append((row, n, r))

    def _remove(self, row):
        self.rows = [x for x in self.rows if x[0] is not row]
        row.setParent(None)
        row.deleteLater()

    def set_members(self, members):
        for row, _n, _r in self.rows:
            row.setParent(None)
            row.deleteLater()
        self.rows = []
        for m in members:
            self.add(m.get('n', ''), m.get('r', ''))

    def members(self):
        return [{'n': n.text().strip(), 'r': r.text().strip()} for _, n, r in self.rows if n.text().strip()]


class TariffsEditor(QWidget):
    """تعرفه خدمات (ماده ۲۱ نسخه ۷٫۷): حفاری، حمل نخاله، کارکرد ماشین‌آلات و ... با واحد و بها.
    این تعرفه‌ها در بخش «خدمات و کارکرد ماشین‌آلات» هنگام ثبت خدمت انتخاب می‌شوند."""

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        box = SectionBox('تعرفه خدمات دهیاری', 'card')
        box.body.addWidget(hint('هر تعرفه: نام خدمت، واحد اندازه‌گیری (مترمکعب، ساعت، سرویس و ...) و بها هر واحد به ریال '
                                'با هزارگان. در بخش «خدمات و کارکرد ماشین‌آلات»، با انتخاب نوع خدمت، واحد و بها خودکار می‌آید '
                                'و مبلغ کل = مقدار × بها حساب می‌شود.'))
        head = QHBoxLayout()
        for text, w in (('نام خدمت', 320), ('واحد', 150), ('بها هر واحد (ریال)', 180)):
            lab = QLabel(text)
            lab.setObjectName('hint')
            lab.setFixedWidth(w)
            head.addWidget(lab)
        head.addStretch(1)
        box.body.addWidget(self._wrap(head))
        self.holder = QVBoxLayout()
        self.holder.setSpacing(6)
        box.body.addLayout(self.holder)
        box.body.addWidget(button('+ افزودن تعرفه', 'secondary', lambda: self.add()))
        root.addWidget(box)
        self.rows = []

    @staticmethod
    def _wrap(layout):
        w = QWidget()
        w.setLayout(layout)
        layout.setContentsMargins(0, 0, 0, 0)
        return w

    def add(self, values=None):
        values = values or {}
        row = QWidget()
        lay = QHBoxLayout(row)
        lay.setContentsMargins(0, 0, 0, 0)
        name = QLineEdit(str(values.get('name') or ''))
        name.setPlaceholderText('مثلاً حفاری')
        name.setFixedWidth(320)
        unit = QLineEdit(str(values.get('unit') or ''))
        unit.setPlaceholderText('مثلاً مترمکعب')
        unit.setFixedWidth(150)
        price = MoneyEdit('')
        price.setValue(values.get('price') or '')
        price.setFixedWidth(180)
        lay.addWidget(name)
        lay.addWidget(unit)
        lay.addWidget(price)
        lay.addWidget(icon_button('trash', 'حذف این تعرفه', 'danger', lambda: self._remove(row)))
        lay.addStretch(1)
        self.holder.addWidget(row)
        self.rows.append((row, name, unit, price))

    def _remove(self, row):
        self.rows = [x for x in self.rows if x[0] is not row]
        row.setParent(None)
        row.deleteLater()

    def set_rows(self, rows):
        for row, *_ in self.rows:
            row.setParent(None)
            row.deleteLater()
        self.rows = []
        for r in rows or []:
            self.add(r)

    def collect(self):
        out = []
        for _row, name, unit, price in self.rows:
            if name.text().strip():
                out.append({'name': name.text().strip(), 'unit': unit.text().strip(), 'price': num(price.value())})
        return out



GUIDE_HTML = """
<div style="direction:rtl; font-family:Vazirmatn,Tahoma; line-height:1.9">
<h2 style="color:#1e5aa8">راهنمای قالب‌ها، متغیرها و مارکرها</h2>
<p class="hint">هر جا که برنامه از شما «قالب Word» می‌پذیرد، فایل را طراحی کنید و در محل پرشدن، متغیر را داخل دو آکولاد بنویسید؛ برنامه فقط همان‌ها را جایگزین می‌کند و ظاهر فایل شما دست‌نخورده می‌ماند.</p>

<h3 style="color:#0f6a35">۱) قالب نامه (سربرگ Word)</h3>
<p>{{شماره}} {{تاریخ}} {{گیرنده}} {{موضوع}} {{متن}} {{پیوست}} {{امضا}} — برای متقاضی محلی: {{نام}} {{نام خانوادگی}} {{نام پدر}} {{شماره ملی}} {{شماره همراه}} {{نشانی}}</p>

<h3 style="color:#0f6a35">۲) قالب صورتجلسه شورا</h3>
<p>{{شماره جلسه}} {{نام شورا}} {{تاریخ}} {{ساعت}} {{محل}} {{حاضرین}} {{غائبین}} {{دستور کار}} {{مصوبات}} {{امضا}}</p>

<h3 style="color:#0f6a35">۳) قالب فیش حقوقی (تنظیمات ← قالب و کاغذ)</h3>
<p>{{نام و نام خانوادگی}} {{کد پرسنلی}} {{کد ملی}} {{سمت}} {{نوع استخدام}} {{ماه}} {{روز قابل پرداخت}} {{روزهای کارکرد ماه}} {{شماره حساب پرسنل}} {{نام بانک پرسنل}} {{حقوق پایه}} {{مزایای ثابت}} {{اضافه‌کاری}} {{تشویقی}} {{جمع حقوق و مزایا}} {{بیمه}} {{مالیات}} {{جریمه تأخیر}} {{کسر غیبت}} {{تنبیهی‌ها}} {{قسط وام}} {{سایر کسورات}} {{جمع کسورات}} {{خالص پرداختی}} {{بیمه سهم کارفرما}} {{نام دهیاری}} {{حساب دهیاری}} {{تاریخ}} {{نام امضا کننده}} {{سمت امضا کننده}} {{توضیحات فیش}}</p>

<p class="hint">ردیف تکرارشونده (موارد چندگانهٔ مزایا و کسورات): سطری از جدول فیش که یکی از این چهار مارکر را داشته باشد،
به تعداد آیتم‌های همان شخص تکرار می‌شود و فقط آیتم‌های موجود چاپ می‌شوند:
<span dir="ltr">{{عنوان_مزایا}} {{مبلغ_مزایا}} {{عنوان_کسورات}} {{مبلغ_کسورات}}</span> —
مثلاً یک سطر «{{عنوان_مزایا}} | {{مبلغ_مزایا}}» برای هر مزایت جدا چاپ می‌شود.
هر دو املای زیرخط و فاصله معتبر است ({{عنوان_مزایا}} = {{عنوان مزایا}})؛ مارکر {{پرسنلی کسورات}} هم مقدار «جمع کسورات» همان شخص را می‌گیرد (ماده ۱۰ اصلاحات ۷٫۹).
در قالب Word فیش همین مارکرها پشتیبانی می‌شود؛ سطر تکرارشوندهٔ Word هم به تعداد آیتم‌ها چاپ می‌شود و هیچ مارکری «بدون مقدار» نمی‌ماند.</p>

<h3 style="color:#0f6a35">۴) قالب‌های فرم پروانه ساخت (سربرگ)</h3>
<p>همه‌ی متغیرهای فرم‌های متنی همین‌جا قابل استفاده‌اند؛ مثل {{نام مالک}} {{کد ملی}} {{پلاک ثبتی}} {{مساحت زمین}} {{شماره پروانه}} {{تاریخ صدور پروانه}} {{X نقطه ۱}} {{Y نقطه ۱}} (مختصات دقیق پاسخ بنیاد) و {{X تقریبی نقطه ۱}} {{Y تقریبی نقطه ۱}} (مختصات تقریبی نقشه برای فرم استعلام).</p>

<h3 style="color:#0f6a35">۵) مارکرهای مخصوص متن فرم‌های پروانه</h3>
<table border="1" cellpadding="6" cellspacing="0" style="border-collapse:collapse; width:100%">
<tr style="background:#e3eefb"><th>مارکر</th><th>کار</th></tr>
<tr><td dir="ltr">@floors</td><td>جدول کامل طبقات و کاربری‌ها (با ارتفاع و جمع‌ها)</td></tr>
<tr><td dir="ltr">@floorsc</td><td>جدول فشرده طبقات (بدون ارتفاع — برای گواهی پایان ساخت)</td></tr>
<tr><td dir="ltr">@floors2</td><td>جدول طبقات پس از اصلاحات و تغییرات</td></tr>
<tr><td dir="ltr">@sketch[{{عکس کروکی}},5600]</td><td>کروکی دقیق داخل متن فرم (عدد دوم = ارتفاع تصویر)</td></tr>
<tr><td dir="ltr">@sf[{{عکس کروکی تقریبی}},7200]</td><td>کروکی تمام‌صفحه برای فرم استعلام</td></tr>
<tr><td dir="ltr">{{@نوع کاربری}}</td><td>فقط گزینه‌ی انتخاب‌شده چاپ می‌شود (نسخه‌ی فشرده)</td></tr>
<tr><td dir="ltr">{{#وکیل}} ... {{/وکیل}}</td><td>بلوک شرطی: فقط وقتی «مالک وکیل دارد» تیک خورده باشد</td></tr>
<tr><td dir="ltr">{{#درخت}} ... {{/درخت}}</td><td>بلوک شرطی زمین مشجر</td></tr>
</table>

<h3 style="color:#0f6a35">۶) نشانی‌ها و بانک خیابان‌ها</h3>
<p>در نشانی اهالی از الگوی «خیابان ...، کوچه ...، پلاک ...» استفاده کنید تا بانک خیابان‌ها/کوچه‌ها/پلاک‌ها به‌طور خودکار پر شود (دکمه «استخراج از بانک اهالی» در بانک خیابان‌ها).</p>

<h3 style="color:#0f6a35">۷) نکات پرینت</h3>
<p>برای فرم‌های بلند (۴ تا ۷) فونت قالب به‌طور خودکار کوچک‌تر می‌شود تا داخل سربرگ دهیاری جا بگیرد. اندازه فونت فرم‌ها در تب «قالب و کاغذ» قابل تنظیم است.</p>
</div>"""


class SettingsPage(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.outer = QVBoxLayout(self)
        self.tabs = QTabWidget()      # تنظیمات در گروه‌های جدا تا یافتن هر مورد آسان باشد
        self.outer.addWidget(self.tabs, 1)
        self.e = {}
        self._build()

    def _page(self, title):
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        body = QWidget()
        sc.setWidget(body)
        lay = QVBoxLayout(body)
        self.tabs.addTab(sc, title)
        return lay

    def _line(self, key, grid, label, width=200):
        w = QLineEdit()
        self.e[key] = w
        grid.add_field(label, w, width)
        return w

    def _line_set(self, key, text):
        self.e[key].setText(text)

    def _build(self):
        p_gen, p_tpl = self._page('عمومی'), self._page('قالب و کاغذ')
        p_sign, p_sms = self._page('امضا و مهر'), self._page('پیامک')
        p_pay, p_map = self._page('حقوق و دستمزد'), self._page('نقشه و شورا')
        p_fee, p_bk = self._page('عوارض'), self._page('پشتیبان و انتقال')
        p_acc = self._page('حساب‌های بانکی')
        p_fin = self._page('مالی و سال مالی')   # اصلاح FN-9/FN-1: سال مالی و واحد تنخواه
        p_trf = self._page('تعرفه خدمات')
        p_bin = self._page('حذف شده‌ها')
        p_gist = self._page('یادآور ابری')   # ماده ۲۵ اصلاحات ۷٫۸: GitHub Gist + اپ موبایل
        p_soc = self._page('پیام‌رسان‌ها')   # ماده ۱۵ اصلاحات ۷٫۹: توکن/مقصد/پروکسی در تنظیمات
        p_guide = self._page('راهنما')   # ماده ۸: راهنمای متمرکز قالب‌ها و مارکرها
        # نسخه ۷٫۶: همه‌ی بخش‌های بودجه به بخش «بودجه» (گروه مالی و عمرانی) منتقل شد
        g = SectionBox('اطلاعات دهیاری و شماره‌گذاری', 'home')
        grid = FlowGrid()
        for key, label, w in [('org', 'نام دهیاری', 240), ('sub', 'زیرعنوان سربرگ', 340), ('council', 'نام شورا', 260),
                              ('head', 'عنوان امضاکننده', 160), ('cnm', 'نام و نام خانوادگی دهیار (برای {{نام امضا کننده}})', 260),
                              ('pi', 'پیشوند وارده', 110), ('ni', 'آخرین شماره وارده امسال', 130),
                              ('po', 'پیشوند صادره', 110), ('no', 'آخرین شماره صادره امسال', 130),
                              ('pp', 'پیشوند شماره پروانه', 110), ('np', 'آخرین شماره پروانه امسال', 130)]:
            self._line(key, grid, label, w)
        g.body.addWidget(grid)
        # درجه دهیاری: مبنای فوق‌العاده شغل و مزایای سرپرستی دهیار در موتور حقوق
        grow = QHBoxLayout()
        grow.addWidget(QLabel('درجه دهیاری (برای فوق‌العاده شغل و مزایای سرپرستی دهیار):'))
        self.grade = QComboBox()
        self.grade.addItem('— درجه دهیاری —', '')
        for gi in range(1, 7):
            self.grade.addItem('درجه %s' % fa(gi), str(gi))
        self.grade.setMaximumWidth(210)
        grow.addWidget(self.grade)
        grow.addStretch(1)
        g.body.addLayout(grow)
        p_gen.addWidget(g)

        g2 = SectionBox('مشخصات خودکار فرم‌های پروانه', 'pin')
        g2.body.addWidget(hint('این مشخصات در فرم‌های پروانه ساخت خودکار پر می‌شوند و در پرونده پرسیده نمی‌شوند.'))
        grid = FlowGrid()
        for key, label in [('village', 'روستا'), ('dehestan', 'دهستان'), ('bakhsh', 'بخش'), ('bakhshSabti', 'بخش ثبتی'),
                           ('shahrestan', 'شهرستان'), ('bakhshdari', 'بخشداری'), ('province', 'استان'),
                           ('bakhshdar', 'نام و نام خانوادگی بخشدار')]:
            self._line(key, grid, label, 190 if key != 'bakhshdar' else 250)
        g2.body.addWidget(grid)
        p_gen.addWidget(g2)
        gd = SectionBox('پیش‌فرض‌ها (کاهش کار تکراری)', 'check')
        gd.body.addWidget(hint('مقدارهایی که در هر نامه‌ی جدید خودکار پر می‌شوند؛ هنگام ساخت نامه فقط در صورت لزوم تغییر دهید. امضاکننده‌ی پیش‌فرض در تب «امضا و مهر» انتخاب می‌شود.'))
        gdg = FlowGrid()
        self._line('def_att', gdg, 'متن پیش‌فرض «پیوست» نامه (مثلاً ندارد)', 260)
        gd.body.addWidget(gdg)
        p_gen.addWidget(gd)

        g3 = SectionBox('قالب‌ها، کاغذ و فونت', 'file')
        grid = FlowGrid()
        # نسخه ۸٫۲ (بازخورد ۱۱): انتخاب قالب پیش‌فرض هر فرم به بخش «نمونه‌ها» منتقل شد؛
        # دیگر برای هر فرم متغیری در تنظیمات نیست.
        self.lh = QComboBox()
        for k, n in LETTER_HEADS:
            self.lh.addItem(n, k)
        self.sz = QComboBox()
        for sz in PAPER_SIZES + ['custom']:
            self.sz.addItem('دلخواه' if sz == 'custom' else sz, sz)
        grid.add_field('سربرگ پیش‌فرض', self.lh, 220)
        grid.add_field('اندازه کاغذ', self.sz, 110)
        for key, label, w in [('cw', 'عرض دلخواه (میلی‌متر)', 130), ('ch', 'طول دلخواه (میلی‌متر)', 130), ('font', 'فونت Word', 160),
                              ('fs', 'اندازه فونت', 100), ('pfont', 'فونت فرم‌های پروانه (Word)', 160),
                              ('pfs', 'اندازه فونت فرم‌ها (پوینت)', 130)]:
            self._line(key, grid, label, w)
        g3.body.addWidget(grid)
        p_tpl.addWidget(g3)

        gmap = SectionBox('نقشه پایه روستا', 'map')
        gmap.body.addWidget(hint('ورود نقشه برداری DWG/DXF، ثبت نقاط کنترل و تنظیم سیستم مختصات فقط از این بخش انجام می‌شود.'))
        gmap.body.addWidget(button('تنظیم نقشه پایه و سیستم مختصات', 'secondary', self._map_settings, 'map'))
        p_map.addWidget(gmap)

        gm = SectionBox('اعضای شورا', 'users')
        gm.body.addWidget(hint('در هر جلسه‌ی شورا همه‌ی این افراد حاضر ثبت می‌شوند، مگر اینکه به‌عنوان غایب انتخاب شوند.'))
        self.members = MembersEditor()
        gm.body.addWidget(self.members)
        p_map.addWidget(gm)

        self.fee_box = SectionBox('عوارض ساختمان', 'card')
        grid = FlowGrid()
        for key, label, w in [('fy', 'سال', 90), ('fr', 'ضریب کاهش هیئت وزیران (درصد)', 190), ('fp0', 'قیمت منطقه‌ای مسکونی', 150),
                              ('fp1', 'قیمت منطقه‌ای تجاری', 150), ('fp2', 'قیمت منطقه‌ای اداری', 150), ('fu', 'واحد پول', 100),
                              ('fmin', 'حداقل عرض معبر (متر)', 140), ('fmax', 'حداکثر عرض معبر (متر)', 140)]:
            if key.startswith('fp'):
                self.e[key] = MoneyEdit()          # مبلغ‌ها با جداسازی هزارگان (نسخه ۷٫۶)
                grid.add_field(label, self.e[key], w)
            else:
                self._line(key, grid, label, w)
        self.basis = QPlainTextEdit()
        self.basis.setFixedHeight(80)
        grid.add_field('مبنای وصول (هر خط یک سطر)', self.basis, None)
        self.fee_box.body.addWidget(grid)
        self.fee_box.body.addWidget(QLabel('ضریب B (زیرزمین/پیلوت، همکف، اول، دوم و بالاتر)'))
        self.b_grid = QGridLayout()
        w = QWidget()
        w.setLayout(self.b_grid)
        self.fee_box.body.addWidget(w)
        self.b_edits = {}
        p_fee.addWidget(self.fee_box)
        self.signers = SignersEditor(self.ctx)
        p_sign.addWidget(self.signers)
        self.sms = SmsBox(self.ctx)
        p_sms.addWidget(self.sms)
        self.pay = PayrollParamsBox(self.ctx)
        p_pay.addWidget(self.pay)
        self.pay_year = AnnualPayrollBox(self.ctx)
        p_pay.addWidget(self.pay_year)
        # نسخه ۸٫۲: قالب فیش به بخش «نمونه‌ها ← نمونه‌های فرم رسمی» منتقل شد
        from .helpers import hint as _hint
        p_tpl.addWidget(_hint('قالب Word فیش حقوقی (و همه‌ی فرم‌های دیگر) از بخش «نمونه‌ها ← نمونه‌های فرم رسمی» بارگذاری و به‌عنوان پیش‌فرض انتخاب می‌شود.'))
        # تعرفه خدمات (نسخه ۷٫۷)
        self.tariffs = TariffsEditor()
        p_trf.addWidget(self.tariffs)
        # راهنمای قالب‌ها و مارکرها (نسخه ۷٫۷ — ماده ۸)
        self.gist_box = GistBox(self.ctx)
        p_gist.addWidget(self.gist_box)
        # پیام‌رسان‌ها (ماده ۱۵ اصلاحات ۷٫۹): توکن و مقصد و پروکسی اینجا ثبت می‌شود
        self.social_box = SocialBox(self.ctx)
        p_soc.addWidget(self.social_box)
        p_guide.addWidget(self._guide_box())
        # حذف شده‌ها (سطل بازیافت)
        self.bin_box = RecycleBinBox(self.ctx)
        p_bin.addWidget(self.bin_box)
        # حساب‌های بانکی دهیاری و شورا
        self.acc_dehyari = AccountsEditor('حساب‌های بانکی دهیاری')
        self.acc_council = AccountsEditor('حساب‌های بانکی شورای اسلامی روستا')
        p_acc.addWidget(self.acc_dehyari)
        p_acc.addWidget(self.acc_council)
        self.fiscal = FiscalBox(self.ctx)
        p_fin.addWidget(self.fiscal)
        row = QHBoxLayout()
        row.addWidget(button('ذخیره تنظیمات', on_click=self.save))
        row.addStretch(1)
        self.outer.addLayout(row)
        # لوگوی دهیاری (ماده ۱۵ اصلاحات ۸٫۰): هدر وب + مارکر «لوگو» در فرم‌ها و قالب‌های Word
        self.logo_box = LogoBox(self.ctx)
        p_bk.addWidget(self.logo_box)
        c = SectionBox('پشتیبان‌گیری', 'download')
        c.body.addWidget(hint('اطلاعات در پوشه data کنار برنامه ذخیره می‌شود و هر روز یک نسخه پشتیبان خودکار هم در data/backup ساخته می‌شود.'))
        row = QHBoxLayout()
        row.addWidget(button('دریافت فایل پشتیبان', 'secondary', self.backup, 'download'))
        row.addWidget(button('بازیابی از فایل', 'secondary', self.restore))
        row.addStretch(1)
        c.body.addLayout(row)
        p_bk.addWidget(c)
        # ماده ۹ اصلاحات ۷٫۹: محل دقیق دیتابیس و نحوه دسترسی
        loc = SectionBox('محل ذخیره داده‌ها (دیتابیس)', 'home')
        import os as _os
        from .. import config as _cfg
        loc.body.addWidget(hint('تمام اطلاعات برنامه (اهالی، پروانه‌ها، نامه‌ها، امور مالی، بانک معابر و ...) در یک فایل '
                                'SQLite به نام «dabirkhane.db» در پوشه‌ی data کنار برنامه ذخیره می‌شود:\n'
                                + _cfg.DATA + '\n'
                                'هم‌زمان هر روز یک نسخه‌ی پشتیبان JSON در data\\backup و تصاویر/اسناد در data\\images و '
                                'data\\attachments نگه‌داری می‌شود. برای پشتیبان‌گیری دستی، کل پوشه‌ی data را کپی کنید؛ '
                                'برای باز کردن فایل دیتابیس می‌توانید از نرم‌افزارهایی مثل «DB Browser for SQLite» استفاده کنید '
                                '(کل داده‌ها در جدول kv، سطر db است).'))
        lrow = QHBoxLayout()
        lrow.addWidget(button('باز کردن پوشه داده‌ها', 'secondary', self.open_data_dir, 'folder'))
        lrow.addStretch(1)
        loc.body.addLayout(lrow)
        p_bk.addWidget(loc)
        # ---- مهاجرت پایگاه داده به ساختار سریع (بازخورد ۳ نسخه ۸٫۵) — کلید یک‌بارمصرف این نسخه:
        # پس از مهاجرت موفق، دکمه حذف می‌شود و پایگاه قدیمی (سطر JSON) هم در همان تراکنش پاک می‌گردد.
        try:
            store_obj = self.ctx.repo.store
        except Exception:
            store_obj = None
        if store_obj is not None and hasattr(store_obj, 'migrate_to_v2') and not getattr(store_obj, '_v2', False):
            mig = SectionBox('مهاجرت پایگاه داده به ساختار سریع (نسخه ۲)', 'download')
            mig.body.addWidget(hint('کل داده‌ها به ساختار جدید منتقل می‌شود: هر رکورد یک سطر با ایندکس (به‌جای یک بلوک JSON بزرگ) و '
                                    'هر ذخیره فقط سطرهای واقعاً تغییرکرده را می‌نویسد؛ نتیجه‌اش سرعت محسوس باز و بسته شدن صفحات و ذخیره‌هاست.\n'
                                    'پیش از مهاجرت، یک نسخه پشتیبان کامل JSON در data/backup ذخیره می‌شود و اگر راستی‌آزمایی شکست بخورد، '
                                    'همه‌چیز برمی‌گردد. پس از مهاجرت، نسخه‌های قدیمی برنامه این پایگاه را نمی‌خوانند و این دکمه خودبه‌خود حذف می‌شود.'))

            def _migrate_db():
                from .qt import QApplication, Qt as _Qt
                if not confirm(self, 'مهاجرت پایگاه داده انجام شود؟\n'
                                     'پیش از شروع پشتیبان کامل ذخیره می‌شود و اگر مشکلی پیش بیاید پایگاه قدیمی دست‌نخورده می‌ماند.\n'
                                     'پس از مهاجرت، نسخه‌های قبلی برنامه این پایگاه را باز نمی‌کنند.'):
                    return
                QApplication.setOverrideCursor(_Qt.CursorShape.WaitCursor)
                try:
                    ok, msg = store_obj.migrate_to_v2()
                finally:
                    QApplication.restoreOverrideCursor()
                if ok:
                    info(self, msg + '\nاز این پس ذخیره‌ها فقط فهرست‌های تغییرکرده را می‌نویسند (سرعت بیشتر).')
                    try:
                        mig.setVisible(False)
                        mig.setParent(None)
                        mig.deleteLater()
                    except Exception:
                        pass
                else:
                    warn(self, msg)

            mig.body.addWidget(button('انجام مهاجرت پایگاه داده (یک‌بار برای همیشه)', 'primary', _migrate_db, 'download'))
            p_bk.addWidget(mig)
        tr = SectionBox('انتقال تنظیمات به رایانه‌ی دیگر', 'upload')
        tr.body.addWidget(hint('اطلاعات دهیاری، قالب‌ها، اعضای شورا، عوارض، نرخ‌های حقوق و تنظیمات پیامک در یک فایل ذخیره می‌شود تا در نصب جدید دوباره وارد نکنید. شماره‌شمارنده‌ها، تصاویر و کلید API منتقل نمی‌شوند.'))
        r2 = QHBoxLayout()
        r2.addWidget(button('خروجی تنظیمات', 'secondary', self.export_settings, 'download'))
        r2.addWidget(button('ورود تنظیمات از فایل', 'secondary', self.import_settings, 'upload'))
        r2.addStretch(1)
        tr.body.addLayout(r2)
        p_bk.addWidget(tr)
        for lay in (p_gen, p_tpl, p_sign, p_sms, p_pay, p_map, p_fee, p_bk, p_acc, p_trf, p_bin, p_gist, p_soc, p_guide):
            lay.addStretch(1)

    def _guide_box(self):
        """راهنمای متمرکز قالب‌ها و مارکرها (ماده ۸ + ماده ۱۷ اصلاحات ۷٫۸): کل صفحه،
        کلیک روی هر متغیر/مارکر = کپی در حافظه، خروجی Word."""
        from .qt import QSizePolicy, QApplication
        from .qt import QTextBrowser
        box = SectionBox('راهنمای قالب‌ها، متغیرها و مارکرهای قابل استفاده', 'list')
        from .helpers import html_browser as _html_browser
        br = _html_browser()
        br.setMinimumHeight(560)
        br.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        br.setOpenLinks(False)
        br.setHtml(self._guide_copy_html())
        cop = QLabel('با کلیک روی هر متغیر یا مارکر، همان متن در حافظه کپی می‌شود؛ دکمه‌ی «خروجی Word» هم نسخه‌ی کامل را می‌سازد.')
        cop.setObjectName('hint')
        cop.setWordWrap(True)

        def on_anchor(url):
            u = url.toString()
            if u.startswith('copy:'):
                import urllib.parse as _up
                val = _up.unquote(u[len('copy:'):])
                QApplication.clipboard().setText(val)
                cop.setText('کپی شد: %s' % val)

        br.anchorClicked.connect(on_anchor)
        box.body.addWidget(br)
        row = QHBoxLayout()
        row.addWidget(cop, 1)
        row.addWidget(button('خروجی Word راهنما', 'secondary', self._guide_docx, 'download'))
        box.body.addLayout(row)
        return box

    @staticmethod
    def _guide_copy_html():
        """GUIDE_HTML با لینک کپی روی همه‌ی {{متغیر}}ها و مارکرهای @ (ماده ۱۷)."""
        import html as _html
        import urllib.parse as _up

        def anchor(m):
            val = m.group(0)
            return '<a href="copy:%s">%s</a>' % (_up.quote(val, safe=''), _html.escape(val))

        s = GUIDE_HTML
        # اول مارکرهای @(…[...] که ممکن است {{}} داخلشان باشد، بعد متغیرهای باقی‌مانده
        s = re.sub(r'@(?:floorsc|floors2|floors|sketch|sf)\[[^\]]*\]', anchor, s)
        s = re.sub(r'@[a-z]+\b(?!\[)', anchor, s)
        s = re.sub(r'\{\{[^}]+\}\}', anchor, s)
        return s

    def _guide_docx(self):
        """خروجی Word راهنمای قالب‌ها (ماده ۱۷ اصلاحات ۷٫۸)."""
        import html as _html
        text = re.sub(r'<br\s*/?>', '\n', GUIDE_HTML)
        text = re.sub(r'</(p|h[1-6]|tr|li|div)>', '\n', text)
        text = re.sub(r'<[^>]+>', '', text)
        lines = [_html.unescape(x).strip() for x in text.split('\n')]
        lines = [x for x in lines if x]
        from ..domain import blocks as BL
        blocks = [BL.P('راهنمای قالب‌ها، متغیرها و مارکرهای دبیرخانه', {'b': 1, 'z': 26, 'j': 'center', 'af': 240})]
        for ln in lines:
            o = {'b': 1} if ln.startswith(('راهنمای', '۱)', '۲)', '۳)', '۴)', '۵)', '۶)', '۷)')) else {'z': 11, 'j': 'both'}
            blocks.append(BL.P(ln, o))
        save_docx(self, 'راهنمای-قالب‌ها.docx', {'docs': [{'name': 'راهنمای-قالب‌ها.docx', 'blocks': blocks, 'lh': '0'}]})

    def _map_settings(self):
        dlg = MapDialog(self.ctx, None, self)
        dlg.exec()

    def export_settings(self):
        save_bytes(self, settings_io.dumps(self.ctx.repo.db['cfg']), 'dabirkhane-settings.json', 'JSON (*.json)')

    def import_settings(self):
        path = pick_open(self, 'انتخاب فایل تنظیمات', 'JSON (*.json)')
        if not path or not confirm(self, 'تنظیمات فایل روی تنظیمات فعلی اعمال شود؟'):
            return
        repo = self.ctx.repo
        repo.pull()
        try:
            with open(path, 'rb') as f:
                changed = settings_io.import_settings(repo.db['cfg'], f.read())
        except (ValueError, OSError) as e:
            warn(self, str(e))
            return
        repo.save()
        self.refresh()
        self.ctx.window.update_title()
        info(self, '%s مورد از تنظیمات به‌روز شد.' % fa(len(changed)))

    def refresh(self):
        db = self.ctx.repo.db
        c = db['cfg']
        self.sms.load(db)
        self.pay.load(db)
        self.pay_year.load(db)
        self.signers.refresh()
        self.bin_box.load()
        self.gist_box.load()
        self.social_box.load(db)
        self.fiscal.load(db)
        self.logo_box.load(db)
        self.tariffs.set_rows(TR.items(db))
        self.grade.setCurrentIndex(max(self.grade.findData(str(c.get('grade') or '')), 0))
        self._line_set('def_att', c.get('def_att') or '')
        fee = c['fee']
        T = lambda k, v: self.e[k].setText('' if v is None else str(v))  # noqa: E731
        T('org', c['org']); T('sub', c['sub']); T('council', c['council']); T('head', c['head'])
        T('pi', c['pre']['in']); T('po', c['pre']['out']); T('ni', fa(c['cn']['in'])); T('no', fa(c['cn']['out']))
        T('pp', c['pre']['pr']); T('np', fa(c['cn']['pr'])); T('cnm', c.get('name') or '')
        for k in ('village', 'dehestan', 'bakhsh', 'bakhshSabti', 'shahrestan', 'bakhshdari', 'province', 'bakhshdar'):
            T(k, c.get(k) or '')
        T('cw', fa(c.get('cw'))); T('ch', fa(c.get('ch'))); T('font', c.get('font')); T('fs', fa(c.get('fs')))
        T('pfont', c.get('pfont') or 'B Nazanin'); T('pfs', fa(c.get('pfs') or 13))
        self.lh.setCurrentIndex(max(self.lh.findData(str(c.get('lh', '1'))), 0))
        self.sz.setCurrentIndex(max(self.sz.findData(c.get('sz', 'A4')), 0))
        self.members.set_members(c.get('members') or [])
        acc = c.get('accounts') or {}
        self.acc_dehyari.set_rows(acc.get('dehyari') or [])
        self.acc_council.set_rows(acc.get('council') or [])
        T('fy', fa(fee['year'])); T('fr', fa(fee['red']))
        for i, k in enumerate(('مسکونی', 'تجاری', 'اداری')):
            self.e['fp%d' % i].setValue(fee['pr'][k])     # با جداسازی هزارگان
        T('fu', fee['unit']); T('fmin', fa(fee['min'])); T('fmax', fa(fee['max']))
        self.basis.setPlainText(fee.get('basis') or '')
        while self.b_grid.count():
            w = self.b_grid.takeAt(0).widget()
            if w:
                w.setParent(None)
        self.b_edits = {}
        for j, lab in enumerate(B_LABELS):
            # ماده ۸ اصلاحات ۸٫۰: یادآوری اینکه ضریب B درصدی است (۱۰۰ = پایه) — عامل اصلی محاسبه‌ی نادرست
            self.b_grid.addWidget(QLabel(fa(lab) + ' (٪)'), 0, j + 1)
        for i, (k, vals) in enumerate(fee['B'].items()):
            self.b_grid.addWidget(QLabel(k), i + 1, 0)
            for j, x in enumerate(vals):
                ed = QLineEdit(fa(x))
                self.b_edits[(k, j)] = ed
                self.b_grid.addWidget(ed, i + 1, j + 1)

    def save(self):
        repo = self.ctx.repo
        repo.pull()
        c, E = repo.db['cfg'], self.e
        try:
            payroll_params = self.pay.collect()
        except ValueError as e:
            warn(self, str(e))
            return
        c['payroll'] = payroll_params
        c['sms'] = self.sms.collect(c.get('sms'))
        self.social_box.save(silent=True)   # پیام‌رسان‌ها (ماده ۱۵ اصلاحات ۷٫۹) با «ذخیره تنظیمات» هم ذخیره می‌شوند
        # ماده ۱۲ اصلاحات ۷٫۹: تعرفه‌ها باید در خود db (cfg ریشه) ذخیره شوند؛
        # قبلاً c (همان cfg) پاس داده می‌شد و در cfg['cfg'] می‌نشست و خوانده نمی‌شد.
        TR.save(repo.db, self.tariffs.collect())   # تعرفه خدمات (نسخه ۷٫۷)
        self.logo_box.save_to(repo.db)             # لوگو (ماده ۱۵ اصلاحات ۸٫۰)
        c['def_att'] = E['def_att'].text().strip()
        t = lambda k: E[k].text().strip()  # noqa: E731
        c['org'], c['sub'], c['council'], c['head'] = t('org'), t('sub'), t('council'), t('head')
        c['pre']['in'], c['pre']['out'] = t('pi'), t('po')
        c['cn']['in'], c['cn']['out'] = int(num(t('ni'))), int(num(t('no')))
        c['pre']['pr'], c['cn']['pr'] = t('pp'), int(num(t('np')))
        c['name'] = t('cnm')
        c['pfont'], c['pfs'] = t('pfont') or 'B Nazanin', num(t('pfs')) or 13
        for k in ('village', 'dehestan', 'bakhsh', 'bakhshSabti', 'shahrestan', 'bakhshdari', 'province', 'bakhshdar'):
            c[k] = t(k)
        c['lh'], c['sz'] = self.lh.currentData(), self.sz.currentData()
        c['cw'], c['ch'] = en(t('cw')), en(t('ch'))
        c['font'], c['fs'] = t('font') or 'B Nazanin', int(num(t('fs'))) or 14
        c['members'] = self.members.members()
        c['accounts'] = {'dehyari': self.acc_dehyari.rows_value(), 'council': self.acc_council.rows_value()}
        # بازتاب حساب اول به مسیرهای قالب فیش/موتور حقوق (سازگار با نسخه‌های قبلی)
        for kind, key in (('dehyari', 'bank_dehyari'), ('council', 'bank_council')):
            first = next((a for a in c['accounts'].get(kind) or [] if a.get('no') or a.get('bank')), None)
            if first:
                c[key] = {'bank': first.get('bank') or '', 'account': first.get('no') or ''}
        c['grade'] = self.grade.currentData() or ''
        try:
            self.pay_year.save_to(repo.db)
        except ValueError as e:
            warn(self, str(e))
            return
        try:
            self.fiscal.save_to(repo.db)
        except ValueError as e:
            warn(self, str(e))
            return
        # قالب فیش (FishTemplateBox) خودش هنگام آپلود/بازنشانی ذخیره می‌کند.
        f = c['fee']
        f['year'], f['red'] = int(num(t('fy'))), num(t('fr'))
        for i, k in enumerate(('مسکونی', 'تجاری', 'اداری')):
            f['pr'][k] = num(self.e['fp%d' % i].value())   # خواندن از مبلغ با هزارگان
        f['unit'] = t('fu') or 'ریال'
        f['min'], f['max'] = num(t('fmin')) or 8, num(t('fmax')) or 20
        f['basis'] = self.basis.toPlainText()
        for (k, j), ed in self.b_edits.items():
            f['B'][k][j] = num(ed.text())
        repo.save()
        self.ctx.window.update_title()
        info(self, 'تنظیمات ذخیره شد.')

    def backup(self):
        try:
            data = backends.current().backup()
        except Exception as e:
            warn(self, 'دریافت پشتیبان ممکن نشد: %s' % e)
            return
        from datetime import datetime
        if save_bytes(self, data, 'dabirkhane-backup-%s.zip' % datetime.now().strftime('%Y%m%d-%H%M'), 'ZIP (*.zip)'):
            info(self, 'فایل پشتیبان ذخیره شد.')

    def open_data_dir(self):
        """باز کردن پوشه‌ی داده‌ها در مرورگر فایل ویندوز (ماده ۹ اصلاحات ۷٫۹)."""
        from .. import config as _cfg
        import os as _os
        from .qt import QDesktopServices, QUrl
        try:
            _cfg.ensure_dirs()
        except OSError:
            pass
        QDesktopServices.openUrl(QUrl.fromLocalFile(_cfg.DATA))

    def restore(self):
        path = pick_open(self, 'انتخاب فایل پشتیبان', 'ZIP (*.zip)')
        if not path or not confirm(self, 'همه اطلاعات فعلی با فایل پشتیبان جایگزین شود؟'):
            return
        try:
            with open(path, 'rb') as f:
                backends.current().restore(f.read())
        except Exception as e:
            warn(self, str(e) or 'فایل پشتیبان معتبر نیست.')
            return
        self.ctx.repo.load()
        self.refresh()
        info(self, 'بازیابی انجام شد.')
