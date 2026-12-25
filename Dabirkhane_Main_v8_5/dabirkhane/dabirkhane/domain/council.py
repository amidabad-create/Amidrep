"""شورا: جلسات و درخواست‌های اهالی."""
import time

from .blocks import P, PS, TB, flat, header, signature
from .dbmodel import DEFAULT_MINUTES_TXT, find, next_no, tomb
from .ids import new_id
from .variables import fill
from .jalali import today
from .textutil import en, fa

GOALS = ['طرح در جلسه شورا', 'طرح در جلسه تدوین برنامه سال آتی', 'پیگیری توسط دهیاری',
         'ارجاع به بخشداری یا مرجع بالاتر', 'فقط ثبت و اطلاع']
STATUSES = ['جدید', 'در دستور کار', 'مطرح شد', 'در حال اجرا', 'انجام شد', 'رد شد / مختومه']


def lines(t):
    return [a.strip() for a in str(t or '').split('\n') if a.strip()]


def items_of(s, key):
    """موارد دستور کار ('ag') یا مصوبات ('res'): هر سطر یک مورد."""
    return lines(s.get(key))


def numbered_lines(items, min_count=1):
    """متن شماره‌دار «۱) …»؛ اگر تعداد موارد از min_count کمتر باشد شماره نمی‌خورد."""
    items = [' '.join(str(i).split()) for i in items]
    if len(items) < min_count:
        return items
    return ['%s) %s' % (fa(k + 1), i) for k, i in enumerate(items)]


def numbered(items, min_count=1):
    out = numbered_lines(items if isinstance(items, list) else lines(items), min_count)
    return [P(t, {'j': 'both', 'af': 80}) for t in out] if out else [P('—')]


# ------------------------------------------------------------------ اعضای شورا
def members(db):
    return [m for m in (db['cfg'].get('members') or []) if (m.get('n') or '').strip()]


def member_label(m):
    return m['n'].strip() + (' - ' + m['r'].strip() if (m.get('r') or '').strip() else '')


def attendance_texts(db, absent_names, extra_present=''):
    """حاضرین = همه‌ی اعضا به جز غایب‌ها (+ مهمان‌ها). متن حاضرین و غائبین را برمی‌گرداند."""
    absent = set(absent_names)
    present = [member_label(m) for m in members(db) if m['n'].strip() not in absent]
    present += lines(extra_present)
    return '\n'.join(present), '\n'.join(n for n in (m['n'].strip() for m in members(db)) if n in absent)


# ------------------------------------------------------------------ درخواست‌ها
def new_request(db):
    return {'no': next_no(db, 'rq'), 'date': today(), 'title': '', 'who': '', 'phone': '', 'subject': '',
            'goal': GOALS[0], 'status': STATUSES[0], 'sid': '', 'outcome': ''}


def filter_requests(db, query='', status=''):
    s = (query or '').strip()
    out = []
    for x in db['R']:
        if s:
            h = ' '.join(str(a or '') for a in (x.get('no'), fa(x.get('no')), x.get('title'), x.get('who'),
                                                  x.get('subject'), x.get('goal'), x.get('status')))
            if s not in h and en(s) not in h:
                continue
        if status and x.get('status') != status:
            continue
        out.append(x)
    return list(reversed(out))


def save_request(repo, data, edit_id=None):
    db = repo.pull()
    x = find(db['R'], edit_id) if edit_id else None
    is_new = x is None
    if is_new:
        x = {'id': new_id(), 'by': repo.user['name']}
        db['R'].append(x)
    no = en(data['no'])
    notice = None
    if is_new and any(r.get('no') == no for r in db['R'] if r is not x):
        no = next_no(db, 'rq')
        notice = 'این شماره قبلاً توسط کاربر دیگری گرفته شده بود. شماره جدید: ' + fa(no)
        db['cfg']['cn']['rq'] += 1
    elif is_new and no == next_no(db, 'rq'):
        db['cfg']['cn']['rq'] += 1
    x.update({'no': no, 'date': en(data['date']), 'title': data['title'], 'who': data['who'], 'phone': data['phone'],
              'subject': data['subject'], 'goal': data['goal'], 'status': data['status'],
              'sid': int(data['sid']) if data.get('sid') else '', 'outcome': data['outcome']})
    repo.save()
    return x, notice


def delete_request(repo, id_):
    tomb(repo.db, id_)
    repo.db['R'] = [r for r in repo.db['R'] if str(r.get('id')) != str(id_)]
    repo.save()


def requests_list_spec(db, items, status=''):
    cfg = db['cfg']
    lh = cfg.get('lh', '1')
    rows = [['ردیف', 'شماره', 'عنوان', 'ارائه‌دهنده', 'هدف', 'وضعیت']] + [
        [fa(i + 1), fa(x.get('no')), x.get('title'), x.get('who'), x.get('goal'), x.get('status')]
        for i, x in enumerate(items)]
    blocks = flat(header(cfg, lh),
                  P('گزارش درخواست‌های اهالی' + (' - ' + status if status else ''), {'b': 1, 'z': 30, 'j': 'center', 'af': 200}),
                  P('تاریخ گزارش: %s          تعداد: %s' % (fa(today()), fa(len(items))), {'b': 1, 'af': 200}),
                  TB(rows) if items else P('درخواستی وجود ندارد.'))
    return 'گزارش-درخواست-اهالی.docx', {'docs': [{'name': 'گزارش-درخواست-اهالی.docx', 'blocks': blocks, 'lh': lh}]}


def request_receipt_spec(db, x):
    cfg = db['cfg']
    lh = cfg.get('lh', '1')
    blocks = flat(header(cfg, lh), P('رسید ثبت درخواست', {'b': 1, 'z': 32, 'j': 'center', 'af': 240}),
                  P('شماره ثبت: %s          تاریخ: %s' % (fa(x.get('no')), fa(x.get('date'))), {'b': 1, 'af': 200}),
                  P('درخواست‌کننده: ' + (x.get('who') or '') + ('          تلفن: ' + fa(x['phone']) if x.get('phone') else ''), {}),
                  P('عنوان درخواست: ' + (x.get('title') or ''), {'b': 1}),
                  PS('شرح: ' + (x.get('subject') or ''), {'j': 'both'}),
                  P('هدف از ثبت: ' + (x.get('goal') or ''), {}),
                  P('درخواست شما ثبت شد و پس از بررسی نتیجه به اطلاع شما خواهد رسید.', {'bf': 200}),
                  P(signature(cfg), {'b': 1, 'j': 'right', 'bf': 600}), P('محل مهر و امضا', {'j': 'right'}))
    name = 'رسید-درخواست-%s.docx' % fa(x.get('no'))
    return name, {'docs': [{'name': name, 'blocks': blocks, 'lh': lh}]}


# ------------------------------------------------------------------ جلسات
def new_session(db):
    return {'no': len(db['S']) + 1, 'date': today(), 'time': '18:00', 'place': '', 'att': '', 'abs': '', 'ag': '', 'res': '',
            'absent': [], 'guests': ''}


def agenda_items_from_requests(db, goal_index, exclude_ids):
    """درخواست‌های «جدید» با هدف مشخص را به صورت مورد دستور کار برمی‌گرداند: (متن‌ها، شناسه‌ها)."""
    el = [r for r in db['R'] if r.get('goal') == GOALS[goal_index] and r.get('status') == 'جدید' and r['id'] not in exclude_ids]
    texts = ['بررسی درخواست «%s»%s (شماره %s)' % (r.get('title'), (' ' + r['who']) if r.get('who') else '',
                                                  fa(r.get('no'))) for r in el]
    return texts, [r['id'] for r in el]


def save_session(repo, data, edit_id=None, agenda_req_ids=()):
    db = repo.db
    data = dict(data, no=en(data['no']), date=en(data['date']))
    s = find(db['S'], edit_id) if edit_id else None
    if s is None:
        s = dict(data, id=new_id())
        db['S'].append(s)
    else:
        s.update(data)
    for i in agenda_req_ids:
        r = find(db['R'], i)
        if r:
            r['status'], r['sid'] = 'در دستور کار', s['id']
    repo.save()
    return s


def delete_session(repo, id_):
    tomb(repo.db, id_)
    repo.db['S'] = [a for a in repo.db['S'] if str(a.get('id')) != str(id_)]
    repo.save()


def invitation_spec(db, s):
    cfg = db['cfg']
    lh = cfg.get('lh', '1')
    council = cfg.get('council') or ''
    blocks = flat(header(cfg, lh),
                  P('شماره: %s          تاریخ: %s' % (fa(next_no(db, 'out')), fa(today())), {'b': 1, 'af': 200}),
                  P('دعوتنامه جلسه ' + council, {'b': 1, 'z': 30, 'j': 'center', 'af': 200}),
                  P('اعضای محترم ' + council, {'b': 1}), P('با سلام و احترام', {}),
                  P('بدین‌وسیله از شما دعوت می‌شود در جلسه شماره %s شورا که در تاریخ %s ساعت %s در محل %s تشکیل می‌شود، حضور به هم رسانید.'
                    % (fa(s['no']), fa(s['date']), fa(s['time']), s.get('place') or '.....'), {'j': 'both'}),
                  P('دستور کار جلسه:', {'b': 1}), numbered(items_of(s, 'ag'), 2),
                  P((cfg.get('head') or '') + ' و دبیر شورا', {'b': 1, 'j': 'right', 'bf': 600}))
    name = 'دعوتنامه-جلسه-%s.docx' % fa(s['no'])
    return name, {'docs': [{'name': name, 'blocks': blocks, 'lh': lh}]}


def minutes_vars(db, s):
    """متغیرهای قالب صورتجلسه (برای متن نمونه و قالب Word)."""
    cfg = db['cfg']
    return {'شماره جلسه': fa(s['no']), 'تاریخ': fa(s['date']), 'ساعت': fa(s['time']), 'محل': s.get('place') or '.....',
            'نام شورا': cfg.get('council') or '', 'حاضرین': '\n'.join(lines(s.get('att'))),
            'غائبین': '، '.join(lines(s.get('abs'))), 'دستور کار': '\n'.join(numbered_lines(items_of(s, 'ag'), 2)),
            'مصوبات': '\n'.join(numbered_lines(items_of(s, 'res'))), 'امضا': (cfg.get('head') or '') + ' و دبیر شورا'}


def minutes_template_text(db):
    cfg = db['cfg']
    t = find(db.get('tpl'), cfg.get('minutesTpl')) if cfg.get('minutesTpl') else None
    t = t or next((x for x in db.get('tpl', []) if x.get('cat') == 'minutes'), None)
    return (t or {}).get('txt') or DEFAULT_MINUTES_TXT


def minutes_spec(db, s):
    cfg = db['cfg']
    lh = cfg.get('lh', '1')
    name = 'صورتجلسه-%s.docx' % fa(s['no'])
    v = minutes_vars(db, s)
    from .templates import default_tpl as _dtpl
    dtm = _dtpl(db, 'minutes')
    if dtm and find(db.get('dt'), dtm):
        rows = []
        for i, a in enumerate(lines(s.get('att'))):
            p = a.split(' - ', 1) if ' - ' in a else a.split('-', 1)
            rows.append({'ردیف': fa(i + 1), 'نام حاضر': p[0].strip(), 'سمت حاضر': (p[1] if len(p) > 1 else '').strip()})
        return name, {'docs': [{'name': name, 'tid': dtm, 'map': v, 'need': ['شماره جلسه', 'مصوبات'], 'rows': rows}]}
    at = lines(s.get('att'))
    rows = [['ردیف', 'نام و نام خانوادگی', 'سمت', 'امضا']]
    for i, a in enumerate(at or ['']):
        p = a.split(' - ', 1) if ' - ' in a else a.split('-', 1)
        rows.append([fa(i + 1), p[0].strip(), (p[1] if len(p) > 1 else '').strip(), ''])
    blocks = flat(header(cfg, lh),
                  P('صورتجلسه شماره %s %s' % (fa(s['no']), cfg.get('council') or ''), {'b': 1, 'z': 30, 'j': 'center', 'af': 200}),
                  P(fill(minutes_template_text(db), v), {'j': 'both'}),
                  TB(rows),
                  P('غائبین: ' + v['غائبین'], {}) if lines(s.get('abs')) else None,
                  P('دستور کار:', {'b': 1}), numbered(items_of(s, 'ag'), 2), P('مصوبات:', {'b': 1}), numbered(items_of(s, 'res')),
                  P('امضای اعضای شورا و دهیار', {'b': 1, 'j': 'right', 'bf': 600}))
    return name, {'docs': [{'name': name, 'blocks': blocks, 'lh': lh}]}


def starter_minutes_spec(db):
    """فایل Word نمونه برای طراحی قالب صورتجلسه."""
    cfg = db['cfg']
    blocks = flat(header(cfg, '1'), P('صورتجلسه شماره {{شماره جلسه}} {{نام شورا}}', {'b': 1, 'z': 30, 'j': 'center', 'af': 200}),
                  P('تاریخ: {{تاریخ}}          ساعت: {{ساعت}}          محل: {{محل}}', {'b': 1}),
                  P('حاضرین:', {'b': 1}), P('{{حاضرین}}', {}), P('غائبین: {{غائبین}}', {}),
                  P('دستور کار:', {'b': 1}), P('{{دستور کار}}', {}), P('مصوبات:', {'b': 1}), P('{{مصوبات}}', {'j': 'both'}),
                  P('{{امضا}}', {'b': 1, 'j': 'right', 'bf': 600}))
    return 'قالب-نمونه-صورتجلسه.docx', {'docs': [{'name': 'قالب.docx', 'blocks': blocks, 'lh': '1'}]}


# ------------------------------------------------------------------ مذاکرات، رأی‌گیری و گزارش مصوبات
def vote_result(v):
    """نتیجه‌ی رأی‌گیری یک مصوبه از شمار موافق/مخالف/ممتنع."""
    try:
        y, n, a = (int(en(str(v.get(k) or 0))) for k in ('yes', 'no', 'abstain'))
    except ValueError:
        return ''
    if y + n + a == 0:
        return ''
    txt = '%s موافق، %s مخالف، %s ممتنع' % (fa(y), fa(n), fa(a))
    return txt + (' ← تصویب شد' if y > n else ' ← تصویب نشد' if n > y else ' ← مساوی')


def validate_votes(votes, members_count=0):
    errs = []
    for i, v in enumerate(votes or [], 1):
        try:
            total = sum(int(en(str(v.get(k) or 0))) for k in ('yes', 'no', 'abstain'))
        except ValueError:
            errs.append('در رأی‌گیری %s آرا باید عدد باشند.' % fa(i))
            continue
        if members_count and total > members_count:
            errs.append('در رأی‌گیری %s مجموع آرا (%s) از تعداد اعضا (%s) بیشتر است.' % (fa(i), fa(total), fa(members_count)))
    return errs


def resolution_rows(db, start='', end='', text=''):
    """همه‌ی مصوبات جلسات؛ اگر برای مصوبه‌ای رأی‌گیری ثبت شده نتیجه کنارش می‌آید."""
    from .jalali import norm
    from .textutil import norm_key
    q = norm_key(text)
    out = []
    for s in sorted(db.get('S') or [], key=lambda x: norm(x.get('date'))):
        d = norm(s.get('date'))
        if (start and d < norm(start)) or (end and d > norm(end)):
            continue
        votes = {str(v.get('text') or '').strip(): v for v in s.get('votes') or []}
        for t in items_of(s, 'res'):
            if q and q not in norm_key(t):
                continue
            out.append({'session': s.get('no'), 'date': s.get('date') or '', 'text': t,
                        'result': vote_result(votes[t.strip()]) if t.strip() in votes else '', 'sid': s.get('id')})
    return out
