"""طرح‌واره‌ی (schema) ماژول‌های جدید. هر ماژول فقط داده‌ی توصیفی است؛ رابط عمومی از روی آن ساخته می‌شود.

انواع فیلد: text, multi, date, time, int, money, pct, choice, link, bool
فیلد link به فهرست دیگری در db اشاره می‌کند (مثلاً H = اهالی، PR = املاک) و فقط شناسه ذخیره می‌شود.
"""


class F:
    def __init__(self, key, label, kind='text', choices=None, link=None, required=False, width='auto',
                 col=False, default='', ro=False, hint=''):
        self.key, self.label, self.kind = key, label, kind
        self.choices, self.link, self.required = choices or [], link, required
        self.width, self.col, self.default, self.ro, self.hint = width, col, default, ro, hint


class Sub:
    """جدول درون‌رکورد (مثلاً صورت‌وضعیت‌های یک پروژه)."""

    def __init__(self, key, label, fields, total=None):
        self.key, self.label, self.fields, self.total = key, label, fields, total


class Schema:
    def __init__(self, key, tab, title, singular, icon, fields, subs=(), search=(), status=None, number=None,
                 sort_date=None, roles=('dehyar', 'clerk'), group=None, attachments=True, referral=True):
        self.key, self.tab, self.title, self.singular, self.icon = key, tab, title, singular, icon
        self.fields, self.subs, self.search = list(fields), list(subs), list(search)
        self.status, self.number, self.sort_date = status, number, sort_date
        self.roles, self.group = roles, group
        self.attachments, self.referral = attachments, referral

    def field(self, key):
        return next((f for f in self.fields if f.key == key), None)

    def columns(self):
        return [f for f in self.fields if f.col]


# ----------------------------------------------------------------------------- گزینه‌ها
OWNERSHIP = ['شش‌دانگ', 'مشاع', 'وقفی', 'دولتی / عمومی', 'سایر']
USAGES = ['مسکونی', 'تجاری', 'کشاورزی / باغ', 'خدماتی / عمومی', 'صنعتی / کارگاهی', 'بایر', 'سایر']
PROPERTY_KINDS = ['زمین', 'خانه / ساختمان', 'مغازه', 'باغ', 'ملک عمومی (دهیاری)', 'سایر']
INCOME_CATS = ['کمک دولتی', 'عوارض ساخت‌وساز', 'سایر عوارض و درآمدهای محلی', 'مشارکت مردمی', 'درآمد اموال',
               'کمک بلاعوض سازمان‌ها', 'سایر درآمدها']
EXPENSE_CATS = ['حقوق و دستمزد', 'اداری و دفتری', 'عمرانی', 'فرهنگی و اجتماعی', 'تأسیسات و انرژی',
                'نگهداری اموال', 'حمل‌ونقل', 'سایر هزینه‌ها']
FN_KINDS = ['درآمد', 'هزینه']
# بخش ۹ سند الزامات: گزینه‌ی «شارژ تنخواه» از پنجره‌ی سند مالی حذف شد؛
# شارژ فقط با دکمه‌ی مستقل در بخش تنخواه انجام می‌شود و سند حسابداری‌اش خودکار ساخته می‌شود
# (سند خودکار همچنان با مقدار 'شارژ تنخواه (انتقال داخلی)' در داده ذخیره و نمایش داده می‌شود.)
# بخش ۹: انواع گردش تنخواه — خرید شخصی/بدهی/پرداخت بدهی برای گزارش کامل گردش
TX_KINDS = [('هزینه', 'expense'), ('خرید شخصی (از پول شخصی تنخواه‌گردان)', 'personal'),
            ('برگشت وجه به خزانه', 'return'), ('ثبت بدهی به اشخاص', 'debt'), ('پرداخت بدهی', 'debt_pay')]
# بخش ۱۰: سند جاری
JR_KINDS = ['خرید کالا', 'پرداخت قبض', 'سایر پرداخت‌ها']
JR_SOURCES = ['تنخواه', 'شخصی']
JR_PAY = ['پرداخت‌شده', 'پرداخت‌نشده']
# بخش ۱۱: بانک طرف‌های حساب
PARTY_ROLES = ['تنخواه‌گردان', 'فروشنده', 'پرداخت‌کننده شخصی', 'سایر']
# بخش ۱۴: انواع برنامه‌های سال آتی
PLAN_TYPES = ['پروژه عمرانی', 'خدماتی', 'فرهنگی', 'اجتماعی', 'سایر']
PLAN_ECO = ['عمرانی (تملک دارایی سرمایه‌ای)', 'تعهدات مالی (تملک دارایی مالی)']
PAY_METHODS = ['نقد', 'کارت / پوز', 'حواله / واریز', 'چک', 'سایر']
PJ_TYPES = ['راه و معابر', 'آب و فاضلاب', 'برق و روشنایی', 'ساختمانی', 'فضای سبز و پارک', 'بهسازی / ایمن‌سازی',
            'فرهنگی ـ ورزشی', 'سایر']
PJ_STATUS = ['در مرحله مطالعه', 'در انتظار شروع', 'در حال اجرا', 'متوقف', 'تحویل موقت', 'تحویل قطعی', 'لغو شده']
PJ_FINAL = ('تحویل قطعی', 'لغو شده')
FUND_SOURCES = ['اعتبار دولتی', 'دهیاری', 'مشارکت مردمی', 'خیرین', 'بخشداری / فرمانداری', 'سایر']
STATEMENT_STATUS = ['تهیه‌شده', 'تأیید ناظر', 'پرداخت‌شده', 'پرداخت جزئی']
CP_KINDS = ['درخواست', 'شکایت', 'پیشنهاد', 'گزارش مشکل']
CP_CATS = ['آب', 'برق', 'گاز', 'معابر و آسفالت', 'پسماند و نظافت', 'روشنایی', 'ساخت‌وساز', 'فرهنگی ـ اجتماعی', 'سایر']
CP_STATUS = ['ثبت شده', 'در حال بررسی', 'ارجاع شده', 'انجام شد', 'مختومه / رد']
CP_FINAL = ('انجام شد', 'مختومه / رد')
PRIORITIES = ['عادی', 'مهم', 'فوری']
CT_TYPES = ['پیمانکاری', 'خرید کالا / خدمات', 'اجاره', 'مشاوره / نظارت', 'مشارکت', 'سایر']
CT_STATUS = ['فعال', 'تعلیق', 'تمام‌شده', 'فسخ‌شده']
CT_FINAL = ('تمام‌شده', 'فسخ‌شده')
OB_STATUS = ['در انتظار', 'انجام شد', 'معوق']
ORG_KINDS = ['دستگاه اجرایی', 'سازمان / اداره', 'شرکت خدماتی', 'پیمانکار', 'شورا / نهاد محلی', 'سایر']
SALUTATIONS = ['', 'جناب آقای', 'سرکار خانم']
RESPECTS = ['محترم', 'معزز', 'گرامی', 'موقر', '']
EDU_LEVELS = ['زیر دیپلم', 'دیپلم', 'فوق دیپلم', 'لیسانس', 'فوق لیسانس', 'دکتری و بالاتر']
WORK_TYPES = ['تمام‌وقت', 'نیمه‌وقت']
CU_CATS = ['فرهنگی', 'ورزشی', 'اجتماعی', 'مذهبی', 'آموزشی', 'سایر']
CU_STATUS = ['برنامه‌ریزی‌شده', 'برگزار شد', 'لغو شد']
ECON_LEVELS = ['خیلی خوب', 'خوب', 'متوسط', 'ضعیف', 'خیلی ضعیف (نیازمند حمایت)']
HOUSING_KINDS = ['مالک', 'استیجاری', 'ملاک رایگان', 'سایر']
PAY_WAYS = ['نقدی', 'چک', 'حواله / واریز بانکی', 'کارت / پوز']
# نسخه ۸٫۱ (اصلاح FN-6): وضعیت «برگشتی» برای چک‌های برگشتی — هشدار دائم تا اصلاح
PAY_STATUS = ['پرداخت‌شده', 'در انتظار پرداخت', 'برگشتی']
MF_KINDS = ['مفاصاحساب عوارض ساخت‌وساز', 'تسویه‌حساب عمومی', 'سایر']
ASSET_KINDS = ['اموال و تجهیزات', 'تأسیسات']
ASSET_COND = ['سالم', 'نیازمند سرویس', 'نیازمند تعمیر', 'خراب', 'از رده خارج']
MAINT_KINDS = ['سرویس دوره‌ای', 'تعمیر', 'خرابی', 'بازرسی']
WF_STATUS = ['ارجاع شد', 'در حال انجام', 'انجام شد', 'برگشت داده شد']
WF_FINAL = ('انجام شد', 'برگشت داده شد')
TD_KINDS = ['جلسه', 'تماس', 'مراجعه / بازدید', 'پیگیری', 'یادآوری', 'سایر']
TD_STATUS = ['در انتظار', 'انجام شد', 'لغو شد', 'منقضی شد']
TD_FINAL = ('انجام شد', 'لغو شد', 'منقضی شد')
TD_REPEAT = ['', 'روزانه', 'هفتگی', 'ماهانه', 'سالانه']
# بخش ۳ سند الزامات: انواع مرجع ارجاع — سه مورد تازه + نگاشت به بانک مربوطه
REF_KINDS = ['نامه', 'پرونده پروانه', 'ملک', 'پروژه', 'قرارداد', 'درخواست / شکایت', 'اقدام', 'سند مالی', 'جلسه شورا', 'فرد (اهالی)', 'سایر']
# نگاشت نوع مرجع ← کلید فهرست داده (ارتباط با شناسه‌ی یکتای رکورد)
REF_SRC = {'نامه': 'L', 'پرونده پروانه': 'P', 'ملک': 'PR', 'پروژه': 'PJ', 'قرارداد': 'CT',
           'درخواست / شکایت': 'CP', 'اقدام': 'DL', 'سند مالی': 'FN', 'جلسه شورا': 'S', 'فرد (اهالی)': 'H'}

# ----------------------------------------------------------------------------- ماژول‌ها
PROPERTIES = Schema('PR', 'properties', 'بانک املاک', 'ملک', 'home', [
    F('code', 'شناسه ملک', col=True, ro=True),
    F('kind', 'نوع ملک', 'choice', PROPERTY_KINDS, col=True),
    F('neighborhood', 'محله', col=True),
    F('street', 'خیابان'), F('alley', 'کوچه'),
    F('plak', 'پلاک ساختمانی', col=True), F('reg_plak', 'پلاک ثبتی', col=True),
    F('postal', 'کد پستی'),
    F('area', 'مساحت زمین (مترمربع)', 'int', col=True), F('built_area', 'زیربنا (مترمربع)', 'int'),
    F('usage', 'کاربری', 'choice', USAGES, col=True), F('ownership', 'نوع مالکیت', 'choice', OWNERSHIP),
    F('address', 'نشانی کامل', 'multi'),
    F('x1', 'X نقطه ۱'), F('y1', 'Y نقطه ۱'), F('x2', 'X نقطه ۲'), F('y2', 'Y نقطه ۲'),
    F('x3', 'X نقطه ۳'), F('y3', 'Y نقطه ۳'), F('x4', 'X نقطه ۴'), F('y4', 'Y نقطه ۴'),
    F('xp', 'X نقطه موقعیت ملک'), F('yp', 'Y نقطه موقعیت ملک'),
    F('notes', 'توضیحات', 'multi'),
], subs=[Sub('owners', 'مالکان', [F('resident', 'مالک (از بانک اهالی)', 'link', link='H', required=True),
                                 F('share', 'سهم / دانگ'), F('note', 'توضیحات')])],
    search=['code', 'neighborhood', 'street', 'alley', 'plak', 'reg_plak', 'postal', 'address', 'notes'],
    number=('pr', 'م-'))

FINANCE = Schema('FN', 'finance', 'امور مالی', 'سند مالی', 'card', [
    F('no', 'شماره', col=True, ro=True),
    F('date', 'تاریخ', 'date', col=True, required=True),
    F('kind', 'نوع', 'choice', FN_KINDS, col=True, required=True, default=FN_KINDS[1]),
    # ماده ۹ اصلاحات ۸٫۰: سرفصل سند مالی از درخت بودجه انتخاب می‌شود (در module_page با BudgetPicker ساخته می‌شود)
    F('category', 'سرفصل بودجه (درخت کل به جز یا کد تفضیلی)', 'choice', INCOME_CATS + EXPENSE_CATS, col=True),
    F('party', 'طرف حساب', col=True),
    F('amount', 'مبلغ (ریال)', 'money', col=True, required=True),
    F('doc_no', 'شماره سند / فیش'), F('method', 'روش پرداخت', 'choice', PAY_METHODS),
    F('project', 'پروژه مرتبط', 'link', link='PJ'), F('contract', 'قرارداد مرتبط', 'link', link='CT'),
    F('desc', 'شرح', 'multi'),
], search=['no', 'party', 'doc_no', 'desc', 'category'], number=('fn', 'ح-'), sort_date='date', roles=('dehyar', 'clerk'))

PROJECTS = Schema('PJ', 'projects', 'پروژه‌های عمرانی', 'پروژه', 'tool', [
    F('no', 'شماره', col=True, ro=True),
    F('title', 'عنوان پروژه', col=True, required=True, width=330),
    F('type', 'نوع پروژه', 'choice', PJ_TYPES, col=True),
    F('location', 'محل اجرا'),
    F('contractor_org', 'پیمانکار (از بانک دستگاه‌ها)', 'link', link='OR'), F('contractor', 'پیمانکار (نام دستی)', col=True),
    F('supervisor', 'ناظر / مسئول پیگیری'),
    F('status', 'وضعیت', 'choice', PJ_STATUS, col=True, default=PJ_STATUS[1]),
    F('credit', 'اعتبار مصوب (ریال)', 'money'), F('amount', 'مبلغ قرارداد / برآورد (ریال)', 'money', col=True),
    F('start', 'تاریخ شروع', 'date'), F('end_plan', 'پایان طبق برنامه', 'date', col=True), F('end_actual', 'پایان واقعی', 'date'),
    F('notes', 'توضیحات', 'multi'),
], subs=[
    # بخش ۷ سند الزامات: منبع تأمین اعتبار و صورت‌وضعیت‌ها به سرفصل‌های بودجه مرتبط می‌شوند
    Sub('funding', 'منابع تأمین اعتبار', [F('source', 'منبع', 'choice', FUND_SOURCES), F('amount', 'مبلغ (ریال)', 'money'),
                                          F('received', 'دریافت‌شده (ریال)', 'money'),
                                          F('budget', 'سرفصل بودجه مرتبط', 'choice', []), F('note', 'توضیحات')], total='amount'),
    Sub('statements', 'صورت‌وضعیت‌ها', [F('no', 'شماره'), F('date', 'تاریخ', 'date'), F('amount', 'مبلغ (ریال)', 'money'),
                                        F('paid', 'پرداخت‌شده (ریال)', 'money'), F('pay_date', 'تاریخ پرداخت', 'date'),
                                        F('budget', 'سرفصل بودجه مرتبط', 'choice', []),
                                        F('status', 'وضعیت', 'choice', STATEMENT_STATUS)], total='paid'),
    Sub('progress', 'گزارش پیشرفت', [F('date', 'تاریخ', 'date'), F('physical', 'پیشرفت فیزیکی (درصد)', 'pct'),
                                     F('note', 'شرح مرحله اجرا', 'multi')]),
], search=['no', 'title', 'location', 'contractor', 'supervisor', 'notes'], status='status', number=('pj', 'ع-'), sort_date='start')

COMPLAINTS = Schema('CP', 'complaints', 'درخواست‌ها و شکایات', 'درخواست / شکایت', 'clipboard', [
    F('no', 'شماره', col=True, ro=True),
    F('date', 'تاریخ ثبت', 'date', col=True, required=True),
    F('kind', 'نوع', 'choice', CP_KINDS, col=True),
    F('subject', 'موضوع', col=True, required=True, width=330),
    F('category', 'دسته', 'choice', CP_CATS),
    F('applicant', 'متقاضی (از بانک اهالی)', 'link', link='H'), F('applicant_name', 'نام متقاضی (دستی)', col=True),
    F('phone', 'تلفن تماس'), F('property', 'ملک مرتبط', 'link', link='PR'),
    F('assignee', 'مسئول پیگیری', col=True), F('priority', 'اولویت', 'choice', PRIORITIES, default='عادی'),
    F('status', 'وضعیت', 'choice', CP_STATUS, col=True, default=CP_STATUS[0]),
    F('due', 'مهلت رسیدگی', 'date', col=True),
    F('desc', 'شرح', 'multi'), F('result', 'نتیجه اقدامات', 'multi'),
], subs=[Sub('actions', 'اقدامات و پیگیری‌ها', [F('date', 'تاریخ', 'date'), F('text', 'اقدام', 'multi'), F('by', 'اقدام‌کننده')])],
    search=['no', 'subject', 'applicant_name', 'assignee', 'desc', 'result', 'phone'], status='status',
    number=('cp', 'ش-'), sort_date='date')

CONTRACTS = Schema('CT', 'contracts', 'قراردادها و تعهدات', 'قرارداد', 'file', [
    F('no', 'شماره', col=True, ro=True),
    F('title', 'موضوع قرارداد', col=True, required=True, width=330),
    F('type', 'نوع', 'choice', CT_TYPES, col=True),
    F('party_org', 'طرف قرارداد (از بانک دستگاه‌ها)', 'link', link='OR'), F('party', 'طرف قرارداد (نام دستی)', col=True),
    F('amount', 'مبلغ (ریال)', 'money', col=True),
    F('date', 'تاریخ عقد', 'date'), F('start', 'تاریخ شروع', 'date'),
    F('end', 'تاریخ پایان', 'date', col=True), F('duration', 'مدت (ماه)', 'int'),
    F('status', 'وضعیت', 'choice', CT_STATUS, col=True, default=CT_STATUS[0]),
    F('alert_days', 'هشدار پیش از پایان (روز)', 'int', default='30'),
    F('project', 'پروژه مرتبط', 'link', link='PJ'), F('property', 'ملک مرتبط', 'link', link='PR'),
    F('summary', 'خلاصه مفاد', 'multi'),
], subs=[
    Sub('obligations', 'تعهدات', [F('text', 'شرح تعهد', 'multi'), F('who', 'متعهد', 'choice', ['دهیاری', 'طرف قرارداد']),
                                  F('due', 'سررسید', 'date'), F('status', 'وضعیت', 'choice', OB_STATUS)]),
    Sub('amendments', 'الحاقیه‌ها و تغییرات', [F('no', 'شماره'), F('date', 'تاریخ', 'date'), F('text', 'شرح تغییر', 'multi'),
                                              F('delta', 'تغییر مبلغ (ریال؛ منفی = کاهش)', 'money'), F('new_end', 'پایان جدید', 'date')]),
], search=['no', 'title', 'party', 'summary'], status='status', number=('ct', 'ق-'), sort_date='date', roles=('dehyar', 'clerk'))

ORGS = Schema('OR', 'orgs', 'بانک دستگاه‌ها', 'دستگاه / سازمان', 'briefcase', [
    F('name', 'نام دستگاه / سازمان', col=True, required=True, width=330),
    F('kind', 'نوع', 'choice', ORG_KINDS, col=True),
    F('parent', 'تابع / زیرمجموعه', 'link', link='OR'),
    F('title', 'عنوان مخاطب سازمانی', hint='مثلاً: ریاست محترم بخشداری مرکزی', width=330),
    F('phone', 'تلفن', col=True), F('fax', 'نمابر'), F('email', 'پست الکترونیک'),
    F('address', 'نشانی', 'multi'), F('notes', 'توضیحات', 'multi'),
], subs=[Sub('contacts', 'واحدها و مسئولان', [
    F('name', 'نام و نام خانوادگی', required=True), F('salutation', 'خطاب', 'choice', SALUTATIONS),
    F('position', 'سمت'), F('respect', 'احترام (بعد از سمت)', 'choice', RESPECTS, default='محترم'),
    F('unit', 'واحد'), F('phone', 'تلفن'), F('mobile', 'همراه'), F('email', 'پست الکترونیک'),
    F('active', 'در سمت', 'bool', default='1')])],
    search=['name', 'title', 'phone', 'address', 'notes'], number=None, attachments=False, referral=False)

CULTURAL = Schema('CU', 'cultural', 'امور فرهنگی و اجتماعی', 'برنامه', 'calendar', [
    F('no', 'شماره', col=True, ro=True),
    F('title', 'عنوان برنامه / مناسبت', col=True, required=True, width=330),
    F('category', 'دسته', 'choice', CU_CATS, col=True),
    F('date', 'تاریخ', 'date', col=True), F('time', 'ساعت', 'time'), F('place', 'محل برگزاری', col=True),
    F('organizer', 'برگزارکننده / مسئول'),
    F('status', 'وضعیت', 'choice', CU_STATUS, col=True, default=CU_STATUS[0]),
    F('desc', 'شرح برنامه', 'multi'), F('report', 'گزارش برگزاری و نتیجه', 'multi'),
], subs=[
    Sub('participants', 'مشارکت‌کنندگان', [F('resident', 'از بانک اهالی', 'link', link='H'), F('name', 'نام (دستی)'), F('role', 'نقش')]),
    Sub('expenses', 'هزینه‌ها', [F('item', 'شرح هزینه'), F('amount', 'مبلغ (ریال)', 'money'), F('doc', 'شماره سند')], total='amount'),
], search=['no', 'title', 'place', 'organizer', 'desc', 'report'], status='status', number=('cu', 'ف-'), sort_date='date')

ASSETS = Schema('A', 'assets', 'اموال و تأسیسات', 'مال', 'box', [
    F('code', 'کد اموال', col=True), F('name', 'نام مال / تأسیسات', col=True, required=True, width=300),
    F('asset_kind', 'نوع', 'choice', ASSET_KINDS, col=True, default=ASSET_KINDS[0]),
    F('category', 'گروه'), F('location', 'محل استقرار', col=True), F('custodian', 'مسئول نگهداری', col=True),
    F('serial', 'شماره سریال / شناسنامه فنی'),
    F('purchase_date', 'تاریخ خرید / نصب', 'date'), F('purchase_price', 'ارزش / قیمت خرید (ریال)', 'money'),
    F('tech_status', 'وضعیت فنی', 'choice', ASSET_COND, col=True, default=ASSET_COND[0]),
    F('service_days', 'فاصله سرویس دوره‌ای (روز)', 'int'),
    F('condition', 'وضعیت فعلی (توضیح)'), F('notes', 'توضیحات', 'multi'),
], subs=[Sub('maint', 'تعمیرات و سرویس‌ها', [
    F('date', 'تاریخ', 'date'), F('kind', 'نوع', 'choice', MAINT_KINDS), F('text', 'شرح', 'multi'),
    F('cost', 'هزینه (ریال)', 'money'), F('by', 'انجام‌دهنده'), F('next_due', 'سررسید بعدی', 'date')], total='cost')],
    search=['code', 'name', 'category', 'location', 'custodian', 'serial', 'notes'], status='tech_status',
    number=None, sort_date=None, referral=True)

REFERRALS = Schema('WF', 'referrals', 'ارجاعات و پیگیری', 'ارجاع', 'refresh', [
    F('no', 'شماره', col=True, ro=True),
    F('date', 'تاریخ ارجاع', 'date', col=True, required=True),
    F('subject', 'موضوع', col=True, required=True, width=330),
    F('ref_kind', 'مربوط به', 'choice', REF_KINDS, col=True),
    # بخش ۳ سند الزامات: اطلاعات مرتبط وابسته به نوع مرجع است و با شناسه‌ی یکتای رکورد پیوند می‌خورد
    F('ref_id', 'اطلاعات مرتبط (انتخاب از بانک مربوطه)', 'choice', [], hint='بر اساس «مربوط به» فهرست رکوردهای همان بانک نمایش داده می‌شود'),
    F('ref_title', 'عنوان مورد مرتبط', col=True, hint='با انتخاب از کادر بالا خودکار پر می‌شود؛ یا دستی بنویسید'),
    F('from_', 'ارجاع‌دهنده', col=True), F('to', 'ارجاع‌گیرنده / مسئول', col=True, required=True),
    F('due', 'مهلت', 'date', col=True),
    F('status', 'وضعیت', 'choice', WF_STATUS, col=True, default=WF_STATUS[0]),
    F('instruction', 'دستور / توضیح', 'multi'), F('result', 'نتیجه', 'multi'),
], search=['no', 'subject', 'ref_title', 'from_', 'to', 'instruction', 'result'], status='status',
    number=('wf', 'ا-'), sort_date='date', attachments=True, referral=False)

TODO = Schema('TD', 'todo', 'برنامه‌ها و یادآورها', 'برنامه', 'calendar', [
    F('date', 'تاریخ', 'date', col=True, required=True),
    F('time', 'ساعت', 'time', col=True),
    F('kind', 'نوع', 'choice', TD_KINDS, col=True, default=TD_KINDS[0]),
    F('title', 'عنوان (مثلاً جلسه با بخشدار / تماس با آب منطقه‌ای)', col=True, required=True, width=380),
    F('place', 'محل یا طرف تماس', col=True),
    F('org', 'دستگاه مرتبط (اختیاری)', 'link', link='OR'), F('person', 'فرد مرتبط (اختیاری)', 'link', link='H'),
    F('priority', 'اولویت', 'choice', PRIORITIES, default='عادی'),
    F('remind_days', 'یادآوری از چند روز قبل', 'int', default='1'),
    F('repeat', 'تکرار', 'choice', TD_REPEAT),
    F('status', 'وضعیت', 'choice', TD_STATUS, col=True, default=TD_STATUS[0]),
    F('executor_phone', 'شماره همراه مجری (برای پیامک یادآور)'),
    F('sms', 'ارسال پیامک یادآور به مجری', 'bool'),
    F('notes', 'توضیحات', 'multi'),
], search=['title', 'place', 'notes', 'kind'], status='status', sort_date='date', attachments=True, referral=False)

PS_POSITIONS = ['دهیار', 'متصدی امور دفتری', 'راننده', 'کارگر خدمات', 'نگهبان', 'مسئول فنی', 'آتش‌نشان', 'سایر']
PS_EMP = ['رسمی / ابلاغی', 'قراردادی', 'روزمزد', 'حق‌الزحمه‌ای']
PY_STATUS = ['پیش‌نویس', 'تأییدشده', 'پرداخت‌شده']
ADJ_KINDS = ['تشویقی', 'تنبیهی']
# بخش ۱۲ سند الزامات: «تأخیر» وضعیت مستقل کاربرگ روزانه است (حاضر با تأخیر + مدت تأخیر)
AT_STATUS = ['حاضر', 'تأخیر', 'مرخصی استحقاقی', 'مرخصی استعلاجی', 'مرخصی بدون حقوق', 'ماموریت', 'غیبت غیرموجه']

PERSONNEL = Schema('PS', 'personnel', 'پرسنل دهیاری', 'پرسنل', 'users', [
    F('resident', 'گام اول — انتخاب از بانک اهالی (بهترین روش)', 'link', link='H', width=330, col=False,
      hint='اگر فرد در بانک اهالی هست، همین‌جا جستجو و انتخاب کنید تا نام، نام خانوادگی، کد ملی و همراه خودکار پر شود'),
    F('code', 'کد پرسنلی', col=True, ro=True),
    F('name', 'نام', col=True, required=True), F('family', 'نام خانوادگی', col=True, required=True),
    F('nid', 'کد ملی'), F('phone', 'شماره همراه', col=True),
    F('position', 'سمت', 'choice', PS_POSITIONS, col=True), F('emp', 'نوع استخدام', 'choice', PS_EMP, col=True),
    F('work_type', 'نوع همکاری', 'choice', WORK_TYPES, col=True, default=WORK_TYPES[0]),
    F('education', 'آخرین مدرک تحصیلی', 'choice', EDU_LEVELS, col=True),
    F('hire_date', 'تاریخ شروع به کار', 'date'), F('end_date', 'تاریخ پایان همکاری', 'date'),
    F('active', 'در حال خدمت', 'bool', default='1'),
    # نسخه ۷٫۸ (ماده ۲۳): «حقوق پایه ماهانه» از فرم پرسنل حذف شد؛ حقوق پایه هر فرد از حداقل مزد
    # ماهانه‌ی همان سال (تنظیمات ← حقوق) یا مزایای ثابت فیش محاسبه می‌شود؛ مقدار قدیمی داده‌ها محفوظ است.
    F('married', 'متأهل (مشمول حق تأهل و عائله‌مندی)', 'bool'), F('children', 'تعداد فرزند', 'int'),
    F('seniority_bases', 'پایه سنوات‌های دریافت‌شده (خالی = خودکار)', 'int'),
    # نسخه ۸٫۱ (دستورالعمل ۱۴۰۵): حق مسئولیت نیروی مالی/فنی + نیروی مشترک چند دهیاری
    F('tech_fin', 'نیروی مالی / فنی (حق مسئولیت ۲۰٪ — تبصره ۱ ماده ۲)', 'bool'),
    F('extra_dehyaris', 'تعداد دهیاری‌های دیگر تحت مسئولیت (نیروی مشترک — سقف اضافه‌کاری ماده ۱۰)', 'int'),
    F('insured', 'مشمول بیمه', 'bool', default='1'), F('insurance_no', 'شماره بیمه'),
    F('bank_name', 'نام بانک (برای واریز حقوق)'), F('account', 'شماره حساب / شبا (برای واریز)'),
    F('notes', 'توضیحات', 'multi'),
], subs=[Sub('training', 'گواهینامه‌های آموزشی', [
    F('title', 'عنوان دوره', required=True), F('place', 'محل برگزاری'), F('org', 'سازمان صادرکننده'),
    F('date', 'تاریخ', 'date'), F('score', 'نمره'), F('hours', 'ساعت', 'int')]),
    # نسخه ۸٫۱: ارزیابی سالانه عملکرد (ماده ۸ دستورالعمل ۱۴۰۵) — پاداش برترین‌ها با حقوق اسفند
    Sub('evals', 'ارزیابی سالانه عملکرد (ماده ۸)', [
        F('year', 'سال (مثل ۱۴۰۵)', 'int', required=True), F('score', 'نمره ارزیابی (۰ تا ۱۰۰)', 'int'),
        F('top', 'جزو برترین‌های استان (٪۱۰ برتر — پاداش پایان سال)', 'bool'), F('note', 'توضیح', 'multi')]),
    # ماده ۱۴ اصلاحات ۸٫۰: مرخصی و ماموریت پرسنل با فرم‌های رسمی قابل چاپ (lm_forms)
    Sub('leaves', 'مرخصی‌ها (فرم رسمی قابل چاپ)', [
        F('type', 'نوع مرخصی', 'choice', ('استحقاقی', 'استعلاجی', 'بدون حقوق'), required=True),
        F('from', 'از تاریخ', 'date', required=True), F('to', 'تا تاریخ', 'date', required=True),
        F('days', 'مدت (روز — خالی = خودکار)', 'int'),
        # نسخه ۸٫۲ (مورد ۹): مرخصی ساعتی — ساعت‌ها به معادل روز تبدیل و در مانده مرخصی و فیش لحاظ می‌شود
        F('hours', 'ساعت مرخصی (فقط مرخصی ساعتی — خالی = روزانه)', 'text', hint='مثل ۳٫۵'),
        F('from_time', 'از ساعت (مرخصی ساعتی)', 'time'), F('to_time', 'تا ساعت (مرخصی ساعتی)', 'time'),
        F('docs', 'مدارک پیوست مرخصی استعلاجی'),
        F('council_ok', 'موافقت شورا (برای دهیار)', 'choice', ('موافقت می‌شود', 'موافقت نمی‌شود')),
        F('bakhdar_ok', 'تایید بخشدار (برای دهیار)', 'choice', ('تایید می‌شود', 'تایید نمی‌شود')),
        F('note', 'توضیح', 'multi')]),
    Sub('missions', 'ماموریت‌ها (فرم رسمی قابل چاپ)', [
        F('request', 'نوع درخواست', 'choice', ('صدور حکم ماموریت', 'تمدید ماموریت'), required=True),
        F('mkind', 'نوع ماموریت', 'choice', ('انفرادی', 'گروهی')),
        F('subject', 'موضوع ماموریت', required=True), F('place', 'محل ماموریت'),
        F('from', 'از تاریخ', 'date', required=True), F('to', 'تا تاریخ', 'date', required=True),
        F('days', 'مدت (روز — خالی = خودکار)', 'int'),
        F('accom', 'محل اقامت', 'choice', ('تامین شده است', 'تامین نشده است')),
        F('vehicle', 'وسایل رفت و برگشت'),
        F('council_ok', 'موافقت شورا (برای دهیار)', 'choice', ('موافقت می‌شود', 'موافقت نمی‌شود')),
        F('bakhdar_ok', 'تایید بخشدار (برای دهیار)', 'choice', ('تایید می‌شود', 'تایید نمی‌شود')),
        F('note', 'توضیح', 'multi')])],
    search=['code', 'name', 'family', 'nid', 'phone', 'position', 'notes'], number=('ps', 'پ-'), roles=('dehyar', 'clerk'),
    referral=False)

PAYROLL = Schema('PY', 'payroll', 'حقوق و دستمزد', 'فیش حقوق', 'wallet', [
    F('no', 'شماره', col=True, ro=True),
    F('month', 'ماه حقوق', col=True, required=True, hint='۱۴۰۵/۰۸ — ماه را از کادر بالای صفحه با نام ماه انتخاب کنید'),
    F('work_days', 'روزهای کارکرد ماه (خودکار؛ پاره‌وقت طبق جدول ماده ۱۷)', 'int',
      hint='شش‌ماهه اول ۳۱، شش‌ماهه دوم ۳۰؛ اسفند سال کبیسه ۳۰ و سال معمولی ۲۹ — پاره‌وقت: ۱۷ تا ۲۷ روز بر اساس جمعیت روستا — حداقل مزد ماهانه = حداقل روزانه × این عدد'),
    F('person', 'پرسنل', 'link', link='PS', col=True, required=True),
    F('unpaid_days', 'روز مرخصی بدون حقوق', 'int'), F('absence_days', 'روز غیبت غیرموجه', 'int'),
    F('late_minutes', 'مجموع تأخیر (دقیقه)', 'int'),
    F('overtime_hours', 'اضافه‌کاری (ساعت — سقف جمعیتی ماده ۱۰ خودکار اعمال می‌شود)', 'int'),
    # نسخه ۸٫۱ (دستورالعمل ۱۴۰۵): پاداش‌های سالانه دهیار — ماده ۸
    F('omran_amount', 'اعتبار عمرانی هزینه‌شده در سال (ریال — فوق‌العاده عمران ماده ۸؛ در فیش اسفند)', 'money'),
    F('revenue_income', 'درآمد خالص سال اول طرح درآمدزا (ریال — پاداش ماده ۸؛ یک بار)', 'money'),
    F('loan_installment', 'قسط وام / مساعده (ریال)', 'money'), F('other_deduction', 'سایر کسورات (ریال)', 'money'),
    F('gross', 'جمع حقوق و مزایا (محاسبه‌شده)', 'money', col=True, ro=True),
    F('deductions', 'جمع کسورات (محاسبه‌شده)', 'money', ro=True),
    F('net', 'خالص پرداختی (محاسبه‌شده)', 'money', col=True, ro=True),
    F('status', 'وضعیت', 'choice', PY_STATUS, col=True, default=PY_STATUS[0]),
    F('notes', 'توضیحات', 'multi'),
], subs=[Sub('adjust', 'تشویقی‌ها و تنبیهی‌ها', [F('date', 'تاریخ', 'date'), F('kind', 'نوع', 'choice', ADJ_KINDS, required=True),
                                                 F('reason', 'علت / شرح', 'multi'), F('amount', 'مبلغ (ریال)', 'money', required=True)],
                  total='amount')],
    search=['no', 'month', 'notes'], status='status', number=('py', 'حق-'), roles=('dehyar', 'clerk'), referral=False)

# نسخه ۸٫۱ — پرسنل ۲٫۰: حضور و غیاب روزانه؛ به فیش حقوقی و مانده مرخصی وصل می‌شود (اصلاح PY-5)
# نسخه ۸٫۲ (بازخورد ۱۳): هسته بحران و آتش‌نشانی — دو مجموعه: اعضا (CF) و حوادث (FI)
CRISIS_MEMBER = Schema('CF', 'crisis', 'اعضای هسته بحران', 'عضو هسته بحران', 'shield', [
    F('name', 'نام', col=True, required=True), F('family', 'نام خانوادگی', col=True, required=True),
    F('nid', 'کد ملی'), F('phone', 'شماره تماس', col=True, required=True),
    F('role', 'نقش در هسته', 'choice', ('فرمانده هسته بحران', 'معاون/جانشین', 'رابط امداد و نجات',
      'اطلاع‌رسانی و ارتباطات', 'تأمین و لجستیک', 'امدادگر جوانان/پزشکی', 'عضو'), col=True, required=True),
    F('org', 'سازمان / دستگاه', 'link', link='OR'), F('org_text', 'نام دستی سازمان', col=True),
    F('skill', 'تخصص / گواهی امدادی'), F('ready', 'آماده به خدمت در شرایط بحران', 'bool', default='1', col=True),
    F('notes', 'توضیحات', 'multi'),
], search=['name', 'family', 'nid', 'phone', 'skill'], roles=('dehyar', 'clerk'), attachments=False, referral=False)

FIRE_INCIDENT = Schema('FI', 'crisis', 'حوادث و آتش‌نشانی', 'گزارش حادثه', 'clipboard', [
    F('date', 'تاریخ وقوع', 'date', col=True, required=True), F('time', 'ساعت وقوع', 'time', col=True),
    F('kind', 'نوع حادثه', 'choice', ('آتش‌سوزی مسکونی', 'آتش‌سوزی مزرعه/باغ', 'آتش‌سوزی خودرو', 'آتش‌سوزی انبار/تجاری',
      'آتش‌سوزی علفزار/زباله', 'تصادف و عملیات رهاسازی', 'سیل و طغیان آب', 'سایر حوادث'), col=True, required=True),
    F('place', 'محل حادثه / نشانی', col=True, required=True, width=330),
    F('reporter', 'گزارش‌دهنده', col=True), F('reporter_phone', 'تماس گزارش‌دهنده'),
    F('units', 'تعداد نیروهای اعزامی', 'int', col=True), F('vehicles', 'تجهیزات و خودروهای اعزامی'),
    F('arrival_time', 'ساعت رسیدن نیرو', 'time'),
    F('damage', 'خسارت تقریبی (ریال)', 'money', col=True), F('injured', 'تعداد مصدوم', 'int'),
    F('deaths', 'تعداد جان‌باخته', 'int'), F('cause', 'علت احتمالی حادثه'),
    F('action', 'شرح حادثه و اقدامات انجام‌شده', 'multi'),
    F('status', 'وضعیت', 'choice', ('در حال رسیدگی', 'ختم حادثه', 'ارجاع به دستگاه دیگر'), col=True, default='ختم حادثه'),
    F('ref_org', 'دستگاه مرجع (آتش‌نشانی/بخشداری و ...)'),
], subs=[Sub('losses', 'خسارت‌وردگان / متضرران', [
    F('owner', 'نام متضرر', required=True), F('desc', 'شرح خسارت'), F('est', 'برآورد خسارت (ریال)', 'money')])],
    search=['place', 'reporter', 'cause', 'action'], sort_date='date', roles=('dehyar', 'clerk'), referral=False)

ATTENDANCE = Schema('AT', 'attendance', 'حضور و غیاب', 'کارت حضور', 'clipboard', [
    F('date', 'تاریخ', 'date', col=True, required=True),
    F('person', 'پرسنل', 'link', link='PS', col=True, required=True),
    F('status', 'وضعیت روز', 'choice', AT_STATUS, col=True, required=True, default='حاضر'),
    F('in_time', 'ساعت ورود', 'time'), F('out_time', 'ساعت خروج', 'time'),
    F('late_minutes', 'تأخیر (دقیقه)', 'int', col=True),
    F('overtime_hours', 'اضافه‌کاری (ساعت)', 'int', col=True),
    F('notes', 'توضیحات', 'multi'),
], search=['date', 'notes'], sort_date='date', roles=('dehyar', 'clerk'), attachments=False, referral=False)

DAILY_LOG = Schema('DL', 'dailylog', 'اقدامات روزانه و پیگیری‌ها', 'اقدام روزانه', 'clipboard', [
    # بخش ۱ سند الزامات — ترتیب پنجره‌ی «اقدام جدید»: نوع → شرح → اقدام‌کننده → دستگاه → فرد → نتیجه →
    # پیگیری بعدی → تاریخ/ساعت → توضیحات (بازخورد: تاریخ به‌صورت پیش‌فرض «امروز» پر می‌شود و فقط دکمه‌ی «روز قبل» دارد)
    F('cat', 'نوع اقدام', 'choice', ['خدماتی', 'اداری و سایر'], col=True, default='اداری و سایر'),
    F('kind', 'نوع اقدام (دسته‌بندی)', 'choice', [], col=True),
    F('title', 'شرح اقدام', col=True, required=True, width=380),
    F('actor_kind', 'اقدام‌کننده', 'choice', ['دهیار', 'پرسنل', 'عضو شورا'], col=True, default='دهیار'),
    F('actor_person', 'پرسنل اقدام‌کننده (از بانک پرسنل)', 'link', link='PS'),
    F('actor_member', 'عضو شورا اقدام‌کننده', 'choice', []),
    F('org', 'دستگاه مرتبط (از بانک دستگاه‌ها)', 'link', link='OR', col=True),
    F('org_text', 'دستگاه/طرف مرتبط (نام دستی)', col=True),
    F('person', 'فرد مرتبط (از بانک اهالی)', 'link', link='H'),
    F('result', 'نتیجه اقدام', 'choice', ['انجام شد', 'در دست اقدام', 'نیازمند پیگیری', 'انجام نشد', 'لغو شد'],
      col=True, default='در دست اقدام'),
    F('result_desc', 'شرح نتیجه', 'multi'),
    F('follow', 'نیاز به پیگیری بعدی', 'bool'),
    F('follow_date', 'تاریخ پیگیری', 'date', col=True), F('follow_time', 'ساعت پیگیری', 'time'),
    F('date', 'تاریخ', 'date', col=True, required=True), F('time', 'ساعت', 'time', col=True),
    F('notes', 'توضیحات', 'multi'),
], subs=[Sub('steps', 'اقدامات جزئی (شرح، مسئول، تاریخ، نتیجه)', [F('date', 'تاریخ', 'date'), F('text', 'شرح', 'multi'),
                                                                 F('by', 'مسئول'),
                                                                 F('result', 'نتیجه', 'choice', ['انجام شد', 'در دست اقدام', 'نیازمند پیگیری', 'انجام نشد', 'لغو شد'])])],
    search=['title', 'org_text', 'result_desc', 'notes'], sort_date='date', attachments=True, referral=False)

HOUSEHOLDS = Schema('HH', 'households', 'خانوارها', 'خانوار', 'home', [
    F('no', 'شماره خانوار', col=True, required=True, width=150),
    F('head', 'سرپرست خانوار (از بانک اهالی)', 'link', link='H', col=True, required=True),
    F('econ', 'وضعیت اقتصادی خانوار', 'choice', ECON_LEVELS, col=True, default=ECON_LEVELS[2]),
    F('income', 'درآمد تقریبی ماهانه (ریال)', 'money', col=True),
    F('housing_kind', 'وضعیت مسکن', 'choice', HOUSING_KINDS),
    F('members', 'تعداد اعضا', 'int', col=True),
    F('support', 'نیازمند حمایت دهیاری', 'bool', col=True),
    F('address', 'نشانی', 'multi'), F('notes', 'توضیحات', 'multi'),
], subs=[Sub('members_tbl', 'اعضای خانوار', [F('resident', 'از بانک اهالی', 'link', link='H'), F('name', 'نام (دستی)'),
                                              F('relation', 'نسبت'), F('job', 'شغل / اشتغال')])],
    search=['no', 'address', 'notes'], sort_date=None, attachments=True, referral=False)


# -------------------------------------------------------------------------- بانک طرف‌های حساب (بخش ۱۱ سند الزامات)
PARTIES = Schema('PT', 'parties', 'بانک طرف‌های حساب دهیاری', 'طرف حساب', 'card', [
    # بازخورد: در پنجره‌ی تعریف طرف‌حساب (و هر فرم تعریفی که فیلد انتخاب از بانک دارد) اولین فیلد
    # باید «انتخاب از بانک اطلاعات» باشد؛ سپس بقیه‌ی مشخصات دستی
    F('resident', 'انتخاب از بانک اهالی (نام، کد ملی خودکار پر می‌شود)', 'link', link='H'),
    F('name', 'نام و نام خانوادگی', col=True, required=True, width=240),
    F('nid', 'شماره ملی', col=True),
    F('shop', 'نام فروشگاه', col=True),
    F('phone', 'شماره تماس', col=True),
    F('role', 'نقش', 'choice', PARTY_ROLES, col=True, hint='تنخواه‌گردان، فروشنده، پرداخت‌کننده شخصی یا سایر'),
    F('roles_extra', 'نقش‌های دیگر (با ویرگول)', col=True),
    F('note', 'توضیحات', 'multi'),
], subs=[Sub('accs', 'حساب‌های بانکی (چند حساب برای هر شخص + حساب پیش‌فرض)', [
    F('bank', 'نام بانک'), F('acc', 'شماره حساب'), F('iban', 'شماره شبا'),
    F('default', 'حساب پیش‌فرض', 'bool')])],
    search=['name', 'nid', 'shop', 'phone', 'note'], number=('pt', 'ط-'), roles=('dehyar', 'clerk'), referral=False)


# -------------------------------------------------------------------------- سند جاری (بخش ۱۰ سند الزامات)
JOURNAL = Schema('J', 'journal', 'تهیه سند جاری', 'سند جاری', 'card', [
    F('no', 'شماره سند', col=True, ro=True),
    F('date', 'تاریخ', 'date', col=True, required=True),
    F('kind', 'نوع عملیات', 'choice', JR_KINDS, col=True, default=JR_KINDS[0]),
    F('amount', 'مبلغ (ریال)', 'money', col=True, required=True),
    F('desc', 'شرح', 'multi', col=True),
    F('party', 'فروشگاه / طرف حساب (از بانک طرف‌های حساب)', 'link', link='PT', col=True),
    F('person', 'نام فرد (خودکار از طرف‌های حساب)', col=True),
    F('person_nid', 'شماره ملی فرد (خودکار)', col=True),
    F('source', 'منبع پرداخت', 'choice', JR_SOURCES, col=True, default=JR_SOURCES[0]),
    F('pay_status', 'وضعیت پرداخت', 'choice', JR_PAY, col=True, default=JR_PAY[0]),
    F('iban', 'شماره شبا (در صورت پرداخت‌نشده)', col=True),
    F('category', 'سرفصل بودجه', 'choice', [], col=True),
    F('notes', 'توضیحات', 'multi'),
], search=['no', 'desc', 'person', 'person_nid', 'iban', 'notes'], number=('jr', 'س‌ج-'), sort_date='date',
    roles=('dehyar', 'clerk'), referral=True)

PLANS = Schema('PL', 'plans', 'برنامه‌های سال آتی شورا', 'برنامه سال آتی', 'calendar', [
    F('title', 'عنوان برنامه', col=True, required=True, width=360),
    # بخش ۱۴ سند الزامات: نوع برنامه
    F('ptype', 'نوع برنامه', 'choice', PLAN_TYPES, col=True, default=PLAN_TYPES[1]),
    F('budget', 'سرفصل بودجه', 'choice', [], col=True, hint='از سرفصل‌های بودجه (بخش بودجه) انتخاب کنید'),
    F('amount', 'مبلغ پیشنهادی (ریال)', 'money', col=True),
    F('priority', 'اولویت', 'choice', ['۱ (اولویت بالا)', '۲', '۳ (اولویت پایین)'], col=True, default='۱ (اولویت بالا)'),
    F('session', 'جلسه‌ی شورا مصوب‌کننده', 'link', link='S'),
    F('status', 'وضعیت', 'choice', ['پیشنهادی', 'مصوب شورا', 'حذف شده'], col=True, default='پیشنهادی'),
    # ---- اطلاعات «پروژه عمرانی» (فقط برای نوع پروژه عمرانی نمایش داده می‌شود — بخش ۱۴)
    F('op_task', 'طبقه‌بندی عملیاتی — عنوان وظیفه (مرتبط با سرفصل بودجه)'),
    F('op_program', 'طبقه‌بندی عملیاتی — عنوان برنامه'),
    F('op_plan', 'طبقه‌بندی عملیاتی — عنوان طرح'),
    F('op_project', 'طبقه‌بندی عملیاتی — عنوان پروژه'),
    F('eco_class', 'طبقه‌بندی اقتصادی', 'choice', PLAN_ECO),
    F('proj_addr', 'آدرس پروژه', 'multi'),
    F('start_year', 'سال شروع', 'int'), F('end_year', 'سال پایان', 'int'),
    F('est_total', 'برآورد کل پروژه (ریال)', 'money'),
    F('volume', 'حجم عملیات', 'int'), F('unit_price', 'قیمت واحد (ریال)', 'money'), F('unit', 'واحد عملیات'),
    F('est_annual', 'هزینه‌ی برآورد سالانه (ریال)', 'money'),
    F('prev_credit', 'اعتبار مصوب سال‌های قبل (ریال)', 'money'),
    F('prev_perf', 'عملکرد سال‌های قبل (ریال)', 'money'),
    F('next_credit', 'پیش‌بینی اعتبار سال بعد (ریال)', 'money'),
    F('desc', 'شرح و توجیه', 'multi'),
], subs=[Sub('fin', 'اطلاعات مالی سالانه پروژه (اعتبار مصوب، عملکرد و پیش‌بینی هر سال)', [
    F('year', 'سال (مثل ۱۴۰۵)', 'int', required=True),
    F('credit', 'اعتبار مصوب این سال (ریال)', 'money'),
    F('perf', 'عملکرد این سال (ریال)', 'money'),
    F('forecast', 'پیش‌بینی اعتبار سال بعد (ریال)', 'money'),
    F('note', 'توضیح', 'multi')], total='credit')],
    search=['title', 'desc', 'op_task', 'op_program', 'op_plan', 'op_project'], sort_date=None, attachments=True, referral=False)

CLEARANCES = Schema('MF', 'clearances', 'مفاصاحساب‌ها', 'مفاصاحساب', 'file', [
    F('no', 'شماره', col=True, ro=True),
    F('date', 'تاریخ صدور', 'date', col=True, required=True),
    F('resident', 'ساکن (از بانک اهالی)', 'link', link='H', col=True, required=True),
    F('kind', 'نوع مفاصاحساب', 'choice', MF_KINDS, col=True, default=MF_KINDS[0]),
    F('summary', 'خلاصه‌ی بررسی عوارض و مطالبات', 'multi'),
    F('notes', 'ملاحظات', 'multi'),
], search=['no', 'summary', 'notes'], number=('mf', 'م-'), sort_date='date', attachments=True, referral=False)

# خدمات و کارکرد ماشین‌آلات (نسخه ۷٫۷ — ماده ۲۰): فروش خدمات (حفاری، حمل نخاله، کارکرد ماشین‌آلات و ...)
# به اهالی، شرکت‌ها و سازمان‌ها؛ نوع خدمت از «تعرفه خدمات» تنظیمات می‌آید و در مفاصاحساب اهالی لحاظ می‌شود.
SERVICE_CUSTOMERS = ['اهالی', 'شرکت', 'سازمان / اداره', 'سایر']
SERVICES = Schema('SV', 'services', 'خدمات و کارکرد ماشین‌آلات', 'خدمت', 'tool', [
    F('no', 'شماره', col=True, ro=True),
    F('date', 'تاریخ ارائه خدمت', 'date', col=True, required=True),
    F('kind', 'نوع خدمت / تعرفه', 'choice', [], col=True,
      hint='از تعرفه‌های تعریف‌شده در «تنظیمات ← تعرفه خدمات» انتخاب شود؛ واحد و بها خودکار می‌آید'),
    F('customer_kind', 'نوع مشتری', 'choice', SERVICE_CUSTOMERS, col=True, default=SERVICE_CUSTOMERS[0]),
    F('resident', 'مشتری از بانک اهالی', 'link', link='H', col=False),
    F('org', 'مشتری از بانک دستگاه‌ها / شرکت‌ها', 'link', link='OR', col=False),
    F('customer_name', 'نام مشتری (دستی یا خودکار)', col=True),
    F('unit', 'واحد (از تعرفه)', width=140),
    F('qty', 'مقدار / تعداد', 'int', width=120),
    F('price', 'بهای هر واحد (ریال)', 'money'),
    F('amount', 'مبلغ کل خدمت (ریال)', 'money', col=True, required=True),
    F('pay_status', 'وضعیت پرداخت', 'choice', PAY_STATUS, col=True, default='در انتظار پرداخت'),
    F('pay_date', 'تاریخ پرداخت', 'date', col=True),
    F('method', 'نحوه پرداخت', 'choice', PAY_METHODS),
    F('desc', 'شرح خدمت', 'multi'),
], search=['no', 'kind', 'customer_name', 'desc'], number=('sv', 'خ-'), sort_date='date', attachments=True, referral=False)

SCHEMAS = {s.key: s for s in (PROPERTIES, FINANCE, PROJECTS, COMPLAINTS, CONTRACTS, ORGS, CULTURAL, ASSETS, REFERRALS, TODO,
                              PERSONNEL, PAYROLL, ATTENDANCE, DAILY_LOG, HOUSEHOLDS, PLANS, CLEARANCES, SERVICES,
                              CRISIS_MEMBER, FIRE_INCIDENT, PARTIES, JOURNAL)}
BY_TAB = {s.tab: s for s in SCHEMAS.values()}
NEW_LISTS = ['PR', 'FN', 'PJ', 'CP', 'CT', 'OR', 'CU', 'WF', 'TD', 'AU', 'PS', 'PY', 'AT', 'DL', 'HH', 'PL', 'MF', 'SV', 'CF', 'FI', 'PT', 'J']
