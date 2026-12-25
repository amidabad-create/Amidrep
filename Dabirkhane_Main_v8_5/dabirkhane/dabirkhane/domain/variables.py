"""متغیرهای قالب‌ها: استخراج {{نام}}، پر کردن، و گروه‌بندی فیلدهای فرم."""
import re

from .seeds import OPT

LETTER_HEADS = [('0', 'بدون سربرگ'), ('1', 'سربرگ ساده (خط‌دار)'), ('2', 'سربرگ قاب‌دار رسمی'), ('3', 'سربرگ نواری رنگی')]
PAPER_SIZES = ['A4', 'A5', 'A3', 'Letter']

_VAR_RE = re.compile(r'\{\{([^}]+)\}\}')
_COND_RE = re.compile(r'\{\{#([^}]+)\}\}([\s\S]*?)\{\{/\1\}\}')
_OPT_RE = re.compile(r'\{\{@([^}]+)\}\}')


def tvars(t):
    """نام متغیرهای یک قالب متنی به ترتیب ظهور."""
    s = '\n'.join([t.get('who') or '', t.get('sub') or '', t.get('txt') or ''])
    out = []
    for m in _VAR_RE.finditer(s):
        k = m.group(1).strip()
        if not k or k[0] in '#/':
            continue
        if k[0] == '@':
            k = k[1:].strip()
        if k not in out:
            out.append(k)
    return out


def _cond_sub(m, v):
    kk = m.group(1).strip()
    f = v.get('__' + kk)
    on = (f == '1') if f is not None else bool(v.get(kk))
    return m.group(2) if (on or re.match(r'^نام پدر', kk)) else ''


def apply_conditions(s, v):
    """فقط بلوک‌های شرطی {{#k}}…{{/k}} را اعمال می‌کند."""
    return _COND_RE.sub(lambda m: _cond_sub(m, v), '' if s is None else str(s))


def selected_options(s, v):
    """{{@k}} را فقط با گزینه‌ی انتخاب‌شده جایگزین می‌کند (برای نسخه‌ی فشرده)؛ بدون انتخاب: متن خالی."""
    def opt(m):
        k = m.group(1).strip()
        val = str(v.get(k) or '').strip()
        if val == 'سایر' and v.get(k + ' سایر'):
            val = 'سایر: ' + str(v[k + ' سایر'])
        return val
    return _OPT_RE.sub(opt, '' if s is None else str(s))


def fill(s, v, blank=False, bold=False):
    """جایگزینی {{متغیر}}، بلوک‌های شرطی {{#k}}…{{/k}} و گزینه‌ها {{@k}}."""
    s = '' if s is None else str(s)

    def cond(m):
        return _cond_sub(m, v)

    def opt(m):
        k = m.group(1).strip()
        res = []
        for o in OPT.get(k, []):
            chosen = v.get(k) == o
            extra = ': ' + v[k + ' سایر'] if chosen and o == 'سایر' and v.get(k + ' سایر') else ''
            res.append(('☒ ' if chosen else '☐ ') + o + extra)
        return '  '.join(res)

    def var(m):
        k = m.group(1).strip()
        x = v.get(k)
        if x is None or str(x).strip() == '':
            return '...............' if blank else m.group(0)
        return '\u0001%s\u0002' % x if bold else str(x)

    s = _COND_RE.sub(cond, s)
    s = _OPT_RE.sub(opt, s)
    return _VAR_RE.sub(var, s)


def boldify(s):
    return re.sub('«([^»]*)»', lambda m: '\u0001%s\u0002' % m.group(1), '' if s is None else str(s))


# ---------------------------------------------------------------- گروه‌بندی فیلدهای پرونده
DIRS = ['شمال', 'جنوب', 'شرق', 'غرب']
DIR_KEYS = ['طول', 'حد', 'ابعاد سند', 'ابعاد موجود', 'عرض گذر', 'ابعاد باقیمانده', 'ابعاد', 'اصلاحی', 'گذر']
DIR_RE = re.compile(r'^(طول|حد|ابعاد سند|ابعاد موجود|عرض گذر|ابعاد باقیمانده|ابعاد|اصلاحی|گذر) (شمال|جنوب|شرق|غرب)$')
COORD_RE = re.compile(r'^(X|Y) (نقطه [۱-۴]|نقطه موقعیت ملک|مرکز زمین)$')
COORD_POINTS = ['نقطه ۱', 'نقطه ۲', 'نقطه ۳', 'نقطه ۴', 'نقطه موقعیت ملک']

GROUPS = [('owner', 'اطلاعات مالک'), ('other', 'اطلاعات پروانه ساخت'), ('property', 'اطلاعات ملک'),
          ('building', 'اطلاعات سازه و ساختمان'), ('engineers', 'اطلاعات مهندسین')]

_PROP_RE = re.compile('شمال|جنوب|شرق|غرب|حدود|ابعاد|پلاک ثبتی|مساحت زمین|نشانی ملک|خیابان|کوچه|پلاک ساختمانی|کد پستی|مختصات|نقطه [۱-۴]|مرکز زمین|نقطه موقعیت ملک|عرض گذر|اصلاحی|وضعیت موجود ملک|وضعیت درختکاری|سند')
_BLD_RE = re.compile('طبقه|واحد|زیربنا|مساحت|کاربری|سازه|سقف|نما|تراکم|اشغال|ارتفاع|پارکینگ|ساختمان|مصالح|صرفه‌جویی|زلزله|تعداد')
_OWN_RE = re.compile('مالک|متقاضی|پدر|شناسنامه|کد ملی|تلفن|موبایل|تماس|وکیل|وکالت|نشانی|خانوادگی|تولد|شغل')
OWNER_FIELD_RE = re.compile(r'مالک|متقاضی|پدر|شناسنامه|کد ملی|تلفن|موبایل|همراه|تماس|تولد|شغل|وکیل|وکالت|^نشانی$|^آدرس$|^کد پستی$')
WIDE_RE = re.compile('نشانی|توضیحات|آدرس|شرح|سایر')


def group_of(v, roles):
    if any(v in fields for fields in roles.values()):
        return 'engineers'
    if DIR_RE.match(v) or COORD_RE.match(v) or _PROP_RE.search(v):
        return 'property'
    if _BLD_RE.search(v):
        return 'building'
    if _OWN_RE.search(v):
        return 'owner'
    return 'other'
