"""بخش‌های تازه‌ی تنظیمات: افراد دارای حق امضا (امضا و مهر)، پیامک، نرخ‌های حقوق و دستمزد."""
from ..backends import files
from ..domain import payroll as PAY, signers as SG, sms as SMS
from ..domain.textutil import en, fa
from .helpers import button, confirm, hint, image_file_to_jpeg, info, pick_open, warn
from .jdate import TimeEdit
from .qt import (QAbstractItemView, QCheckBox, QComboBox, QColor, QDialog, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit,
                 QPixmap, QPlainTextEdit, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, Qt)
from .widgets import FlowGrid, MoneyEdit, SectionBox


# ----------------------------------------------------------------------------- امضاکنندگان
class ImagePick(QWidget):
    """انتخاب یک تصویر (امضا یا مهر) با پیش‌نمایش؛ شناسه‌ی تصویر ذخیره‌شده را نگه می‌دارد."""

    def __init__(self, image_id='', parent=None):
        super().__init__(parent)
        self.image_id, self.new_ids = image_id or '', []
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.preview = QLabel('بدون تصویر')
        self.preview.setFixedSize(150, 70)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setStyleSheet('border: 1px dashed #9db8bc; border-radius: 8px; background: white;')
        lay.addWidget(self.preview)
        lay.addWidget(button('انتخاب تصویر', 'secondary', self.pick, 'upload'))
        lay.addWidget(button('حذف', 'secondary', self.clear))
        lay.addStretch(1)
        self._show()

    def _show(self):
        if self.image_id:
            try:
                pm = QPixmap(files.image_path(self.image_id))
                if not pm.isNull():
                    self.preview.setPixmap(pm.scaled(146, 66, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
                    return
            except Exception:  # noqa: BLE001 - فایل از دست رفته
                pass
        self.preview.setPixmap(QPixmap())
        self.preview.setText('بدون تصویر')

    def pick(self):
        path = pick_open(self, 'انتخاب تصویر', 'تصویر (*.png *.jpg *.jpeg *.bmp *.webp)')
        if not path:
            return
        try:
            res = files.save_image(image_file_to_jpeg(path, 900, 90))
        except Exception as e:  # noqa: BLE001
            warn(self, 'ذخیره‌ی تصویر ناموفق بود: %s' % e)
            return
        self.new_ids.append(res['id'])
        self.image_id = res['id']
        self._show()

    def clear(self):
        self.image_id = ''
        self._show()


class SignerDialog(QDialog):
    def __init__(self, signer=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle('ویرایش امضاکننده' if signer else 'امضاکننده‌ی جدید')
        self.resize(560, 420)
        self.signer = dict(signer or {})
        self.result_signer = None
        root = QVBoxLayout(self)
        grid = FlowGrid()
        self.name = QLineEdit(self.signer.get('name', ''))
        self.title = QLineEdit(self.signer.get('title', ''))
        grid.add_field('نام و نام خانوادگی', self.name, 250, True)
        grid.add_field('سمت (مثلاً دهیار)', self.title, 220)
        root.addWidget(grid)
        root.addWidget(QLabel('نمونه امضا:'))
        self.sig = ImagePick(self.signer.get('sig'))
        root.addWidget(self.sig)
        root.addWidget(QLabel('نمونه مهر (جدا از امضا):'))
        self.stamp = ImagePick(self.signer.get('stamp'))
        root.addWidget(self.stamp)
        self.default = QCheckBox('امضاکننده‌ی پیش‌فرض نامه‌ها')
        self.default.setChecked(bool(self.signer.get('default')))
        root.addWidget(self.default)
        root.addWidget(hint('تصویر بهتر است زمینه‌ی سفید و حاشیه‌ی کم داشته باشد. در قالب Word از مارکرهای {{امضا}} و {{مهر}} استفاده کنید.'))
        row = QHBoxLayout()
        row.addWidget(button('ذخیره', on_click=self._ok))
        row.addWidget(button('انصراف', 'secondary', self.reject))
        row.addStretch(1)
        root.addLayout(row)

    def _ok(self):
        if not self.name.text().strip():
            warn(self, 'نام امضاکننده را وارد کنید.')
            return
        self.result_signer = dict(self.signer, name=self.name.text().strip(), title=self.title.text().strip(),
                                  sig=self.sig.image_id, stamp=self.stamp.image_id, default=self.default.isChecked())
        self.accept()


class SignersEditor(SectionBox):
    """مدیریت افراد دارای حق امضا؛ تغییرات هم‌زمان در پایگاه داده ذخیره می‌شوند."""

    def __init__(self, ctx, parent=None):
        super().__init__('افراد دارای حق امضا (نمونه امضا و مهر)', 'edit', parent=parent)
        self.ctx = ctx
        self.body.addWidget(hint('هر نامه هنگام ساخت، یکی از این افراد را به‌عنوان امضاکننده می‌گیرد؛ تصویر امضا و مهر به‌جای مارکرهای '
                                 '{{امضا}} و {{مهر}} در فایل Word قرار می‌گیرد. یکی را به‌عنوان پیش‌فرض انتخاب کنید.'))
        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(['نام', 'سمت', 'امضا', 'مهر', 'پیش‌فرض'])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setMinimumHeight(240)
        self.table.cellDoubleClicked.connect(lambda r, c: self.edit(r))
        self.body.addWidget(self.table, 1)
        row = QHBoxLayout()
        row.addWidget(button('+ افزودن', on_click=lambda: self.edit(None)))
        row.addWidget(button('ویرایش', 'secondary', lambda: self.edit(self.table.currentRow())))
        row.addWidget(button('پیش‌فرض شود', 'secondary', self.make_default))
        row.addWidget(button('حذف', 'danger', self.remove))
        row.addStretch(1)
        self.body.addLayout(row)

    def items(self):
        return SG.items(self.ctx.repo.db)

    def refresh(self):
        lst = self.items()
        self.table.setRowCount(len(lst))
        for i, s in enumerate(lst):
            for j, v in enumerate((s.get('name'), s.get('title'), '✓' if s.get('sig') else '—', '✓' if s.get('stamp') else '—',
                                   '★' if s.get('default') else '')):
                self.table.setItem(i, j, QTableWidgetItem(v or ''))

    def edit(self, row):
        repo = self.ctx.repo
        repo.pull()
        lst = self.items()
        cur = lst[row] if row is not None and 0 <= row < len(lst) else None
        dlg = SignerDialog(cur, self)
        if dlg.exec() and dlg.result_signer:
            try:
                SG.upsert(repo.db, dlg.result_signer)
            except ValueError as e:
                warn(self, str(e))
                return
            repo.save()
            self.refresh()

    def _selected(self):
        r = self.table.currentRow()
        lst = self.items()
        if r < 0 or r >= len(lst):
            warn(self, 'ابتدا یک ردیف را انتخاب کنید.')
            return None
        return lst[r]

    def make_default(self):
        s = self._selected()
        if s:
            SG.set_default(self.ctx.repo.db, s['id'])
            self.ctx.repo.save()
            self.refresh()

    def remove(self):
        s = self._selected()
        if s and confirm(self, 'امضاکننده‌ی «%s» حذف شود؟' % s.get('name')):
            for iid in SG.delete(self.ctx.repo.db, s['id']):
                try:
                    files.delete_image(iid)
                except Exception:  # noqa: BLE001
                    pass
            self.ctx.repo.save()
            self.refresh()


# ----------------------------------------------------------------------------- پیامک
class SmsBox(SectionBox):
    def __init__(self, ctx, parent=None):
        super().__init__('اتصال به سامانه‌ی پیامکی (API)', 'mail', parent=parent)
        self.ctx = ctx
        self.body.addWidget(hint('با وارد کردن کلید API سامانه‌ی پیامکی، پیامک تبریک تولد اهالی (از تاریخ تولد و شماره‌ی همراه بانک اهالی) و '
                                 'یادآور برنامه‌ها به مجری در ساعت تعیین‌شده خودکار فرستاده می‌شود. ارسال خودکار وقتی انجام می‌شود که برنامه '
                                 'یا سرور روشن باشد. پیش از استفاده، «ارسال آزمایشی» را بزنید.'))
        grid = FlowGrid()
        self.enabled = QCheckBox('ارسال خودکار فعال باشد')
        self.provider = QComboBox()
        for k, n in SMS.PROVIDERS.items():
            self.provider.addItem(n, k)
        self.api_key = QLineEdit()
        self.api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.sender = QLineEdit()
        self.send_time = TimeEdit('09:00')
        grid.add_field('', self.enabled, 230)
        grid.add_field('سامانه', self.provider, 190)
        grid.add_field('کلید API', self.api_key, 280)
        grid.add_field('شماره‌ی خط ارسال‌کننده', self.sender, 190)
        grid.add_field('ساعت ارسال روزانه', self.send_time, 130)
        self.body.addWidget(grid)
        cg = FlowGrid()
        self.url = QLineEdit()
        self.url.setPlaceholderText('https://example.ir/send?key={apikey}&to={to}&text={text}')
        self.method = QComboBox()
        self.method.addItems(['GET', 'POST'])
        self.ctype = QComboBox()
        self.ctype.addItem('فرم (form)', 'form')
        self.ctype.addItem('JSON', 'json')
        self.req_body = QPlainTextEdit()
        self.req_body.setPlaceholderText('to={to}&text={text}&sender={sender}')
        self.req_body.setFixedHeight(70)
        cg.add_field('آدرس API (حالت سفارشی؛ نشانه‌ها: {to} {text} {sender} {apikey})', self.url, None)
        cg.add_field('روش', self.method, 100)
        cg.add_field('نوع بدنه (POST)', self.ctype, 150)
        cg.add_field('بدنه‌ی درخواست (POST)', self.req_body, None)
        self.custom_box = cg
        self.body.addWidget(cg)
        mg = FlowGrid()
        self.birthday = QCheckBox('تبریک تولد به اهالی')
        self.birthday_text = QPlainTextEdit()
        self.birthday_text.setFixedHeight(70)
        self.reminder = QCheckBox('یادآور برنامه‌ها به مجری (در برنامه‌ها «ارسال پیامک» را تیک بزنید)')
        self.reminder_text = QPlainTextEdit()
        self.reminder_text.setFixedHeight(70)
        self.reminder_days = QLineEdit()
        mg.add_field('', self.birthday, None)
        mg.add_field('متن تبریک ({name} {family} {village} {age})', self.birthday_text, None)
        mg.add_field('', self.reminder, None)
        mg.add_field('متن یادآور ({title} {date} {time} {place})', self.reminder_text, None)
        mg.add_field('ارسال از چند روز قبل از برنامه', self.reminder_days, 200)
        self.body.addWidget(mg)
        row = QHBoxLayout()
        row.addWidget(button('ارسال آزمایشی', 'secondary', self.test, 'mail'))
        self.log_btn = button('گزارش ارسال‌ها', 'secondary', self.show_log, 'list')
        row.addWidget(self.log_btn)
        row.addStretch(1)
        self.body.addLayout(row)
        self.provider.currentIndexChanged.connect(self._mode)

    def _mode(self, *_):
        self.custom_box.setVisible(self.provider.currentData() == 'custom')

    def load(self, db):
        c = SMS.conf(db)
        self.enabled.setChecked(bool(c['enabled']))
        self.provider.setCurrentIndex(max(self.provider.findData(c['provider']), 0))
        self.api_key.setText(c['api_key'])
        self.sender.setText(c['sender'])
        self.send_time.setText(fa(c['send_time']))
        self.url.setText(c['url'])
        self.method.setCurrentText(c['method'])
        self.ctype.setCurrentIndex(max(self.ctype.findData(c['content_type']), 0))
        self.req_body.setPlainText(c['body'])
        self.birthday.setChecked(bool(c['birthday']))
        self.birthday_text.setPlainText(c['birthday_text'])
        self.reminder.setChecked(bool(c['reminder']))
        self.reminder_text.setPlainText(c['reminder_text'])
        self.reminder_days.setText(fa(c['reminder_days']))
        self._mode()

    def collect(self, old=None):
        try:
            days = int(en(self.reminder_days.text()) or 1)
        except ValueError:
            days = 1
        d = dict(old or {})
        d.update(enabled=self.enabled.isChecked(), provider=self.provider.currentData(), api_key=self.api_key.text().strip(),
                 sender=self.sender.text().strip(), send_time=self.send_time.value() or '09:00', url=self.url.text().strip(),
                 method=self.method.currentText(), content_type=self.ctype.currentData(), body=self.req_body.toPlainText(),
                 birthday=self.birthday.isChecked(), birthday_text=self.birthday_text.toPlainText(),
                 reminder=self.reminder.isChecked(), reminder_text=self.reminder_text.toPlainText(), reminder_days=max(0, days))
        return d

    def test(self):
        num_, ok = QInputDialog.getText(self, 'ارسال آزمایشی', 'شماره‌ی همراه گیرنده (مثلاً ۰۹۱۲۱۲۳۴۵۶۷):')
        if not ok:
            return
        c = SMS.conf({'cfg': {'sms': self.collect()}})
        good, detail = SMS.send(c, num_, 'پیامک آزمایشی دبیرخانه دهیاری')
        (info if good else warn)(self, ('ارسال شد. ' if good else 'ارسال نشد: ') + detail)

    def show_log(self):
        log = (self.ctx.repo.db.get('cfg', {}).get('sms') or {}).get('log') or []
        if not log:
            info(self, 'هنوز پیامکی ارسال نشده است.')
            return
        lines = ['%s · %s · %s · %s' % (fa(x.get('date')), x.get('kind'), x.get('to'), 'موفق' if x.get('ok') else 'ناموفق: ' + str(x.get('detail')))
                 for x in reversed(log[-40:])]
        info(self, '\n'.join(lines))


# ----------------------------------------------------------------------------- نرخ‌های حقوق
class PayrollParamsBox(SectionBox):
    FIELDS = [('days_in_month', 'روز مبنای ماه', 110), ('daily_hours', 'ساعت کار روزانه', 120), ('overtime_factor', 'ضریب اضافه‌کاری (۱٫۴ = قانون)', 150),
              ('overtime_base_hours', 'مخرج فرمول اضافه‌کاری (مزد ÷ این عدد؛ قانون: ۲۲۰)', 260), ('overtime_max_hours', 'سقف مطلق ساعت اضافه‌کاری در ماه (تبصره ۳ ماده ۱۰)', 240),
              ('ins_employee_pct', 'بیمه سهم کارمند (درصد)', 170), ('ins_employer_pct', 'بیمه سهم کارفرما (درصد)', 170),
              ('max_children', 'سقف فرزند مشمول', 130), ('hardship_pct', 'سختی کار آتش‌نشان (٪ حداقل مزد — ماده ۹)', 220),
              ('train_divisor', 'مخرج پاداش آموزش (حداقل مزد ماهانه ÷ این عدد؛ ماده ۱۶: ۱۷۶)', 300), ('train_max_hours', 'سقف ساعت آموزش در سال (ماده ۱۶: ۵۰)', 210),
              ('village_population', 'جمعیت روستا (سقف اضافه‌کاری ماده ۱۰، سرپرستی ماده ۳ و کارکرد پاره‌وقت ماده ۱۷)', 380),
              ('staff_dehyari_count', 'تعداد دهیاری طرف قرارداد — فوق‌العاده شغل کارکنان (ماده ۲-ب)', 320),
              ('prev_year_budget', 'تفریغ بودجه سال قبل (ریال — ساعت اضافه نیروی مشترک، تبصره ۲ ماده ۱۰)', 340),
              ('tax_exempt', 'معافیت ماهانه مالیات (ریال)', 190), ('late_factor', 'ضریب جریمه تأخیر', 130),
              ('absence_extra_factor', 'ضریب کسر اضافه غیبت غیرموجه (هر روز)', 260)]

    def __init__(self, ctx, parent=None):
        super().__init__('نرخ‌ها و سیاست‌های حقوق و دستمزد (دستورالعمل ۱۴۰۵)', 'card', parent=parent)
        self.ctx = ctx
        self.body.addWidget(hint('جداول فوق‌العاده شغل، سرپرستی و بهره‌وری و ضریب عمران طبق دستورالعمل ابلاغی ۱۴۰۵ در برنامه ثابت‌اند. '
                                 'عددهای این فرم فقط مقادیر متغیر سالانه‌اند (سقف‌ها، بیمه، مالیات و جمعیت روستا). '
                                 'جریمه تأخیر = ساعت تأخیر × نرخ ساعتی × ضریب؛ نرخ ساعتی = مزد ثابت ماهانه ÷ ۲۲۰ (تبصره ۴ ماده ۱۰).'))
        grid = FlowGrid()
        self.e = {}
        for k, label, w in self.FIELDS:
            self.e[k] = MoneyEdit() if k == 'tax_exempt' else QLineEdit()
            grid.add_field(label, self.e[k], w)
        self.insure_rewards = QCheckBox('پاداش تشویقی مشمول بیمه باشد')
        grid.add_field('', self.insure_rewards, 200)
        self.pay_prod = QCheckBox('پاداش بهره‌وری ماهانه دهیار پرداخت شود (ماده ۸-الف؛ با تأیید دفتر امور روستایی)')
        self.pay_prod.setChecked(True)
        grid.add_field('', self.pay_prod, 420)
        self.brackets = QPlainTextEdit()
        self.brackets.setFixedHeight(80)
        self.brackets.setPlaceholderText('هر خط: سقف ماهانه:درصد  (سقف ۰ = بدون سقف)\nمثال:\n10000000:0\n20000000:10\n0:20')
        grid.add_field('پله‌های مالیات (اختیاری؛ خالی = بدون مالیات)', self.brackets, None)
        self.body.addWidget(grid)

    def load(self, db):
        p = PAY.params(db)
        for k, _, _ in self.FIELDS:
            v = p.get(k, PAY.DEFAULTS.get(k, 0))
            if k == 'tax_exempt':
                self.e[k].setValue(fa(v) if v else '')
            else:
                self.e[k].setText(fa(v) if v not in (0, '', None) else '')
        self.insure_rewards.setChecked(bool(p['insure_rewards']))
        self.pay_prod.setChecked(bool(p.get('pay_dehyar_productivity', True)))
        self.brackets.setPlainText('\n'.join('%s:%s' % (fa(int(b.get('upto') or 0)), fa(b.get('pct'))) for b in p['tax_brackets']))

    def collect(self):
        out = {}
        for k, label, _ in self.FIELDS:
            w = self.e[k]
            raw = w.value() if hasattr(w, 'value') else w.text()
            t = en(raw).replace(',', '').replace('٬', '').replace('٫', '.').strip()
            try:
                out[k] = float(t) if t else PAY.DEFAULTS[k]
            except ValueError:
                raise ValueError('«%s» باید عدد باشد.' % label)
            if out[k] < 0:
                raise ValueError('«%s» نمی‌تواند منفی باشد.' % label)
        out['days_in_month'] = int(out['days_in_month']) or 30
        out['max_children'] = int(out['max_children'])
        out['insure_rewards'] = self.insure_rewards.isChecked()
        out['pay_dehyar_productivity'] = self.pay_prod.isChecked()
        # سازگاری با نسخه‌های قبل: کلید قدیمی حذف می‌شود (فرمول آموزش طبق ماده ۱۶ با مخرج ۱۷۶ است)
        out['train_factor'] = 0
        br = []
        for line in self.brackets.toPlainText().splitlines():
            if not line.strip():
                continue
            try:
                a, b = en(line).replace(',', '').split(':')
                br.append({'upto': float(a), 'pct': float(b)})
            except ValueError:
                raise ValueError('پله‌ی مالیات «%s» درست نیست؛ قالب: سقف:درصد' % line.strip())
        out['tax_brackets'] = br
        return out


# ----------------------------------------------------------------------------- مقادیر سالانه حقوق
class AnnualPayrollBox(SectionBox):
    """آیتم‌های مشترک سالانه: حداقل مزد روزانه، حق مسکن، بن، حق تأهل، پایه سنوات روزانه و تعداد پایه عیدی (۱ تا ۳).
    نسخه ۷٫۶: «تعداد روز کاری» از تنظیمات حذف شد؛ روزهای کارکرد از تقویم شمسی می‌آید و هنگام صدور هر فیش قابل تغییر است."""
    FIELDS = [('min_daily', 'حداقل مزد روزانه (ریال)', 190),
              ('housing', 'حق مسکن (ریال)', 160), ('bon', 'بن / اقلام مصرفی خانوار (ریال)', 190),
              ('taahol', 'حق تأهل (ریال؛ مجرد و متأهل)', 190),
              ('seniority_daily', 'پایه سنوات روزانه (ریال)', 180), ('eid_bases', 'تعداد پایه‌ی عیدی (۱ تا ۳؛ هر پایه = حداقل مزد ماهانه)', 300)]
    MONEY_KEYS = ('min_daily', 'housing', 'bon', 'taahol', 'seniority_daily')

    def __init__(self, ctx, parent=None):
        super().__init__('مقادیر سالانه حقوق (مشترک برای همه پرسنل)', 'calendar', parent=parent)
        self.ctx = ctx
        self.body.addWidget(hint('این مقادیر هر سال طبق مصوبه‌ی شورای عالی کار تنظیم می‌شوند و برای همه‌ی پرسنل مشترک‌اند. '
                                 'حداقل مزد ماهانه و حق اولاد (۳ × حداقل مزد روزانه هر فرزند) خودکار محاسبه می‌شوند و ورود دستی ندارند. '
                                 'روزهای کارکرد هر ماه از تقویم شمسی می‌آید (شش‌ماهه اول ۳۱، دوم ۳۰، اسفند کبیسه ۳۰ و معمولی ۲۹) '
                                 'و هنگام صدور فیش همان‌جا قابل تغییر است — در تنظیمات جای ندارد. '
                                 'حق تأهل، بن و حق مسکن به مجرد و متأهل داده می‌شود و عائله‌مندی طبق ماده ۸۶ قانون تأمین اجتماعی. '
                                 'پایه سنوات همیشه دو شکل پرداخت می‌شود: ماهانه (روزانه × روزهای کارکرد) + یک پایه سالانه با حقوق بهمن.'))
        row = QHBoxLayout()
        row.addWidget(QLabel('سال:'))
        self.year = QLineEdit()
        self.year.setMaximumWidth(90)
        from ..domain.jalali import today
        from ..domain.textutil import fa
        self.year.setText(fa(str(today()[:4])))
        row.addWidget(self.year)
        row.addWidget(button('نمایش', 'secondary', self.load_year))
        row.addStretch(1)
        self.body.addLayout(row)
        grid = FlowGrid()
        self.e = {}
        for k, label, w in self.FIELDS:
            self.e[k] = MoneyEdit() if k in self.MONEY_KEYS else QLineEdit()
            grid.add_field(label, self.e[k], w)
        self.body.addWidget(grid)
        self.body.addWidget(hint('پایه سنوات: به پرسنلی که حداقل یک سال سابقه دارد (یا یک سال از آخرین پایه سنوات گذشته باشد) '
                                 'یک پایه سنوات همراه حقوق بهمن پرداخت می‌شود؛ علاوه بر آن، مبلغ ماهانه‌ی پایه سنوات در مزد هر ماه اضافه می‌شود (بدون انتخاب).'))

    def load_year(self, *_):
        repo = self.ctx.repo
        repo.pull()
        self.load(repo.db)

    def load(self, db):
        from ..domain import payroll as PAY
        from ..domain.textutil import en, fa
        y = en(self.year.text()).strip() or None
        a = PAY.annual_params(db, y)
        for k, _, _ in self.FIELDS:
            v = a.get(k)
            if v in (0, '', None) and k in ('eid_bases',):
                v = PAY.ANNUAL_DEFAULTS.get(k)
            if k in self.MONEY_KEYS:
                self.e[k].setValue(fa(v) if v not in (0, '', None) else '')
            else:
                self.e[k].setText(fa(v) if v not in (0, '', None) else '')

    def collect(self):
        from ..domain.textutil import en, num
        y = en(self.year.text()).strip()
        if not y.isdigit() or len(y) < 4:
            raise ValueError('سال مقادیر سالانه را به شکل ۱۴۰۵ وارد کنید.')
        out = {}
        for k, label, _ in self.FIELDS:
            w = self.e[k]
            raw = w.value() if hasattr(w, 'value') else w.text()
            v = num(en(raw))
            if v < 0:
                raise ValueError('«%s» نمی‌تواند منفی باشد.' % label)
            out[k] = v
        if not out.get('eid_bases'):
            out['eid_bases'] = 2
        # روزهای کارکرد دیگر در تنظیمات ذخیره نمی‌شود (از تقویم + فیش می‌آید)؛ مقدار قدیمی پاک می‌شود
        out['work_days'] = 0
        bases = out['eid_bases']
        if bases and (bases < 1 or bases > 3):
            raise ValueError('تعداد پایه‌ی عیدی باید ۱ تا ۳ باشد.')
        # مقادیر قدیمی که دیگر دستی وارد نمی‌شوند پاک می‌شوند تا با فرمول جدید تداخل نکنند
        out['min_wage'] = 0
        out['child_allowance'] = 0
        out['eid_bonus'] = 0
        out['seniority_mode'] = 'both'
        return y, out

    def save_to(self, db):
        y, data = self.collect()
        tbl = db['cfg'].setdefault('payroll_year', {})
        old = tbl.get(y) or {}
        old.update(data)
        tbl[y] = old


# ----------------------------------------------------------------------------- قالب فیش حقوقی
class FishTemplateBox(SectionBox):
    """قالب فیش حقوقی — مسیر اصلی و تنها مسیر قالب، **Word** است (ماده ۵: ورود HTML لازم نیست).
    قالب بارگذاری‌شده در تنظیمات ← قالب و کاغذ (قالب Word فیش حقوقی) به‌عنوان پیش‌فرض انتخاب و نمایش داده می‌شود."""

    def __init__(self, ctx, parent=None):
        super().__init__('قالب فیش حقوقی (Word)', 'file', parent=parent)
        self.ctx = ctx
        self.body.addWidget(hint('فایل Word خود را طراحی کنید و در جاهایی که باید پر شود متغیرها را بنویسید؛ '
                                 'مثل {{نام و نام خانوادگی}}، {{حقوق پایه}}، {{جمع حقوق و مزایا}}، {{جمع کسورات}}، {{خالص پرداختی}}، '
                                 '{{روزهای کارکرد ماه}}. قالب Word در بخش «نمونه‌ها» با دسته «فیش حقوقی» ذخیره و '
                                 'به‌عنوان قالب پیش‌فرض فیش انتخاب می‌شود؛ در تنظیمات ← قالب و کاغذ هم قابل تغییر است.'))
        self.status = QLabel('')
        self.status.setObjectName('hint')
        self.body.addWidget(self.status)
        row = QHBoxLayout()
        row.addWidget(button('دریافت قالب Word نمونه فیش', 'secondary', self.starter_word, 'download'))
        row.addWidget(button('بارگذاری قالب Word فیش', 'secondary', self.upload_word, 'upload'))
        row.addWidget(button('پیش‌نمایش با فیش نمونه', 'secondary', self.preview, 'printer'))
        row.addWidget(button('بازگشت به قالب پیش‌فرض برنامه', 'secondary', self.reset, 'refresh'))
        row.addStretch(1)
        self.body.addLayout(row)
        self.body.addWidget(hint('اگر قالبی انتخاب نشده باشد، قالب داخلی برنامه (همان نمونه‌ی تأییدشده با مزایای سبز و '
                                 'کسورات قرمز) به کار می‌رود؛ بنابراین چاپ فیش همیشه کار می‌کند.'))

    def load(self, db):
        from ..domain import payroll as PAY
        tid = PAY.slip_tpl(db)
        word = next((x.get('n') for x in db.get('dt') or [] if str(x.get('id')) == str(tid)), None)
        self.status.setText('قالب Word فعال (پیش‌فرض فیش): %s'
                            % (word or '— تعریف نشده؛ چاپ با قالب داخلی برنامه —'))

    def starter_word(self):
        """دریافت فایل Word نمونه برای طراحی قالب فیش."""
        from ..domain import payroll as PAY
        from .helpers import save_docx
        name, spec = PAY.starter_slip_spec(self.ctx.repo.db)
        save_docx(self, name, spec)

    def upload_word(self):
        """بارگذاری قالب Word فیش و انتخاب خودکار آن به‌عنوان قالب فیش."""
        from ..backends import files
        from ..domain.textutil import fa
        path = pick_open(self, 'انتخاب فایل Word قالب فیش', 'Word (*.docx)')
        if not path:
            return
        try:
            with open(path, 'rb') as f:
                entry = files.add_word_template(f.read(), path.replace('\\', '/').split('/')[-1], 'slip')
        except Exception as e:  # noqa: BLE001
            warn(self, str(e) or 'بارگذاری فایل Word ممکن نشد. فقط فایل docx پشتیبانی می‌شود.')
            return
        repo = self.ctx.repo
        repo.pull()
        repo.db.setdefault('dt', []).append(entry)
        repo.db['cfg']['dts'] = str(entry['id'])
        repo.save()
        self.load(repo.db)
        info(self, 'قالب Word «%s» ثبت و به‌عنوان قالب فیش حقوقی انتخاب شد.' % fa(entry.get('n') or ''))

    def reset(self):
        repo = self.ctx.repo
        repo.pull()
        repo.db['cfg'].pop('fish_tpl', None)
        repo.db['cfg']['dts'] = ''          # بازگشت به قالب داخلی برنامه
        repo.save()
        self.load(repo.db)
        info(self, 'قالب فیش به حالت پیش‌فرض برنامه بازگشت.')

    def preview(self):
        """پیش‌نمایش قالب فیش با یک فیش واقعی یا نمونه — در پنجره‌ی برنامه (نه مرورگر)."""
        from ..domain import payroll as PAY
        from .slips_dialog import SlipPreviewDialog
        db = self.ctx.repo.db
        entry = next((e for e in db.get('PY') or []), None)
        if not entry:
            # فیش نمونه‌ی آزمایشی بدون ذخیره
            per = {'id': 'demo', 'name': 'نمونه', 'family': 'آزمایشی', 'code': '۱۰۱', 'position': 'متصدی امور دفتری',
                   'hire_date': '۱۴۰۰/۰۱/۰۱', 'married': '1', 'children': '2', 'insurance_no': '', 'account': '', 'bank_name': '', 'base_salary': '120000000'}
            entry = {'id': 'demo', 'month': PAY.current_month(), 'person': 'demo', 'overtime_hours': '10', 'unpaid_days': '0', 'absence_days': '0', 'late_minutes': '0', 'loan_installment': '0', 'other_deduction': '0', 'work_days': str(PAY.month_days(PAY.current_month()))}
            from ..domain import fish_tpl as FT
            V, items, _per = PAY.slip_vars(db, entry, per=per)
            html = FT.slips_page([FT.render_fish(V, items['earn'], items['ded'], FT.fish_template(db)['html'])])
            SlipPreviewDialog(self.ctx, [entry], self, title='پیش‌نمایش قالب فیش حقوقی (نمونه)', html=html).exec()
        else:
            SlipPreviewDialog(self.ctx, [entry], self, title='پیش‌نمایش قالب فیش حقوقی').exec()


# ----------------------------------------------------------------------------- سال مالی و واحد تنخواه (FN-9 / FN-1)
class FiscalBox(SectionBox):
    """سال مالی و واحد ثبت تنخواه:
    * سال مالی (مثل ۱۴۰۵): جمع‌های «همه‌ی دوره» در گزارش‌ها و داشبورد فقط همین سال را می‌شمارند؛
      خالی = همه‌ی دوره‌ها (رفتار قدیمی).
    * واحد تنخواه: داده‌ی قدیمی به تومان ثبت می‌شد؛ گزارش‌های اصلی همیشه ریال‌اند و در جمع‌ها
      ×۱۰ نرمال می‌شوند. با «تبدیل یک‌باره» همه‌ی گردش‌های تنخواه به ریال تبدیل و واحد ثبت ریال می‌شود."""

    def __init__(self, ctx, parent=None):
        super().__init__('سال مالی و واحد تنخواه', 'card', parent=parent)
        self.ctx = ctx
        self.body.addWidget(hint('سال مالی برای گزارش‌های قابل مقایسه است؛ بعد از بستن سال قبل، سال جدید را اینجا ثبت کنید تا '
                                 'موجودی و جمع‌های داشبورد از اول سال جدید شمارش شوند. تبدیل تنخواه به ریال یک‌بار انجام می‌شود و '
                                 'پیش از آن یک پشتیبان JSON روزانه در data/backup ثبت می‌شود.'))
        g = FlowGrid()
        self.fy = QLineEdit()
        self.fy.setPlaceholderText('مثلاً ۱۴۰۵ — خالی = بدون فیلتر')
        g.add_field('سال مالی', self.fy, 160)
        self.unit_lab = QLabel('')
        self.unit_lab.setObjectName('hint')
        g.add_field('واحد فعلی ثبت تنخواه', self.unit_lab, 220)
        self.body.addWidget(g)
        row = QHBoxLayout()
        row.addWidget(button('تبدیل یک‌باره تنخواه به ریال', 'secondary', self.convert_cashbox, 'refresh'))
        row.addStretch(1)
        self.body.addLayout(row)

    def load(self, db=None):
        from ..domain import finance_report as FRX
        from ..domain.textutil import fa
        db = db if db is not None else self.ctx.repo.db
        fy = FRX.fiscal_year(db)
        self.fy.setText(fa(fy) if fy else '')
        self.unit_lab.setText('«%s»%s' % (FRX.cashbox_unit(db),
                                          ' — داده‌های قدیمی به تومان ثبت شده‌اند' if FRX.cashbox_unit(db) == 'تومان' else ''))

    def convert_cashbox(self):
        from ..domain import finance_report as FRX
        from ..domain.textutil import fa
        repo = self.ctx.repo
        repo.pull()
        if FRX.cashbox_unit(repo.db) == 'ریال':
            info(self, 'داده‌های تنخواه از قبل ریالی است.')
            return
        if not confirm(self, 'همه‌ی گردش‌های تنخواه ×۱۰ شده و به ریال تبدیل می‌شود (مثلاً ۱٬۰۰۰ تومان → ۱۰٬۰۰۰ ریال). ادامه می‌دهید؟',
                       'تبدیل به ریال', 'انصراف'):
            return
        n = FRX.cashbox_to_rial(repo.db)
        repo.save()
        self.load(repo.db)
        info(self, '%s گردش تنخواه به ریال تبدیل شد؛ از این پس واحد ثبت «ریال» است.' % fa(n))

    def save_to(self, db):
        from ..domain.textutil import en, num
        t = en(self.fy.text()).strip()
        y = int(num(t)) if t else 0
        if t and not (1200 <= y <= 1700):
            raise ValueError('سال مالی را به شکل ۱۴۰۵ وارد کنید یا خالی بگذارید.')
        db.setdefault('cfg', {})['fiscal_year'] = str(y) if y else ''


# ----------------------------------------------------------------------------- یادآور ابری (ماده ۲۵ اصلاحات ۷٫۸)
class GistBox(SectionBox):
    """اتصال به GitHub Gist برای «برنامه‌ها و یادآور»:
    * متن یادآور (سطرهای «تاریخ | عنوان | توضیح») از فایل روی Gist خوانده می‌شود؛
    * «دریافت و اعمال» سطرها را به بخش «برنامه‌ها» اضافه می‌کند و متن فایل روی گیت‌هاب را حذف می‌کند؛
    * با تیک «بررسی خودکار»، برنامه هر نیم‌ساعت یک‌بار و هنگام باز شدن، فایل را بررسی می‌کند؛
    * اپ موبایل همراه (فایل yadavar-app.html کنار برنامه) از هر گوشی مقدار جدید روی همان فایل می‌گذارد."""

    def __init__(self, ctx, parent=None):
        super().__init__('یادآور ابری — GitHub Gist + Token', 'cloud' if False else 'refresh')
        self.ctx = ctx
        self.body.addWidget(hint('در گیت‌هاب یک Gist مخفی (Secret gist) با یک فایل متنی بسازید و یک توکن Personal Access Token '
                                 'با دسترسی gist بسازید. شناسه‌ی Gist (در نشانی فایل)، نام فایل و توکن را اینجا وارد کنید. '
                                 'اپ موبایل (فایل yadavar-app.html) با همان توکن، برنامه‌ی روز بعد را از هر جا روی همین فایل می‌گذارد.'))
        g = FlowGrid()
        self.gist_id = QLineEdit()
        self.filename = QLineEdit()
        self.token = QLineEdit()
        self.token.setEchoMode(QLineEdit.EchoMode.Password)
        self.auto = QCheckBox('بررسی خودکار هر نیم‌ساعت (و هنگام باز شدن برنامه)')
        g.add_field('شناسه Gist', self.gist_id, 220)
        g.add_field('نام فایل در Gist', self.filename, 220)
        g.add_field('توکن دسترسی (PAT)', self.token, 220)
        self.body.addWidget(g)
        self.body.addWidget(self.auto)
        row = QHBoxLayout()
        row.addWidget(button('ذخیره تنظیمات', on_click=self.save))
        row.addWidget(button('دریافت و اعمال یادآورها', 'secondary', self.sync_now, 'download'))
        row.addWidget(button('خالی‌کردن فایل روی گیت‌هاب', 'secondary', self.clear_now, 'trash'))
        row.addWidget(button('ذخیره اپ موبایل یادآور', 'secondary', self.save_app, 'download'))
        row.addWidget(button('راهنمای اپ موبایل', 'secondary', self.show_app_help, 'file'))
        row.addStretch(1)
        self.body.addLayout(row)
        self.status = QLabel('')
        self.status.setObjectName('hint')
        self.status.setWordWrap(True)
        self.body.addWidget(self.status)
        self.load()

    def load(self):
        from ..domain import gist as GS
        g = GS.cfg_gist(self.ctx.repo.db)
        self.gist_id.setText(g['gist_id'])
        self.filename.setText(g['filename'])
        self.token.setText(g['token'])
        self.auto.setChecked(g['auto'])

    def save(self):
        from ..domain import gist as GS
        repo = self.ctx.repo
        repo.pull()
        GS.save_cfg(repo.db, {'gist_id': self.gist_id.text(), 'filename': self.filename.text(),
                              'token': self.token.text(), 'auto': self.auto.isChecked()})
        repo.save()
        info(self, 'تنظیمات یادآور ابری ذخیره شد.')

    def sync_now(self):
        from ..domain import gist as GS
        self.save()
        repo = self.ctx.repo
        repo.pull()
        try:
            n, err = GS.sync(repo.db)
        except Exception as e:  # noqa: BLE001
            warn(self, 'خطا: %s' % e)
            return
        if err:
            self.status.setText('⛔ ' + err)
            warn(self, err)
            return
        repo.save()
        self.status.setText('✅ %s برنامه‌ی تازه از گیت‌هاب به «برنامه‌ها» اضافه شد و متن فایل خالی شد.' % fa(n))
        info(self, self.status.text())

    def clear_now(self):
        from ..domain import gist as GS
        self.save()
        if not confirm(self, 'متن فایل یادآور روی گیت‌هاب حذف شود؟ (برنامه‌های اعمال‌نشده از دست می‌روند)', 'حذف متن', 'انصراف'):
            return
        repo = self.ctx.repo
        repo.pull()
        try:
            GS.clear_file(repo.db)
        except Exception as e:  # noqa: BLE001
            warn(self, str(e))
            return
        repo.save()
        info(self, 'متن فایل روی گیت‌هاب خالی شد.')

    def save_app(self):
        """ذخیره‌ی فایل اپ موبایل (yadavar-app.html) در محل دلخواه (ماده ۲۵)."""
        import os
        from .helpers import save_bytes as _save_bytes
        base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        src = os.path.join(base, 'yadavar-app.html')
        try:
            with open(src, 'rb') as f:
                data = f.read()
        except OSError:
            warn(self, 'فایل yadavar-app.html کنار برنامه پیدا نشد؛ از پوشه‌ی برنامه کپی کنید.')
            return
        _save_bytes(self, data, 'yadavar-app.html', 'HTML (*.html)')

    def show_app_help(self):
        info(self, 'اپ موبایل یادآور (رایگان و بدون نصب):\n\n'
                   'فایل «yadavar-app.html» کنار برنامه (و داخل پوشه‌ی برنامه) قرار دارد؛ آن را به گوشی بفرستید و با '
                   'کروم/سافاری باز کنید — می‌توانید آن را روی صفحه‌ی اصلی گوشی اضافه کنید تا مثل اپلیکیشن کار کند.\n\n'
                   'در اپ، همان شناسه Gist، نام فایل و توکن را یک‌بار وارد کنید (روی خود گوشی ذخیره می‌شود). بعد از این '
                   'میتوانید برنامه‌ی روز بعد را اضافه یا کامل جایگزین کنید؛ دبیرخانه با «دریافت و اعمال» همان‌ها را به '
                   'برنامه‌ها اضافه می‌کند و فایل را خالی می‌کند.')


# ----------------------------------------------------------------------------- پیام‌رسان‌ها (ماده ۱۵ اصلاحات ۷٫۹)
class SocialBox(SectionBox):
    """تنظیم ربات‌های پیام‌رسان در «تنظیمات» (ماده ۱۵ اصلاحات ۷٫۹):
    توکن هر ربات، شناسه کانال مقصد، پروکسی تلگرام (برای ایران) و آزمون اتصال.
    بخش «انتشار پیام» فقط متن/تصویر می‌گیرد و از همین تنظیمات استفاده می‌کند."""

    def __init__(self, ctx, parent=None):
        from ..domain import social as SO
        super().__init__('پیام‌رسان‌ها (تلگرام، ایتا، روبیکا، بله)', 'megaphone', parent=parent)
        self.ctx = ctx
        # اصلاح SM-5: توکن‌ها فقط برای دهیار (مدیر) قابل دیدن/ویرایش‌اند؛ نقش دیگر فقط «ثبت شده» می‌بیند
        self.is_admin = str((ctx.repo.user or {}).get('role')) == 'dehyar'
        self.body.addWidget(hint('توکن هر ربات را از BotFather/سامانه‌ی همان پیام‌رسان بگیرید. شناسه مقصد، شناسه‌ی کانال است '
                                 '(مثل @mychannel یا شناسه عددی)؛ ربات باید عضو کانال باشد و اجازه ارسال داشته باشد. '
                                 'تلگرام در ایران فیلتر است — نشانی پروکسی (مثل socks5://127.0.0.1:1080 یا http://...) را ثبت کنید.'))
        cfg = SO.cfg_social(ctx.repo.db)
        g = FlowGrid()
        self.tokens, self.chat_ids = {}, {}
        for key, label in SO.CHANNELS:
            t = QLineEdit(str(cfg['tokens'].get(key) or ''))
            t.setPlaceholderText('توکن ربات ' + label)
            self.tokens[key] = t
            c = QLineEdit(str(cfg['chat_ids'].get(key) or ''))
            c.setPlaceholderText('@کانال یا شناسه مقصد')
            self.chat_ids[key] = c
            g.add_field('توکن ' + label, t, 300)
            g.add_field('مقصد ' + label, c, 220)
        if not self.is_admin:
            for key, t in self.tokens.items():
                t.setEchoMode(QLineEdit.EchoMode.Password)
                t.setReadOnly(True)
                if str(cfg['tokens'].get(key) or '').strip():
                    t.setText('•••••••• (ثبت شده — فقط مدیر)')
        self.proxy_mode = QComboBox()
        self.proxy_mode.addItem('پروکسی خاموش', 'off')
        self.proxy_mode.addItem('فقط تلگرام از پروکسی بگذرد', 'telegram')
        self.proxy_mode.addItem('همه‌ی سرویس‌ها از پروکسی بگذرند', 'all')
        self.proxy_mode.setCurrentIndex(max(0, SO.PROXY_MODES.index(cfg['proxy'].get('mode') or 'off')))
        self.proxy_url = QLineEdit(str(cfg['proxy'].get('url') or ''))
        self.proxy_url.setPlaceholderText('مثلاً socks5://127.0.0.1:1080 یا http://127.0.0.1:8118')
        g.add_field('حالت پروکسی', self.proxy_mode, 240)
        g.add_field('نشانی پروکسی', self.proxy_url, 300)
        # ماده ۸ اصلاحات ۸٫۰: شناسه‌های API تلگرام برای ارسال با پروکسی MTProto (کد نمونه‌ی پیوست کاربر)
        self.tg_api_id = QLineEdit(str(cfg.get('tg_api_id') or ''))
        self.tg_api_id.setPlaceholderText('API ID از my.telegram.org')
        self.tg_api_hash = QLineEdit(str(cfg.get('tg_api_hash') or ''))
        self.tg_api_hash.setPlaceholderText('API Hash از my.telegram.org')
        g.add_field('API ID تلگرام (MTProto)', self.tg_api_id, 200)
        g.add_field('API Hash تلگرام', self.tg_api_hash, 300)
        self.body.addWidget(g)

        # ---------- فهرست پروکسی‌های MTProto تلگرام (سبز = سالم، قرمز = قطع)
        self.body.addWidget(hint('لینک پروکسی‌های MTProto تلگرام (t.me/proxy?server=..&port=..&secret=..) را اضافه کنید؛ '
                                 'با «آزمون اتصال» وضعیت هر کدام سبز (سالم) یا قرمز (قطع) می‌شود و ارسال تلگرام از پروکسی سبز انجام می‌شود. '
                                 'برای MTProto، ماژول telethon لازم است (pip install telethon).'))
        self.proxies_tbl = QTableWidget(0, 4)
        self.proxies_tbl.setHorizontalHeaderLabels(['وضعیت', 'سرور:پورت', 'لینک کامل', 'آخرین بررسی'])
        self.proxies_tbl.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.proxies_tbl.setColumnWidth(0, 110)
        self.proxies_tbl.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.proxies_tbl.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.proxies_tbl.setMinimumHeight(220)
        self.body.addWidget(self.proxies_tbl)
        prow = QHBoxLayout()
        prow.addWidget(button('+ از کلیپ‌بورد', 'secondary', self.proxy_from_clip, 'copy'))
        prow.addWidget(button('+ دستی', 'secondary', self.proxy_add_manual, 'pin'))
        prow.addWidget(button('حذف مورد انتخاب‌شده', 'danger', self.proxy_remove, 'trash'))
        prow.addWidget(button('آزمون اتصال پروکسی‌ها', 'secondary', self.proxies_test, 'check'))
        prow.addStretch(1)
        self.body.addLayout(prow)
        row = QHBoxLayout()
        row.addWidget(button('ذخیره تنظیمات پیام‌رسان‌ها', on_click=self.save))
        row.addWidget(button('آزمون ارسال به همه', 'secondary', self.test, 'megaphone'))
        row.addWidget(button('ذخیره اپ موبایل پیام‌رسان', 'secondary', self.save_app, 'download'))
        row.addStretch(1)
        self.body.addLayout(row)
        self.status = QLabel('')
        self.status.setObjectName('hint')
        self.status.setWordWrap(True)
        self.body.addWidget(self.status)

    def load(self, db=None):
        from ..domain import social as SO
        cfg = SO.cfg_social((db if db is not None else self.ctx.repo.db))
        for key, e in self.tokens.items():
            e.setText(str(cfg['tokens'].get(key) or ''))
        for key, e in self.chat_ids.items():
            e.setText(str(cfg['chat_ids'].get(key) or ''))
        self.proxy_mode.setCurrentIndex(max(0, SO.PROXY_MODES.index(cfg['proxy'].get('mode') or 'off')))
        self.proxy_url.setText(str(cfg['proxy'].get('url') or ''))
        self.tg_api_id.setText(str(cfg.get('tg_api_id') or ''))
        self.tg_api_hash.setText(str(cfg.get('tg_api_hash') or ''))
        self._fill_proxies(cfg.get('tg_proxies') or [])

    def _fill_proxies(self, proxies):
        """فهرست پروکسی‌ها با رنگ وضعیت: سبز = سالم، قرمز = قطع (ماده ۸ اصلاحات ۸٫۰)."""
        from ..domain import social as _SO
        from ..domain.textutil import fa as _fa
        self.proxies_tbl.setRowCount(len(proxies))
        for i, x in enumerate(proxies):
            state = str(x.get('state') or '')
            st_item = QTableWidgetItem('سبز (سالم)' if state == 'ok' else ('قرمز (قطع)' if state == 'fail' else 'آزمون نشده'))
            st_item.setForeground(QColor('#15803d') if state == 'ok' else (QColor('#b91c1c') if state == 'fail' else QColor('#64748b')))
            p_ = _SO.parse_proxy_link(x.get('raw') or '') or {}
            sp = QTableWidgetItem('%s:%s' % (p_.get('server') or '', _fa(p_.get('port') or '')))
            raw_item = QTableWidgetItem(str(x.get('raw') or ''))
            raw_item.setData(Qt.ItemDataRole.UserRole, str(x.get('raw') or ''))
            chk = QTableWidgetItem(_fa(x.get('checked') or ''))
            self.proxies_tbl.setItem(i, 0, st_item)
            self.proxies_tbl.setItem(i, 1, sp)
            self.proxies_tbl.setItem(i, 2, raw_item)
            self.proxies_tbl.setItem(i, 3, chk)

    def _selected_proxy(self):
        r = self.proxies_tbl.currentRow()
        it = self.proxies_tbl.item(r, 2) if r >= 0 else None
        return it.data(Qt.ItemDataRole.UserRole) if it else ''

    def proxy_from_clip(self):
        """افزودن پروکسی از متن کلیپ‌بورد (یک یا چند لینک، هر سطر یکی) — ماده ۸."""
        from ..domain import social as SO
        from .qt import QApplication
        from ..domain.textutil import en
        text = en(QApplication.clipboard().text() or '')
        links = [x.strip() for x in text.splitlines() if x.strip()]
        if not links:
            warn(self, 'کلیپ‌بورد خالی است؛ لینک پروکسی را کپی کنید.')
            return
        repo = self.ctx.repo
        repo.pull()
        n = SO.save_proxies(repo.db, links)
        repo.save()
        self.load()
        info(self, '%s پروکسی از کلیپ‌بورد افزوده شد؛ با «آزمون اتصال» وضعیتشان را ببینید.' % fa(n))

    def proxy_add_manual(self):
        """افزودن دستی لینک پروکسی با ورودی متنی."""
        from ..domain import social as SO
        text, ok = QInputDialog.getMultiLineText(self, 'افزودن پروکسی تلگرام',
                                                 'لینک یا server:port:secret را بچسبانید (هر سطر یک پروکسی):', '')
        if not ok or not text.strip():
            return
        repo = self.ctx.repo
        repo.pull()
        n = SO.save_proxies(repo.db, [x.strip() for x in text.splitlines() if x.strip()])
        repo.save()
        self.load()
        if n:
            info(self, '%s پروکسی افزوده شد.' % fa(n))
        else:
            warn(self, 'لینک قابل تفسیر نبود؛ باید server، port و secret داشته باشد.')

    def proxy_remove(self):
        from ..domain import social as SO
        raw = self._selected_proxy()
        if not raw:
            warn(self, 'ابتدا یک پروکسی را انتخاب کنید.')
            return
        repo = self.ctx.repo
        repo.pull()
        SO.remove_proxy(repo.db, raw)
        repo.save()
        self.load()

    def proxies_test(self):
        """آزمون اتصال همه‌ی پروکسی‌ها؛ سبز/قرمز شدن هر سطر (ماده ۸)."""
        from ..domain import social as SO
        repo = self.ctx.repo
        repo.pull()
        proxies = [str(x.get('raw') or '') for x in SO.cfg_social(repo.db)['tg_proxies']]
        if not proxies:
            warn(self, 'پروکسی‌ای در فهرست نیست.')
            return
        res = []
        for raw in proxies:
            ok, msg = SO.test_proxy(repo.db, raw)
            res.append('%s ← %s' % (msg, 'سبز' if ok else 'قرمز'))
        repo.save()
        self.load()
        self.status.setText('نتیجه‌ی آزمون پروکسی‌ها:\n' + '\n'.join(res))

    def save(self, silent=False):
        from ..domain import social as SO
        repo = self.ctx.repo
        repo.pull()
        data = self.collect()
        data['channels'] = data['channels'] or [k for k, _l in SO.CHANNELS]
        SO.save_cfg(repo.db, data)
        repo.save()
        if not silent:
            info(self, 'تنظیمات پیام‌رسان‌ها ذخیره شد.')

    def collect(self):
        from ..domain import social as SO
        # اصلاح SM-5: نقش غیرمدیر توکن‌ها را نمی‌بیند و نباید با مقدار ماسک‌شده بازنویسی شود
        if not self.is_admin:
            old = SO.cfg_social(self.ctx.repo.db)
            return {'tokens': dict(old['tokens']), 'chat_ids': dict(old['chat_ids']),
                    'proxy': {'mode': self.proxy_mode.currentData(), 'url': self.proxy_url.text()},
                    'tg_api_id': old.get('tg_api_id') or '', 'tg_api_hash': old.get('tg_api_hash') or '',
                    'channels': list(dict.fromkeys(list((SO.cfg_social(self.ctx.repo.db)['channels']) or [])))}
        return {'tokens': {k: e.text() for k, e in self.tokens.items()},
                'chat_ids': {k: e.text() for k, e in self.chat_ids.items()},
                'proxy': {'mode': self.proxy_mode.currentData(), 'url': self.proxy_url.text()},
                'tg_api_id': self.tg_api_id.text().strip(),
                'tg_api_hash': self.tg_api_hash.text().strip(),
                'channels': list(dict.fromkeys(list((SO.cfg_social(self.ctx.repo.db)['channels']) or [])))}

    def test(self):
        from ..domain import social as SO
        self.save(silent=True)
        repo = self.ctx.repo
        repo.pull()
        res = SO.send_all(repo.db, 'پیام آزمایشی نرم‌افزار دبیرخانه — اگر این پیام را می‌بینید، اتصال درست است.',
                          kinds=[k for k, _l in SO.CHANNELS])
        label = dict(SO.CHANNELS)
        lines = ['%s: %s' % (label.get(k, k), ('✅ ' if ok else '⛔ ') + m) for k, (ok, m) in res.items()]
        self.status.setText('\n'.join(lines))

    def save_app(self):
        """ذخیره‌ی اپ موبایل پیام‌رسان (payam-app.html) در محل دلخواه."""
        import os
        from .helpers import save_bytes as _save_bytes
        base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        src = os.path.join(base, 'payam-app.html')
        try:
            with open(src, 'rb') as f:
                data = f.read()
        except OSError:
            warn(self, 'فایل payam-app.html کنار برنامه پیدا نشد؛ از پوشه‌ی برنامه کپی کنید.')
            return
        _save_bytes(self, data, 'payam-app.html', 'HTML (*.html)')
        info(self, 'اپ موبایل ذخیره شد؛ فایل را به گوشی بفرستید و با مرورگر باز کنید.')
