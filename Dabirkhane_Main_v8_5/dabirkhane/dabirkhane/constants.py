"""ثابت‌های مشترک (بدون وابستگی به دیسک)."""
LISTS = ['L', 'S', 'P', 'tpl', 'dt', 'R', 'E', 'H', 'T', 'A', 'AM', 'PR', 'FN', 'PJ', 'CP', 'CT', 'OR', 'CU', 'WF', 'TD', 'AU', 'PS', 'PY', 'AT', 'BS',
         'HH', 'DL', 'PL', 'MF', 'SV', 'GEO', 'BIN', 'SG', 'SQ', 'SH', 'PT', 'J']
# فهرست‌هایی که فقط دهیار می‌بیند و کاربر دهیاری نمی‌تواند تغییر دهد
DEHYAR_ONLY = ('FN', 'CT', 'PS', 'PY', 'AT', 'PL', 'MF', 'BIN', 'PT', 'J')
DOCX_MIME = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
ROLE_NAMES = {'dehyar': 'دهیار', 'clerk': 'کاربر دهیاری', 'council': 'شورا'}

# بخش‌هایی که دهیار می‌تواند برای هر کاربر جداگانه مجاز یا ممنوع کند (کلید سربرگ، عنوان). «داشبورد» همیشه مجاز است
# و «کاربران» فقط برای دهیار است.
SECTIONS = [('todo', 'برنامه‌ها'), ('dailylog', 'اقدامات روزانه'), ('letters', 'نامه‌ها'), ('permit', 'پروانه ساخت'), ('properties', 'بانک املاک'),
            ('map', 'نقشه (نسخه وب)'), ('residents', 'بانک اهالی'), ('households', 'خانوارها'), ('complaints', 'درخواست‌ها و شکایات'),
            ('projects', 'پروژه‌های عمرانی'), ('contracts', 'قراردادها'), ('finance', 'امور مالی'), ('journal', 'سند جاری'),
            ('services', 'خدمات و کارکرد ماشین‌آلات'), ('council', 'شورا'), ('plans', 'برنامه‌های سال آتی'), ('resolutions', 'مصوبات و رأی‌گیری (وب)'),
            ('cashbox', 'تنخواه‌گردان'), ('parties', 'طرف‌های حساب'), ('assets', 'اموال و تأسیسات'), ('orgs', 'بانک دستگاه‌ها'),
            ('cultural', 'فرهنگی و اجتماعی'), ('referrals', 'ارجاعات'),
            ('attendance', 'حضور و غیاب پرسنل (بدون حقوق و مزایا)'),
            ('personnel', 'پرسنل (فهرست، حضور و غیاب، مرخصی، حقوق)'),
            ('clearances', 'مفاصاحساب‌ها'), ('crisis', 'بحران و آتش‌نشانی'),
            ('reports', 'گزارش‌ها'), ('tpl', 'نمونه‌ها'), ('set', 'تنظیمات')]
SECTION_KEYS = tuple(k for k, _ in SECTIONS)
# فهرست‌های داده‌ای که فقط با مجوز بخش مربوط برای کاربر دهیاری باز می‌شوند
COUNCIL_LISTS = ('S', 'R', 'T', 'A', 'AM')
TAB_LISTS = {'council': COUNCIL_LISTS, 'resolutions': COUNCIL_LISTS, 'finance': ('FN', 'BS'), 'contracts': ('CT',),
             'attendance': ('PS', 'AT'), 'personnel': ('PS', 'PY', 'AT'), 'payroll': ('PS', 'PY', 'AT'), 'dailylog': ('DL',), 'households': ('HH',),
             'plans': ('PL',), 'clearances': ('MF',), 'services': ('SV',), 'social': ('SG', 'SQ', 'SH'), 'crisis': ('CF', 'FI'),
             'parties': ('PT',), 'journal': ('J',)}
CLERK_DENIED_TABS = ('council', 'users', 'cashbox', 'assets', 'finance', 'journal', 'parties', 'contracts', 'audit', 'backup', 'resolutions',
                     'personnel', 'payroll', 'plans', 'clearances')


# کلیدهای قدیمی دسترسی که بعد از یکپارچه‌شدن «پرسنل» (بازخورد ۷) همچنان معتبرند:
# کاربرانی که قبلاً به منشی «حضور و غیاب» یا «حقوق و دستمزد» جداگانه دسترسی داده بودند،
# پس از ارتقا همان دسترسی را داخل هاب پرسنل خواهند داشت.
# نسخه ۸٫۵ (بازخورد ۴): کلید «attendance» اکنون کلید رسمی بخش است — فقط حضور و غیاب و مرخصی،
# بدون فیش حقوق (PY)؛ «payroll» همان دسترسی کامل حقوق می‌ماند.
LEGACY_PERM_KEYS = ('payroll',)


def clean_perms(perms):
    """فهرست دسترسی را به کلیدهای معتبر محدود می‌کند؛ None یعنی «طبق نقش»."""
    if perms is None:
        return None
    ok = set(SECTION_KEYS) | set(LEGACY_PERM_KEYS)
    return [k for k in perms if k in ok]
