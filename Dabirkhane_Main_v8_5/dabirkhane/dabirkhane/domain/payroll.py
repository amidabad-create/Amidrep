"""پرسنل دهیاری و محاسبه‌ی حقوق و مزایا — مطابق «دستورالعمل نحوه تعیین حقوق و مزایای دهیاران و کارکنان دهیاری»
(نسخه ابلاغی اردیبهشت ۱۴۰۵ معاونت امور دهیاری‌ها؛ ۲۰ ماده و ۱۳ تبصره، اجرا از ۰۱/۰۱/۱۴۰۵).

قواعد پیاده‌شده (نسخه ۸٫۱ — بازنویسی دقیق طبق دستورالعمل ۱۴۰۵):
  * ماده ۱: حداقل مزد روزانه از مصوبه شورای عالی کار (تنظیمات ← حقوق ← مقادیر سالانه).
  * ماده ۲: فوق‌العاده شغل بر مبنای «حداقل مزد»:
      - دهیار: ضریب درجه (۱و۲←۱۰٪، ۳و۴←۱۵٪، ۵و۶←۲۰٪) + مدرک تحصیلی (دیپلم/فوق‌دیپلم ۵٪، لیسانس ۱۰٪، فوق‌لیسانس ۱۵٪، دکتری ۲۰٪)
      - کارکنان: تعداد دهیاری طرف قرارداد (تا ۱۰←۱۲٪، ۱۱–۲۰←۱۵٪، ۲۱–۳۰←۲۰٪، بیش از ۳۰←۲۵٪) + مدرک تحصیلی؛
        سقف مجموع فوق‌العاده شغل کارکنان ۴۰٪ حداقل مزد (تبصره ۲).
    تبصره ۱: حق مسئولیت نیروی مالی/فنی = ۲۰٪ حداقل مزد؛ تبصره ۲: جمع فوق‌العاده شغل + حق مسئولیت نیروهای مالی/فنی
    نیز نباید از ۴۰٪ حداقل مزد بگذرد.
  * ماده ۳: مزایای سرپرستی فقط دهیار (۱و۲←۱۰٪، ۳و۴←۲۰٪، ۵و۶←۳۰٪ حداقل مزد)؛ تبصره: روستای بالای ۱۰ هزار نفر +۲۰٪ حداقل مزد.
  * ماده ۴: پایه سنوات — ماهانه (روزانه × روزهای کارکرد) + یک پایه سالانه با حقوق بهمن.
  * ماده ۵: حق اولاد هر فرزند = ۳ × حداقل مزد روزانه (ماده ۸۶ تأمین اجتماعی).
  * ماده ۸: پاداش بهره‌وری دهیار (۱و۲←۱۰٪، ۳و۴←۲۰٪، ۵و۶←۳۰٪ حداقل مزد؛ با تأیید دفتر امور روستایی؛ قابل خاموش‌کردن)؛
      فوق‌العاده عمران = اعتبار عمرانی سال × ضریب درجه (در هزار: ۱←۷، ۲←۶.۵، ۳←۶، ۴←۵.۵، ۵←۵، ۶←۴.۵) با سقف ۴ برابر مزد ثابت ماهانه؛
      طرح درآمدزا = ۱۰٪ درآمد خالص سال اول، یک بار، سقف ۷ برابر حداقل مزد ماهانه؛
      پاداش بهره‌وری کارکنان حداکثر ۲ بار در سال و هر بار تا سقف حداقل مزد (کنترل در بخش تشویقی).
  * ماده ۹: سختی کار آتش‌نشان تمام‌وقت = ۱۰٪ حداقل مزد، ماهانه.
  * ماده ۱۰: اضافه‌کاری = (مزد ثابت ماهانه ÷ ۲۲۰) × ۱٫۴ × ساعت واقعی؛ دهیار تمام‌وقت تا ۱۲۰ ساعت؛
      کارکنان بر اساس جمعیت روستاهای مسئول: کمتر از ۳۰۰۰←۵۰، ۳۰۰۰–۶۰۰۰←۶۰، ۶۰۰۰–۹۰۰۰←۸۰، ۹۰۰۰–۱۲۰۰۰←۱۰۰، بیش از ۱۲۰۰۰←۱۲۰ ساعت؛
      نیروی مشترک بیش از ۱۰ دهیاری: +۵ ساعت به‌ازای هر دهیاری؛ بودجه سال قبل بیش از ۲۰ میلیارد ریال: +۵ ساعت به‌ازای هر ۱۰ میلیارد؛
      تبصره ۳: سقف مطلق ۱۲۰ ساعت؛ پاره‌وقت‌ها اضافه‌کاری ندارند (ماده ۱۵).
  * ماده ۱۵ و ۱۷: کارکرد ماهانه دهیار پاره‌وقت بر اساس جمعیت روستا: تا ۲۰۰←۱۷ روز، ۲۰۱–۴۰۰←۱۹، ۴۰۱–۶۰۰←۲۱، ۶۰۱–۸۰۰←۲۴، ۸۰۱–۹۹۹←۲۷ روز.
  * ماده ۱۴: عیدی پایان سال (بهمن) = تعداد پایه × حداقل مزد ماهانه — مشمول بیمه نیست.
  * ماده ۱۶: پاداش آموزش = ساعت آموزش × (حداقل مزد ماهانه ÷ ۱۷۶)، سقف ۵۰ ساعت، با حقوق اسفند؛
      گواهی بدون تاریخ فقط یک بار پرداخت می‌شود (اصلاح PY-4).
  * اصلاحات دیگر (گزارش ارزیابی): عیدی/پایه سنوات سالانه/پاداش آموزش در جمع فیش می‌آید (PY-1)؛
      مبنای مالیات = همه مزایا − بیمه (PY-2)؛ گرد کردن و نرخ ساعتی یکدست (PY-3)؛
      اتصال مرخصی/مأموریت و حضور و غیاب به فیش (PY-5).
  * فیش حقوقی: مزایا و کسورات به‌صورت «آیتم» (حلقه تکرارشونده در قالب فیش) + شماره حساب و نام بانک فرد
    + عنوان ماه با نام ماه («فیش حقوقی شهریور ۱۴۰۵»).
"""
from . import jalali as J
from .textutil import en, fa, fmt, js_round

R = js_round   # گرد کردن یکدست در کل موتور (اصلاح PY-3)

# ============================================================ جدول‌های رسمی دستورالعمل ۱۴۰۵
GRADE_JOB_PCT = {1: 10.0, 2: 10.0, 3: 15.0, 4: 15.0, 5: 20.0, 6: 20.0}      # درجه دهیاری
GRADE_SUP_PCT = {1: 10.0, 2: 10.0, 3: 20.0, 4: 20.0, 5: 30.0, 6: 30.0}      # مزایای سرپرستی (ماده ۳)
GRADE_PROD_PCT = {1: 10.0, 2: 10.0, 3: 20.0, 4: 20.0, 5: 30.0, 6: 30.0}     # بهره‌وری دهیار (ماده ۸-الف)
EDU_PCT = {'دیپلم': 5.0, 'فوق دیپلم': 5.0, 'لیسانس': 10.0, 'فوق لیسانس': 15.0, 'دکتری و بالاتر': 20.0}
# کارکنان: تعداد دهیاری طرف قرارداد → درصد (سقف بالای جدول)
STAFF_JOB_PCT = ((10, 12.0), (20, 15.0), (30, 20.0), (10 ** 9, 25.0))
TECHFIN_PCT = 20.0        # تبصره ۱ ماده ۲: حق مسئولیت نیروی مالی/فنی
STAFF_CAP_PCT = 40.0      # تبصره ۲ ماده ۲: سقف فوق‌العاده شغل (+ حق مسئولیت) کارکنان
BIG_VILLAGE_POP = 10000   # تبصره ماده ۳
BIG_VILLAGE_SUP_PCT = 20.0
OMRAN_COEF = {1: 7.0, 2: 6.5, 3: 6.0, 4: 5.5, 5: 5.0, 6: 4.5}   # در هزار (ماده ۸-ب)
OMRAN_CAP_MULT = 4.0      # سقف: ۴ برابر مجموع مزد ثابت ماهانه
REVENUE_PCT = 10.0        # طرح درآمدزا (ماده ۸-ج)
REVENUE_CAP_MULT = 7.0
FIREFIGHTER_PCT = 10.0    # ماده ۹
EVAL_BONUS_PCT = 10.0     # ارزیابی برتر (۱۰٪ برترین‌های استان) — سالانه یک بار
STAFF_BONUS_YEAR_MAX = 2  # بهره‌وری کارکنان: حداکثر ۲ بار در سال، هر بار تا سقف حداقل مزد
# ساعات اضافه‌کاری کارکنان بر اساس جمعیت روستاهای دارای مسئولیت (ماده ۱۰-ب)
OT_HOURS_BY_POP = ((3000, 50), (6000, 60), (9000, 80), (12000, 100), (10 ** 9, 120))
OT_MAX_HOURS = 120        # دهیار تمام‌وقت (ماده ۱۰-الف) و سقف مطلق (تبصره ۳)
SHARED_OT_MIN_DEHYARIS = 10
SHARED_OT_PER_DEHYARI = 5
SHARED_OT_BUDGET_MIN = 20 * 10 ** 9    # ۲۰ میلیارد ریال
SHARED_OT_BUDGET_STEP = 10 * 10 ** 9   # هر ۱۰ میلیارد ریال → ۵ ساعت
PARTTIME_DAYS = ((200, 17), (400, 19), (600, 21), (800, 24), (999, 27))   # ماده ۱۷
PARTTIME_POP_MAX = 999
WORK_MONTH_HOURS = 220    # مخرج فرمول یک ساعت اضافه‌کاری (تبصره ۴ ماده ۱۰)
TRAIN_DIVISOR = 176       # ماده ۱۶: پاداش آموزش = ساعت × (حداقل مزد ÷ ۱۷۶)

# نرخ‌های عمومی (سیاست محاسبه؛ مستقل از سال)
DEFAULTS = {
    'days_in_month': 30,          # فقط برای ماه‌های بدون تاریخ معتبر؛ ماه‌های واقعی از تقویم شمسی گرفته می‌شوند
    'daily_hours': 7.33,          # ساعت کار روزانه (برای نرخ ساعتی جریمه)
    'overtime_factor': 1.4,       # ضریب اضافه‌کاری (تبصره ۴ ماده ۱۰ دستورالعمل)
    'overtime_base_hours': 220,   # مخرج فرمول یک ساعت اضافه‌کاری (مزد ÷ ۲۲۰)
    'overtime_max_hours': 120,    # سقف مطلق ساعت اضافه‌کاری در ماه (تبصره ۳ ماده ۱۰)
    'overtime_for_dehyar': True,  # اضافه‌کاری دهیار تمام‌وقت (تا ۱۲۰ ساعت با تأیید دفتر امور روستایی)
    'ins_employee_pct': 7.0,      # بیمه، سهم کارمند (درصد)
    'ins_employer_pct': 23.0,     # بیمه، سهم کارفرما (درصد؛ اطلاعاتی)
    'insure_rewards': False,      # آیا پاداش تشویقی مشمول بیمه است
    'tax_exempt': 0,              # معافیت ماهانه‌ی مالیات (ریال)
    'tax_brackets': [],           # [{'upto': مبلغ ماهانه یا 0 = بدون سقف, 'pct': درصد}]
    'max_children': 2,            # سقف فرزند مشمول عائله‌مندی
    'hardship_pct': 10.0,         # سختی کار آتش‌نشان تمام‌وقت = ۱۰٪ حداقل مزد (ماده ۹)
    'train_divisor': 176,         # ماده ۱۶: پاداش آموزش = ساعت × (حداقل مزد ماهانه ÷ این عدد)
    'train_max_hours': 50,        # سقف ساعت آموزش پرداخت‌شده در سال
    'eid_month': 11,              # ماه پرداخت عیدی و پایه سنوات (بهمن = ماه ۱۱)
    'train_month': 12,            # ماه پرداخت پاداش آموزش (اسفند)
    'pay_dehyar_productivity': True,   # پاداش بهره‌وری ماهانه دهیار (ماده ۸-الف؛ با تأیید دفتر امور روستایی)
    'village_population': 0,      # جمعیت روستا — سقف اضافه‌کاری کارکنان و سرپرستی دهیار و کارکرد پاره‌وقت
    'staff_dehyari_count': 0,     # تعداد دهیاری طرف قرارداد — فوق‌العاده شغل کارکنان (ماده ۲-ب)
    'prev_year_budget': 0,        # تفریغ بودجه سال قبل (ریال) — ساعت اضافه نیروی مشترک (تبصره ۲ ماده ۱۰)
    'seniority_mode': 'both',     # همیشه «ماهانه + یکجا با بهمن»؛ کلید قدیمی فقط برای سازگاری
    'seniority_days': 365,        # در پرداخت سالانه: هر پایه سنوات = روزانه × این تعداد روز
    'job_allowance_all': False,   # فوق‌العاده شغل فقط برای دهیار (False) یا همه پرسنل (True)
    'late_factor': 1.0,           # کسر تأخیر = ساعت تأخیر × نرخ ساعتی × این ضریب
    'absence_extra_factor': 0.0,  # کسر اضافه‌ی غیبت غیرموجه (برای هر روز، ضریبی از حقوق روزانه)
}

# آیتم‌های مشترک سالانه (تنظیمات ← حقوق ← مقادیر سالانه)
ANNUAL_DEFAULTS = {
    'min_daily': 0,           # حداقل مزد روزانه (ریال)
    'work_days': 0,           # نسخه ۷٫۶: روزهای کارکرد از تقویم می‌آید و روی فیش قابل تغییر است؛ دیگر از تنظیمات خوانده نمی‌شود
    'min_wage': 0,            # فقط سازگاری با داده‌ی قدیمی؛ محاسبه‌شده = حداقل مزد روزانه × روزهای کارکرد
    'housing': 0,             # کمک هزینه مسکن (ریال ماهانه)
    'bon': 0,                 # بن / کمک هزینه اقلام مصرفی خانوار (ریال ماهانه)
    'child_allowance': 0,     # فقط سازگاری با داده‌ی قدیمی؛ حق اولاد = ۳ × حداقل مزد روزانه
    'taahol': 0,              # حق تأهل (ریال ماهانه؛ اعم از مجرد و متأهل)
    'seniority_daily': 0,     # پایه سنوات روزانه (ریال)
    'eid_bases': 2,           # عیدی پایان سال: تعداد پایه (۱ تا ۳)؛ هر پایه = حداقل مزد ماهانه
    'eid_bonus': 0,           # فقط سازگاری با داده‌ی قدیمی؛ اگر ثبت شده و پایه تنظیم نشده باشد به کار می‌رود
}

# ماه‌های بدون پایه‌ی سنواتِ ثبت‌شده در رکورد پرسنل؛ محاسبه‌ی خودکار از تاریخ استخدام انجام می‌شود
EID_BASE_CHOICES = (1, 2, 3)


def month_days(ym, fallback=30):
    """تعداد روز واقعی ماه شمسی (فروردین تا شهریور = ۳۱ روز)؛ ماه نامعتبر = عدد پیش‌فرض."""
    ym = en(str(ym or ''))
    try:
        y, m = int(ym[:4]), int(ym[5:7])
        if 1200 <= y <= 1700 and 1 <= m <= 12:
            return J.days_in_month(y, m)
    except ValueError:
        pass
    return max(1, int(fallback))


def month_title(ym):
    """«۱۴۰۵/۰۶» → «شهریور ۱۴۰۵» (برای عنوان فیش حقوقی)."""
    ym = en(str(ym or ''))
    try:
        y, m = int(ym[:4]), int(ym[5:7])
        if 1200 <= y <= 1700 and 1 <= m <= 12:
            return '%s %s' % (J.MONTHS[m - 1], fa(y))
    except ValueError:
        pass
    return fa(ym.replace('/', ' / '))


def wage_base_of(db, per, entry):
    """مبنای درصدی مزایا طبق دستورالعمل ۱۴۰۵ = «حداقل مزد ماهانه» همان ماه
    (ماده ۲ و ۳ و ۸ و ۹ همه بر مبنای حداقل مزد تعریف شده‌اند، نه مجموع مزایا)."""
    a = annual_params(db, en(str(entry.get('month') or ''))[:4] or None)
    dim = month_days(entry.get('month'))
    min_daily = _n(a.get('min_daily'))
    if not min_daily:
        legacy = _n(a.get('min_wage'))
        min_daily = legacy / dim if legacy else 0.0
    work_days = _n(entry.get('work_days')) or dim
    return int(min_daily * work_days)

EDU_LEVELS = ['زیر دیپلم', 'دیپلم', 'فوق دیپلم', 'لیسانس', 'فوق لیسانس', 'دکتری و بالاتر']
WORK_TYPES = ['تمام‌وقت', 'نیمه‌وقت']

KINDS = ('تشویقی', 'تنبیهی')


def params(db):
    p = dict(DEFAULTS)
    p.update((db.get('cfg') or {}).get('payroll') or {})
    p['dehyari_grade'] = str((db.get('cfg') or {}).get('grade') or '').strip()
    return p


def annual_params(db, year=None):
    """آیتم‌های مشترک سالانه برای یک سال شمسی؛ اگر سال ثبت نشده باشد نزدیک‌ترین سال قبل به کار می‌رود."""
    a = dict(ANNUAL_DEFAULTS)
    tbl = (db.get('cfg') or {}).get('payroll_year') or {}
    year = int(year or (en(str(J.today()[:4])) or 0))
    if not year:
        return a
    best = None
    for k in tbl:
        try:
            y = int(en(str(k))[:4] or 0)
        except ValueError:
            continue
        if y <= year and (best is None or y > best):
            best = y
    if best is not None:
        a.update(tbl.get(str(best)) or tbl.get(best) or {})
    return a


def dehyar_job_pct(grade):
    try:
        return GRADE_JOB_PCT.get(int(grade), 0.0)
    except (TypeError, ValueError):
        return 0.0


def supervision_pct(grade):
    try:
        return GRADE_SUP_PCT.get(int(grade), 0.0)
    except (TypeError, ValueError):
        return 0.0


def edu_pct(education):
    return EDU_PCT.get(str(education or '').strip(), 0.0)


def staff_job_pct(count):
    """فوق‌العاده شغل کارکنان بر اساس تعداد دهیاری طرف قرارداد (ماده ۲-ب)."""
    n = int(_n(count))
    for up, pct in STAFF_JOB_PCT:
        if n <= up:
            return pct
    return STAFF_JOB_PCT[-1][1]


def parttime_days(population, dim=30):
    """کارکرد ماهانه دهیار پاره‌وقت بر اساس جمعیت روستا (ماده ۱۷).
    جمعیت بالای ۹۹۹ نفر = کارکرد یک ماه کامل (dim)."""
    n = int(_n(population))
    for up, days in PARTTIME_DAYS:
        if n <= up:
            return days
    return max(1, int(dim or 30))      # بالای جدول رسمی = کارکرد کل ماه


def overtime_cap(person, p):
    """سقف ساعت اضافه‌کاری این فرد در ماه (ماده ۱۰ و تبصره‌های ۱ تا ۳).
    پاره‌وقت = صفر (ماده ۱۵). دهیار تمام‌وقت = ۱۲۰. کارکنان = جدول جمعیت +
    نیروی مشترک (۵ ساعت به‌ازای هر دهیاری بالای ۱۰ دهیاری + ۵ ساعت به‌ازای هر ۱۰ میلیارد ریال
    از تفریغ بودجه سال قبل وقتی بیش از ۲۰ میلیارد باشد)؛ سقف مطلق ۱۲۰ ساعت."""
    fulltime = str(person.get('work_type') or WORK_TYPES[0]).strip() != WORK_TYPES[1]
    if not fulltime:
        return 0
    if is_dehyar(person):
        return int(_n(p.get('overtime_max_hours'), OT_MAX_HOURS))
    pop = _n(p.get('village_population'))
    if pop > 0:
        base = OT_HOURS_BY_POP[0][1]
        for up, h in OT_HOURS_BY_POP:
            if pop <= up:
                base = h
                break
    else:
        # جمعیت ثبت نشده: محتاطانه سقف مطلق ۱۲۰ ساعت (کسر حقوق بی‌دلیل نداریم)
        base = int(_n(p.get('overtime_max_hours'), OT_MAX_HOURS))
    extra = int(_n(person.get('extra_dehyaris')))
    if extra > 0:
        base += SHARED_OT_PER_DEHYARI * extra          # بیش از ۱۰ دهیاری → +۵ ساعت به‌ازای هر دهیاری
    budget = _n(p.get('prev_year_budget'))
    if budget > SHARED_OT_BUDGET_MIN:
        base += SHARED_OT_PER_DEHYARI * int(budget // SHARED_OT_BUDGET_STEP)
    return min(int(_n(p.get('overtime_max_hours'), OT_MAX_HOURS)), max(0, base))


def construction_bonus(spend, grade, fixed_monthly):
    """فوق‌العاده عمران سالانه دهیار (ماده ۸-ب): اعتبار عمرانی × ضریب درجه (در هزار)،
    با سقف ۴ برابر مجموع مزد ثابت ماهانه."""
    spend = _n(spend)
    if spend <= 0:
        return 0.0
    try:
        coef = OMRAN_COEF.get(int(grade), 0.0)
    except (TypeError, ValueError):
        coef = 0.0
    if coef <= 0:
        return 0.0
    cap = _n(fixed_monthly) * OMRAN_CAP_MULT
    return min(spend * coef / 1000.0, cap) if cap > 0 else spend * coef / 1000.0


def revenue_project_bonus(net_income, min_monthly):
    """پاداش اجرای طرح سرمایه‌گذاری/درآمدزا (ماده ۸-ج): ۱۰٪ درآمد خالص سال اول،
    یک بار، با سقف ۷ برابر حداقل مزد ماهانه."""
    inc = _n(net_income)
    if inc <= 0:
        return 0.0
    return min(inc * REVENUE_PCT / 100.0, _n(min_monthly) * REVENUE_CAP_MULT)


def staff_bonus_check(db, person, year=None):
    """کنترل سقف بهره‌وری کارکنان (ماده ۸-ب): حداکثر ۲ بار در سال و هر بار تا سقف حداقل مزد.
    خروجی: فهرست هشدارهای متن فارسی."""
    y = str(year or en(str(J.today())[:4]))
    a = annual_params(db, y)
    dim = month_days('%s/01' % y)
    min_daily = _n(a.get('min_daily'))
    cap = (min_daily * dim) if min_daily else 0.0
    warns = []
    for e in db.get('PY') or []:
        if str(e.get('person')) != str(person.get('id')):
            continue
        if en(str(e.get('month') or ''))[:4] != y:
            continue
        for adj in e.get('adjust') or []:
            if adj.get('kind') != 'تشویقی':
                continue
            amt = _n(adj.get('amount'))
            if cap and amt > cap:
                warns.append('پاداش «%s» در ماه %s (%s ریال) از سقف حداقل مزد ماهانه (%s ریال) بیشتر است (ماده ۸).'
                             % (str(adj.get('reason') or 'تشویقی')[:30], fa(e.get('month')), fmt(int(amt)), fmt(int(cap))))
    return warns


def leave_hours_to_days(hours, daily_hours=None):
    """تبدیل مرخصی ساعتی به معادل روز (نسخه ۸٫۲ — مورد ۹)؛ ساعت کاری روزانه از تنظیمات حقوق."""
    dh = float(daily_hours or DEFAULTS.get('daily_hours') or 7.33)
    if dh <= 0:
        dh = 7.33
    try:
        return max(0.0, float(str(hours or '').replace('٫', '.')) or 0.0) / dh
    except ValueError:
        return 0.0


def leave_days_in_month(person, ym, daily_hours=None):
    """جمع روزهای مرخصی/مأموریت ثبت‌شده‌ی فرد در ماه حقوق (اتصال به فیش — اصلاح PY-5).
    مرخصی ساعتی (فیلد hours) به معادل روز تبدیل می‌شود (نسخه ۸٫۲ — مورد ۹).
    خروجی: dict(esthaqiqi, sick, mission, unpaid, days)"""
    ym = en(str(ym or ''))
    y, m = (int(ym[:4]), int(ym[5:7])) if len(ym) >= 7 and ym[4] == '/' else (0, 0)
    out = {'esthaqiqi': 0.0, 'sick': 0.0, 'mission': 0.0, 'unpaid': 0.0, 'days': 0.0}
    if not y:
        return out
    dim = J.days_in_month(y, m)
    start, end = '%04d/%02d/01' % (y, m), '%04d/%02d/%02d' % (y, m, dim)
    for key in ('leaves', 'missions'):
        for lv in person.get(key) or []:
            f, t = J.norm(lv.get('from')), J.norm(lv.get('to'))
            if not f and not t:
                continue
            # مرخصی ساعتی: فقط روزِ تاریخ ثبت و ساعت به معادل روز تبدیل می‌شود
            h = _n(lv.get('hours'))
            if h > 0:
                d0 = f or t or ''
                if start <= d0 <= end:
                    eq = leave_hours_to_days(h, daily_hours)
                    out['days'] += eq
                    typ = str(lv.get('type') or '')
                    if key == 'leaves':
                        out['unpaid' if typ == 'بدون حقوق' else ('sick' if typ == 'استعلاجی' else 'esthaqiqi')] += eq
                    else:
                        out['mission'] += eq
                continue
            if not f or not t:
                continue
            f2, t2 = max(f, start), min(t, end)
            if f2 > t2:
                continue
            days = _n(lv.get('days'))
            if not days:
                days = (J.days_between(f, t) or 0) + 1
            overlap_days = (J.days_between(f2, t2) or 0) + 1
            if days > 0 and t > f:
                days = days * overlap_days / max(1, (J.days_between(f, t) or 0) + 1)
            else:
                days = overlap_days
            out['days'] += days
            typ = str(lv.get('type') or '')
            if key == 'leaves':
                out['unpaid' if typ == 'بدون حقوق' else ('sick' if typ == 'استعلاجی' else 'esthaqiqi')] += days
            else:
                out['mission'] += days
    return out


def leave_balance(person, upto=None, daily_hours=None):
    """مانده مرخصی استحقاقی (۲.۵ روز در ماه خدمت؛ سالانه ۳۰ روز) — برای نمایش در پرسنل/فیش.
    مرخصی ساعتی هم به معادل روز شمرده می‌شود (نسخه ۸٫۲ — مورد ۹).
    خروجی: dict(earned, taken, remaining)"""
    years = service_years(person, upto)
    months = int(years * 12)
    hire = J.parse(person.get('hire_date') or '')
    ty, tm, _td = (J.parse(str(upto)) if upto else None) or J.parse(J.today())
    if hire:
        months += max(0, (ty - hire[0]) * 12 + tm - hire[1] - years * 12)
    earned = months * 2.5
    taken = 0.0
    for lv in person.get('leaves') or []:
        h = _n(lv.get('hours'))
        if str(lv.get('type')) != 'استحقاقی':
            continue
        if h > 0:
            taken += leave_hours_to_days(h, daily_hours)
            continue
        d = _n(lv.get('days'))
        if not d:
            f, t = J.norm(lv.get('from')), J.norm(lv.get('to'))
            d = ((J.days_between(f, t) or 0) + 1) if f and t else 0.0
        taken += d
    return {'earned': round(earned, 1), 'taken': round(taken, 1), 'remaining': round(max(0.0, earned - taken), 1)}


def eval_top(person, year):
    """آیا فرد در ارزیابی سالانه جزو برترین‌ها (٪۱۰ برتر استان) بوده است؟ (ماده ۸-الف)"""
    y = str(year or en(str(J.today())[:4]))
    for ev in person.get('evals') or []:
        if en(str(ev.get('year') or ''))[:4] == y and str(ev.get('top')) in ('1', 'True', 'true'):
            return True
    return False


def attendance_prefill(db, entry):
    """پیش‌پر کردن فیش حقوقی از حضور و غیاب و مرخصی‌های همان ماه (اصلاح PY-5).
    فقط خانه‌های خالی را پر می‌کند تا داده‌ی دستی کاربر بازنویسی نشود."""
    ym = en(str(entry.get('month') or ''))
    if len(ym) < 7 or ym[4] != '/':
        return
    per = next((x for x in db.get('PS') or [] if str(x.get('id')) == str(entry.get('person'))), None)
    if not per:
        return
    lv = leave_days_in_month(per, ym, params(db).get('daily_hours'))
    absent, late, ot, unpaid = 0.0, 0, 0.0, 0.0
    for r in db.get('AT') or []:
        if str(r.get('person')) != str(per.get('id')) or en(str(r.get('date') or ''))[:7] != ym:
            continue
        st = str(r.get('status') or '')
        if st == 'غیبت غیرموجه':
            absent += 1
        elif st == 'مرخصی بدون حقوق':
            unpaid += 1
        late += int(_n(r.get('late_minutes')))
        ot += _n(r.get('overtime_hours'))
    if lv['days'] and not _n(entry.get('unpaid_days')):
        # مرخصی استحقاقی/استعلاجی/مأموریت پرداختی است؛ فقط بدون‌حقوق از روزهای قابل پرداخت کم می‌شود
        pass
    if absent and not _n(entry.get('absence_days')):
        entry['absence_days'] = str(int(absent))
    if unpaid and not _n(entry.get('unpaid_days')):
        entry['unpaid_days'] = str(int(unpaid))
    if late and not _n(entry.get('late_minutes')):
        entry['late_minutes'] = str(int(late))
    if ot and not _n(entry.get('overtime_hours')):
        entry['overtime_hours'] = str(R(ot))


def _n(v, default=0.0):
    t = en(str(v if v is not None else '')).replace(',', '').replace('٬', '').replace('٫', '.').strip()
    try:
        return float(t) if t else default
    except ValueError:
        return default


def is_dehyar(person):
    return str(person.get('position') or '').strip() == 'دهیار'


def service_years(person, upto=None):
    """سابقه‌ی کامل (سال شمسی) تا تاریخ مشخص؛ تاریخ استخدام خالی = صفر."""
    hire = en(str(person.get('hire_date') or '').strip())
    if not hire:
        return 0
    h = J.parse(hire)
    if not h:
        return 0
    y, m, d = h
    ty, tm, td = (J.parse(str(upto)) if upto else None) or J.parse(J.today())
    years = ty - y
    if (tm, td) < (m, d):
        years -= 1
    return max(0, years)


def seniority_due(person, ym):
    """تعداد پایه سنواتِ پرداخت‌نشده تا ماه مورد نظر (seniority_bases خالی = خودکار از تاریخ استخدام)."""
    recorded = person.get('seniority_bases')
    if recorded in (None, '', '0'):
        recorded = 0
    else:
        recorded = int(_n(recorded))
    y = int(en(str(ym))[:4] or 0)
    end_of_year = '%04d/12/29' % y
    years = service_years(person, end_of_year)
    return max(0, years - recorded)


def calc(person, entry, p, annual=None, year_cfg=None):
    """حقوق یک ماه یک نفر طبق دستورالعمل ۱۴۰۵.
    person = رکورد پرسنل، entry = رکورد حقوق ماهانه، p = نرخ‌ها، annual = آیتم‌های سالانه.
    تضمین مهم (اصلاح PY-1): «جمع ناخالص» دقیقاً برابر جمع ردیف‌های فیش (items.earn) است."""
    a = dict(ANNUAL_DEFAULTS)
    a.update(annual or year_cfg or {})
    ym = en(str(entry.get('month') or ''))
    y = int(ym[:4] or 0)
    m = int(ym[5:7] or 0)
    dim = month_days(ym, p.get('days_in_month', 30))          # روزهای واقعی ماه (شهریور = ۳۱ روز)
    min_daily = _n(a.get('min_daily'))
    if not min_daily:                                          # سازگاری با داده‌ی قدیمی (فقط حداقل مزد ماهانه ثبت شده بود)
        legacy_wage = _n(a.get('min_wage'))
        min_daily = legacy_wage / dim if legacy_wage else 0.0
    # روزهای کارکرد: اول مقدار خود فیش (قابل تغییر هنگام صدور)، وگرنه روزهای واقعی ماه شمسی
    parttime = str(person.get('work_type') or WORK_TYPES[0]).strip() == WORK_TYPES[1]
    work_days = _n(entry.get('work_days')) or dim
    min_wage = min_daily * work_days                           # حداقل مزد ماهانه = حداقل مزد روزانه × روزهای کارکرد
    base = _n(person.get('base_salary')) or min_wage           # حقوق پایه ثبت‌نشده = حداقل مزد ماهانه (از تنظیمات)
    unpaid = min(dim, _n(entry.get('unpaid_days')))
    absent = min(dim, _n(entry.get('absence_days')))
    paid_days = max(0.0, dim - unpaid - absent)
    ratio = paid_days / dim if dim else 0.0
    kids = min(_n(person.get('children')), _n(p.get('max_children'), 2))
    married = str(person.get('married')) in ('1', 'True', 'true')
    fulltime = not parttime
    dehyar = is_dehyar(person)
    grade = int(_n(str(p.get('dehyari_grade') or '').strip() or '0'))
    pop = _n(p.get('village_population'))

    earn = []                       # ردیف‌های مزایا (عنوان، مبلغ) — جمعش = ناخالص (PY-1)
    ins_earn = []                   # ردیف‌های مشمول بیمه
    fixed_total = 0.0

    def add(title, amount, insurable=True):
        nonlocal fixed_total
        if amount > 0:
            earn.append((title, R(amount)))
            fixed_total += amount
            if insurable:
                ins_earn.append(R(amount))

    # ---------------- حقوق پایه (نسبت به روزهای قابل پرداخت)
    base_pay = base * ratio
    earn.append(('حقوق پایه', R(base_pay)))
    ins_earn.append(R(base_pay))

    # ---------------- مزایای ثابت مشترک (ماده ۷: مسکن/بن به مجرد و متأهل؛ ماده ۵: عائله‌مندی)
    housing_v = _n(a.get('housing')) or _n(person.get('housing'))
    bon_v = _n(a.get('bon')) or _n(person.get('food'))
    taahol_v = _n(a.get('taahol'))
    child_rate = (3.0 * min_daily) if min_daily > 0 else (_n(a.get('child_allowance')) or _n(p.get('child_allowance')))
    for title, val in (('حق مسکن', housing_v), ('بن (اقلام مصرفی خانوار)', bon_v), ('حق تأهل', taahol_v)):
        if val > 0:
            add(title, val * ratio)
    legacy_family_flat = _n(person.get('family_allowance')) if (married and not child_rate) else 0.0
    if legacy_family_flat > 0:
        add('حق عائله‌مندی', legacy_family_flat * ratio)
    if child_rate > 0 and married and kids > 0:
        add('حق اولاد (عائله‌مندی) — %s فرزند' % fa(int(kids)), child_rate * kids * ratio, insurable=False)

    # ---------------- فوق‌العاده شغل (ماده ۲) — مبنای قانونی: حداقل مزد ماهانه
    job_pct = 0.0
    job_all = bool(p.get('job_allowance_all'))
    if dehyar:
        job_pct = dehyar_job_pct(grade) + edu_pct(person.get('education'))
    elif job_all or _n(p.get('staff_dehyari_count')) > 0 or not _n(person.get('base_salary')):
        job_pct = staff_job_pct(p.get('staff_dehyari_count')) + edu_pct(person.get('education'))
    job_v = min_wage * job_pct / 100.0
    if dehyar:
        add('فوق‌العاده شغل (درجه %s + تحصیلات)' % fa(grade) if grade else 'فوق‌العاده شغل', job_v * ratio)
    elif job_v > 0:
        cap_v = min_wage * STAFF_CAP_PCT / 100.0
        add('فوق‌العاده شغل کارکنان (سقف ۴۰٪)' if job_pct > STAFF_CAP_PCT else 'فوق‌العاده شغل کارکنان', min(job_v, cap_v) * ratio)
    job_full = min(job_v, min_wage * STAFF_CAP_PCT / 100.0) if not dehyar else job_v

    # ---------------- حق مسئولیت نیروی مالی/فنی (تبصره ۱ و ۲ ماده ۲)
    tech_fin = str(person.get('tech_fin')) in ('1', 'True', 'true') or \
        str(person.get('position') or '').strip() in ('مسئول فنی',)
    tech_v = 0.0
    if tech_fin and not dehyar:
        tech_v = min_wage * TECHFIN_PCT / 100.0
        cap2 = min_wage * STAFF_CAP_PCT / 100.0
        if job_full + tech_v > cap2:                       # تبصره ۲: جمع با فوق‌العاده شغل ≤ ۴۰٪
            tech_v = max(0.0, cap2 - job_full)
        add('حق مسئولیت (نیروی مالی/فنی — ۲۰٪)', tech_v * ratio)
    tech_full = tech_v

    # ---------------- مزایای سرپرستی دهیار (ماده ۳) — ۱۰/۲۰/۳۰٪ حداقل مزد
    if dehyar:
        sp = supervision_pct(grade)
        add('مزایای سرپرستی', min_wage * sp / 100.0 * ratio)
        if pop > BIG_VILLAGE_POP:                          # تبصره ماده ۳: روستای بالای ۱۰ هزار نفر
            add('سرپرستی روستای پرجمعیت (بالای ۱۰ هزار نفر)', min_wage * BIG_VILLAGE_SUP_PCT / 100.0 * ratio)

    # ---------------- پاداش بهره‌وری ماهانه دهیار (ماده ۸-الف؛ قابل تنظیم)
    if dehyar and bool(p.get('pay_dehyar_productivity', True)):
        add('پاداش بهره‌وری (ماده ۸)', min_wage * GRADE_PROD_PCT.get(grade, 0.0) / 100.0 * ratio)

    # ---------------- سختی کار آتش‌نشان (ماده ۹) — ۱۰٪ حداقل مزد، ماهانه، تمام‌وقت
    if str(person.get('position') or '').strip() == 'آتش‌نشان' and fulltime:
        add('سختی کار (آتش‌نشانی)', min_wage * _n(p.get('hardship_pct'), FIREFIGHTER_PCT) / 100.0 * ratio)

    # ---------------- مزد ثابت ماهانه: مبنای نرخ ساعتی اضافه‌کاری و جریمه‌ها (تبصره ۴ ماده ۱۰)
    sen_daily = _n(a.get('seniority_daily'))
    fixed_month = base + job_full + tech_full + (sen_daily * work_days if sen_daily else 0.0)
    hourly_rate = (fixed_month / _n(p.get('overtime_base_hours'), WORK_MONTH_HOURS)) if fixed_month else 0.0

    # ---------------- اضافه‌کاری (ماده ۱۰): ساعت واقعی × (مزد ثابت ÷ ۲۲۰) × ۱٫۴؛ با سقف جمعیتی
    ot_pay = 0.0
    ot_hours = _n(entry.get('overtime_hours'))
    cap = overtime_cap(person, p)
    if ot_hours and cap > 0:
        ot_hours = min(ot_hours, cap)
    elif ot_hours and not cap:
        ot_hours = 0                                       # پاره‌وقت: بدون اضافه‌کاری (ماده ۱۵)
    if ot_hours and hourly_rate:
        ot_pay = ot_hours * hourly_rate * _n(p.get('overtime_factor'), 1.4)
        add('اضافه‌کاری (%s ساعت)' % fa(js_round(ot_hours)), ot_pay)

    # ---------------- پایه سنوات (ماده ۴): ماهانه + یک پایه سالانه با حقوق بهمن (PY-1: در جمع فیش)
    seniority_amt = 0.0
    if sen_daily > 0:
        due = seniority_due(person, ym or '0000/00')
        monthly_amt = sen_daily * paid_days
        if monthly_amt > 0:
            seniority_amt += monthly_amt
            add('پایه سنوات روزانه (ماهانه)', monthly_amt)
        if m == int(_n(p.get('eid_month'), 7)) and due >= 1:
            yearly_amt = sen_daily * _n(p.get('seniority_days'), 365)
            seniority_amt += yearly_amt
            add('پایه سنوات سالانه (%s پایه پرداخت‌نشده)' % fa(due), yearly_amt)

    # ---------------- عیدی پایان سال (ماده ۱۴؛ بهمن) — مشمول بیمه نیست
    eid_amt = 0.0
    if m == int(_n(p.get('eid_month'), 7)):
        bases = _n(a.get('eid_bases'))
        if bases > 0:
            eid_amt = bases * min_wage * ratio
        elif _n(a.get('eid_bonus')) > 0:                        # سازگاری با داده‌ی قدیمی
            eid_amt = _n(a.get('eid_bonus')) * ratio
        if eid_amt > 0:
            earn.append(('عیدی و پایان سال', R(eid_amt)))
            fixed_total += eid_amt

    # ---------------- پاداش آموزش (ماده ۱۶؛ اسفند): ساعت × (حداقل مزد ÷ ۱۷۶)، سقف ۵۰ ساعت
    train_amt, train_hours = 0.0, 0.0
    if m == int(_n(p.get('train_month'), 12)) and min_daily > 0:
        hours = training_hours(person, y, ignore_nodate_year=person.get('train_nodate_year'))
        if hours > 0:
            train_hours = min(hours, _n(p.get('train_max_hours'), 50))
            divisor = _n(p.get('train_divisor'), TRAIN_DIVISOR) or TRAIN_DIVISOR
            train_amt = min_wage / divisor * train_hours   # حداقل مزد ماهانه (مبنای فیش) ÷ ۱۷۶ × ساعت
            earn.append(('پاداش آموزش (%s ساعت)' % fa(js_round(train_hours)), R(train_amt)))
            fixed_total += train_amt

    # ---------------- پاداش ارزیابی عملکرد برتر (ماده ۸-الف؛ اسفند، سالانه یک بار)
    eval_amt = 0.0
    if m == int(_n(p.get('train_month'), 12)) and dehyar and eval_top(person, y):
        eval_amt = min_wage * EVAL_BONUS_PCT / 100.0
        earn.append(('پاداش ارزیابی عملکرد برتر (پایان سال)', R(eval_amt)))
        fixed_total += eval_amt

    # ---------------- فوق‌العاده عمران سالانه (ماده ۸-ب) — با ثبت اعتبار عمرانی روی فیش
    omran_amt = 0.0
    if dehyar and _n(entry.get('omran_amount')) > 0:
        omran_amt = construction_bonus(entry.get('omran_amount'), grade, fixed_month)
        if omran_amt > 0:
            earn.append(('فوق‌العاده عمران سالانه (ماده ۸)', R(omran_amt)))
            fixed_total += omran_amt

    # ---------------- پاداش طرح درآمدزا (ماده ۸-ج) — با ثبت درآمد خالص سال اول روی فیش
    rev_amt = 0.0
    if dehyar and _n(entry.get('revenue_income')) > 0:
        rev_amt = revenue_project_bonus(entry.get('revenue_income'), min_wage)
        if rev_amt > 0:
            earn.append(('پاداش طرح درآمدزا (سال اول — ماده ۸)', R(rev_amt)))
            fixed_total += rev_amt

    # ---------------- تشویقی/تنبیهی دستی (کنترل سقف بهره‌وری کارکنان ماده ۸-ب)
    rewards = sum(_n(a_.get('amount')) for a_ in entry.get('adjust') or [] if a_.get('kind') == 'تشویقی')
    if rewards:
        earn.append(('تشویقی / پاداش', R(rewards)))
        fixed_total += rewards
        if not dehyar and bool(p.get('pay_dehyar_productivity', True)):
            pass   # هشدار سقف در staff_bonus_check (ماژول‌محور) داده می‌شود
    allow = fixed_total  # سازگاری با نسخه قبل
    gross = sum(v for _t, v in earn) if earn else 0.0    # ← اصلاح PY-1: جمع دقیق ردیف‌های فیش

    # ---------------- کسورات
    insured = str(person.get('insured', '1')) not in ('0', '', 'False', 'false')
    ins_base = sum(ins_earn) + (rewards if p.get('insure_rewards') else 0)
    insurance = ins_base * _n(p.get('ins_employee_pct')) / 100 if insured else 0.0
    taxable_earn = gross                                   # اصلاح PY-2: همه‌ی مزایا مبنای مالیات
    tax = _tax(taxable_earn - insurance - _n(p.get('tax_exempt')), p.get('tax_brackets') or [])
    late = _n(entry.get('late_minutes')) / 60 * hourly_rate * _n(p.get('late_factor'), 1.0)
    abs_extra = absent * (base / dim if dim else 0.0) * _n(p.get('absence_extra_factor'))
    manual_pen = sum(_n(a_.get('amount')) for a_ in entry.get('adjust') or [] if a_.get('kind') == 'تنبیهی')
    loan = _n(entry.get('loan_installment'))
    other = _n(entry.get('other_deduction'))
    penalties = late + abs_extra + manual_pen
    deductions = insurance + tax + penalties + loan + other

    ded = []
    if insurance > 0:
        ded.append(('بیمه (سهم کارمند)', R(insurance)))
    if tax > 0:
        ded.append(('مالیات', R(tax)))
    if late > 0:
        ded.append(('جریمه تأخیر', R(late)))
    if abs_extra > 0:
        ded.append(('کسر غیبت غیرموجه', R(abs_extra)))
    if manual_pen > 0:
        ded.append(('تنبیهی‌های ثبت‌شده', R(manual_pen)))
    if loan > 0:
        ded.append(('قسط وام / مساعده', R(loan)))
    if other > 0:
        ded.append(('سایر کسورات', R(other)))

    return {'paid_days': round(paid_days, 2), 'work_days': int(work_days), 'base_pay': R(base_pay), 'allowances': R(allow), 'overtime': R(ot_pay),
            'rewards': R(rewards), 'gross': R(gross), 'insurance': R(insurance), 'tax': R(tax),
            'late_penalty': R(late), 'absence_penalty': R(abs_extra), 'manual_penalties': R(manual_pen),
            'penalties': R(penalties), 'loan': R(loan), 'other_deduction': R(other), 'deductions': R(deductions),
            'net': R(gross - deductions),
            'employer_insurance': R(ins_base * _n(p.get('ins_employer_pct')) / 100) if insured else 0,
            'items': {'earn': [(t, v) for t, v in earn if v > 0], 'ded': [x for x in ded if x[1] > 0]},
            'seniority': R(seniority_amt), 'eid': R(eid_amt), 'train': R(train_amt), 'train_hours': round(train_hours, 1),
            'eval_bonus': R(eval_amt), 'omran': R(omran_amt), 'revenue': R(rev_amt),
            'overtime_hours_paid': R(ot_hours), 'overtime_cap': cap,
            'earn_total': R(sum(v for _t, v in earn if v > 0))}


def js_round(x):
    return int(x // 1 + (1 if x - int(x) >= 0.5 else 0)) if x >= 0 else -js_round(-x)


def training_hours(person, year=None, ignore_nodate_year=None):
    """جمع ساعت گواهینامه‌های آموزشی سال مشخص (۰ = همه).
    اصلاح PY-4: گواهی بدون تاریخ فقط تا وقتی حساب می‌شود که سال پرداختشده‌ی آن (train_nodate_year)
    برابر سال فعلی نباشد — یعنی هر گواهی بدون تاریخ فقط یک بار پرداخت می‌شود."""
    total = 0.0
    for c in person.get('training') or []:
        try:
            h = float(en(str(c.get('hours') or '')).replace(',', '').replace('٫', '.')) or 0.0
        except ValueError:
            h = 0.0
        if h <= 0:
            continue
        d = en(str(c.get('date') or ''))[:4]
        if d and year and d != str(year):
            continue
        if not d and ignore_nodate_year not in (None, '', '0'):
            continue    # اصلاح PY-4: گواهی بدون تاریخ قبلاً یک بار پرداخت شده و تکرار نمی‌شود
        total += h
    return total


def _tax(taxable, brackets):
    """مالیات پله‌ای ماهانه؛ بدون جدول یا مبلغ غیرمثبت = صفر."""
    if taxable <= 0 or not brackets:
        return 0.0
    out, low = 0.0, 0.0
    for b in brackets:
        up = _n(b.get('upto'))
        top = up if up > 0 else float('inf')
        if taxable > low:
            out += (min(taxable, top) - low) * _n(b.get('pct')) / 100
        if taxable <= top:
            break
        low = top
    return out


def apply(db, entry):
    """نتیجه‌ی محاسبه را روی رکورد حقوق ماهانه می‌نویسد (فیلدهای فقط‌خواندنی).
    در ماه اسفند، سال مصرف‌شدن گواهی‌های بدون تاریخ هم ثبت می‌شود (اصلاح PY-4)."""
    person = next((x for x in db.get('PS') or [] if str(x.get('id')) == str(entry.get('person'))), None)
    if not person:
        return None
    ym = en(str(entry.get('month') or ''))
    p = params(db)
    c = calc(person, entry, p, annual_params(db, ym[:4] or None))
    entry.update(gross=str(c['gross']), deductions=str(c['deductions']), net=str(c['net']))
    if c.get('train', 0) > 0 and int(ym[5:7] or 0) == int(_n(p.get('train_month'), 12)):
        person['train_nodate_year'] = ym[:4]
    return c


def month_key(y, m):
    return '%04d/%02d' % (y, m)


def current_month():
    y, m, _ = J.parse(J.today())
    return month_key(y, m)


def generate_month(db, ym, user=None):
    """برای همه‌ی پرسنل فعالِ بدون فیش در آن ماه، فیش پیش‌نویس می‌سازد؛ تعداد ایجادشده را برمی‌گرداند.
    در ماه بهمن، پایه سنواتِ پرداخت‌نشده‌ی هر فرد در رکورد پرسنل ثبت می‌شود تا سال بعد تکرار نشود."""
    from . import records as RC
    from .schemas import SCHEMAS
    sch = SCHEMAS['PY']
    have = {(str(x.get('person')), en(str(x.get('month') or ''))) for x in db.get('PY') or []}
    n = 0
    p = params(db)
    annual = annual_params(db, en(str(ym))[:4] or None)
    bahman = int(en(str(ym))[5:7] or 0) == int(_n(p.get('eid_month'), 7))
    for per in db.get('PS') or []:
        if str(per.get('active', '1')) in ('0', ''):
            continue
        if (str(per['id']), ym) in have:
            continue
        r = RC.new_record(db, sch, user, numbered=False)
        parttime = str(per.get('work_type') or WORK_TYPES[0]).strip() == WORK_TYPES[1]
        wd = month_days(ym)
        if parttime:
            wd = parttime_days(p.get('village_population'))   # ماده ۱۷: کارکرد ماهانه پاره‌وقت بر اساس جمعیت
        r.update(person=per['id'], month=ym, status='پیش‌نویس', work_days=str(wd))
        attendance_prefill(db, r)                              # اصلاح PY-5: پیش‌پر کردن از حضور/مرخصی
        RC.assign_number(db, sch, r)
        calc(per, r, p, annual)
        RC.upsert(db, sch, r)
        if bahman and _n(annual.get('seniority_daily')) > 0:
            recorded = per.get('seniority_bases')
            recorded = int(_n(recorded)) if recorded not in (None, '', '0') else 0
            years = service_years(per, '%s/12/29' % en(str(ym))[:4])
            if years > recorded:
                per['seniority_bases'] = years
        n += 1
    return n


def month_report(db, ym):
    """ردیف‌های لیست حقوق یک ماه + جمع کل برای گزارش/Excel."""
    rows, tot = [], {'gross': 0, 'insurance': 0, 'penalties': 0, 'deductions': 0, 'net': 0, 'employer_insurance': 0}
    pr = params(db)
    annual = annual_params(db, en(str(ym))[:4] or None)
    for e in sorted(db.get('PY') or [], key=lambda x: str(x.get('no'))):
        if en(str(e.get('month') or '')) != ym:
            continue
        per = next((x for x in db.get('PS') or [] if str(x['id']) == str(e.get('person'))), None)
        if not per:
            continue
        c = calc(per, e, pr, annual)
        rows.append([' '.join(filter(None, [per.get('name'), per.get('family')])), per.get('position') or '', c['paid_days'],
                     c['gross'], c['insurance'], c['tax'], c['penalties'], c['deductions'], c['net']])
        for k in tot:
            tot[k] += c[k]
    return rows, tot


# ----------------------------------------------------------------------------- فیش حقوقی قابل چاپ (قالب کاربر یا پیش‌فرض)
def person_line(per):
    return ' '.join(x for x in (per.get('name'), per.get('family')) if x)


def slip_vars(db, entry, c=None, per=None):
    """متغیرهای قالب فیش حقوقی (مشترک دسکتاپ و وب)."""
    p = params(db)
    annual = annual_params(db, en(str(entry.get('month') or ''))[:4] or None)
    per = per or next((x for x in db.get('PS') or [] if str(x.get('id')) == str(entry.get('person'))), None)
    if not per:
        return None, None, None
    c = c or calc(per, entry, p, annual)
    wb = wage_base_of(db, per, entry)
    cfg = db.get('cfg') or {}
    org = cfg.get('org') or ''
    ym = en(str(entry.get('month') or ''))
    mtitle = month_title(ym)                                   # «شهریور ۱۴۰۵»
    married = 'متأهل' if str(per.get('married')) in ('1', 'True', 'true') else 'مجرد'
    from .fish_tpl import emblem_uri
    logo_name = str(cfg.get('village') or cfg.get('org') or '').replace('دهیاری', '').strip()
    # ماده ۱۵ اصلاحات ۸٫۰: اگر لوگوی بارگذاری‌شده باشد، مارکر «لوگو» همان را می‌گیرد؛ وگرنه آرم رسمی
    from .brand import logo_data_uri
    logo_html = ''
    try:
        uri = logo_data_uri(db)
        if uri:
            logo_html = '<img src="%s" style="height:78px"/>' % uri
    except Exception:
        logo_html = ''
    if not logo_html:
        logo_html = '<img src="%s" style="height:78px"/>' % emblem_uri(logo_name)
    V = {'لوگو': logo_html, 'دهیاری': fa(org),
         'ماه_سال': fa(mtitle), 'ماه': fa(ym.replace('/', ' / ')), 'عنوان_فیش': fa('فیش حقوقی ' + mtitle),
         'مشخصات_فردی': fa(person_line(per)), 'نام و نام خانوادگی': fa(person_line(per)),
         'کد_پرسنلی': fa(per.get('code') or ''), 'سمت': fa(per.get('position') or ''),
         'شماره_بیمه': fa(per.get('insurance_no') or ''), 'تاریخ_استخدام': fa(per.get('hire_date') or ''),
         'روزهای_کارکرد': fa(c['paid_days']), 'وضعیت_تأهل': married, 'وضعیت_تاهل': married,
         'شماره_حساب': fa(per.get('account') or ''), 'نام_بانک': fa(per.get('bank_name') or ''),
         'مبنای_درصدی': fmt(wb),
         'جمع_مزایا': fmt(c['gross']), 'جمع_کسورات': fmt(c['deductions']), 'خالص_پرداختی': fmt(c['net'])}
    adj = ['%s – %s (%s ریال)%s' % (_esc2(a_.get('kind')), _esc2(a_.get('reason') or ''), fmt(_n(a_.get('amount'))),
                                   (' – ' + fa(a_['date'])) if a_.get('date') else '')
           for a_ in entry.get('adjust') or []]
    V['تشویقی_تنبیهی'] = '<ul class="adjlist">%s</ul>' % ''.join('<li>%s</li>' % x for x in adj) if adj else ''
    V['توضیحات'] = _esc2(entry.get('notes') or '')
    return V, c['items'], per


def _esc2(x):
    return str(x if x is not None else '').replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def slip_body(db, entry):
    """بدنه‌ی HTML یک فیش حقوقی (بدون <html>)؛ None اگر فرد پیدا نشود. قالب فعال کاربر (اگر ثبت شده باشد) استفاده می‌شود."""
    from .fish_tpl import render_fish, fish_template
    V, items, per = slip_vars(db, entry)
    if not V:
        return None
    return render_fish(V, items['earn'], items['ded'], fish_template(db)['html'])


def slips_html(db, entries, autoprint=False):
    """صفحه‌ی کامل HTML یک یا چند فیش (هر فیش در یک صفحه‌ی چاپی)؛ None اگر فیشی ساخته نشود."""
    from .fish_tpl import slips_page
    bodies = [b for b in (slip_body(db, e) for e in entries) if b]
    if not bodies:
        return None
    return slips_page(bodies, autoprint=autoprint)


def month_entries(db, ym):
    return sorted([e for e in db.get('PY') or [] if en(str(e.get('month') or '')) == ym], key=lambda x: str(x.get('no')))


# ============================================================ قالب Word فیش حقوقی (مثل قالب نامه)
SLIP_VARS = [
    ('نام و نام خانوادگی', 'نام پرسنل'), ('کد پرسنلی', ''), ('کد ملی', ''), ('سمت', ''), ('نوع استخدام', ''),
    ('ماه', 'ماه حقوق مثل ۱۴۰۵/۰۸'), ('روز قابل پرداخت', ''), ('روزهای کارکرد ماه', '۳۱/۳۰/۲۹ بر اساس ماه؛ روی فیش قابل تغییر'), ('شماره حساب پرسنل', ''), ('نام بانک پرسنل', ''),
    ('حقوق پایه', ''), ('مزایای ثابت', ''), ('اضافه‌کاری', ''), ('تشویقی', ''),
    ('جمع حقوق و مزایا', ''), ('بیمه', ''), ('مالیات', ''), ('جریمه تأخیر', ''), ('کسر غیبت', ''),
    ('تنبیهی‌ها', ''), ('قسط وام', ''), ('سایر کسورات', ''), ('جمع کسورات', ''),
    ('خالص پرداختی', ''), ('بیمه سهم کارفرما', ''),
    ('نام دهیاری', 'از تنظیمات'), ('حساب دهیاری', 'حساب‌های تعریف‌شده در تنظیمات'),
    ('تاریخ', 'تاریخ امروز'), ('نام امضا کننده', ''), ('سمت امضا کننده', ''), ('توضیحات فیش', ''),
    # مارکرهای ردیف تکرارشونده (ماده ۲۲): سطری که این‌ها را دارد به تعداد آیتم‌های همان شخص تکرار می‌شود
    # (نسخه ۷٫۹: در قالب Word هم کار می‌کنند؛ هر دو املای زیرخط و فاصله معتبر است)
    ('عنوان_مزایا', 'در سطر تکرارشوندهٔ مزایا؛ به تعداد آیتم‌های مزایا تکرار می‌شود'),
    ('مبلغ_مزایا', 'مبلغ همان آیتم مزایا'),
    ('عنوان_کسورات', 'در سطر تکرارشوندهٔ کسورات؛ به تعداد آیتم‌های کسورات تکرار می‌شود'),
    ('مبلغ_کسورات', 'مبلغ همان آیتم کسر'),
    ('پرسنلی کسورات', 'جمع کسورات همان شخص (ماده ۱۰ اصلاحات ۷٫۹)'),
]


def slip_tpl(db, cfg=None):
    """شناسه قالب Word فیش حقوقی انتخاب‌شده در تنظیمات؛ اگر انتخاب نشده باشد اولین قالب «فیش حقوقی»."""
    from .dbmodel import find
    from .templates import default_tpl
    tid = default_tpl(db, 'slip')
    cands = [t for t in db.get('dt') or [] if t.get('cat') == 'slip']
    if tid and str(tid) not in ('', 'none', '0') and find(cands, tid):
        return tid
    return cands[0]['id'] if cands else ''


def slip_map(db, entry, items=None):
    """متغیرهای {{قالب}} یک فیش؛ خروجی: (نام فایل، نقشه‌ی متغیرها، سطرهای حلقه) یا None اگر پرسنل پیدا نشود.
    ماده ۱۰/۲۲ اصلاحات: سطر تکرارشوندهٔ مزایا/کسورات (عنوان_مزایا و ...) در قالب Word هم
    به تعداد آیتم‌های همان شخص تکرار و پر می‌شود؛ هر دو املای زیرخط و فاصله پشتیبانی می‌شود."""
    per = next((x for x in db.get('PS') or [] if str(x.get('id')) == str(entry.get('person'))), None)
    if not per:
        return None
    c = calc(per, entry, params(db), annual_params(db, en(str(entry.get('month') or ''))[:4] or None))
    items = items or c['items']
    cfg = db.get('cfg') or {}
    accs = cfg.get('accounts') or {}
    dehyari_no = '، '.join(' '.join(x for x in (a.get('bank') or '', a.get('no') or '') if x)
                           for a in (accs.get('dehyari') or []) if (a.get('no') or a.get('bank'))) or ''
    sg = None
    try:
        from . import signers as SG
        sg = SG.get(db) if SG.get(db) else None
    except Exception:
        sg = None
    m = {
        'نام و نام خانوادگی': ' '.join(x for x in (per.get('name'), per.get('family')) if x),
        'کد پرسنلی': fa(per.get('code') or ''),
        'کد ملی': fa(per.get('nid') or ''),
        'سمت': per.get('position') or '',
        'نوع استخدام': per.get('emp') or '',
        'ماه': fa(entry.get('month') or ''),
        'روز قابل پرداخت': fa(c['paid_days']),
        'روزهای کارکرد ماه': fa(c.get('work_days') or month_days(entry.get('month'))),
        'شماره حساب پرسنل': fa(per.get('account') or ''),
        'نام بانک پرسنل': fa(per.get('bank_name') or ''),
        'حقوق پایه': fmt(c['base_pay']), 'مزایای ثابت': fmt(c['allowances']), 'اضافه‌کاری': fmt(c['overtime']),
        'تشویقی': fmt(c['rewards']), 'جمع حقوق و مزایا': fmt(c['gross']),
        'بیمه': fmt(c['insurance']), 'مالیات': fmt(c['tax']),
        'جریمه تأخیر': fmt(c['late_penalty']), 'کسر غیبت': fmt(c['absence_penalty']),
        'تنبیهی‌ها': fmt(c['manual_penalties']), 'قسط وام': fmt(c['loan']), 'سایر کسورات': fmt(c['other_deduction']),
        'جمع کسورات': fmt(c['deductions']), 'خالص پرداختی': fmt(c['net']),
        'بیمه سهم کارفرما': fmt(c['employer_insurance']),
        'نام دهیاری': cfg.get('org') or '', 'حساب دهیاری': dehyari_no,
        'تاریخ': fa(J.today()),
        'نام امضا کننده': (cfg.get('name') or (sg or {}).get('name') or ''),
        'سمت امضا کننده': (sg or {}).get('title') or cfg.get('head') or 'دهیار',
        'توضیحات فیش': entry.get('notes') or '',
    }
    # ماده ۱۰ اصلاحات ۷٫۹: مارکرهای حلقه‌ی مزایا/کسورات — هر دو املای زیرخط و فاصله؛
    # «پرسنلی کسورات» هم همان جمع کسورات در نظر گرفته می‌شود تا در قالب بدون مقدار نماند.
    earn, ded = items.get('earn') or [], items.get('ded') or []
    n = max(len(earn), len(ded))
    loop_rows = []
    for i in range(n):
        e = earn[i] if i < len(earn) else ('', '')
        d_ = ded[i] if i < len(ded) else ('', '')
        loop_rows.append({'عنوان_مزایا': str(e[0] or ''), 'مبلغ_مزایا': fmt(e[1]) if e[1] != '' else '',
                          'عنوان_کسورات': str(d_[0] or ''), 'مبلغ_کسورات': fmt(d_[1]) if d_[1] != '' else '',
                          'عنوان مزایا': str(e[0] or ''), 'مبلغ مزایا': fmt(e[1]) if e[1] != '' else '',
                          'عنوان کسورات': str(d_[0] or ''), 'مبلغ کسورات': fmt(d_[1]) if d_[1] != '' else ''})
    joined_e = '، '.join(str(t) for t, _v in earn)
    joined_d = '، '.join(str(t) for t, _v in ded)
    m.update({
        'عنوان_مزایا': joined_e, 'مبلغ_مزایا': '، '.join(fmt(v) for _t, v in earn),
        'عنوان_کسورات': joined_d, 'مبلغ_کسورات': '، '.join(fmt(v) for _t, v in ded),
        'عنوان مزایا': joined_e, 'مبلغ مزایا': '، '.join(fmt(v) for _t, v in earn),
        'عنوان کسورات': joined_d, 'مبلغ کسورات': '، '.join(fmt(v) for _t, v in ded),
        'پرسنلی کسورات': fmt(c['deductions']), 'کسورات پرسنلی': fmt(c['deductions']),
        'پرسنلی_کسورات': fmt(c['deductions']),
    })
    loops = [{'keys': ('عنوان_مزایا', 'مبلغ_مزایا', 'عنوان_کسورات', 'مبلغ_کسورات'), 'rows': loop_rows}] if loop_rows else []
    name = 'فیش-%s-%s.docx' % (fa(entry.get('month') or '').replace('/', '-'), m['نام و نام خانوادگی'] or per.get('code') or 'پرسنل')
    return name.replace('\\', '-').replace('/', '-'), m, loops


def slips_docs_spec(db, entries, tid):
    """spec یک یا چند فیش با قالب Word برای make_docs (چند فیش = خروجی ZIP)؛
    سطرهای تکرارشوندهٔ مزایا/کسورات هم پاس داده می‌شوند (ماده ۱۰ اصلاحات ۷٫۹)."""
    docs = []
    for e in entries:
        pair = slip_map(db, e)
        if pair:
            docs.append({'name': pair[0], 'tid': str(tid), 'map': pair[1], 'loops': pair[2]})
    return {'docs': docs}


def starter_slip_spec(db):
    """فایل Word نمونه برای طراحی قالب فیش حقوقی توسط کاربر."""
    from .blocks import P, flat, header
    blocks = flat(
        header(dict(db['cfg'], sz='A5'), '0'),
        P('فیش حقوق و مزایا – {{ماه}}', {'b': 1, 'j': 'center', 'af': 120}),
        P('نام و نام خانوادگی: {{نام و نام خانوادگی}}          کد پرسنلی: {{کد پرسنلی}}', {'j': 'right'}),
        P('کد ملی: {{کد ملی}}          سمت: {{سمت}}          نوع استخدام: {{نوع استخدام}}', {'j': 'right'}),
        P('روز قابل پرداخت: {{روز قابل پرداخت}}          شماره حساب: {{شماره حساب پرسنل}}', {'j': 'right', 'af': 120}),
        P('حقوق پایه: {{حقوق پایه}} ریال          مزایای ثابت: {{مزایای ثابت}} ریال', {'j': 'right'}),
        P('اضافه‌کاری: {{اضافه‌کاری}} ریال          تشویقی/پاداش: {{تشویقی}} ریال', {'j': 'right'}),
        P('جمع حقوق و مزایا: {{جمع حقوق و مزایا}} ریال', {'b': 1, 'j': 'right'}),
        P('بیمه: {{بیمه}} ریال          مالیات: {{مالیات}} ریال', {'j': 'right'}),
        P('جریمه تأخیر: {{جریمه تأخیر}}          کسر غیبت: {{کسر غیبت}}          تنبیهی‌ها: {{تنبیهی‌ها}}', {'j': 'right'}),
        P('قسط وام: {{قسط وام}}          سایر کسورات: {{سایر کسورات}} ریال', {'j': 'right'}),
        P('جمع کسورات: {{جمع کسورات}} ریال', {'b': 1, 'j': 'right'}),
        P('خالص قابل پرداخت: {{خالص پرداختی}} ریال', {'b': 1, 'j': 'center', 'af': 120}),
        P('امضای دهیار: {{نام امضا کننده}}          امضای دریافت‌کننده: ................................', {'j': 'right'}),
    )
    return 'قالب-نمونه-فیش-حقوقی.docx', {'docs': [{'name': 'قالب-فیش.docx', 'blocks': blocks, 'lh': '0'}]}
