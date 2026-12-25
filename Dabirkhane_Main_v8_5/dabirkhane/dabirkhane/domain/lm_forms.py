# -*- coding: utf-8 -*-
"""فرم‌های رسمی مرخصی و ماموریت روزانه دهیاری (ماده ۱۴ اصلاحات ۸٫۰).

چهار فرم رسمی طبق نمونه‌های پیوست کاربر (بخش مرکزی — ماده ۹ آیین‌نامه استخدامی دهیاری‌های
کشور مصوب ۱۳۸۲ و ماده ۱۶ اساسنامه تشکیلات و سازمان دهیاری‌ها مصوب ۱۳۸۰):
  * مرخصی روزانه کارکنان دهیاری (۲ نسخه)
  * ماموریت روزانه کارکنان دهیاری (۲ نسخه)
  * درخواست مرخصی روزانه دهیار (۴ نسخه — با موافقت شورا و تایید بخشدار)
  * ماموریت روزانه دهیار (۴ نسخه — با موافقت شورا و تایید بخشدار)
خروجی هر تابع متن DSL فرم است (مثل فرم‌های پروانه) و با همان موتور Word/PDF چاپ می‌شود.
سابقه‌ی مرخصی/ماموریت هر پرسنل در زیرجدول‌های «leaves» و «missions» رکورد پرسنل (PS) است.
"""
from . import jalali as J
from .textutil import fa, num

ON = '☑'
OFF = '☐'

LEAVE_TYPES = ['استحقاقی', 'استعلاجی']
MISSION_REQUESTS = ['صدور حکم ماموریت', 'تمدید ماموریت']
MISSION_KINDS = ['انفرادی', 'گروهی']
ACCOM = ['تامین شده است', 'تامین نشده است']
ACTIVITY = ['تمام وقت', 'پاره وقت']

LEAVE_FIELDS = ['type', 'from', 'to', 'days', 'docs', 'status', 'note']
MISSION_FIELDS = ['request', 'mkind', 'subject', 'place', 'from', 'to', 'days', 'accom', 'vehicle', 'note']


def _mark(choices, value):
    """مربع تیک‌دار/تک‌دار برای گزینه‌ها؛ مقدار ثبت‌شده ☑ می‌گیرد."""
    out = []
    for c in choices:
        out.append((ON if str(value or '').strip() == c else OFF) + ' ' + c)
    return '   '.join(out)


def _days(row):
    d = num(row.get('days'))
    if d:
        return int(d)
    a, b = J.norm(row.get('from')), J.norm(row.get('to'))
    if a and b:
        try:
            return J.days_between(a, b) + 1
        except Exception:
            return ''
    return ''


def _head(db):
    c = db.get('cfg') or {}
    return ['@r دهیاری: ' + fa(c.get('org') or c.get('village') or '') + ' | بخش: ' + fa(c.get('bakhsh') or c.get('dehestan') or '') +
            ' | شهرستان: ' + fa(c.get('shahrestan') or '') + ' | استان: ' + fa(c.get('province') or '')]


def _person(person):
    n = ' '.join(x for x in (person.get('name') or '', person.get('family') or '') if x)
    return n or '—'


def _dates(row):
    """سطر تاریخ شروع/خاتمه/مدت."""
    d = _days(row)
    return '@r تاریخ شروع: ' + fa(J.norm(row.get('from')) or '....') + ' | تاریخ خاتمه: ' + fa(J.norm(row.get('to')) or '....') + \
           ' | مدت: ' + (fa(d) + ' روز' if d != '' else '.... روز')


def _leave_body(db, person, row):
    L = _head(db)
    L += ['@r سمت: ' + fa(person.get('position') or '....') + ' | نام و نام خانوادگی: ' + fa(_person(person)),
          _dates(row),
          '@r نوع مرخصی:   ' + _mark(LEAVE_TYPES, row.get('type')),
          '@r مدارک پیوست مرخصی استعلاجی: ' + fa(str(row.get('docs') or '').strip() or '—')]
    return L


def _mission_body(db, person, row):
    L = _head(db)
    L += ['@r سمت: ' + fa(person.get('position') or '....') + ' | نام و نام خانوادگی: ' + fa(_person(person)),
          '@r نوع درخواست:   ' + _mark(MISSION_REQUESTS, row.get('request')),
          '@r نوع ماموریت:   ' + _mark(MISSION_KINDS, row.get('mkind')),
          '@r موضوع ماموریت: ' + fa(str(row.get('subject') or '').strip() or '....') + ' | محل ماموریت: ' + fa(str(row.get('place') or '').strip() or '....'),
          _dates(row),
          '@r محل اقامت:   ' + _mark(ACCOM, row.get('accom')),
          '@r وسیله رفت و برگشت: ' + fa(str(row.get('vehicle') or '').strip() or '....')]
    return L


NOTE_9 = ('این فرم در راستای اجرای ماده ۹ آیین‌نامه استخدامی دهیاری‌های کشور مصوب ۱۳۸۲ و اجرای ضوابط مربوط '
          'به مرخصی مندرج در قانون کار و تامین اجتماعی تهیه شده است.')
NOTE_16 = ('این فرم در راستای اجرای ماده ۱۶ اساسنامه، تشکیلات و سازمان دهیاری‌ها مصوب ۱۳۸۰ و اجرای ضوابط '
           'مربوط به مرخصی مندرج در قانون کار و تامین اجتماعی تهیه شده است.')
NOTE_SELF = 'فرد متقاضی باید به‌طریق مقتضی قبل از درخواست مرخصی از استحقاق خود برای استفاده از مرخصی مورد نظر اطمینان یابد.'


def _fsize(lines):
    """اندازه‌ی قلم متناسب با حجم فرم (نیم‌پوینت Word)."""
    return 20 if len(lines) < 22 else 18


def leave_staff_dsl(db, person, row):
    """فرم درخواست مرخصی روزانه کارکنان دهیاری — ۲ نسخه."""
    L = ['@sz %d' % _fsize([]), '@c بسمه تعالی', '@t فرم درخواست مرخصی روزانه کارکنان دهیاری']
    L += _leave_body(db, person, row)
    L += ['@h نام و نام خانوادگی دهیار: ' + fa((db.get('cfg') or {}).get('name') or '....') + ' | تاریخ، امضا و مهر دهیاری: ............',
          '@smallcenter[20] ' + NOTE_SELF,
          '@smallcenter[20] ' + NOTE_9,
          '@smallcenter[20] این فرم در ۲ نسخه تنظیم و هر نسخه حکم واحد را دارد و پس از امضا، مهر و ثبت معتبر خواهد بود. '
          '(متقاضی و دهیاری موظف به حفظ و نگهداری نسخه‌های امضا شده می‌باشند).',
          '@pb', '@c بسمه تعالی', '@t فرم درخواست مرخصی روزانه کارکنان دهیاری (نسخه دوم)']
    L += _leave_body(db, person, row)
    L += ['@h نام و نام خانوادگی دهیار: ' + fa((db.get('cfg') or {}).get('name') or '....') + ' | تاریخ، امضا و مهر دهیاری: ............',
          '@smallcenter[20] ' + NOTE_SELF,
          '@smallcenter[20] ' + NOTE_9,
          '@smallcenter[20] این فرم در ۲ نسخه تنظیم و هر نسخه حکم واحد را دارد و پس از امضا، مهر و ثبت معتبر خواهد بود. '
          '(متقاضی و دهیاری موظف به حفظ و نگهداری نسخه‌های امضا شده می‌باشند).']
    return '\n'.join(L)


def mission_staff_dsl(db, person, row):
    """فرم ماموریت روزانه کارکنان دهیاری — ۲ نسخه."""
    L = ['@sz %d' % _fsize([]), '@c بسمه تعالی', '@t فرم ماموریت روزانه کارکنان دهیاری']
    L += _mission_body(db, person, row)
    L += ['@h نام و نام خانوادگی دهیار: ' + fa((db.get('cfg') or {}).get('name') or '....') + ' | تاریخ، امضا و مهر دهیاری: ............',
          '@smallcenter[20] ' + NOTE_9,
          '@smallcenter[20] این فرم در ۲ نسخه تنظیم و هر نسخه حکم واحد را دارد و پس از امضا، مهر و ثبت معتبر خواهد بود. '
          '(متقاضی و دهیاری موظف به حفظ و نگهداری نسخه‌های امضا شده می‌باشند).',
          '@pb', '@c بسمه تعالی', '@t فرم ماموریت روزانه کارکنان دهیاری (نسخه دوم)']
    L += _mission_body(db, person, row)
    L += ['@h نام و نام خانوادگی دهیار: ' + fa((db.get('cfg') or {}).get('name') or '....') + ' | تاریخ، امضا و مهر دهیاری: ............',
          '@smallcenter[20] ' + NOTE_9,
          '@smallcenter[20] این فرم در ۲ نسخه تنظیم و هر نسخه حکم واحد را دارد و پس از امضا، مهر و ثبت معتبر خواهد بود. '
          '(متقاضی و دهیاری موظف به حفظ و نگهداری نسخه‌های امضا شده می‌باشند).']
    return '\n'.join(L)


def _council_block(row):
    return ['@h موافقت شورای اسلامی روستا:',
            '@r موافقت می‌شود: ' + _mark(['موافقت می‌شود'], row.get('council_ok')) + '   موافقت نمی‌شود: ' + _mark(['موافقت نمی‌شود'], row.get('council_ok') == 'موافقت نمی‌شود' and 'موافقت نمی‌شود' or ''),
            '@r تاریخ، امضا و مهر شورای اسلامی روستا: ............']


def leave_dehyar_dsl(db, person, row):
    """فرم درخواست مرخصی روزانه دهیار — ۴ نسخه با موافقت شورا و تایید بخشدار."""
    c = db.get('cfg') or {}
    name = _person(person) if person else fa(c.get('name') or '....')
    def body():
        L = _head(db)
        L += ['@r نوع فعالیت دهیار:   ' + _mark(ACTIVITY, row.get('work_type') or c.get('work_type') or 'تمام وقت') +
              ' | نام و نام خانوادگی دهیار: ' + name,
              _dates(row),
              '@r نوع مرخصی:   ' + _mark(LEAVE_TYPES, row.get('type')),
              '@r مدارک پیوست مرخصی استعلاجی: ' + fa(str(row.get('docs') or '').strip() or '—')]
        return L
    L = ['@sz %d' % _fsize([]), '@c بسمه تعالی', '@t فرم درخواست مرخصی روزانه دهیار']
    L += body()
    L += _council_block(row)
    L += ['@h تایید بخشداری:',
          '@r تایید می‌شود: ' + _mark(['تایید می‌شود'], row.get('bakhdar_ok') == 'تایید می‌شود' and 'تایید می‌شود' or '') +
          '   تایید نمی‌شود: ' + _mark(['تایید نمی‌شود'], row.get('bakhdar_ok') == 'تایید نمی‌شود' and 'تایید نمی‌شود' or ''),
          '@r نام و نام خانوادگی بخشدار: ' + fa(c.get('bakhshdar') or '....') + ' | تاریخ، امضا و مهر بخشداری: ............',
          '@smallcenter[20] ' + NOTE_SELF,
          '@smallcenter[20] ' + NOTE_16,
          '@smallcenter[20] این فرم در ۴ نسخه تنظیم و هر نسخه حکم واحد را دارد و پس از امضا، مهر و ثبت معتبر خواهد بود. '
          '(دهیار، دهیاری، شورا و بخشداری موظف به حفظ و نگهداری نسخه‌های امضا شده می‌باشند).']
    return '\n'.join(L)


def mission_dehyar_dsl(db, person, row):
    """فرم ماموریت روزانه دهیار — ۴ نسخه با موافقت شورا و تایید بخشدار."""
    c = db.get('cfg') or {}
    name = _person(person) if person else fa(c.get('name') or '....')
    def body():
        L = _head(db)
        L += ['@r نوع فعالیت دهیار:   ' + _mark(ACTIVITY, row.get('work_type') or c.get('work_type') or 'تمام وقت') +
              ' | نام و نام خانوادگی دهیار: ' + name,
              '@r نوع درخواست:   ' + _mark(MISSION_REQUESTS, row.get('request')),
              '@r نوع ماموریت:   ' + _mark(MISSION_KINDS, row.get('mkind')),
              '@r موضوع ماموریت: ' + fa(str(row.get('subject') or '').strip() or '....') + ' | محل ماموریت: ' + fa(str(row.get('place') or '').strip() or '....'),
              _dates(row),
              '@r محل اقامت:   ' + _mark(ACCOM, row.get('accom')),
              '@r وسیله رفت و برگشت: ' + fa(str(row.get('vehicle') or '').strip() or '....')]
        return L
    L = ['@sz %d' % _fsize([]), '@c بسمه تعالی', '@t فرم ماموریت روزانه دهیار']
    L += body()
    L += _council_block(row)
    L += ['@h تایید بخشداری:',
          '@r تایید می‌شود: ' + _mark(['تایید می‌شود'], row.get('bakhdar_ok') == 'تایید می‌شود' and 'تایید می‌شود' or '') +
          '   تایید نمی‌شود: ' + _mark(['تایید نمی‌شود'], row.get('bakhdar_ok') == 'تایید نمی‌شود' and 'تایید نمی‌شود' or ''),
          '@r نام و نام خانوادگی بخشدار: ' + fa(c.get('bakhshdar') or '....') + ' | تاریخ، امضا و مهر بخشداری: ............',
          '@smallcenter[20] ' + NOTE_16,
          '@smallcenter[20] این فرم در ۴ نسخه تنظیم و هر نسخه حکم واحد را دارد و پس از امضا، مهر و ثبت معتبر خواهد بود. '
          '(دهیار، دهیاری، شورا و بخشداری موظف به حفظ و نگهداری نسخه‌های امضا شده می‌باشند).']
    return '\n'.join(L)


# ---------------------------------------------------------------- چاپ/ذخیره
def output(db, kind, person, row, mode='print', parent=None):
    """ساخت خروجی فرم رسمی: mode='dsl' متن، 'pdf' بایت PDF، 'docx' spec ذخیره‌ی Word.
    kind: leave_staff / mission_staff / leave_dehyar / mission_dehyar."""
    fn = {'leave_staff': leave_staff_dsl, 'mission_staff': mission_staff_dsl,
          'leave_dehyar': leave_dehyar_dsl, 'mission_dehyar': mission_dehyar_dsl}.get(kind)
    if fn is None:
        raise ValueError('نوع فرم ناشناخته است.')
    dsl = fn(db, person, row or {})
    if mode == 'dsl':
        return dsl
    if mode == 'docx':
        from .permit_outputs import compact_text
        return {'docs': [{'name': 'form.docx', 'form': {'txt': dsl, 'lhid': -1, 'map': {}}}]}
    return dsl

# ------------------------------------------------------------------ قالب Word کاربر (نسخه ۸٫۲ — بازخورد ۱۱)
LEAVE_MAP_VARS = ['نام و نام خانوادگی', 'سمت', 'نوع مرخصی', 'از تاریخ', 'تا تاریخ', 'مدت', 'مدارک پیوست', 'توضیح']
MISSION_MAP_VARS = ['نام و نام خانوادگی', 'سمت', 'نوع درخواست', 'موضوع ماموریت', 'محل ماموریت', 'از تاریخ', 'تا تاریخ', 'مدت', 'توضیح']


def _common_map(db, person, row, kind):
    from . import jalali as J
    d = _days(row)
    m = {'نام و نام خانوادگی': _person(person or {}),
         'سمت': fa((person or {}).get('position') or '....'),
         'از تاریخ': fa(J.norm(row.get('from')) or '....'),
         'تا تاریخ': fa(J.norm(row.get('to')) or (fa(row.get('hours') or '') + ' ساعت') if kind == 'leave' else '....'),
         'مدت': (fa(d) + ' روز') if d != '' else '....',
         'توضیح': fa(str(row.get('note') or '') or '—')}
    c = db.get('cfg') or {}
    m['دهیاری'] = fa(c.get('org') or c.get('village') or '')
    if kind == 'leave':
        m['نوع مرخصی'] = fa(str(row.get('type') or ''))
        m['مدارک پیوست'] = fa(str(row.get('docs') or '') or 'ندارد')
    else:
        m['نوع درخواست'] = fa(str(row.get('request') or ''))
        m['موضوع ماموریت'] = fa(str(row.get('subject') or '') or '....')
        m['محل ماموریت'] = fa(str(row.get('place') or '') or '....')
    return m


def doc_spec(db, kind, person, row, tid):
    """ساخت spec پر کردن قالب Word کاربر برای فرم مرخصی/ماموریت (نسخه ۸٫۲).
    kind: leave_staff/leave_dehyar/mission_staff/mission_dehyar — فقط دسته مرخصی/ماموریت."""
    kind_base = 'leave' if str(kind).startswith('leave') else 'mission'
    m = _common_map(db, person, row or {}, kind_base)
    name = 'فرم-%s-%s.docx' % ('مرخصی' if kind_base == 'leave' else 'ماموریت',
                               _person(person or {}) or 'پرسنل')
    need = LEAVE_MAP_VARS if kind_base == 'leave' else MISSION_MAP_VARS
    return name, {'docs': [{'name': 'form.docx', 'tid': tid, 'map': m, 'need': need}]}
