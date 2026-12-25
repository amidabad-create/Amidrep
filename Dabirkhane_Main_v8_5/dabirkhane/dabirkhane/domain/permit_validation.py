"""اعتبارسنجی کمکی پرونده پروانه؛ بدون تحمیل ضوابط حقوقی/محلیِ تأییدنشده."""
import re

from .textutil import en, num


def _digits(value):
    return re.sub(r'\D', '', en(str(value or '')))


def valid_national_id(value):
    s = _digits(value)
    if not s:
        return True  # خالی بودن جداگانه در فیلدهای ضروری بررسی می‌شود
    if len(s) != 10 or len(set(s)) == 1:
        return False
    check = int(s[-1])
    total = sum(int(s[i]) * (10 - i) for i in range(9)) % 11
    return (total < 2 and check == total) or (total >= 2 and check == 11 - total)


def validate_permit(p, db, required_names=None):
    """خروجی: دو فهرست errors و warnings؛ هشدارها مانع ذخیره نیستند."""
    vals = p.get('vals') or {}
    errors, warnings = [], []

    nid = vals.get('کد ملی') or vals.get('کد ملی مالک')
    if nid and not valid_national_id(nid):
        errors.append('کد ملی واردشده معتبر نیست.')

    for key, value in vals.items():
        if any(x in key for x in ('مساحت', 'طول ', 'عرض ', 'ارتفاع', 'درصد', 'تعداد')) and str(value or '').strip():
            x = num(value)
            if x < 0:
                errors.append(f'مقدار فیلد «{key}» نمی‌تواند منفی باشد.')

    if required_names:
        missing = [x for x in required_names if not str(vals.get(x) or '').strip()]
        if missing:
            warnings.append('فیلدهای ضروری تکمیل نشده‌اند: ' + '، '.join(dict.fromkeys(missing)))

    # کنترل‌های سازگاری داده‌های طبقات، بدون تعیین سقف قانونی ساخت
    for floor_index, floor in (p.get('fl') or {}).items():
        for row_index, row in enumerate((floor or {}).get('rows') or [], 1):
            area = str(row.get('area') or '').strip()
            units = str(row.get('units') or '').strip()
            use = str(row.get('use') or '').strip()
            if any((area, units, use)) and not use:
                warnings.append(f'کاربری طبقه {floor_index}، ردیف {row_index} انتخاب نشده است.')
            if area and num(area) <= 0:
                errors.append(f'مساحت ردیف {row_index} در طبقه {floor_index} باید بیشتر از صفر باشد.')
            if units and num(units) < 0:
                errors.append(f'تعداد واحد ردیف {row_index} در طبقه {floor_index} منفی است.')

    inquiry_list = p.get('inquiries') or []
    for i, item in enumerate(inquiry_list, 1):
        if item.get('status') == 'دریافت شده':
            if not str(item.get('number') or '').strip():
                warnings.append(f'استعلام شماره {i} دریافت‌شده است، اما شماره پاسخ ثبت نشده.')
            if not str(item.get('date') or '').strip():
                warnings.append(f'استعلام شماره {i} دریافت‌شده است، اما تاریخ پاسخ ثبت نشده.')

    return {'errors': list(dict.fromkeys(errors)), 'warnings': list(dict.fromkeys(warnings))}
