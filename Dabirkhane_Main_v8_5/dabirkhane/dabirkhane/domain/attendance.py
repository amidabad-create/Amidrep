"""محاسبات حضور و غیاب — نسخه ۸٫۳ (بخش ۱۲ سند الزامات).

* فراخوانی وضعیت مرخصی/ماموریت «تأییدشده»ی هر روز از درخواست‌های ثبت‌شده‌ی پرسنل
  (برای دهیار: نیازمند موافقت شورا/بخشدار؛ برای سایر پرسنل ثبت درخواست کافی است)؛
* خلاصه‌ی روزانه (حاضر، تأخیر با مدت، غایب، ماموریت، مرخصی)؛
* گزارش‌های تحلیلی روزانه/ماهانه/سالانه و عملکرد هر پرسنل با خروجی چاپ و اکسل.

مأخذ گزارش‌ها کاربرگ‌های ذخیره‌شده‌ی حضور و غیاب (db['AT']) است؛ «تأخیر» وضعیت مستقلی است
(حاضر با تأخیر) و مجموع دقیقه‌های تأخیر هر نفر گزارش می‌شود."""
from .textutil import en, fa

AT_STATUS = ['حاضر', 'تأخیر', 'مرخصی استحقاقی', 'مرخصی استعلاجی', 'مرخصی بدون حقوق', 'ماموریت', 'غیبت غیرموجه']
PRESENT_LIKE = ('حاضر', 'تأخیر')
LEAVE_STATUS = ('مرخصی استحقاقی', 'مرخصی استعلاجی', 'مرخصی بدون حقوق')

_OK_WORDS = ('موافقت می‌شود', 'تایید می‌شود', 'تأیید می‌شود', 'موافقت میشود', 'تایید میشود')
_NO_WORDS = ('موافقت نمی‌شود', 'تایید نمی‌شود', 'تأیید نمی‌شود')


def _approved(row):
    """ردیف مرخصی/ماموریت تأییدشده است؟ اگر فیلد موافقت خالی باشد = ثبت‌شده (برای پرسنل غیردهیار)."""
    vals = []
    for k in ('council_ok', 'bakhdar_ok'):
        v = str(row.get(k) or '').strip()
        if v:
            vals.append(v)
    if not vals:
        return True
    return any(any(w in v for w in _OK_WORDS) for v in vals) and not all(any(w in v for w in _NO_WORDS) for v in vals)


def covers_day(row, d):
    from .jalali import norm as _norm
    day = _norm(d)
    a, b = _norm(str(row.get('from') or '')), _norm(str(row.get('to') or ''))
    if a and day < a:
        return False
    if b and day > b:
        return False
    if not a and not b:
        return False
    return True


def approved_for_day(db, person, d):
    """وضعیت تأییدشده‌ی این فرد در روز d: (وضعیت AT، ردیف) یا (None, None).
    مرخصی ساعتی هم اگر کل روز را نپوشاند، به‌عنوان مرخصی همان روز در نظر گرفته می‌شود
    تا کاربرگ پیش‌فرض درست داشته باشد؛ ساعت/مدت در فیش حقوق جداگانه لحاظ می‌شود."""
    for skey, prefix in (('leaves', None), ('missions', 'ماموریت')):
        for row in (person or {}).get(skey) or []:
            if not covers_day(row, d) or not _approved(row):
                continue
            if skey == 'missions':
                return 'ماموریت', row
            t = str(row.get('type') or 'استحقاقی')
            st = {'استحقاقی': 'مرخصی استحقاقی', 'استعلاجی': 'مرخصی استعلاجی', 'بدون حقوق': 'مرخصی بدون حقوق'}.get(t, 'مرخصی استحقاقی')
            return st, row
    return None, None


def day_rows(db, d):
    """ردیف‌های حضور یک روز: از کاربرگ ذخیره‌شده؛ اگر ردیفی نبود، از مرخصی/ماموریت تأییدشده پیشنهاد می‌شود."""
    at = {str(r.get('person')): r for r in (db.get('AT') or []) if str(r.get('date') or '') == str(d)}
    out = []
    for p in (db.get('PS') or []):
        if str(p.get('end_date') or '').strip() or str(p.get('active') or '1') not in ('1', 'True', 'true'):
            continue
        pid = str(p.get('id'))
        rec = at.get(pid)
        if rec is None:
            st, row = approved_for_day(db, p, d)
            if st:
                rec = {'date': d, 'person': pid, 'status': st, 'in_time': '', 'out_time': '', 'late_minutes': '', 'notes': ''}
        if rec is not None:
            out.append({'person': pid, 'name': ' '.join(x for x in (p.get('name') or '', p.get('family') or '') if x).strip(),
                        'position': p.get('position') or '', **{k: rec.get(k, '') for k in ('status', 'in_time', 'out_time', 'late_minutes', 'notes')}})
    return out


def day_summary(db, d):
    """خلاصه‌ی روزانه (بخش ۱۲ سند الزامات): تعداد و نام‌های هر وضعیت + مجموع دقیقه تأخیر."""
    rows = day_rows(db, d)
    out = {'present': [], 'late': [], 'absent': [], 'mission': [], 'leave': [], 'late_minutes': 0}
    for r in rows:
        st = str(r.get('status') or '')
        if st == 'تأخیر':
            out['late'].append(r.get('name'))
            try:
                out['late_minutes'] += int(en(str(r.get('late_minutes') or '')).replace(',', '') or 0)
            except ValueError:
                pass
        elif st == 'حاضر':
            out['present'].append(r.get('name'))
        elif st == 'ماموریت':
            out['mission'].append(r.get('name'))
        elif st in LEAVE_STATUS:
            out['leave'].append('%s (%s)' % (r.get('name'), st))
        elif st == 'غیبت غیرموجه':
            out['absent'].append(r.get('name'))
    return out


def report_rows(db, y, m=None, d=None):
    """گزارش تحلیلی (بخش ۱۲ سند الزامات): روزانه/ماهانه/سالانه + عملکرد هر پرسنل.
    خروجی: سرستون‌ها + یک سطر برای هر پرسنل فعال با عملکرد حضور و غیاب."""
    prefix = str(d) if d else ('%s/%02d' % (y, m) if m else str(y))
    stats = {}
    for r in (db.get('AT') or []):
        date = en(str(r.get('date') or ''))
        if not date.startswith(prefix):
            continue
        pid = str(r.get('person'))
        st = str(r.get('status') or '')
        s = stats.setdefault(pid, {'present': 0, 'late': 0, 'late_minutes': 0, 'leave': 0, 'leave_unpaid': 0,
                                   'mission': 0, 'absent': 0})
        if st == 'تأخیر':
            s['late'] += 1
        elif st == 'حاضر':
            s['present'] += 1
        elif st == 'ماموریت':
            s['mission'] += 1
        elif st == 'غیبت غیرموجه':
            s['absent'] += 1
        elif st in LEAVE_STATUS:
            s['leave'] += 1
            if st == 'مرخصی بدون حقوق':
                s['leave_unpaid'] += 1
        try:
            s['late_minutes'] += int(en(str(r.get('late_minutes') or '')).replace(',', '') or 0)
        except ValueError:
            pass
    heads = ['پرسنل', 'سمت', 'حاضر', 'تأخیر', 'مجموع تأخیر (دقیقه)', 'مرخصی', 'مرخصی بدون حقوق', 'ماموریت', 'غیبت']
    rows = []
    for p in (db.get('PS') or []):
        pid = str(p.get('id'))
        s = stats.get(pid)
        if s is None:
            continue
        name = ' '.join(x for x in (p.get('name') or '', p.get('family') or '') if x).strip()
        rows.append([name, p.get('position') or '', s['present'], s['late'], s['late_minutes'],
                     s['leave'] - s['leave_unpaid'], s['leave_unpaid'], s['mission'], s['absent']])
    rows.sort(key=lambda x: str(x[0]))
    return heads, rows


# ------------------------------------------------------------------ برگه تحلیل ماهانه (بازخورد حضور و غیاب)
MONTH_DAYS = {1: 31, 2: 31, 3: 31, 4: 30, 5: 31, 6: 30, 7: 30, 8: 30, 9: 30, 10: 30, 11: 30, 12: 29}


def month_days(y, m):
    try:
        return MONTH_DAYS.get(int(m), 30)
    except (TypeError, ValueError):
        return 30


def monthly_matrix(db, y, m):
    """برگه تحلیل ماه حضور و غیاب (بازخورد کاربر):
    ساختار «گروه ستون per پرسنل»: هر پرسنل ۵ زیرستون (حاضر، غایب، مرخصی، ماموریت، تأخیر) و
    ردیف‌ها روزهای ماه (۱ تا پایان ماه) + ردیف آخر «جمع».
    مقادیر: حاضر «*»؛ غایب/مرخصی/ماموریت «1»؛ تأخیر مدت به دقیقه (مثلاً 15).
    خروجی: (persons, ndays, grid) — persons=[{'code','name'}]، grid[day_index][person_index] = dict."""
    prefix = '%s/%02d' % (y, int(m) if str(m).strip().lstrip('-').isdigit() else m)
    nd = month_days(y, m)
    staff = []
    for p in (db.get('PS') or []):
        if str(p.get('end_date') or '').strip() or str(p.get('active') or '1') not in ('1', 'True', 'true'):
            continue
        staff.append({'id': str(p.get('id')), 'code': str(p.get('code') or ''),
                      'name': ' '.join(x for x in (p.get('name') or '', p.get('family') or '') if x).strip() or 'بدون نام'})
    staff.sort(key=lambda x: (en(str(x.get('code') or '9999')), x['name']))
    at = {}
    for r in (db.get('AT') or []):
        d = en(str(r.get('date') or ''))
        if d.startswith(prefix):
            at[(str(r.get('person')), d)] = r
    grid = []
    for day in range(1, nd + 1):
        d = '%s/%02d' % (y, int(m)) + '/%02d' % day
        row = []
        for p in staff:
            rec = at.get((p['id'], d))
            st = str((rec or {}).get('status') or '')
            cell = {'present': '', 'absent': '', 'leave': '', 'mission': '', 'late': ''}
            if st == 'حاضر':
                cell['present'] = '*'
            elif st == 'تأخیر':
                cell['present'] = '*'
                try:
                    cell['late'] = int(en(str((rec or {}).get('late_minutes') or '')).replace(',', '') or 0)
                except ValueError:
                    cell['late'] = 0
            elif st == 'غیبت غیرموجه':
                cell['absent'] = 1
            elif st == 'ماموریت':
                cell['mission'] = 1
            elif st in LEAVE_STATUS:
                cell['leave'] = 1
            row.append(cell)
        grid.append(row)
    totals = []
    for pi in range(len(staff)):
        t = {'present': 0, 'absent': 0, 'leave': 0, 'mission': 0, 'late': 0}
        for row in grid:
            c = row[pi]
            t['present'] += 1 if c['present'] else 0
            t['absent'] += 1 if c['absent'] else 0
            t['leave'] += 1 if c['leave'] else 0
            t['mission'] += 1 if c['mission'] else 0
            t['late'] += int(c['late'] or 0)
        totals.append(t)
    return staff, nd, grid, totals


def matrix_row_labels(nd):
    """برچسب ردیف‌های برگه: شماره روزها + ردیف جمع."""
    return [fa(day) for day in range(1, nd + 1)] + ['جمع']


def hm_to_minutes(v):
    """«۲:۱۵» یا «2:30» یا «۴۵» → دقیقه (None اگر خالی/نامعتبر) — بازخورد حضور و غیاب ۸٫۴."""
    t = en(str(v or '')).strip().replace('٫', '.')
    if not t:
        return None
    try:
        if ':' in t:
            hh, mm = t.split(':')[:2]
            return int(hh or 0) * 60 + int(mm or 0)
        return int(float(t))
    except (ValueError, IndexError):
        return None


def minutes_to_hm(mins):
    """دقیقه → نمایش «ساعت:دقیقه» فارسی؛ خروجی '' برای صفر/نامعتبر."""
    try:
        mins = int(mins or 0)
    except (TypeError, ValueError):
        return ''
    if mins <= 0:
        return ''
    return fa('%d:%02d' % (mins // 60, mins % 60))
