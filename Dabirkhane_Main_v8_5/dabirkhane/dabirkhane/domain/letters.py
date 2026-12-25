"""نامه‌های وارده/صادره: ثبت، حذف و ساخت سند Word."""
import time

from .blocks import P, PS, flat, header, signature
from .dbmodel import find, next_no, tomb
from .ids import new_id
from . import signers as SG
from .jalali import today
from .textutil import en, fa
from .variables import boldify, fill


def new_letter_defaults(db, kind='out'):
    dflt = SG.get(db) if kind == 'out' else None
    return {'t': kind, 'date': today(), 'no': next_no(db, kind), 'who': '', 'sub': '', 'body': '',
            'att': db['cfg'].get('def_att') or '' if kind == 'out' else '',
            'lh': db['cfg'].get('lh', '1'), 'dt': '', 'vals': {}, 'signer': dflt['id'] if dflt else ''}


def filter_letters(db, query):
    q = (query or '').strip()
    items = list(reversed(db['L']))
    if not q:
        return items
    qs = (q, en(q))
    out = []
    for x in items:
        h = ' '.join(str(x.get(k) or '') for k in ('no', 'sub', 'who', 'body', 'date', 'by')) + ' ' + fa(x.get('no'))
        if any(s in h for s in qs):
            out.append(x)
    return out


def apply_template(tpl, vals):
    """گیرنده/موضوع/متن نامه را از نمونه و مقادیر متغیرها می‌سازد."""
    vals = dict(vals or {})
    gender = vals.get('جنسیت')
    title = 'آقای' if gender == 'مرد' else 'خانم' if gender == 'زن' else ''
    vals.setdefault('عنوان شخص', title)
    vals.setdefault('نام با عنوان', ((title + ' ') if title else '') + str(vals.get('نام ساکن') or vals.get('نام مالک') or vals.get('نام متقاضی') or '').strip())
    who, sub, body = fill(tpl.get('who'), vals), fill(tpl.get('sub'), vals), fill(tpl.get('txt'), vals)
    if gender in ('مرد', 'زن'):
        body = body.replace('آقای/خانم', title).replace('خانم/آقای', title).replace('آقا/خانم', title).replace('خانم/آقا', title)
        who = who.replace('آقای/خانم', title).replace('خانم/آقای', title).replace('آقا/خانم', title).replace('خانم/آقا', title)
    else:
        body = body.replace('آقای/خانم ', '').replace('خانم/آقای ', '').replace('آقا/خانم ', '').replace('خانم/آقا ', '')
        who = who.replace('آقای/خانم ', '').replace('خانم/آقای ', '').replace('آقا/خانم ', '').replace('خانم/آقا ', '')
    return who, sub, body


def save_letter(repo, data, edit_id=None):
    """data: t,date,no,who,sub,body,att,imageId,lh,dt,vals,localApplicant,residentId.
    (نامه، پیام‌هشدار یا None) برمی‌گرداند."""
    db = repo.pull()
    x = find(db['L'], edit_id) if edit_id else None
    is_new = x is None
    if is_new:
        x = {'id': new_id(), 'by': repo.user['name']}
        db['L'].append(x)
    kind = data['t']
    no = en(data.get('no'))
    notice = None
    if is_new and any(l.get('t') == kind and l.get('no') == no for l in db['L'] if l is not x):
        no = next_no(db, kind)
        notice = 'این شماره قبلاً توسط کاربر دیگری گرفته شده بود. شماره جدید: ' + fa(no)
    incoming = kind == 'in'
    x.update({'t': kind, 'date': en(data.get('date')), 'no': no, 'who': data.get('who', ''), 'sub': data.get('sub', ''),
              'body': '' if incoming else data.get('body', ''), 'att': data.get('att', ''),
              'imageId': (data.get('imageId') or x.get('imageId') or 0) if incoming else 0,
              'lh': '0' if incoming else data.get('lh', '1'), 'dt': 'none' if incoming else data.get('dt', ''),
              'localApplicant': bool(data.get('localApplicant')) and not incoming,
              'residentId': 0 if incoming else (data.get('residentId') or 0)})
    if not incoming and data.get('vals') is not None:
        x['vals'] = data['vals']
    x['signer'] = '' if incoming else (data.get('signer') or '')   # شناسه‌ی امضاکننده، یا 'none' = بدون امضا
    if not incoming:
        x['sig_mode'] = data.get('sig_mode') or 'both'   # امضا/مهر: both | sig | stamp | none
    if is_new and no == next_no(db, kind):
        db['cfg']['cn'][kind] += 1
    repo.save()
    return x, notice


def delete_letter(repo, id_):
    tomb(repo.db, id_)
    repo.db['L'] = [a for a in repo.db['L'] if str(a.get('id')) != str(id_)]
    repo.save()


def letter_doc_spec(db, x):
    """(نام فایل، spec برای make_docs) یک نامه."""
    cfg = db['cfg']
    sig = signature(cfg)
    sg = SG.get(db, x.get('signer')) if x.get('signer') not in ('none',) and x.get('t') != 'in' and x.get('signer') else None
    sid = sg['id'] if sg else ''
    from .templates import default_tpl as _dtpl
    dtid = '' if x.get('dt') == 'none' else (x.get('dt') or _dtpl(db, 'letter'))
    if dtid and find(db['dt'], dtid):
        m = dict(x.get('vals') or {})
        m.update({'شماره': fa(x.get('no')), 'تاریخ': fa(x.get('date')), 'گیرنده': boldify(x.get('who')),
                  'موضوع': boldify(x.get('sub')), 'متن': boldify(x.get('body')), 'پیوست': x.get('att') or 'ندارد',
                  'امضا': sig, 'نام امضا کننده': cfg.get('name') or '', 'نام دهیار': cfg.get('name') or ''})
        return 'نامه-%s.docx' % fa(x.get('no')), {'docs': [
            {'name': 'نامه.docx', 'tid': dtid, 'map': m, 'need': ['شماره', 'تاریخ', 'گیرنده', 'متن'], 'signer_id': sid,
             'sig_mode': x.get('sig_mode') or 'both'}]}
    lh = x.get('lh') or '0'
    blocks = flat(header(cfg, lh),
                  P('شماره: %s          تاریخ: %s          پیوست: %s' % (fa(x.get('no')), fa(x.get('date')), x.get('att') or 'ندارد'),
                    {'b': 1, 'af': 200}),
                  P(('فرستنده: ' if x.get('t') == 'in' else 'گیرنده: ') + boldify(x.get('who')), {'b': 1}),
                  P('موضوع: ' + boldify(x.get('sub')), {'b': 1, 'af': 200}),
                  PS(boldify(x.get('body')), {'j': 'both'}),
                  *([] if sg else [P(sig, {'b': 1, 'j': 'right', 'bf': 600}), P('محل مهر و امضا', {'j': 'right'})]))
    name = 'نامه-%s.docx' % fa(x.get('no'))
    return name, {'docs': [{'name': name, 'blocks': blocks, 'lh': lh, 'signer_id': sid, 'sig_mode': x.get('sig_mode') or 'both'}]}


def starter_template_spec(db):
    """فایل Word نمونه برای شروع طراحی قالب نامه."""
    cfg = db['cfg']
    blocks = flat(header(cfg, '1'),
                  P('شماره: {{شماره}}          تاریخ: {{تاریخ}}          پیوست: {{پیوست}}', {'b': 1, 'af': 200}),
                  P('گیرنده: {{گیرنده}}', {'b': 1}), P('موضوع: {{موضوع}}', {'b': 1, 'af': 200}),
                  P('{{متن}}', {'j': 'both'}), P('{{امضا}}', {'b': 1, 'j': 'right', 'bf': 600}))
    return 'قالب-نمونه-نامه.docx', {'docs': [{'name': 'قالب.docx', 'blocks': blocks, 'lh': '1'}]}
