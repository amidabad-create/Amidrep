"""صفحه‌ی حقوق و دستمزد: فهرست فیش‌ها + ایجاد دسته‌جمعی فیش ماه (انتخاب ماه با نام) + گزارش و خروجی Excel لیست حقوق + چاپ فیش با قالب Word کاربر."""
from ..domain import payroll as PAY
from ..domain.jalali import MONTHS, today
from ..domain.textutil import en, fa
from ..services.xlsx_export import build_xlsx
from .helpers import button, info, open_html, pick_open, save_bytes, save_docx, warn
from .module_page import ModulePage
from .qt import QComboBox, QHBoxLayout, QLabel, QLineEdit
from .slips_dialog import SlipPreviewDialog


class PayrollPage(ModulePage):
    def __init__(self, ctx):
        from ..domain.schemas import SCHEMAS
        super().__init__(ctx, SCHEMAS['PY'])
        row = QHBoxLayout()
        row.addWidget(QLabel('ماه حقوق:'))
        self.year = QLineEdit(fa(str(today())[:4]))
        self.year.setMaximumWidth(90)
        self.year.setPlaceholderText('۱۴۰۵')
        row.addWidget(self.year)
        self.month = QComboBox()
        for name in MONTHS:
            self.month.addItem(name)
        self.month.setCurrentIndex(int(str(today())[5:7]) - 1)
        row.addWidget(self.month)
        row.addWidget(button('ایجاد فیش این ماه برای همه پرسنل', 'secondary', self.generate, 'plus'))
        row.addWidget(button('گزارش و Excel لیست حقوق ماه', 'secondary', self.report, 'download'))
        row.addWidget(button('نمایش و چاپ همه‌ی فیش‌های ماه', 'secondary', self.slips, 'print'))
        row.addWidget(button('چاپ فیش با قالب Word', 'secondary', self.slips_tpl, 'file'))
        row.addStretch(1)
        self.layout().insertLayout(1, row)

    def _ym(self):
        """ماه انتخابی به شکل ۱۴۰۵/۰۶ (نام ماه با فرمت «فیش حقوقی شهریور ۱۴۰۵» روی فیش چاپ می‌شود)."""
        y = en(self.year.text()).strip()
        m = self.month.currentIndex() + 1
        if y.isdigit() and len(y) == 4 and 1 <= m <= 12:
            return '%04d/%02d' % (int(y), m)
        return None

    def generate(self):
        ym = self._ym()
        if not ym:
            warn(self, 'سال را به شکل ۱۴۰۵ وارد کنید.')
            return
        repo = self.ctx.repo
        repo.pull()
        n = PAY.generate_month(repo.db, ym, repo.user)
        repo.save()
        self.fill()
        info(self, '%s فیش جدید ایجاد شد.' % fa(n) if n else 'برای همه‌ی پرسنل فعال، فیش این ماه از قبل وجود دارد (یا پرسنلی ثبت نشده است).')

    def slips(self):
        """پیش‌نمایش همه‌ی فیش‌های ماه در پنجره‌ی برنامه (نه مرورگر) با چاپ، ذخیره PDF و ذخیره Word."""
        ym = self._ym()
        if not ym:
            warn(self, 'سال را به شکل ۱۴۰۵ وارد کنید.')
            return
        entries = PAY.month_entries(self.ctx.repo.db, ym)
        if not entries:
            warn(self, 'برای این ماه فیشی ثبت نشده است.')
            return
        SlipPreviewDialog(self.ctx, entries, self, title='فیش‌های حقوق ماه «%s»' % ym.replace('/', ' / ')).exec()

    def slips_tpl(self):
        """چاپ فیش‌های ماه با قالب Word تعریف‌شده‌ی کاربر (مثل قالب نامه). چند فیش = یک فایل ZIP."""
        ym = self._ym()
        if not ym:
            warn(self, 'سال را به شکل ۱۴۰۵ وارد کنید.')
            return
        db = self.ctx.repo.db
        tid = PAY.slip_tpl(db)
        if not tid:
            warn(self, 'هنوز قالب Word فیش حقوقی تعریف نشده است.\n\nدر بخش «نمونه‌ها» دکمه‌ی «+ قالب فیش حقوقی» را بزنید و فایل Word خودتان را بارگذاری کنید؛ '
                       'یا ابتدا «دریافت قالب Word نمونه فیش حقوقی» را بگیرید و همان را بارگذاری کنید.')
            return
        entries = PAY.month_entries(db, ym)
        if not entries:
            warn(self, 'برای این ماه فیشی ثبت نشده است.')
            return
        spec = PAY.slips_docs_spec(db, entries, tid)
        if not spec['docs']:
            warn(self, 'پرسنل فیش‌های این ماه پیدا نشد.')
            return
        save_docx(self, 'فیش-حقوق-%s.docx' % ym.replace('/', '-'), spec)

    def report(self):
        ym = self._ym()
        if not ym:
            warn(self, 'سال را به شکل ۱۴۰۵ وارد کنید.')
            return
        rows, tot = PAY.month_report(self.ctx.repo.db, ym)
        if not rows:
            warn(self, 'برای این ماه فیشی ثبت نشده است.')
            return
        heads = ['نام', 'سمت', 'روز قابل پرداخت', 'حقوق و مزایا', 'بیمه', 'مالیات', 'جریمه‌ها', 'جمع کسورات', 'خالص پرداختی']
        body = [[r[0], r[1], r[2]] + [r[i] for i in range(3, 9)] for r in rows]
        body.append(['جمع', '', '', tot['gross'], tot['insurance'], '', tot['penalties'], tot['deductions'], tot['net']])
        data = build_xlsx([('حقوق ' + ym.replace('/', '-'), heads, body)])
        save_bytes(self, data, 'لیست-حقوق-%s.xlsx' % ym.replace('/', '-'), 'Excel (*.xlsx)')


class PersonnelPage(ModulePage):
    """فهرست پرسنل + دریافت فایل نمونه‌ی Excel و ورود دسته‌جمعی از Excel."""

    def __init__(self, ctx):
        from ..domain.schemas import SCHEMAS
        super().__init__(ctx, SCHEMAS['PS'])
        row = QHBoxLayout()
        row.addWidget(button('دریافت فایل نمونه (Excel)', 'secondary', self.sample, 'download'))
        row.addWidget(button('ورود پرسنل از Excel', 'secondary', self.import_xlsx, 'upload'))
        row.addStretch(1)
        self.layout().insertLayout(1, row)

    def sample(self):
        from ..domain import personnel_io as PIO
        save_bytes(self, PIO.sample_xlsx(), 'نمونه-پرسنل.xlsx', 'Excel (*.xlsx)')

    def import_xlsx(self):
        from ..domain import personnel_io as PIO
        path = pick_open(self, 'انتخاب فایل Excel پرسنل', 'Excel (*.xlsx)')
        if not path:
            return
        try:
            with open(path, 'rb') as f:
                parsed, errs = PIO.parse_xlsx(f.read())
        except (ValueError, OSError) as e:
            warn(self, str(e))
            return
        repo = self.ctx.repo
        repo.pull()
        added, msgs = PIO.import_into(repo.db, parsed, repo.user)
        if added:
            repo.save()
        self.fill()
        text = '%s نفر اضافه شد.' % fa(added)
        allm = errs + msgs
        if allm:
            text += '\n\n' + '\n'.join(allm[:12]) + ('\n…' if len(allm) > 12 else '')
        info(self, text)
