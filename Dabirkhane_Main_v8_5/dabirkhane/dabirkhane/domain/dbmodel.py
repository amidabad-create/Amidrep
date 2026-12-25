"""مدل داده‌ی مشترک (db): مقادیر پیش‌فرض، ترمیم ساختار، شماره‌گذاری و جستجو."""
from . import seeds
from .jalali import today
from .ids import dedupe_ids
from . import todo as _todo
from . import budget as _budget
from .textutil import en

SEED_P_VERSION = 9   # ۷٫۷: متن فرم ۱۴/۱۵ (شرح تخلف)، گزینه نوع ملک، ROLES ناظر و fz فرم‌های ۴-۷
ID_CHECKED = ('H', 'A', 'AM', 'T', 'PR', 'FN', 'PJ', 'CP', 'CT', 'OR', 'CU', 'WF', 'TD', 'AU', 'BS', 'HH', 'DL', 'PL', 'MF')
DEFAULT_MINUTES_TXT = ('جلسه شماره {{شماره جلسه}} {{نام شورا}} در تاریخ {{تاریخ}} ساعت {{ساعت}} در محل {{محل}} '
                       'با حضور اعضای زیر تشکیل و پس از بحث و بررسی، مصوبات ذیل به تصویب رسید.')


def find(items, id_):
    for x in items or []:
        if str(x.get('id')) == str(id_):
            return x
    return None


def tomb(db, id_):
    db.setdefault('tomb', []).append(id_)


def _upgrade_backup(db, old_ver):
    """بخش ۱۸–۱ سند الزامات: پیش از تغییرات ساختاری نسخه‌ی جدید، یک نسخه‌ی پشتیبان کامل از
    پایگاه‌داده (JSON) در پوشه‌ی data/backup ذخیره می‌شود؛ آخرین ۳۰ نسخه نگه داشته می‌شود."""
    import json as _json
    import os as _os
    try:
        from ..config import DATA as DATA_DIR
    except Exception:
        return
    try:
        from .. import version as _VER
        bdir = _os.path.join(DATA_DIR, 'backup')
        _os.makedirs(bdir, exist_ok=True)
        name = 'upgrade-%s-to-%s.json' % (str(old_ver or 'old').replace('.', '_'), _VER.APP_VERSION.replace('.', '_'))
        path = _os.path.join(bdir, name.replace('/', '-'))
        with open(path, 'w', encoding='utf-8') as f:
            _json.dump(db, f, ensure_ascii=False)
        # نگه‌داشتن آخرین ۳۰ پشتیبان ارتقا
        ups = sorted([x for x in _os.listdir(bdir) if x.startswith('upgrade-') and x.endswith('.json')])
        for x in ups[:-30]:
            try:
                _os.remove(_os.path.join(bdir, x))
            except OSError:
                pass
        try:
            from . import log as LOG
            LOG.event(db, 'info', 'نسخه‌ی پشتیبان پیش از ارتقا به نسخه‌ی %s ذخیره شد.' % _VER.APP_VERSION, where='dbmodel.upgrade_backup')
        except Exception:  # noqa: BLE001
            pass
    except Exception:  # noqa: BLE001
        pass


def _migrate_inquiry_coordinate_table(db):
    """فقط چیدمان مختصات فرم استعلام را اصلاح می‌کند و سایر ویرایش‌های کاربر را نگه می‌دارد."""
    old = '''@r نقطه ۱: X {{X تقریبی نقطه ۱}} | Y {{Y تقریبی نقطه ۱}}
@r نقطه ۲: X {{X تقریبی نقطه ۲}} | Y {{Y تقریبی نقطه ۲}}
@r نقطه ۳: X {{X تقریبی نقطه ۳}} | Y {{Y تقریبی نقطه ۳}}
@r نقطه ۴: X {{X تقریبی نقطه ۴}} | Y {{Y تقریبی نقطه ۴}}'''
    new = '''@G[1,1,1] نقطه | X | Y
@g نقطه ۱ | {{X تقریبی نقطه ۱}} | {{Y تقریبی نقطه ۱}}
@g نقطه ۲ | {{X تقریبی نقطه ۲}} | {{Y تقریبی نقطه ۲}}
@g نقطه ۳ | {{X تقریبی نقطه ۳}} | {{Y تقریبی نقطه ۳}}
@g نقطه ۴ | {{X تقریبی نقطه ۴}} | {{Y تقریبی نقطه ۴}}'''
    changed = False
    for template in db.get('tpl') or []:
        name = str(template.get('n') or '')
        txt = str(template.get('txt') or '')
        if (template.get('id') == 101 or 'استعلام' in name) and old in txt:
            template['txt'] = txt.replace(old, new, 1)
            changed = True
    return changed


def _migrate_sketch_height(db):
    """ارتفاع قدیمی کروکی فرم ۱ (۲۳٫۸ سانتی‌متر) از ارتفاع مفید صفحه‌ی دوم (حدود ۲۰ سانتی‌متر با سربرگ) بیشتر بود
    و کروکی به صفحه‌ی سوم می‌افتاد؛ فقط همین نشانه‌ی دقیق اصلاح می‌شود."""
    old, new, changed = ',13500]', ',7200]', False
    for t in db.get('tpl') or []:
        txt = t.get('txt') or ''
        if '@sf[' in txt and old in txt:
            t['txt'] = txt.replace(old, new)
            changed = True
    return changed


def _migrate_endwork_stamp(db):
    """ماده ۶ اصلاحات ۷٫۹: گواهی پایان ساخت هم مثل بقیه‌ی فرم‌ها خط «شماره و تاریخ نامه صادره»
    (خط شماره فرم) در سربرگ خروجی می‌گیرد. فقط به قالبی که این خط را ندارد اضافه می‌شود؛
    قالب سفارشی‌شده‌ی کاربر بازنویسی نمی‌شود."""
    changed = False
    for t in db.get('tpl') or []:
        if t.get('id') != 118 and 'پایان ساخت' not in str(t.get('n') or ''):
            continue
        txt = str(t.get('txt') or '')
        if txt and '@x {{خط شماره فرم}}' not in txt:
            t['txt'] = '@x {{خط شماره فرم}}\n' + txt
            changed = True
    return changed


def fix_db(db):
    """ساختار db را کامل می‌کند. اگر db عوض شده و باید ذخیره شود (db, True) برمی‌گرداند.

    نسخه ۸٫۳ (بخش ۱۸ سند الزامات): ثبت مهاجرت‌های کنترل‌شده — قبل از هر تغییر ساختاری نسخه‌ی جدید،
    یک نسخه‌ی پشتیبان خودکار از کل پایگاه‌داده در data/backup تهیه می‌شود (upgrade backup) و
    شماره‌ی نسخه‌ی برنامه در cfg ثبت می‌شود تا مهاجرت‌ها idempotent بمانند."""
    changed = False
    if not db or not db.get('cfg'):
        db = seeds.default_db()
    cfg = db['cfg']
    if db.get('tpl') is None:
        db['tpl'] = seeds.letter_templates()
    for k in ('P', 'dt', 'R', 'E', 'H'):
        if db.get(k) is None:
            db[k] = []
    for k in ('T', 'A', 'AM', 'PR', 'FN', 'PJ', 'CP', 'CT', 'OR', 'CU', 'WF', 'TD', 'AU', 'BS', 'HH', 'DL', 'PL', 'MF', 'SV',
              'GEO', 'BIN', 'AT', 'SG', 'SQ', 'SH', 'PT', 'J'):
        if db.get(k) is None:
            db[k] = []
            changed = True
    # ---- بخش ۱۸–۱ و ۱۸–۲: پشتیبان خودکار پیش از تغییرات ساختاری + دفتر مهاجرت کنترل‌شده
    try:
        from .. import version as _VER
        if str(cfg.get('app_ver') or '') != _VER.APP_VERSION:
            _upgrade_backup(db, cfg.get('app_ver'))
            cfg['app_ver'] = _VER.APP_VERSION
            changed = True
    except Exception:  # noqa: BLE001 — پشتیبان‌گیری نباید اجرا را متوقف کند
        pass
    if not cfg.get('fee'):
        cfg['fee'] = seeds.fee_default()
    if not cfg.get('pfont'):
        cfg['pfont'], cfg['pfs'] = 'B Nazanin', 13
    if db.get('seedP') != SEED_P_VERSION:
        if any(t.get('id') == 4 for t in db['tpl']):
            db['tpl'] = [t for t in db['tpl'] if t.get('id') != 4]
            tomb(db, 4)
        for x in seeds.permit_templates():
            idx = next((j for j, t in enumerate(db['tpl']) if t.get('id') == x['id']), -1)
            if idx < 0:
                db['tpl'].append(x)
            else:
                db['tpl'][idx] = x
        db['seedP'] = SEED_P_VERSION
        changed = True
    # این مهاجرت جزئی، قالب‌های سفارشی‌شده‌ی کاربر را بازنویسی نمی‌کند.
    if _migrate_inquiry_coordinate_table(db):
        changed = True
    if _migrate_sketch_height(db):
        changed = True
    if _migrate_endwork_stamp(db):
        changed = True
    if not db.get('seedM'):
        if not any(t.get('cat') == 'minutes' for t in db['tpl']) and db.get('seedP') is not None:
            db['tpl'].append({'id': 201, 'n': 'صورتجلسه شورا', 'cat': 'minutes', 'who': '', 'sub': '', 'txt': DEFAULT_MINUTES_TXT})
        db['seedM'] = 1
        changed = True
    # شناسه‌های تکراری (خطای قدیمی ورود گروهی) ترمیم می‌شوند تا هر ردیف همیشه به همان رکورد برسد
    for k in ID_CHECKED:
        if db.get(k) and dedupe_ids(db[k]):
            changed = True
    # سرفصل‌های بودجه: اگر تعریف نشده باشد ساختار پیش‌فرض ساخته می‌شود (نسخه ۷٫۵)
    if _budget.ensure_defaults(db):
        changed = True
    # تعرفه‌های خدمات: اگر تعریف نشده باشند، فهرست نمونه ساخته می‌شود (نسخه ۷٫۷ — ماده ۲۱)
    from . import tariffs as _tariffs
    if _tariffs.ensure_defaults(db):
        changed = True
    # خانوارها به‌عنوان موجودیت: برای هر «شماره خانوار» جدید بانک اهالی یک رکورد خانوار ساخته می‌شود
    if _seed_households(db):
        changed = True
    if _todo.auto_expire(db):
        changed = True
    for p in db['P']:
        p['tids'] = ['t%s' % k if isinstance(k, (int, float)) else k for k in p.get('tids', [])]
        p.setdefault('eng', {})
    if not cfg.get('font'):
        cfg['font'], cfg['fs'] = 'B Nazanin', 14
    cfg.setdefault('seq', {})
    cn = cfg.setdefault('cn', {'in': 0, 'out': 0, 'yr': 0})
    pre = cfg.setdefault('pre', {'in': 'و-', 'out': 'ص-'})
    if cn.get('pr') is None:
        cn['pr'] = 0
    if not pre.get('pr'):
        pre['pr'] = 'پ-'
    if cn.get('rq') is None:
        cn['rq'] = 0
    if not pre.get('rq'):
        pre['rq'] = 'ر-'
    if cfg.get('village') is None:
        cfg.update(village='عمیدآباد', bakhsh='مرکزی', shahrestan='ابهر', bakhshdari='مرکزی',
                   dehestan='', bakhshSabti='', bakhshdar='')
    if not cfg.get('province'):
        cfg['province'] = 'زنجان'
    # حساب‌های بانکی دهیاری و شورا (برای تنظیمات، فیش حقوقی و مغایرت‌گیری صورتحساب)
    acc = cfg.get('accounts')
    if not isinstance(acc, dict):
        acc = {}
    acc.setdefault('dehyari', [])
    acc.setdefault('council', [])
    cfg['accounts'] = acc
    return db, changed


def _seed_households(db):
    """از گروه‌های «شماره خانوار» بانک اهالی، رکورد خانوار با وضعیت اقتصادی «متوسط» ساخته می‌شود."""
    from .schemas import ECON_LEVELS
    groups = {}
    for r in db.get('H') or []:
        no = str(r.get('household_no') or '').strip()
        if not no:
            continue
        groups.setdefault(no, []).append(r)
    have = {str(x.get('no') or '') for x in db.get('HH') or []}
    n = 0
    for no, members in groups.items():
        if no in have:
            continue
        head = next((m for m in members if m.get('relation') == 'سرپرست'), members[0])
        db.setdefault('HH', []).append({'id': None, 'no': no, 'head': head.get('id'), 'econ': ECON_LEVELS[2],
                                        'income': '', 'housing_kind': '', 'members': len(members), 'support': '',
                                        'address': (head.get('address') or ''), 'notes': 'ساخته‌شده از بانک اهالی',
                                        'atts': [], 'created': today(), 'by': 'نرم‌افزار'})
        n += 1
    from .ids import new_id
    for x in db.get('HH') or []:
        if not x.get('id'):
            x['id'] = new_id()
    return n > 0


def next_no(db, kind):
    """شماره بعدی (in/out/pr/rq/pc) با پیشوند و سال جاری."""
    c = db['cfg']
    y = int(today()[:4])
    if c['cn'].get('yr') != y:
        c['cn'].update(yr=y, **{'in': 0, 'out': 0, 'pr': 0, 'rq': 0, 'pc': 0, 'pf': 0})
    return '%s%d/%d' % (c['pre'].setdefault(kind, 'پا-'), y, c['cn'].setdefault(kind, 0) + 1)


def to_int(s, default=0):
    try:
        return int(en(s).strip())
    except (ValueError, TypeError):
        return default
