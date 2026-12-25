"""ورود پرسنل از Excel (با فایل نمونه). بدون Qt؛ مشترک دسکتاپ و وب."""
import io

from . import records as RC
from .schemas import PS_EMP, PS_POSITIONS, SCHEMAS
from .textutil import en, norm_key

COLS = [('name', 'نام'), ('family', 'نام خانوادگی'), ('nid', 'کد ملی'), ('phone', 'شماره همراه'), ('position', 'سمت'), ('emp', 'نوع استخدام'),
        ('work_type', 'نوع همکاری'), ('education', 'آخرین مدرک تحصیلی'), ('hire_date', 'تاریخ شروع به کار'), ('base_salary', 'حقوق پایه ماهانه (ریال)'),
        ('married', 'متأهل (بله/خیر)'), ('children', 'تعداد فرزند'), ('tech_fin', 'نیروی مالی/فنی (بله/خیر)'),
        ('extra_dehyaris', 'تعداد دهیاری‌های دیگر (نیروی مشترک)'), ('insured', 'مشمول بیمه (بله/خیر)'), ('insurance_no', 'شماره بیمه'),
        ('bank_name', 'نام بانک'), ('account', 'شماره حساب / شبا')]
_YES = {'بله', 'بلی', 'آری', 'yes', 'y', '1', 'true', 'متاهل', 'متأهل', 'دارد'}
_NO = {'خیر', 'نه', 'no', 'n', '0', 'false', 'مجرد', 'ندارد'}


def sample_rows():
    return [['علی', 'رضایی', '0012345679', '09121234567', 'متصدی امور دفتری', 'قراردادی', 'تمام‌وقت', 'لیسانس', '1404/01/15', '120000000', 'بله', '2', 'بله', '', 'بله', '', 'بانک ملی', 'IR120120000000001234567899'],
            ['مریم', 'احمدی', '0098765434', '09351234567', 'کارگر خدمات', 'روزمزد', 'تمام‌وقت', 'دیپلم', '1404/06/01', '90000000', 'خیر', '0', 'خیر', '0', 'بله', '', '', '']]


def sample_xlsx():
    """فایل نمونه‌ی Excel با دو ردیف مثال و برگه‌ی راهنما (مقدارهای مثال را پاک یا ویرایش کنید)."""
    from ..services.xlsx_export import build_xlsx
    guide = [['نام و نام خانوادگی اجباری است؛ بقیه‌ی ستون‌ها اختیاری‌اند.'], ['سمت یکی از: ' + '، '.join(PS_POSITIONS)],
             ['نوع استخدام یکی از: ' + '، '.join(PS_EMP)], ['تاریخ شروع به شکل ۱۴۰۴/۰۱/۱۵ (شمسی)'],
             ['مبلغ‌ها به ریال و بدون جداکننده (ویرگول مجاز است)'], ['متأهل و مشمول بیمه: بله / خیر'],
             ['اگر کد ملی قبلاً در بانک پرسنل باشد، همان ردیف نادیده گرفته می‌شود (تکراری نمی‌سازد).']]
    return build_xlsx([('پرسنل', [h for _, h in COLS], sample_rows()), ('راهنما', ['راهنمای پر کردن'], guide)])


def _cell(v):
    if v is None:
        return ''
    if isinstance(v, float) and v == int(v):
        v = int(v)
    return str(v).strip()


def parse_xlsx(data):
    """(رکوردهای ورودی، خطاها)؛ ردیف‌های ناقص با شماره‌ی ردیف گزارش می‌شوند."""
    from openpyxl import load_workbook
    try:
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception:
        raise ValueError('فایل Excel معتبر نیست (باید xlsx باشد).')
    ws = wb[wb.sheetnames[0]]
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise ValueError('فایل خالی است.')
    head = [norm_key(_cell(c)) for c in rows[0]]
    idx = {}
    for key, label in COLS:
        for i, h in enumerate(head):
            if h and (h == norm_key(label) or h == norm_key(label.split(' (')[0])):
                idx[key] = i
                break
    if 'name' not in idx or 'family' not in idx:
        raise ValueError('سرستون‌های «نام» و «نام خانوادگی» پیدا نشد؛ از فایل نمونه استفاده کنید.')
    out, errs = [], []
    for n, r in enumerate(rows[1:], 2):
        g = lambda k: _cell(r[idx[k]]) if k in idx and idx[k] < len(r) else ''  # noqa: E731
        if not any(_cell(c) for c in r):
            continue
        if not g('name') or not g('family'):
            errs.append('ردیف %d: نام و نام خانوادگی لازم است.' % n)
            continue
        rec = {k: g(k) for k, _ in COLS}
        for k in ('married', 'insured', 'tech_fin'):
            v = norm_key(rec[k]) if rec[k] else ''
            rec[k] = '1' if v in _YES else '0' if v in _NO else ('1' if k == 'insured' and not v else '')
        if rec['position'] and rec['position'] not in PS_POSITIONS:
            rec['notes'] = 'سمت در فایل: ' + rec['position']
            rec['position'] = 'سایر'
        if rec['emp'] and rec['emp'] not in PS_EMP:
            errs.append('ردیف %d: نوع استخدام «%s» نامعتبر است (نادیده گرفته شد).' % (n, rec['emp']))
            rec['emp'] = ''
        # اصلاح SE-3: هشدار checksum کد ملی در ورود گروهی
        from .textutil import nid_state
        _st = nid_state(rec.get('nid'))
        if _st == 'short' and rec.get('nid'):
            errs.append('ردیف %d: کد ملی باید ۱۰ رقم باشد.' % n)
        elif _st == 'sum':
            errs.append('ردیف %d: کد ملی با الگوریتم کنترل نمی‌خواند (ذخیره شد؛ بررسی کنید).' % n)
        out.append((n, rec))
    return out, errs


def import_into(db, parsed, user=None):
    """رکوردهای معتبر را اضافه می‌کند؛ (تعداد افزوده، فهرست پیام‌های ردیف‌های ردشده)."""
    sch = SCHEMAS['PS']
    have = {en(str(x.get('nid') or '')) for x in db.get('PS') or [] if x.get('nid')}
    added, msgs = 0, []
    for n, rec in parsed:
        nid = en(rec.get('nid') or '')
        if nid and nid in have:
            msgs.append('ردیف %d: کد ملی %s قبلاً ثبت شده است (نادیده گرفته شد).' % (n, nid))
            continue
        r = RC.new_record(db, sch, user)
        r.update({k: v for k, v in rec.items() if v not in (None, '')})
        r['active'] = '1'
        errs = RC.validate(db, sch, r)
        if errs:
            msgs.append('ردیف %d: %s' % (n, '؛ '.join(errs)))
            continue
        RC.upsert(db, sch, r)
        if nid:
            have.add(nid)
        added += 1
    return added, msgs
