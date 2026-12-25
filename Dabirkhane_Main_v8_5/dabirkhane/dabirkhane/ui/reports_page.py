"""گزارش‌ساز: انتخاب گزارش، بازه‌ی زمانی، نمایش جدول، خروجی Excel/CSV و چاپ + نمودارهای تحلیلی بخش گزارش."""
from ..domain import reports as RP
from ..domain import chartdata as CD


def _head_uri(db=None):
    """لوگو/آرم سربرگ چاپ گزارش‌ها — لوگوی بارگذاری‌شده اولویت دارد (ماده ۱۵)."""
    try:
        from ..domain.brand import header_uri
        cfg = (db or {}).get('cfg') or {}
        return header_uri(db or {}, str(cfg.get('village') or ''))
    except Exception:
        from ..domain.fish_tpl import emblem_uri
        return emblem_uri('')
from ..domain.jalali import today, year_range
from ..services.xlsx_export import build_xlsx, csv_bytes
from . import pdf_output
from .charts import ChartCard
from .helpers import button, hint, info, save_bytes, warn
from .jdate import JalaliDateEdit
from .qt import (QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QScrollArea, QTableWidget,
                 QTableWidgetItem, QVBoxLayout, QWidget, QFrame)
from .widgets import ChartPanel, FlowGrid, SectionBox

# نمودارهای تحلیلی مستقل از گزارش‌های جدولی
CHARTS = [('fin_month', 'درآمد و هزینه ماهانه'), ('fin_cat', 'ترکیب هزینه‌ها بر اساس سرفصل'),
          ('proj_status', 'وضعیت پروژه‌های عمرانی'), ('proj_prog', 'پیشرفت فیزیکی پروژه‌ها'),
          ('fin_proj', 'هزینه‌های ثبت‌شده هر پروژه'), ('cp_status', 'وضعیت درخواست‌ها و شکایات'),
          ('cp_cat', 'موضوع درخواست‌ها'), ('letters', 'روند نامه‌های صادره و وارده'),
          ('res_gender', 'ترکیب جنسیتی اهالی'), ('res_age', 'گروه‌های سنی اهالی'),
          ('permit', 'روند پرونده‌های پروانه'), ('contracts', 'وضعیت قراردادها'),
          ('cashbox', 'دسته‌های هزینه تنخواه'), ('assets', 'اموال بر اساس محل استقرار'),
          ('payroll', 'خالص پرداختی حقوق ماهانه')]


class ReportsPage(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx, self.result = ctx, None
        root = QVBoxLayout(self)

        # ---------------- نمودارهای تحلیلی (جمع‌شدنی با فلش؛ با تغییر هر آیتم دوباره رسم می‌شود)
        cbox = ChartPanel('نمودارهای تحلیلی')
        crow = QHBoxLayout()
        self.chart_combo = QComboBox()
        for k, t in CHARTS:
            self.chart_combo.addItem(t, k)
        self.chart_combo.setCurrentIndex(0)   # پیش‌فرض: درآمد و هزینه
        self.chart_combo.currentIndexChanged.connect(self.run_chart)
        crow.addWidget(self.chart_combo, 1)
        self.chart_year = QLineEdit(today()[:4])
        self.chart_year.setMaximumWidth(90)
        self.chart_year.editingFinished.connect(self.run_chart)
        crow.addWidget(QLabel('سال (برای نمودارهای ماهانه):'))
        crow.addWidget(self.chart_year)
        crow.addWidget(button('نمایش نمودار', on_click=self.run_chart))
        cbox.body_layout.addLayout(crow)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.chart_card = ChartCard('')
        self.chart_card.setMinimumHeight(260)
        scroll.setWidget(self.chart_card)
        scroll.setMinimumHeight(270)
        cbox.body_layout.addWidget(scroll)
        root.addWidget(cbox)

        # ---------------- گزارش جدولی
        box = SectionBox('گزارش‌های جدولی', 'list')
        self.combo = QComboBox()
        self.start = JalaliDateEdit(year_range(int(today()[:4]))[0])
        self.end = JalaliDateEdit(today())
        self.year = QLineEdit(today()[:4])
        self.days = QLineEdit('90')
        self.text = QLineEdit()
        g = FlowGrid()
        self.cells = {
            'report': g.add_field('گزارش', self.combo, 330),
            'start': g.add_field('از تاریخ', self.start, 150), 'end': g.add_field('تا تاریخ', self.end, 150),
            'year': g.add_field('سال', self.year, 100), 'days': g.add_field('تا چند روز آینده', self.days, 130),
            'text': g.add_field('عبارت جستجو (اختیاری)', self.text, 220)}
        box.body.addWidget(g)
        row = QHBoxLayout()
        row.addWidget(button('نمایش گزارش', on_click=self.run))
        row.addWidget(button('خروجی Excel', 'secondary', self.to_xlsx, 'download'))
        row.addWidget(button('خروجی CSV', 'secondary', self.to_csv))
        row.addWidget(button('چاپ / PDF', 'secondary', self.to_print, 'printer'))
        row.addStretch(1)
        box.body.addLayout(row)
        row2 = QHBoxLayout()
        row2.addWidget(button('گزارش ماهانه بخشداری (چاپ)', 'secondary', self.monthly_report, 'printer'))
        row2.addWidget(button('پیش‌بینی بودجه سال آتی (چاپ و Excel)', 'secondary', self.budget_forecast, 'chart'))
        row2.addStretch(1)
        box.body.addLayout(row2)
        self.notes = QLabel('')
        self.notes.setWordWrap(True)
        self.notes.setObjectName('hint')
        box.body.addWidget(self.notes)
        root.addWidget(box)
        self.table = QTableWidget(0, 0)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        root.addWidget(self.table, 1)
        self.combo.currentIndexChanged.connect(self._params)

    def refresh(self):
        role = self.ctx.repo.user['role']
        cur = self.combo.currentData()
        self.combo.blockSignals(True)
        self.combo.clear()
        for r in RP.REPORTS:
            if role in r.roles:
                self.combo.addItem(r.title, r.key)
        if cur:
            self.combo.setCurrentIndex(max(self.combo.findData(cur), 0))
        self.combo.blockSignals(False)
        self._params()
        self.run_chart()
        self.run()          # گزارش پیش‌فرض بلافاصله نمایش داده می‌شود

    def run_chart(self, *_):
        """نمودار تحلیلی انتخاب‌شده را از داده‌ی مشترک می‌سازد؛ با هر تغییر آیتم/سال رسم تازه انجام می‌شود
        (رفع مشکل «برنگشتن به درآمد و هزینه»). اگر داده‌ای نیست پیام داخل کادر می‌آید."""
        db = self.ctx.repo.db
        key = self.chart_combo.currentData()
        year = self.chart_year.text().strip() or today()[:4]
        d = None
        try:
            d = {'fin_month': lambda: CD.finance_month(db, year), 'fin_cat': lambda: CD.finance_category(db),
                 'proj_status': lambda: CD.project_status(db), 'proj_prog': lambda: CD.project_progress(db),
                 'fin_proj': lambda: CD.finance_project(db), 'cp_status': lambda: CD.complaint_status(db),
                 'cp_cat': lambda: CD.complaint_category(db), 'letters': lambda: CD.letters_month(db, year),
                 'res_gender': lambda: CD.residents_gender(db), 'res_age': lambda: CD.residents_age(db),
                 'permit': lambda: CD.permit_month(db, year), 'contracts': lambda: CD.contract_status(db),
                 'cashbox': lambda: CD.cashbox_category(db), 'assets': lambda: CD.asset_location(db),
                 'payroll': lambda: CD.payroll_month(db, year)}[key]()
        except Exception:
            d = None
        # رسم تازه: ابتدا خالی می‌شود تا داده‌ی قدیمی نمودار قبلی نماند
        self.chart_card.set_data(d or {'title': 'داده‌ای برای این نمودار وجود ندارد', 'kind': 'bar', 'labels': [],
                                       'series': [], 'center': '', 'total': ''})

    def _params(self, *_):
        rep = RP.BY_KEY.get(self.combo.currentData())
        needs = rep.needs if rep else ()
        for key in ('start', 'end'):
            self.cells[key].setVisible('range' in needs)
        for key in ('year', 'days', 'text'):
            self.cells[key].setVisible(key in needs)

    def _p(self):
        return {'start': self.start.value(), 'end': self.end.value(), 'year': self.year.text().strip(), 'days': self.days.text().strip(),
                'text': self.text.text().strip()}

    def run(self):
        key = self.combo.currentData()
        if not key:
            return
        self.ctx.repo.pull()
        try:
            self.result = RP.run(self.ctx.repo.db, key, self._p())
        except Exception as e:
            warn(self, 'ساخت گزارش ممکن نشد: %s' % e)
            return
        res = self.result
        self.table.setColumnCount(len(res['headers']))
        self.table.setHorizontalHeaderLabels(res['headers'])
        self.table.setRowCount(len(res['rows']))
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for i, r in enumerate(res['rows']):
            for j, v in enumerate(r):
                self.table.setItem(i, j, QTableWidgetItem(str(v)))
        self.notes.setText('\n'.join(res['notes']))

    def _need(self):
        if not self.result:
            self.run()
        return self.result

    def to_xlsx(self):
        r = self._need()
        if r:
            save_bytes(self, build_xlsx([(r['title'], r['headers'], r['rows'], r['notes'])]), '%s-%s.xlsx' % (r['title'], today().replace('/', '-')), 'Excel (*.xlsx)')

    def to_csv(self):
        r = self._need()
        if r:
            save_bytes(self, csv_bytes(r['headers'], r['rows']), '%s.csv' % r['title'], 'CSV (*.csv)')

    def to_print(self):
        r = self._need()
        if not r:
            return
        html = RP.to_html(r, self.ctx.repo.cfg.get('org', ''), today())
        # نسخه ۸٫۲ (بازخورد ۱۲): پیش‌نمایش چاپگر؛ اگر نبود ذخیره‌ی مستقیم PDF — همیشه یک خروجی سالم
        pdf_output.preview_or_pdf(self, html, name='گزارش-' + r['title'], landscape=len(r['headers']) > 6)

    # ------------------------------------------------------------ گزارش‌های ترکیبی نسخه ۷٫۵
    def _year_month(self):
        from .helpers import pick_year_month
        return pick_year_month(self, 'انتخاب ماه گزارش')

    def monthly_report(self):
        """گزارش ماهانه‌ی بخشداری: اقدامات روزانه، پروانه‌ها، پیگیری‌ها، نامه‌ها با نمودار ارتباط با دستگاه‌ها،
        برنامه‌های فرهنگی، مصوبات شورا و خلاصه مالی ماه — در یک گزارش قابل چاپ."""
        from ..domain import monthly_report as MR
        from ..domain.textutil import fa
        pick = self._year_month()
        if not pick:
            return
        y, m = pick
        self.ctx.repo.pull()
        html = MR.html(self.ctx.repo.db, y, m, today())
        pdf_output.preview_or_pdf(self, html, name='گزارش-ماهانه-%s-%s' % (y, m))

    def budget_forecast(self):
        """پیش‌بینی بودجه سال آتی: پرسنل با ۳۰٪ رشد، جاری از اسناد امسال، برنامه‌های شورا و درآمدها."""
        from ..domain import budget as BG
        from ..domain.textutil import fa, fmt
        from ..services.xlsx_export import build_xlsx
        y = self.year.text().strip() or today()[:4]
        self.ctx.repo.pull()
        f = BG.forecast(self.ctx.repo.db, y)
        heads = ['سرفصل / شرح', 'هزینه سال جاری (ریال)', 'پیشنهاد سال آتی (ریال)']
        rows = [[t, fmt(b), fmt(p)] for _code, t, b, p in f['rows']]
        rows.append(['جمع هزینه‌ها', fmt(f['total_base']), fmt(f['total_prop'])])
        rows.append(['درآمدهای پیش‌بینی‌شده (سال جاری: %s)' % fmt(f['income_base']), '', fmt(f['income_prop'])])
        rows.append(['مانده پیش‌بینی‌شده (درآمد − هزینه)', '', fmt(f['balance'])])
        notes = ['پیش‌بینی برای سال %s بر مبنای واقعی سال %s · تعداد پرسنل فعال: %s نفر' % (fa(f['year']), fa(f['base_year']), fa(f['personnel_count'])),
                 'رشد اعمال‌شده — پرسنلی: ٪%s · جاری: ٪%s · درآمد: ٪%s (در بخش بودجه قابل تغییر است)' %
                 (fa(int(f['pct']['personnel_pct'])), fa(int(f['pct']['current_pct'])), fa(int(f['pct']['income_pct'])))]
        data = build_xlsx([('پیش‌بینی بودجه سال %s' % fa(f['year']), heads, rows, notes)])
        ok = save_bytes(self, data, 'پیش‌بینی-بودجه-%s.xlsx' % f['year'], 'Excel (*.xlsx)')
        html = _forecast_html(f, notes, db=self.ctx.repo.db)
        pdf_output.preview_or_pdf(self, html, name='پیش‌بینی-بودجه')


def _forecast_html(f, notes, db=None):
    """صفحه‌ی HTML پیش‌بینی بودجه؛ بدون قالب‌بندی % تا کاراکترهای درصد CSS خطا ندهند (رفع خطای نسخه ۷٫۵)."""
    from ..domain.textutil import fa, fmt
    from ..domain.fish_tpl import emblem_uri
    body_rows = []
    for _c, t, b, p in f['rows']:
        body_rows.append('<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (fa(t), fmt(b) if b else '—', fmt(p)))
    body_rows.append('<tr class="sum"><td>جمع هزینه‌ها</td><td>%s</td><td>%s</td></tr>' % (fmt(f['total_base']), fmt(f['total_prop'])))
    body_rows.append('<tr><td>درآمدهای پیش‌بینی‌شده (سال جاری: %s ریال)</td><td>—</td><td>%s</td></tr>' % (fmt(f['income_base']), fmt(f['income_prop'])))
    body_rows.append('<tr class="sum"><td>مانده پیش‌بینی‌شده (درآمد − هزینه)</td><td>—</td><td>%s</td></tr>' % fmt(f['balance']))
    rows = ''.join(body_rows)
    css = ('@page{size:A4;margin:1.5cm}'
           'body{font-family:Vazirmatn,\'B Nazanin\',Tahoma,sans-serif;direction:rtl;color:#111;font-size:12pt}'
           'h1{color:#0f6a35;text-align:center}h3{color:#0f4c2c}'
           'table{width:100%;border-collapse:collapse}'
           'td,th{border:1px solid #666;padding:7px;font-size:11pt}th{background:#e7f3e2}'
           '.sum{background:#f4f9f0;font-weight:bold}'
           '.note{background:#f4f9f0;border:1px solid #cfe3c2;border-radius:8px;padding:8px;margin-top:10px}.hd{text-align:center}')
    notes_html = ''.join('<div class="note">%s</div>' % fa(n) for n in notes)
    head = ('<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8"><title>پیش‌بینی بودجه</title>'
            '<style>' + css + '</style></head><body>'
            '<div class="hd"><img src="' + _head_uri(db) + '" style="height:64px"/></div>'
            '<h1>پیش‌بینی بودجه سال ' + fa(f['year']) + '</h1>'
            '<p class="hd">بر مبنای هزینه‌ها و درآمدهای واقعی سال ' + fa(f['base_year']) + '</p>'
            '<table dir="rtl"><tr><th>سرفصل / شرح</th><th>سال جاری (ریال)</th><th>پیشنهاد سال آتی (ریال)</th></tr>' + rows + '</table>'
            + notes_html + '</body></html>')
    return head
