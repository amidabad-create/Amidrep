"""رابط برنامه‌نویسی نسخه‌ی وب برای امکانات نسخه‌ی ۶: همه‌ی منطق (اعتبارسنجی، شماره‌گذاری، گزارش، جستجو،
هشدار، برنامه‌ها، خروجی پروانه) همان کدهای مشترک نسخه‌ی Qt است؛ مرورگر فقط نمایش می‌دهد."""
import base64
import json
import os
from urllib.parse import quote

from ..config import IMGDIR
from ..domain import audit, budget as BG, council as C, croq_geo, croquis as CQ, finance as FIN, finance_report as FR
from ..domain import bankstmt as BS
from ..domain import chartdata as CHD
from ..domain import clearance as CL, monthly_report as MR
from ..domain import gsearch, orgs as ORG, permit as PM, properties as PRP, records as RC, reports as RP, todo as TODO
from ..domain import assets as AS, payroll as PAY, personnel_io as PIO, recycle as RB, schemas as SC, settings_io as SIO, sms as SMS, vecbase as VB
from ..domain.dbmodel import find, fix_db
from ..domain.ids import new_id
from ..domain.jalali import today
from ..domain.repository import tab_allowed
from ..domain.schemas import SCHEMAS
from ..domain.textutil import en, fa, fmt, norm_key
from ..images import jpeg_size
from ..services import attachments
from ..services.documents import make_docs
from ..services.xlsx_export import build_xlsx, csv_bytes
from ..state import store
from ..store import filter_for

P = '/api/v6/'


class ApiError(Exception):
    def __init__(self, errors, code=400):
        super().__init__('; '.join(errors) if isinstance(errors, list) else str(errors))
        self.errors = errors if isinstance(errors, list) else [str(errors)]
        self.code = code


# ----------------------------------------------------------------------------- دسترسی به داده
def _view(me, persist=True):
    """نمای نقش کاربر از پایگاه داده؛ تغییرات خودکار (مثل انقضای برنامه‌ها) ذخیره می‌شود."""
    with store.lock:
        db, rev = store.get()
        db, changed = fix_db(db)
        if changed and persist and me['role'] == 'dehyar':
            rev, _ = store.put(rev, db)
        return filter_for(me['role'], db, me.get('perms')), rev


def _mutate(me, fn):
    """fn(view) را روی نمای نقش اجرا و با سوابق تغییرات ذخیره می‌کند (قفل سراسری؛ بدون تداخل هم‌زمان)."""
    with store.lock:
        db, rev = store.get()
        db, _ = fix_db(db)
        view = filter_for(me['role'], db, me.get('perms'))
        shadow = audit.snapshot(view)
        result = fn(view)
        audit.log(view, shadow, me)
        store.put_role(me['role'], rev, view, me.get('perms'))
        return result


def _schema(me, key):
    s = SCHEMAS.get(key)
    if not s or me['role'] not in s.roles or not tab_allowed(me['role'], s.tab, me.get('perms')):
        raise ApiError('دسترسی به این بخش مجاز نیست.', 403)
    return s


def _need(me, *roles):
    if me['role'] not in roles:
        raise ApiError('دسترسی به این بخش مجاز نیست.', 403)


def _f(q, k, d=''):
    return (q.get(k) or [d])[0]


def _schema_json(s, db=None):
    def fj(f):
        choices = list(f.choices)
        if f.key == 'budget' and db is not None:
            choices = BG.choice_labels(db)              # سرفصل‌ها از درخت بودجه (نسخه ۷٫۵)
        if s.key == 'FN' and f.key == 'category' and db is not None:
            choices = BG.choice_labels(db)              # ماده ۹ اصلاحات ۸٫۰: سرفصل سند مالی از درخت بودجه
        if f.key == 'kind' and not choices and db is not None and s.key == 'SV':
            from ..domain import tariffs as _TR         # نوع خدمت از تعرفه خدمات (نسخه ۷٫۷)
            choices = _TR.names(db)
        return {'key': f.key, 'label': f.label, 'kind': f.kind, 'choices': choices, 'link': f.link, 'required': f.required,
                'width': f.width, 'col': f.col, 'default': f.default, 'ro': f.ro, 'hint': f.hint}
    return {'key': s.key, 'tab': s.tab, 'title': s.title, 'singular': s.singular, 'status': s.status, 'attachments': s.attachments,
            'referral': s.referral, 'numbered': bool(s.number), 'fields': [fj(f) for f in s.fields],
            'subs': [{'key': x.key, 'label': x.label, 'total': x.total, 'fields': [fj(f) for f in x.fields]} for x in s.subs]}


def _titles(db, s, rec):
    t = {}
    for f in s.fields:
        if f.kind == 'link' and rec.get(f.key) not in (None, ''):
            t['%s:%s' % (f.link, rec[f.key])] = RC.link_label(db, f.link, rec[f.key])
    for sub in s.subs:
        for row in rec.get(sub.key) or []:
            for f in sub.fields:
                if f.kind == 'link' and row.get(f.key) not in (None, ''):
                    t['%s:%s' % (f.link, row[f.key])] = RC.link_label(db, f.link, row[f.key])
    return t


def _dash(me, db):
    ok = lambda tab: tab_allowed(me['role'], tab, me.get('perms'))  # noqa: E731

    def light(r):
        return {'id': r['id'], 'date': r.get('date'), 'time': r.get('time') or '', 'title': r.get('title') or '', 'kind': r.get('kind') or '', 'place': r.get('place') or ''}
    v = TODO.view(db)
    counts = RC.counts(db)
    counts['open_todos'] = sum(1 for r in db.get('TD') or [] if r.get('status', TODO.OPEN) == TODO.OPEN)
    return {'counts': counts, 'alerts': [a for a in RC.alerts(db) if ok(a['tab'])],
            'todo': {k: [light(r) for r in rows] for k, rows in v.items()}, 'today': today()}


# ----------------------------------------------------------------------------- پروانه
def _permit(db, pid):
    p = find(db.get('P'), pid)
    if not p:
        raise ApiError('پرونده پیدا نشد.', 404)
    return p


def _size(raw):
    return jpeg_size(raw)


def _img_bytes(iid):
    try:
        with open(os.path.join(IMGDIR, '%d.jpg' % int(iid)), 'rb') as f:
            return f.read()
    except (OSError, ValueError, TypeError):
        return None


_VEC_CACHE = {}


def _vector_data(cfg):
    """فایل نقشه‌ی برداری واردشده (در حافظه کش می‌شود)؛ None اگر نقشه‌ی برداری نیست یا فایل نیست."""
    vid = cfg.get('map_vector_attachment_id')
    if not vid:
        return None
    try:
        from ..services import attachments
        from ..domain.vector_map import load_vector
        path = attachments.path(vid)
        key = (path, os.path.getmtime(path))
        if key not in _VEC_CACHE:
            _VEC_CACHE.clear()
            _VEC_CACHE[key] = load_vector(path)
        return _VEC_CACHE[key]
    except (OSError, ValueError, TypeError, KeyError):
        return None


def _base(cfg):
    """نقشه‌ی پایه‌ی مؤثر: {'kind': 'image'|'vector'|None, 'image_id', 'size', 'cfg', 'meta'}؛
    برای نقشه‌ی برداری، cfg در فضای پیکسل مجازی است (همه‌ی محاسبات کروکی بدون تغییر کار می‌کنند)."""
    data = _vector_data(cfg)
    if data is not None:
        m = VB.meta(data)
        return {'kind': 'vector', 'image_id': None, 'size': tuple(m['size']), 'cfg': VB.view_cfg(cfg, m), 'meta': m, 'data': data}
    iid = cfg.get('map_image_id')
    raw = _img_bytes(iid) if iid else None
    if raw:
        return {'kind': 'image', 'image_id': iid, 'size': tuple(_size(raw)), 'cfg': cfg, 'meta': None}
    return {'kind': None, 'image_id': None, 'size': None, 'cfg': cfg, 'meta': None}


def permit_page(db, pid, form, compact):
    """صفحه‌ی HTML قابل چاپ/ذخیره PDF از مرورگر (تصاویر داخل خود صفحه)."""
    from ..docx.html_form import render_html
    p = _permit(db, pid)
    title, text, _ = PM.form_dsl(p, db, form, compact=compact)
    html, images = render_html(text, None, _img_bytes)
    for name, data in images.items():
        html = html.replace('src="%s"' % name, 'src="data:image/jpeg;base64,%s"' % base64.b64encode(data).decode())
    bar = ('<div class="noprint" style="position:sticky;top:0;background:#0f4c5c;color:#fff;padding:8px;font:14px Tahoma;text-align:center">'
           '%s &nbsp; <button onclick="window.print()" style="font:inherit;padding:4px 14px">چاپ / ذخیره PDF</button></div>' %
           ('نسخه‌ی فشرده' if compact else 'نسخه‌ی کامل'))
    css = ('<style>@page{size:A4;margin:%dmm}body{max-width:%s;margin:0 auto;padding:%s}@media print{.noprint{display:none}body{max-width:none;padding:0}}'
           'table{page-break-inside:auto}tr{page-break-inside:avoid}</style>' % (10 if compact else 12, '190mm', '8px'))
    return _inject(html, css, bar)


def _inject(html, css, bar):
    html = html.replace('</head>', css + '</head>', 1)
    i = html.index('<body')
    j = html.index('>', i) + 1
    return html[:j] + bar + html[j:]


# ----------------------------------------------------------------------------- مسیریابی
def handle(h, method, u, q, body):
    """True یعنی پاسخ داده شد."""
    if not u.path.startswith(P):
        return False
    me = h._auth()
    if not me:
        return True
    name = u.path[len(P):]
    try:
        _route(h, me, method, name, q, body)
    except ApiError as e:
        h._json({'ok': False, 'errors': e.errors}, e.code)
    except (KeyError, ValueError, TypeError, CQ.CroquisError) as e:
        h._json({'ok': False, 'errors': [str(e)]}, 400)
    return True


def _json_body(body):
    try:
        return json.loads(body.decode('utf-8') or '{}')
    except ValueError:
        raise ApiError('درخواست نامعتبر است.')


def _route(h, me, method, name, q, body):
    role = me['role']
    if method == 'GET':
        if name == 'meta':
            from ..domain.schemas import SCHEMAS as S
            db0, _ = _view(me, persist=False)
            schemas = {k: _schema_json(s, db0) for k, s in S.items() if role in s.roles and tab_allowed(role, s.tab, me.get('perms'))}
            reps = [{'key': r.key, 'title': r.title, 'needs': list(r.needs)} for r in RP.REPORTS if role in r.roles]
            from ..constants import SECTIONS
            return h._json({'schemas': schemas, 'reports': reps, 'user': me, 'today': today(), 'sections': SECTIONS})
        if name == 'recycle':
            _need(me, 'dehyar')
            db, _ = _view(me)
            return h._json({'rows': [{'id': b.get('id'), 'key': b.get('key'), 'label': b.get('label'), 'title': b.get('title'),
                                      'date': b.get('date'), 'time': b.get('time'), 'by': b.get('by')} for b in RB.items(db)]})
        if name == 'budget':
            db, _ = _view(me)
            return h._json({'items': BG.items(db), 'forecast_cfg': BG.forecast_cfg(db)})
        if name == 'budget/rules':
            db, _ = _view(me)
            return h._json({'rules': [{'src': s, 'text': t} for s, t in BG.RULES], 'warns': BG.check_budget(db),
                            'default_tree': len(BG.DEFAULT_TREE)})
        if name == 'mofasa':
            db, _ = _view(me)
            from ..domain.dbmodel import find as db_find
            r = db_find(db.get('H'), _f(q, 'id'))
            if not r:
                raise ApiError('ساکن پیدا نشد.', 404)
            return h._send(200, CL.html(db, r, notes=_f(q, 'notes')), 'text/html; charset=utf-8')
        if name == 'report/monthly':
            _need(me, 'dehyar', 'clerk')
            db, _ = _view(me)
            return h._send(200, MR.html(db, en(_f(q, 'year')) or None, en(_f(q, 'month')) or None, today()), 'text/html; charset=utf-8')
        if name == 'report/forecast':
            _need(me, 'dehyar')
            db, _ = _view(me)
            f = BG.forecast(db, en(_f(q, 'year')) or None)
            heads = ['سرفصل / شرح', 'سال جاری (ریال)', 'پیشنهاد سال آتی (ریال)']
            rows = [[t, fmt(b) if b else '—', fmt(p)] for _c, t, b, p in f['rows']]
            rows.append(['جمع هزینه‌ها', fmt(f['total_base']), fmt(f['total_prop'])])
            rows.append(['درآمدهای پیش‌بینی‌شده', '—', fmt(f['income_prop'])])
            rows.append(['مانده پیش‌بینی‌شده (درآمد − هزینه)', '—', fmt(f['balance'])])
            notes = ['پیش‌بینی برای سال %s بر مبنای واقعی سال %s · تعداد پرسنل فعال: %s نفر' % (fa(f['year']), fa(f['base_year']), fa(f['personnel_count'])),
                     'رشد اعمال‌شده — پرسنلی: ٪%s · جاری: ٪%s · درآمد: ٪%s' % (fa(int(f['pct']['personnel_pct'])), fa(int(f['pct']['current_pct'])), fa(int(f['pct']['income_pct'])))]
            if _f(q, 'fmt') == 'xlsx':
                fn = quote('پیش‌بینی-بودجه-%s.xlsx' % f['year'])
                return h._send(200, build_xlsx([('پیش‌بینی بودجه سال %s' % fa(f['year']), heads, rows, notes)]),
                               'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                               {'Content-Disposition': "attachment; filename*=UTF-8''%s" % fn})
            return h._json({'title': 'پیش‌بینی بودجه سال %s' % fa(f['year']), 'headers': heads, 'rows': rows, 'notes': notes})
        if name == 'dash':
            db, _ = _view(me)
            out = _dash(me, db)
            try:
                out['kpi'] = CHD.kpi(db)
                out['charts'] = CHD.dashboard_charts(db)
            except Exception:
                pass
            return h._json(out)
        if name == 'charts':
            db, _ = _view(me)
            section = _f(q, 'section', 'dash')
            year = en(_f(q, 'year') or '').strip() or None
            if section == 'reports' and year:
                # نمودارهای تحلیلی با سال انتخابی (مثل دسکتاپ)
                try:
                    charts = [CHD.finance_month(db, year), CHD.finance_category(db), CHD.project_status(db),
                              CHD.complaint_status(db), CHD.letters_month(db, year), CHD.payroll_month(db, year)]
                except Exception as e:
                    raise ApiError('ساخت نمودار ممکن نشد: %s' % e)
                return h._json({'section': section, 'charts': charts})
            try:
                charts = CHD.charts_for(db, section)
            except Exception as e:
                raise ApiError('ساخت نمودار ممکن نشد: %s' % e)
            return h._json({'section': section, 'charts': charts})
        if name == 'list':
            s = _schema(me, _f(q, 'key'))
            db, _ = _view(me)
            items = RC.search(db, s, _f(q, 'q'), _f(q, 'status'))
            cols = s.columns()
            rows = [{'id': r['id'], 'cells': [RC.cell_text(db, s, f, r) for f in cols], 'flag': RC.flag(s, r)} for r in items[:600]]
            return h._json({'cols': [f.label for f in cols], 'rows': rows, 'total': len(items), 'statuses': s.field(s.status).choices if s.status else []})
        if name == 'get':
            s = _schema(me, _f(q, 'key'))
            db, _ = _view(me)
            rid = _f(q, 'id')
            if rid:
                r = find(db.get(s.key), rid)
                if not r:
                    raise ApiError('این مورد دیگر وجود ندارد.', 404)
            else:
                r = RC.new_record(db, s, me, numbered=False)
                if s.key == 'A':
                    r['active'] = True
                r.pop('atts', None)
                r['atts'] = []
            return h._json({'record': r, 'summary': RC.summary_lines(db, s, r), 'titles': _titles(db, s, r), 'new': not rid,
                            'history': [{'date': e['date'], 'time': e.get('time'), 'user': e.get('user'), 'op': e['op']}
                                        for e in reversed(audit.history_of(db, s.key, rid))] if rid and role == 'dehyar' else []})
        if name == 'links':
            db, _ = _view(me)
            key, text = _f(q, 'list'), norm_key(_f(q, 'q'))
            out = []
            for r in db.get(key) or []:
                title = RC.link_label(db, key, r['id'])
                hay = title + ' ' + str(r.get('nid') or '') + ' ' + str(r.get('father') or '')
                if not text or text in RC.norm_key(hay):
                    sub = ''
                    if key == 'H':
                        sub = '، '.join(x for x in ('پدر: %s' % r.get('father') if r.get('father') else '',
                                                    'کد ملی: %s' % r.get('nid') if r.get('nid') else '',
                                                    'همراه: %s' % r.get('mobile') if r.get('mobile') else '') if x)
                    elif key == 'PS':
                        sub = r.get('position') or ''
                    elif key == 'PR':
                        sub = r.get('neighborhood') or ''
                    out.append({'id': r['id'], 'title': title, 'sub': sub})
                if len(out) >= 40:
                    break
            return h._json(sorted(out, key=lambda x: x['title']))
        if name == 'settings/export':
            _need(me, 'dehyar')
            db, _ = _view(me)
            h._send(200, SIO.dumps(db.get('cfg') or {}), 'application/json; charset=utf-8', {'Content-Disposition': 'attachment; filename="dabirkhane-settings.json"'})
            return
        if name in ('payroll/slip', 'payroll/slips'):
            _need(me, 'dehyar', 'clerk')
            if not tab_allowed(role, 'payroll', me.get('perms')):
                raise ApiError('دسترسی به این بخش مجاز نیست.', 403)
            db, _ = _view(me)
            if name == 'payroll/slip':
                entries = [e for e in db.get('PY') or [] if str(e.get('id')) == _f(q, 'id')]
            else:
                entries = PAY.month_entries(db, en(_f(q, 'month')))
            if _f(q, 'fmt') == 'docx':
                # چاپ فیش با قالب Word تعریف‌شده‌ی کاربر (چند فیش = فایل ZIP)
                tid = PAY.slip_tpl(db)
                if not tid:
                    raise ApiError('قالب Word فیش حقوقی تعریف نشده است؛ در بخش «نمونه‌ها» قالب را بارگذاری کنید.')
                spec = PAY.slips_docs_spec(db, entries, tid)
                if not spec['docs']:
                    raise ApiError('فیشی برای ساخت پیدا نشد.', 404)
                data, ctype, _info = make_docs(spec)
                fn = quote('فیش-حقوق-%s%s' % (en(_f(q, 'month')).replace('/', '-'), '.docx' if ctype != 'application/zip' else '.zip'))
                return h._send(200, data, ctype, {'Content-Disposition': "attachment; filename*=UTF-8''%s" % fn})
            html = PAY.slips_html(db, entries)
            if not html:
                raise ApiError('فیشی برای نمایش پیدا نشد.', 404)
            return h._send(200, html, 'text/html; charset=utf-8')
        if name == 'payroll/slips-preview':
            # پیش‌نمایش قالب فعال فیش حقوقی (HTML) با داده‌ی نمونه
            _need(me, 'dehyar', 'clerk')
            db, _ = _view(me)
            from ..domain import fish_tpl as FT
            tpl = FT.fish_template(db)['html']
            per = {'id': 'demo', 'name': 'نمونه', 'family': 'آزمایشی', 'code': '۱۰۱', 'position': 'متصدی امور دفتری',
                   'hire_date': '۱۴۰۰/۰۱/۰۱', 'married': '1', 'children': '2', 'insurance_no': '', 'account': 'IR', 'bank_name': '',
                   'base_salary': '120000000', 'education': 'لیسانس'}
            entry = {'id': 'demo', 'month': PAY.current_month(), 'person': 'demo', 'overtime_hours': '10', 'unpaid_days': '0',
                     'absence_days': '0', 'late_minutes': '0', 'loan_installment': '0', 'other_deduction': '0'}
            V, items, _per = PAY.slip_vars(db, entry, per=per)
            html = FT.slips_page([FT.render_fish(V, items['earn'], items['ded'], tpl)])
            return h._send(200, html, 'text/html; charset=utf-8')
        if name == 'bankstmt':
            _need(me, 'dehyar', 'clerk')
            if not tab_allowed(role, 'finance', me.get('perms')):
                raise ApiError('دسترسی به این بخش مجاز نیست.', 403)
            db, _ = _view(me)
            cfg = db.get('cfg') or {}
            accs = []
            for kind, label in (('dehyari', 'دهیاری'), ('council', 'شورا')):
                for a in (cfg.get('accounts') or {}).get(kind) or []:
                    accs.append('%s — %s (%s)' % (label, a.get('bank') or 'بانک', a.get('no') or 'بدون شماره'))
            rows = list(reversed(db.get('BS') or []))
            fn = {str(x.get('id')): x for x in db.get('FN') or []}
            out = []
            for r in rows:
                x = fn.get(str(r.get('match_id')))
                out.append({'id': r.get('id'), 'date': r.get('date'), 'time': r.get('time'), 'desc': r.get('desc'),
                            'credit': r.get('credit'), 'debit': r.get('debit'), 'category': r.get('category'),
                            'status': r.get('status'), 'account': r.get('account'), 'note': r.get('note'),
                            'match_no': (x.get('no') if x else ''), 'net': BS.net(r)})
            return h._json({'rows': out, 'totals': BS.totals(db.get('BS') or []), 'accounts': accs,
                            'categories': SC.INCOME_CATS + SC.EXPENSE_CATS})
        if name == 'bankstmt/sample':
            _need(me, 'dehyar', 'clerk')
            if not tab_allowed(role, 'finance', me.get('perms')):
                raise ApiError('دسترسی به این بخش مجاز نیست.', 403)
            rows = [['تاریخ', 'زمان', 'شرح', 'مبلغ', 'بستانکار', 'بدهکار'],
                    [today(), '10:25', 'واریز عوارض ساخت‌وساز پلاک ۱۲', '150,000,000', '150,000,000', ''],
                    [today(), '14:02', 'برداشت بابت خرید ملزومات', '4,500,000', '', '4,500,000']]
            return h._send(200, build_xlsx([('صورتحساب بانک', rows[0], rows[1:])]),
                           'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                           {'Content-Disposition': "attachment; filename*=UTF-8''%s" % 'bank-stmt-sample.xlsx'})
        if name == 'bankstmt/export':
            _need(me, 'dehyar', 'clerk')
            if not tab_allowed(role, 'finance', me.get('perms')):
                raise ApiError('دسترسی به این بخش مجاز نیست.', 403)
            db, _ = _view(me)
            heads = ['تاریخ', 'زمان', 'شرح', 'بستانکار', 'بدهکار', 'سرفصل', 'وضعیت تطبیق', 'حساب']
            body = [[r.get('date'), r.get('time'), r.get('desc'), float(r.get('credit') or 0), float(r.get('debit') or 0),
                     r.get('category'), r.get('status'), r.get('account')] for r in db.get('BS') or []]
            t = BS.totals(db.get('BS') or [])
            body.append(['جمع', '', '', t['credit'], t['debit'], '', ''])
            return h._send(200, build_xlsx([('صورتحساب بانک', heads, body,
                                             ['خالص (بستانکار − بدهکار): %s ریال' % BS.amount_txt(t['net'])])]),
                           'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                           {'Content-Disposition': "attachment; filename*=UTF-8''%s" % 'bank-stmt.xlsx'})
        if name == 'personnel/sample':
            _need(me, 'dehyar', 'clerk')
            if not tab_allowed(role, 'personnel', me.get('perms')):
                raise ApiError('دسترسی به این بخش مجاز نیست.', 403)
            return h._send(200, PIO.sample_xlsx(), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                           {'Content-Disposition': "attachment; filename*=UTF-8''%s" % 'personnel-sample.xlsx'})
        if name == 'payroll/report':
            _need(me, 'dehyar', 'clerk')
            if not tab_allowed(role, 'payroll', me.get('perms')):
                raise ApiError('دسترسی به این بخش مجاز نیست.', 403)
            db, _ = _view(me)
            ym = _f(q, 'month') or PAY.current_month()
            rows, tot = PAY.month_report(db, ym)
            return h._json({'month': ym, 'headers': ['نام', 'سمت', 'روز قابل پرداخت', 'حقوق و مزایا', 'بیمه', 'مالیات', 'جریمه‌ها', 'جمع کسورات', 'خالص پرداختی'],
                            'rows': rows, 'total': tot})
        if name == 'search':
            db, _ = _view(me)
            res = gsearch.search(db, _f(q, 'q'), allowed=lambda tab: tab_allowed(role, tab, me.get('perms')))
            return h._json([{'kind': k, 'label': lab, 'title': t, 'sub': sub, 'tab': tab, 'id': rid} for k, lab, t, sub, tab, rid in res])
        if name == 'report':
            rep = RP.BY_KEY.get(_f(q, 'key'))
            if not rep or role not in rep.roles:
                raise ApiError('گزارش مجاز نیست.', 403)
            db, _ = _view(me)
            params = {k: _f(q, k) for k in ('start', 'end', 'year', 'days', 'text')}
            res = RP.run(db, rep.key, params)
            fmt = _f(q, 'fmt', 'json')
            fn = quote('%s-%s' % (res['title'], today().replace('/', '-')))
            if fmt == 'xlsx':
                return h._send(200, build_xlsx([(res['title'], res['headers'], res['rows'], res['notes'])]),
                               'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                               {'Content-Disposition': "attachment; filename*=UTF-8''%s.xlsx" % fn})
            if fmt == 'csv':
                return h._send(200, csv_bytes(res['headers'], res['rows']), 'text/csv; charset=utf-8',
                               {'Content-Disposition': "attachment; filename*=UTF-8''%s.csv" % fn})
            if fmt == 'html':
                html = RP.to_html(res, db.get('cfg', {}).get('org', ''), today())
                html = html.replace('</body>', '<script>window.onload=function(){window.print()}</script></body>')
                return h._send(200, html, 'text/html; charset=utf-8')
            return h._json(res)
        if name == 'cash':
            _need(me, 'dehyar')
            db, _ = _view(me)
            rows = sorted(db.get('T') or [], key=lambda x: (x.get('date') or '', x.get('id') or 0), reverse=True)
            return h._json({'rows': rows, 'balance': FIN.balance(rows), 'totals': FIN.totals(rows)})
        if name == 'loans':
            _need(me, 'dehyar')
            db, _ = _view(me)
            assets = {a['id']: a for a in db.get('A') or []}
            out = [dict(l, asset=(assets.get(l.get('asset_id')) or {}).get('name', '؟'), late=bool(l.get('due_date') and not l.get('returned') and l['due_date'] < today()))
                   for l in db.get('AM') or []]
            return h._json({'loans': out, 'assets': [{'id': a['id'], 'name': a.get('name'), 'code': a.get('code')} for a in assets.values()]})
        if name == 'org_options':
            db, _ = _view(me)
            return h._json([{'label': o[0], 'to': o[3], 'sender': o[4]} for o in ORG.options(db)])
        if name == 'council/session':
            _need(me, 'dehyar', 'council')
            db, _ = _view(me)
            s = find(db.get('S'), _f(q, 'id'))
            if not s:
                raise ApiError('جلسه پیدا نشد.', 404)
            return h._json({'no': s.get('no'), 'date': s.get('date'), 'res': C.items_of(s, 'res'), 'disc': s.get('disc') or '',
                            'votes': s.get('votes') or [], 'atts': s.get('atts') or [], 'members': len(C.members(db)),
                            'sessions': [{'id': x['id'], 'no': x.get('no'), 'date': x.get('date')} for x in db.get('S') or []]})
        if name == 'property/history':
            db, _ = _view(me)
            rows = PRP.history(db, _f(q, 'id'))
            return h._json([{'kind': k, 'title': t, 'date': d, 'tab': tab, 'id': rid} for k, t, d, tab, rid in rows])
        if name == 'map/state':
            db, _ = _view(me)
            cfg = db.get('cfg') or {}
            base = _base(cfg)
            st = croq_geo.calibration_state(cfg)
            size = list(base['size']) if base['kind'] else None
            st.update(image_id=base['image_id'], size=size, vector=base['meta'], map_crs=cfg.get('map_crs') or '', foundation_crs=cfg.get('foundation_crs') or '',
                      can_edit=role == 'dehyar', polygons=[])
            if base['kind']:
                from ..domain.records import link_title
                polys = croq_geo.property_polygons(base['cfg'], db.get('PR') or [], size)
                for pl in polys:
                    pl['title'] = link_title(db, 'PR', pl['id'])
                st['polygons'] = polys
            return h._json(st)
        if name == 'map/vector':
            db, _ = _view(me)
            base = _base(db.get('cfg') or {})
            if base['kind'] != 'vector':
                raise ApiError('نقشه‌ی پایه‌ی برداری تنظیم نشده است.', 404)
            return h._json(VB.payload(base['data'], base['meta']))
        if name == 'permit/info':
            db, _ = _view(me)
            p = _permit(db, _f(q, 'id'))
            forms = []
            for k in p.get('tids') or []:
                t = PM.pk(db, k)
                if t and str(k)[0] == 't':
                    forms.append({'key': k, 'title': t['n']})
            prop = find(db.get('PR'), p.get('property_id')) if p.get('property_id') else None
            return h._json({'forms': forms, 'archive': p.get('archive') or [], 'property': RC.record_title(db, SCHEMAS['PR'], prop) if prop else '',
                            'props': [{'id': x['id'], 'title': RC.link_title(db, 'PR', x['id'])} for x in db.get('PR') or []],
                            'pays': p.get('pays') or [], 'pays_totals': PM.pays_totals(p),
                            'map_ready': bool(croq_geo.model_of(db.get('cfg', {}))[0]), 'croq': p.get('croq'), 'croq1': p.get('croq1'),
                            'base_image': db.get('cfg', {}).get('map_image_id'), 'base_vector': _vector_data(db.get('cfg') or {}) is not None})
        if name == 'permit/page':
            db, _ = _view(me)
            return h._send(200, permit_page(db, _f(q, 'id'), _f(q, 'form'), _f(q, 'compact') == '1'), 'text/html; charset=utf-8')
        return h._send(404, b'not found', 'text/plain')

    data = _json_body(body)
    if name == 'save':
        s = _schema(me, data['key'])
        rec, is_new = data['record'], bool(data.get('is_new'))

        def fn(db):
            errs = RC.validate(db, s, rec)
            if errs:
                raise ApiError(errs)
            old = find(db.get(s.key), rec.get('id')) if rec.get('id') else None
            if is_new or not old:
                rec['id'] = new_id()
                if s.number:
                    RC.assign_number(db, s, rec)
                rec.setdefault('created', today())
                rec.setdefault('by', me['name'])
                if s.key == 'A':
                    rec['active'] = True
                merged = rec
            else:
                merged = dict(old)
                merged.update(rec)
            RC.upsert(db, s, merged)
            # بانک خیابان‌ها/کوچه‌ها/پلاک‌ها: هر مقدار تازه‌ی ملک در وب هم به بانک اضافه می‌شود (ماده ۱۸)
            if s.key == 'PR':
                try:
                    from ..domain import geos as _GEO
                    _GEO.capture(db, merged)
                except Exception:
                    pass
            return merged
        rec = _mutate(me, fn)
        db, _ = _view(me)
        return h._json({'ok': True, 'record': rec, 'summary': RC.summary_lines(db, s, rec)})
    if name == 'summary':
        s = _schema(me, data['key'])
        db, _ = _view(me, persist=False)
        return h._json({'summary': RC.summary_lines(db, s, data['record'])})
    if name == 'delete':
        s = _schema(me, data['key'])
        _need(me, 'dehyar')

        def fn(db):
            # حذف = انتقال به «حذف شده‌ها»؛ پیوست‌ها همراه رکورد در سطل می‌مانند و فقط
            # در «حذف قطعی» از سطل پاک می‌شوند (نسخه ۷٫۵)
            RC.delete(db, s, data['id'], me.get('name', ''))
        _mutate(me, fn)
        return h._json({'ok': True})
    if name == 'recycle/restore':
        _need(me, 'dehyar')

        def fn(db):
            ok, msg = RB.restore(db, data.get('id'))
            if not ok:
                raise ApiError(msg)
        _mutate(me, fn)
        return h._json({'ok': True})
    if name == 'recycle/purge':
        _need(me, 'dehyar')

        def fn(db):
            if data.get('all'):
                att_ids = RB.clear_all(db)
            else:
                att_ids, ok = RB.purge(db, data.get('id'))
                if not ok:
                    raise ApiError('این مورد دیگر در سطل نیست.', 404)
            for iid in att_ids:
                try:
                    attachments.delete(iid)
                except (OSError, ValueError, TypeError):
                    pass
        _mutate(me, fn)
        return h._json({'ok': True})
    if name == 'budget/save':
        _need(me, 'dehyar')

        def fn(db):
            items = data.get('items')
            if not isinstance(items, list):
                raise ApiError('ساختار سرفصل‌ها معتبر نیست.')
            out = []
            for x in items:
                if not str(x.get('title') or '').strip():
                    continue
                code = str(x.get('code') or '').strip()
                out.append({'id': str(x.get('id') or new_id()), 'code': code,
                            'title': str(x.get('title')).strip(), 'kind': BG.INCOME if x.get('kind') == BG.INCOME else BG.EXPENSE,
                            'amount': en(str(x.get('amount') or 0)).replace(',', '') or 0, 'note': str(x.get('note') or ''),
                            'parent': str(x.get('parent') or '') or BG.parent_of(code)})
            BG.save_items(db, out)
            if data.get('forecast'):
                BG.save_forecast_cfg(db, data['forecast'])
        _mutate(me, fn)
        return h._json({'ok': True})
    if name == 'budget/import':
        _need(me, 'dehyar')

        def fn(db):
            rows = data.get('rows')
            if not isinstance(rows, list) or not rows:
                raise ApiError('سطرهای فایل Excel دریافت نشد.')
            items, n = BG.import_rows(rows)
            BG.save_items(db, items)
            db.setdefault('cfg', {})['budget_ver'] = BG.BUDGET_VER
        _mutate(me, fn)
        return h._json({'ok': True})
    if name == 'social/send':
        _need(me, 'dehyar')
        # اصلاح SM-2: ارسال شبکه‌ای بیرون از قفل سراسری انجام می‌شود (فقط خواندن کوتاه داده)
        # تا کل سرور هنگام ارسال بلوکه نشود؛ ثبت سابقه انتشار داخل قفل انجام می‌شود.
        from ..domain import social as SO
        text = str(data.get('text') or '')
        kinds = [str(k) for k in (data.get('kinds') or [])]
        db_snap, _rev = store.get()
        res = SO.send_all(db_snap or {}, text, image_bytes=None, kinds=kinds)

        def fn_history(db):
            SO.save_history(db, text, res, audience='وب', user=me.get('name', ''))
        _mutate(me, fn_history)
        return h._json({'ok': True, 'result': {k: {'ok': v[0], 'msg': v[1]} for k, v in res.items()}})
    if name == 'gist/sync':
        _need(me, 'dehyar')
        # اصلاح SM-2: تماس شبکه‌ای گیت‌هاب هم بیرون از قفل سراسری اجرا می‌شود
        from ..domain import gist as GS
        db_snap, _rev = store.get()
        out = GS.sync(db_snap or {})
        return h._json({'ok': not out[1], 'applied': out[0], 'error': out[1]})
    if name == 'budget/reset':
        _need(me, 'dehyar')

        def fn(db):
            BG.reset_to_default(db)
        _mutate(me, fn)
        return h._json({'ok': True})
    if name == 'permit/pays':
        _need(me, 'dehyar', 'clerk')

        def fn(db):
            p = _permit(db, data.get('id'))
            pays = data.get('pays')
            if not isinstance(pays, list):
                raise ApiError('ساختار اقساط معتبر نیست.')
            out = []
            for x in pays:
                if not str(x.get('amount') or '').strip():
                    continue
                out.append({'amount': en(str(x.get('amount'))).replace(',', ''), 'due': str(x.get('due') or ''),
                            'way': str(x.get('way') or ''), 'check_no': str(x.get('check_no') or ''),
                            'check_bank': str(x.get('check_bank') or ''), 'receipt_no': str(x.get('receipt_no') or ''),
                            'pay_date': str(x.get('pay_date') or ''),
                            'status': 'پرداخت‌شده' if str(x.get('status')) == 'پرداخت‌شده' else 'در انتظار پرداخت'})
            p['pays'] = out
        _mutate(me, fn)
        return h._json({'ok': True})
    if name == 'todo':
        def fn(db):
            r = find(db.get('TD'), data['id'])
            if not r:
                raise ApiError('برنامه پیدا نشد.', 404)
            act = data['action']
            if act == 'done':
                TODO.complete(db, r)
            elif act == 'tomorrow':
                TODO.postpone(r, 1)
            elif act == 'week':
                TODO.postpone(r, 7)
            elif act == 'cancel':
                TODO.cancel(r)
            elif act == 'reopen':
                TODO.reopen(r)
        _mutate(me, fn)
        return h._json({'ok': True})
    if name == 'cash/add':
        _need(me, 'dehyar')

        def fn(db):
            tx = FIN.new_tx(data['kind'], data['amount'], data.get('desc', ''), data.get('date') or today(), data.get('cat', ''),
                            data.get('payee', ''), data.get('doc') or 'فاقد مدرک', data.get('note', ''))
            db.setdefault('T', []).append(tx)
        _mutate(me, fn)
        return h._json({'ok': True})
    if name == 'cash/del':
        _need(me, 'dehyar')

        def fn(db):
            # حذف گردش تنخواه = انتقال به «حذف شده‌ها» (نسخه ۷٫۵)
            tx = find(db.get('T'), data.get('id'))
            if tx is not None:
                RB.move(db, 'T', tx, '%s %s' % (tx.get('description') or tx.get('kind') or '', tx.get('amount') or ''), me.get('name', ''))
            db['T'] = [x for x in db.get('T') or [] if str(x.get('id')) != str(data['id'])]
            from ..domain.dbmodel import tomb
            tomb(db, data['id'])
        _mutate(me, fn)
        return h._json({'ok': True})
    if name in ('loan/add', 'loan/return'):
        _need(me, 'dehyar')

        def fn(db):
            if name == 'loan/add':
                db.setdefault('AM', []).append(AS.new_loan(data['asset_id'], data.get('receiver', ''), data.get('handover_date', ''), data.get('due_date', ''),
                                                           data.get('condition', ''), data.get('notes', '')))
            else:
                AS.mark_return(find(db.get('AM'), data['id']), data.get('return_date') or today(), data.get('condition_in', ''), data.get('notes', ''))
        try:
            _mutate(me, fn)
        except ValueError as e:
            raise ApiError(str(e))
        return h._json({'ok': True})
    if name.startswith('map/'):
        _need(me, 'dehyar')

        def fn(db):
            cfg = db.setdefault('cfg', {})
            op = name[4:]
            if op == 'config':
                cfg['map_crs'] = str(data.get('map_crs') or '').strip()
                cfg['foundation_crs'] = str(data.get('foundation_crs') or '').strip()
            elif op == 'image':
                raw = _img_bytes(data['image_id'])
                if not raw or raw[:2] != b'\xff\xd8':
                    raise ApiError('تصویر نقشه معتبر نیست (باید JPEG باشد).')
                w, hh = _size(raw)
                if max(w, hh) > 9000:
                    raise ApiError('تصویر نقشه بیش از حد بزرگ است؛ حداکثر ۹۰۰۰ پیکسل.')
                old = cfg.get('map_image_id')
                cfg['map_image_id'], cfg['map_control_points'] = data['image_id'], []
                cfg.pop('map_affine', None)
                if old and old != data['image_id']:
                    try:
                        os.remove(os.path.join(IMGDIR, '%d.jpg' % int(old)))
                    except (OSError, ValueError):
                        pass
            elif op == 'point_add':
                raw = _img_bytes(cfg.get('map_image_id'))
                if not raw:
                    raise ApiError('ابتدا تصویر پایه را بارگذاری کنید.')
                w, hh = _size(raw)
                px, py, x, y = (float(data[k]) for k in ('px', 'py', 'x', 'y'))
                if not (0 <= px <= w and 0 <= py <= hh):
                    raise ApiError('نقطه خارج از تصویر نقشه است.')
                pts = cfg.get('map_control_points') or []
                if pts and not all('x' in p and 'y' in p for p in pts):
                    pts = []      # نقاط قدیمی جغرافیایی با X/Y سازگار نیستند
                pts.append({'px': px, 'py': py, 'x': x, 'y': y})
                cfg['map_control_points'] = pts
            elif op == 'point_del':
                pts = cfg.get('map_control_points') or []
                i = int(data['index'])
                if 0 <= i < len(pts):
                    pts.pop(i)
                cfg['map_control_points'] = pts
            elif op == 'points_clear':
                cfg['map_control_points'] = []
            elif op == 'check':
                st = croq_geo.calibration_state(cfg)
                model, _ = croq_geo.model_of(cfg)
                if model:
                    cfg['map_affine'] = model
                else:
                    cfg.pop('map_affine', None)
            else:
                raise ApiError('عملیات ناشناخته.', 404)
            return croq_geo.calibration_state(cfg)
        res = _mutate(me, fn)
        return h._json(dict(res, ok=True))
    if name == 'cp/to_council':
        def fn(db):
            r = find(db.get('CP'), data['id'])
            if not r:
                raise ApiError('مورد پیدا نشد.', 404)

            class _Repo:
                def __init__(self, d):
                    self.db, self.user = d, me

                def save(self):
                    pass

                def pull(self):
                    return self.db
            req = C.new_request(db)
            req.update(title=r.get('subject') or '', who=r.get('applicant_name') or RC.link_title(db, 'H', r.get('applicant')),
                       phone=r.get('phone') or '', subject=r.get('desc') or r.get('subject') or '')
            C.save_request(_Repo(db), req)
        _need(me, 'dehyar')
        _mutate(me, fn)
        return h._json({'ok': True})
    if name == 'council/extras':
        _need(me, 'dehyar', 'council')

        def fn(db):
            s = find(db.get('S'), data['id'])
            if not s:
                raise ApiError('جلسه پیدا نشد.', 404)
            errs = C.validate_votes(data.get('votes') or [], len(C.members(db)))
            if errs:
                raise ApiError(errs)
            s['disc'], s['votes'], s['atts'] = data.get('disc', ''), data.get('votes') or [], data.get('atts') or []
        _mutate(me, fn)
        return h._json({'ok': True})
    if name == 'permit/archive':
        def fn(db):
            p = _permit(db, data['id'])
            title, text, _ = PM.form_dsl(p, db, data['form'], compact=False)
            page = permit_page(db, data['id'], data['form'], False)
            ver = PM.next_version(p, title)
            att = attachments.save(page.encode('utf-8'), PM.archive_name(p, title, ver).replace('.pdf', '.html'))
            return PM.add_archive_version(p, att, title, me['name'], today())
        return h._json({'ok': True, 'entry': _mutate(me, fn)})
    if name == 'permit/property':
        def fn(db):
            p = _permit(db, data['id'])
            if data['action'] == 'apply':
                prop = find(db.get('PR'), data['prop_id'])
                if not prop:
                    raise ApiError('ملک پیدا نشد.', 404)
                PRP.apply_to_permit(p, db, prop)
                return {'msg': 'مشخصات ملک و مالک در پرونده درج شد.'}
            prop, created = PRP.from_permit(p, db)
            return {'msg': ('ملک جدید ثبت شد (%s).' if created else 'ملک متصل به‌روز شد (%s).') % (prop.get('code') or '')}
        return h._json(dict(_mutate(me, fn), ok=True))
    if name == 'croq/layout':
        db, _ = _view(me)
        p = _permit(db, data['id'])
        cfg = db.get('cfg') or {}
        base = _base(cfg)
        if not base['kind']:
            raise ApiError('نقشه پایه در تنظیمات (نسخه‌ی دسکتاپ) بارگذاری نشده است.')
        iid, size, vcfg = base['image_id'], base['size'], base['cfg']
        if data['kind'] == 'exact':
            pts = croq_geo.exact_points(vcfg, p.get('vals') or {})
        else:
            pts = [(float(a), float(b)) for a, b in data['points']]
            if len(pts) != 4:
                raise ApiError('دقیقاً چهار گوشه‌ی تقریبی لازم است.')
        lay = croq_geo.layout(vcfg, pts, data['kind'], size)
        lay['crop'], lay['size'] = list(lay['crop']), list(lay['size'])
        res = {'ok': True, 'layout': lay, 'base_id': iid, 'base_size': list(size), 'points': pts, 'vector': base['meta']}
        if data['kind'] == 'approx':
            # مختصات واقعی چهار گوشه برای درج در فرم و Word (اگر نقشه کالیبره باشد)
            try:
                fill = {}
                croq_geo.fill_vals(fill, croq_geo.approx_coords(vcfg, pts))
                res['fill'] = fill
            except (CQ.CroquisError, ValueError) as e:
                res['fill_error'] = str(e)
        return h._json(res)
    if name == 'croq/attach':
        def fn(db):
            p = _permit(db, data['id'])
            key = 'croq' if data['kind'] == 'exact' else 'croq1'
            old = p.get(key)
            p[key] = data['image_id']
            other = p.get('croq1' if key == 'croq' else 'croq')
            if old and old != other:
                try:
                    os.remove(os.path.join(IMGDIR, '%d.jpg' % int(old)))
                except (OSError, ValueError):
                    pass
            m = p.setdefault('map', {})
            m['base_image_id'] = (db.get('cfg') or {}).get('map_image_id')
            m['base_vector_id'] = (db.get('cfg') or {}).get('map_vector_attachment_id')
            if data['kind'] == 'approx':
                m['approx'] = data.get('points') or []
        _mutate(me, fn)
        return h._json({'ok': True})
    if name == 'geo/coords':
        # مختصات واقعی چهار گوشه‌ی انتخاب‌شده روی نقشه (برای فرم پروانه و بانک املاک)
        db, _ = _view(me)
        try:
            pts = [(float(a), float(b)) for a, b in data['points']]
            fill = {}
            croq_geo.fill_vals(fill, croq_geo.approx_coords(_base(db.get('cfg') or {})['cfg'], pts))
        except (CQ.CroquisError, ValueError, KeyError, TypeError) as e:
            raise ApiError(str(e) or 'مختصات محاسبه نشد.')
        return h._json({'ok': True, 'fill': fill})
    if name == 'settings/import':
        _need(me, 'dehyar')
        changed = []

        def fn(db):
            changed.extend(SIO.import_settings(db.setdefault('cfg', {}), data.get('text') or ''))
        try:
            _mutate(me, fn)
        except ValueError as e:
            raise ApiError(str(e))
        return h._json({'ok': True, 'changed': len(changed)})
    if name == 'personnel/import':
        _need(me, 'dehyar', 'clerk')
        if not tab_allowed(me['role'], 'personnel', me.get('perms')):
            raise ApiError('دسترسی به این بخش مجاز نیست.', 403)
        import base64
        try:
            parsed, errs = PIO.parse_xlsx(base64.b64decode(data.get('b64') or ''))
        except (ValueError, TypeError) as e:
            raise ApiError(str(e) or 'فایل معتبر نیست.')
        out = {}

        def fn(db):
            out['added'], out['msgs'] = PIO.import_into(db, parsed, me)
        _mutate(me, fn)
        return h._json({'ok': True, 'added': out['added'], 'messages': errs + out['msgs']})
    if name == 'bankstmt/import':
        _need(me, 'dehyar', 'clerk')
        if not tab_allowed(me['role'], 'finance', me.get('perms')):
            raise ApiError('دسترسی به این بخش مجاز نیست.', 403)
        import base64
        from ..services.xlsx_import import parse_table
        try:
            matrix = parse_table(base64.b64decode(data.get('b64') or ''))
        except (ValueError, TypeError) as e:
            raise ApiError(str(e) or 'فایل معتبر نیست.')
        rows, msgs = BS.from_matrix(matrix, account=str(data.get('account') or ''))
        if not rows:
            raise ApiError('ردیف معتبری در فایل پیدا نشد.\n' + '\n'.join(msgs))
        out = {}

        def fn(db):
            for rec in rows:
                r = BS.make(account=rec['account'], date=rec['date'], time=rec['time'], desc=rec['desc'],
                            credit=rec['credit'], debit=rec['debit'], category=rec['category'], ref=rec.get('ref'))
                r['status'] = 'مغایرت'
                r['by'] = me.get('name', '')
                db.setdefault('BS', []).append(r)
            out['added'] = len(rows)
        _mutate(me, fn)
        return h._json({'ok': True, 'added': out['added'], 'messages': msgs})
    if name == 'bankstmt/save':
        _need(me, 'dehyar', 'clerk')
        if not tab_allowed(me['role'], 'finance', me.get('perms')):
            raise ApiError('دسترسی به این بخش مجاز نیست.', 403)

        def fn(db):
            r = find(db.get('BS') or [], data.get('id'))
            if not r:
                raise ApiError('این ردیف دیگر وجود ندارد.', 404)
            for k in ('date', 'time', 'desc', 'category', 'note', 'account'):
                if k in data:
                    r[k] = str(data[k] or '').strip()
            for k in ('credit', 'debit'):
                if k in data:
                    r[k] = BS._digits(data[k])
            if not r.get('status'):
                r['status'] = 'مغایرت'
        _mutate(me, fn)
        return h._json({'ok': True})
    if name == 'bankstmt/add':
        _need(me, 'dehyar', 'clerk')
        if not tab_allowed(me['role'], 'finance', me.get('perms')):
            raise ApiError('دسترسی به این بخش مجاز نیست.', 403)

        def fn(db):
            r = BS.make(account=str(data.get('account') or ''), date=data.get('date') or '', time=data.get('time') or '',
                        desc=data.get('desc') or '', credit=data.get('credit') or '', debit=data.get('debit') or '',
                        category=data.get('category') or '', note=data.get('note') or '')
            r['status'] = 'مغایرت'
            r['by'] = me.get('name', '')
            db.setdefault('BS', []).append(r)
        _mutate(me, fn)
        return h._json({'ok': True})
    if name == 'bankstmt/del':
        _need(me, 'dehyar', 'clerk')
        if not tab_allowed(me['role'], 'finance', me.get('perms')):
            raise ApiError('دسترسی به این بخش مجاز نیست.', 403)

        def fn(db):
            # حذف ردیف صورتحساب = انتقال به «حذف شده‌ها» (نسخه ۷٫۵)
            r = find(db.get('BS') or [], data.get('id'))
            if r is not None:
                RB.move(db, 'BS', r, str(r.get('desc') or '')[:60], me.get('name', ''))
            db['BS'] = [x for x in db.get('BS') or [] if str(x.get('id')) != str(data['id'])]
            from ..domain.dbmodel import tomb
            tomb(db, data['id'])
        _mutate(me, fn)
        return h._json({'ok': True})
    if name == 'bankstmt/match':
        _need(me, 'dehyar', 'clerk')
        if not tab_allowed(me['role'], 'finance', me.get('perms')):
            raise ApiError('دسترسی به این بخش مجاز نیست.', 403)
        out = {}

        def fn(db):
            out['n'] = BS.auto_match(db, db.get('BS') or [])
        _mutate(me, fn)
        return h._json({'ok': True, 'matched': out['n']})
    if name == 'bankstmt/link':
        _need(me, 'dehyar', 'clerk')
        if not tab_allowed(me['role'], 'finance', me.get('perms')):
            raise ApiError('دسترسی به این بخش مجاز نیست.', 403)

        def fn(db):
            r = find(db.get('BS') or [], data.get('id'))
            if not r:
                raise ApiError('این ردیف دیگر وجود ندارد.', 404)
            try:
                BS.match_with(db, r, data.get('fn_id'))
            except ValueError as e:
                raise ApiError(str(e))
        _mutate(me, fn)
        return h._json({'ok': True})
    if name == 'bankstmt/unlink':
        _need(me, 'dehyar', 'clerk')
        if not tab_allowed(me['role'], 'finance', me.get('perms')):
            raise ApiError('دسترسی به این بخش مجاز نیست.', 403)

        def fn(db):
            r = find(db.get('BS') or [], data.get('id'))
            if not r:
                raise ApiError('این ردیف دیگر وجود ندارد.', 404)
            BS.unmatch(r)
            r['status'] = 'مغایرت'
        _mutate(me, fn)
        return h._json({'ok': True})
    if name == 'bankstmt/convert':
        _need(me, 'dehyar', 'clerk')
        if not tab_allowed(me['role'], 'finance', me.get('perms')):
            raise ApiError('دسترسی به این بخش مجاز نیست.', 403)
        out = {}

        def fn(db):
            r = find(db.get('BS') or [], data.get('id'))
            if not r:
                raise ApiError('این ردیف دیگر وجود ندارد.', 404)
            if str(r.get('status') or '') == 'تطبیق شده':
                raise ApiError('این ردیف تطبیق داده شده است؛ برای تبدیل، ابتدا تطبیق را قطع کنید.')
            if not str(r.get('desc') or '').strip():
                raise ApiError('ابتدا شرح ردیف را مشخص کنید (مبلغ بدون شرح قابل تبدیل به سند نیست).')
            new = BS.convert_to_fn(db, r, me)
            out['no'] = new.get('no')
        _mutate(me, fn)
        return h._json({'ok': True, 'no': out['no']})
    if name == 'sms/test':
        _need(me, 'dehyar')
        c = SMS.conf({'cfg': {'sms': data.get('sms') or {}}})
        ok, detail = SMS.send(c, data.get('to'), data.get('text') or 'پیامک آزمایشی دبیرخانه دهیاری')
        return h._json({'ok': ok, 'detail': detail})
    if name == 'payroll/generate':
        _need(me, 'dehyar', 'clerk')
        if not tab_allowed(me['role'], 'payroll', me.get('perms')):
            raise ApiError('دسترسی به این بخش مجاز نیست.', 403)
        ym = en(str(data.get('month') or '')).strip()
        parts = ym.split('/')
        if not (len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit() and 1 <= int(parts[1]) <= 12):
            raise ApiError('ماه حقوق را به شکل ۱۴۰۵/۰۸ وارد کنید.')
        ym = '%04d/%02d' % (int(parts[0]), int(parts[1]))
        return h._json({'ok': True, 'created': _mutate(me, lambda db: PAY.generate_month(db, ym, me))})
    if name == 'permit/out':
        # خروجی Word پروانه از همان مسیر سرور دسکتاپ (کروکی و جدول مختصات هم‌تراز دسکتاپ)
        _need(me, 'dehyar', 'clerk')
        out = {}

        def fn(db):
            p = _permit(db, data.get('id'))
            only = str(data.get('only') or '') or None
            fname, spec = PM.export_spec(p, db, only)
            out['fname'], out['spec'] = fname, spec
        _mutate(me, fn)
        return h._json({'ok': True, 'fname': out['fname'], 'spec': out['spec']})
    raise ApiError('مسیر ناشناخته.', 404)
