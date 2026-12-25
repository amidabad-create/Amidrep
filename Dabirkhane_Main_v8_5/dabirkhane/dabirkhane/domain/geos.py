"""بانک خیابان‌ها، کوچه‌ها و پلاک‌ها — نسخه ۸٫۱ (بازطراحی طبق گزارش ارزیابی؛ اصلاحات GE-1 تا GE-6).

ساختار چهار سطحی: **روستا ← خیابان ← کوچه ← پلاک (+ خانوار/مالک)**

اصلاحات نسخه ۸٫۱ نسبت به ۷٫۸/۸٫۰:
  * GE-2: تکرار خیابان هم‌نام در «همان روستا» مجاز است؛ دامنه تکرارخیابان دیگر کل بانک نیست.
  * GE-3/GE-4: پیوند والد با **شناسه (pid)** نگه داشته می‌شود؛ نام والد فقط برای نمایش/سازگاری است.
    در نتیجه کوچه‌ی هم‌نام در دو خیابانِ دو روستا با هم قاطی نمی‌شوند و تغییر نام والد فرزندان را نمی‌شکند.
  * GE-1: پارسر نشانی بازنویسی شد؛ نام خیابان/کوچه روی «کوچه»، «بن‌بست»، «پلاک»، «طبقه»، «واحد»،
    «فاز» یا ویرگول/خط جدید متوقف می‌شود و دیگر کل جمله نشانی نام خیابان نمی‌شود.
  * GE-5: تغییر نام/ویرایش کد و حذف هر سطح از توابع همین ماژول پشتیبانی می‌شود (rename/edit/delete).
  * GE-6: تعارض مالکیت پلاک با نام یا کد ملی متفاوت هم اعلام می‌شود (قبلاً بی‌صدا نادیده گرفته می‌شد).
  * مهاجرت: `migrate_v2` پیوند pid را از نام والد + کد خیابان بازسازی می‌کند؛ idempotent و بی‌خطر.
"""
import re

from .dbmodel import find
from .ids import new_id
from .textutil import en, norm_key

KINDS = {'street': 'خیابان', 'alley': 'کوچه', 'plak': 'پلاک'}
PARENT_OF = {'street': '', 'alley': 'street', 'plak': 'alley'}
_ORDER = {'street': 0, 'alley': 1, 'plak': 2}

# کلمه‌های توقف پارسر نشانی (GE-1): نام خیابان/کوچه تا رسیدن به یکی از این‌ها گرفته می‌شود
_STOP_RE = r'(کوچه|کوچه‌?|بن\s?بست|بنبست|پلاک|پلاك|طبقه|واحد|فاز|بلوک|بلوك|فاز|میدان|بولوار|بلوار|جاده|اتباز|کارگاه|کارگاهی|پارک|پارك|نظام|فنی|آشپزخانه|سرویس|تاسیسات)'


# ------------------------------------------------------------------ پایه
def items(db):
    out = db.get('GEO')
    return out if isinstance(out, list) else []


def ensure_list(db):
    if not isinstance(db.get('GEO'), list):
        db['GEO'] = []
        return True
    return False


def _key(name):
    return norm_key(str(name or ''))


def village_code(db):
    """کد روستا از تنظیمات؛ برای جدول خیابان‌ها."""
    c = db.get('cfg') or {}
    return str(c.get('village_code') or c.get('villageCode') or '').strip()


def _norm_loose(name):
    """نرمال‌سازی نرم برای جلوگیری از تکرار با املای نزدیک (فاصله/اعراب/ی-ک عربی/اعداد فارسی)."""
    t = str(name or '').strip()
    t = en(t)
    t = t.replace('ي', 'ی').replace('ك', 'ک').replace('ة', 'ه').replace('أ', 'ا').replace('إ', 'ا')
    t = re.sub(r'[\u064B-\u065F\u0670]', '', t)
    t = re.sub(r'\s+', ' ', t)
    return t.lower()


# ------------------------------------------------------------------ کدگذاری
def _next_code(kind, siblings):
    """کد ترتیبی بعدی: خیابان در کل بانک، کوچه داخل خیابان."""
    used = set()
    for x in siblings:
        c = en(str(x.get('code') or '')).strip()
        if c.isdigit():
            used.add(int(c))
    n = 1
    while n in used:
        n += 1
    return str(n)


def village_name(db):
    """نام روستای پیش‌فرض از تنظیمات (ماده ۴ اصلاحات ۸٫۰)."""
    c = db.get('cfg') or {}
    return str(c.get('village') or c.get('org') or '').replace('دهیاری', '').strip()


# ------------------------------------------------------------------ پیوند والد (GE-3/GE-4)
def _same_parent(rec, parent_id='', parent_name='', village=''):
    """آیا والد این رکورد همان والد داده‌شده است؟ با شناسه (دقیق)، بعد نام (+ روستا برای خیابان‌یابی)."""
    pid = str(rec.get('pid') or '')
    if parent_id and pid:
        return pid == str(parent_id)
    pn = _norm_loose(rec.get('parent') or '')
    if parent_name and pn:
        same = pn == _norm_loose(parent_name)
        if same and rec.get('kind') == 'alley' and village and parent_id:
            # فقط وقتی هم شناسه و هم نام داریم مطمئن می‌شویم
            return True
        return same
    return bool(parent_id and pid == str(parent_id))


def street_of(db, alley):
    """رکورد خیابانِ والد یک کوچه: با pid، بعد کد خیابان، بعد نام والد."""
    if not alley:
        return None
    lst = items(db)
    pid = str(alley.get('pid') or '')
    if pid:
        s = find(lst, pid)
        if s is not None and s.get('kind') == 'street':
            return s
    sc = str(alley.get('street_code') or '').strip()
    v = _norm_loose(alley.get('village') or _village_of_alley(db, alley))
    cands = [x for x in lst if x.get('kind') == 'street']
    if sc:
        by_code = [x for x in cands if str(x.get('code') or '') == sc]
        if len(by_code) == 1:
            return by_code[0]
        if by_code and v:
            by_code = [x for x in by_code if _norm_loose(x.get('village') or '') == v]
            if len(by_code) == 1:
                return by_code[0]
    pn = _norm_loose(alley.get('parent') or '')
    if pn:
        by_name = [x for x in cands if _norm_loose(x.get('name') or '') == pn]
        if v:
            in_v = [x for x in by_name if _norm_loose(x.get('village') or '') == v]
            if in_v:
                by_name = in_v
        if len(by_name) == 1:
            return by_name[0]
    return None


def _village_of_alley(db, alley):
    """روستای یک کوچه از طریق خیابان والد."""
    lst = items(db)
    pid = str(alley.get('pid') or '')
    if pid:
        s = find(lst, pid)
        if s:
            return str(s.get('village') or '')
    sc = str(alley.get('street_code') or '').strip()
    if sc:
        for x in lst:
            if x.get('kind') == 'street' and str(x.get('code') or '') == sc:
                return str(x.get('village') or '')
    return ''


def alleys_of(db, street='', village=''):
    """کوچه‌های یک خیابان (با شناسه/نام) یا همه؛ village داده شود فیلتر روستایی هم اعمال می‌شود."""
    out = []
    sid = ''
    if street:
        for x in items(db):
            if x.get('kind') == 'street' and (str(x.get('id')) == str(street) or _norm_loose(x.get('name') or '') == _norm_loose(street)):
                if village and _norm_loose(x.get('village') or '') != _norm_loose(village):
                    continue
                sid = str(x.get('id'))
                break
    for x in items(db):
        if x.get('kind') != 'alley':
            continue
        if street:
            if sid and str(x.get('pid') or '') == sid:
                out.append(x)
            elif not str(x.get('pid') or '') and _norm_loose(x.get('parent') or '') == _norm_loose(street):
                out.append(x)
        elif village:
            if _norm_loose(_village_of_alley(db, x) or '') == _norm_loose(village):
                out.append(x)
    return sorted(out, key=lambda x: (en(str(x.get('code') or '')), _key(x.get('name'))))


def plates_of_street(db, street=''):
    """پلاک‌های ثبت‌شده‌ی مستقیم زیر یک خیابان (خیابان‌هایی که کوچه ندارند و پلاک‌ها بدون کوچه ثبت شده‌اند — بازخورد کاربر).
    street با شناسه یا نام؛ خروجی مرتب بر اساس نام.
    رفع اشکال: پلاک‌های زیر ریشه‌ی خیابان دو حالت دارند — pid=شناسه خیابان (ثبت از بانک) یا فقط
    نام والد (ثبت قدیمی/فرم‌ها). اگر با شناسه صدا زده شود، نام خیابان هم برای تطبیق حالت دوم استفاده می‌شود."""
    srec = None
    if street:
        srec = next((x for x in items(db) if x.get('kind') == 'street' and
                     (str(x.get('id')) == str(street) or _norm_loose(x.get('name') or '') == _norm_loose(street))), None)
    sid = str(srec.get('id')) if srec else ''
    sname = str(srec.get('name') or '') if srec else str(street or '')
    out = []
    for x in items(db):
        if x.get('kind') != 'plak':
            continue
        pid = str(x.get('pid') or '')
        if sid and pid == sid:
            out.append(x)
        elif not pid:
            # رکوردهای قدیمی: «نام خیابان» یا حتی شناسه‌ی خیابان در فیلد والد (رفع اشکال نمایش ریشه)
            if _norm_loose(x.get('parent') or '') in (_norm_loose(sname), _norm_loose(sid) if sid else None):
                if sid:
                    x['pid'] = sid            # ترمیم خودکار پیوند
                    x['parent'] = sname
                out.append(x)
    return sorted(out, key=lambda x: en(str(x.get('name') or '')))


def plates_of(db, alley=''):
    """پلاک‌های یک کوچه (با شناسه/نام) یا همه. رفع اشکال: اگر با شناسه صدا زده شود، نام کوچه
    برای تطبیق پلاک‌های قدیمیِ «فقط نام والد» هم استفاده می‌شود."""
    arec = None
    if alley:
        arec = next((x for x in items(db) if x.get('kind') == 'alley' and
                     (str(x.get('id')) == str(alley) or _norm_loose(x.get('name') or '') == _norm_loose(alley))), None)
    aid = str(arec.get('id')) if arec else ''
    aname = str(arec.get('name') or '') if arec else str(alley or '')
    out = []
    for x in items(db):
        if x.get('kind') != 'plak':
            continue
        if alley:
            pid = str(x.get('pid') or '')
            if aid and pid == aid:
                out.append(x)
            elif not pid and _norm_loose(x.get('parent') or '') == _norm_loose(aname):
                out.append(x)
        else:
            out.append(x)
    return sorted(out, key=lambda x: en(str(x.get('name') or '')))


def streets(db, village=''):
    """خیابان‌های بانک؛ village داده شود فقط خیابان‌های همان روستا (ماده ۴ اصلاحات ۸٫۰)."""
    out = [x for x in items(db) if x.get('kind') == 'street']
    v = _norm_loose(village)
    if v:
        out = [x for x in out if _norm_loose(x.get('village') or '') == v]
    return sorted(out, key=lambda x: _key(x.get('name')))


def villages(db):
    """فهرست روستاهای موجود در بانک (برای جعبه‌ی انتخاب روستا)."""
    out = {str(x.get('village') or '').strip() for x in items(db) if x.get('village')}
    out.discard('')
    return sorted(out)


def ensure_villages(db):
    """خیابان‌های بدون روستا (نسخه‌های قبل) به روستای پیش‌فرض تنظیمات منتسب می‌شوند. تعداد."""
    v = village_name(db)
    if not v:
        return 0
    n = 0
    for x in items(db):
        if x.get('kind') == 'street' and not str(x.get('village') or '').strip():
            x['village'] = v
            n += 1
    return n


# ------------------------------------------------------------------ مهاجرت نسخه ۸٫۱
def migrate_v2(db):
    """سازگاری بانک‌های قدیمی: پیوند pid را برای کوچه/پلاک بازسازی و روستای کوچه‌ها را کامل می‌کند.
    idempotent است؛ تعداد رکوردهای به‌روزشده را برمی‌گرداند."""
    ensure_list(db)
    n = 0
    lst = items(db)
    streets_list = [x for x in lst if x.get('kind') == 'street']
    scodes = {}
    for s in streets_list:
        scodes.setdefault(_norm_loose(s.get('name') or ''), []).append(s)
    for a in [x for x in lst if x.get('kind') == 'alley']:
        if not str(a.get('pid') or '').strip():
            pid = ''
            pn = _norm_loose(a.get('parent') or '')
            sc = str(a.get('street_code') or '').strip()
            if sc:
                by_code = [x for x in streets_list if str(x.get('code') or '') == sc]
                if len(by_code) == 1:
                    pid = str(by_code[0].get('id'))
            if not pid and pn and len(scodes.get(pn, [])) == 1:
                pid = str(scodes[pn][0].get('id'))
            if pid:
                a['pid'] = pid
                n += 1
        if not str(a.get('village') or '').strip():
            v = _village_of_alley(db, a)
            if v:
                a['village'] = v
                n += 1
    for p_ in [x for x in lst if x.get('kind') == 'plak']:
        if not str(p_.get('pid') or '').strip():
            pn = _norm_loose(p_.get('parent') or '')
            if pn:
                cands = [x for x in lst if x.get('kind') == 'alley' and _norm_loose(x.get('name') or '') == pn]
                if len(cands) == 1:
                    p_['pid'] = str(cands[0].get('id'))
                    n += 1
    return n


def ensure_codes(db):
    """مهاجرت بانک‌های نسخه‌های قبلی: کد خیابان/کوچه و کد خانوار پلاک‌ها را کامل می‌کند.
    تعداد رکوردهای به‌روزرسانی‌شده را برمی‌گرداند."""
    n = migrate_v2(db)
    scodes = {}
    for s in streets(db):
        if not en(str(s.get('code') or '')).strip():
            s['code'] = _next_code('street', streets(db))
            n += 1
        scodes[_key(s.get('name'))] = str(s.get('code') or '')
    for a in [x for x in items(db) if x.get('kind') == 'alley']:
        if not en(str(a.get('code') or '')).strip():
            a['code'] = _next_code('alley', alleys_of(db, str(a.get('pid') or '') or a.get('parent') or ''))
            n += 1
        if not str(a.get('street_code') or '').strip():
            s = street_of(db, a)
            if s:
                a['street_code'] = str(s.get('code') or '')
                n += 1
    for p in [x for x in items(db) if x.get('kind') == 'plak']:
        p.setdefault('hh', '')
        p.setdefault('owner_nid', '')
        if p.get('label') and 'owner_nid' not in p:
            n += 1
    return n


def merge_duplicates(db):
    """ادغام تکراری‌های واقعی: خیابان هم‌نامِ «همان روستا» یکی می‌شود، کوچه هم‌نام زیر یک خیابان (pid)
    و پلاک هم‌نام زیر یک کوچه یکی می‌شود (اصلاح GE-2 — دامنه روستا/والد رعایت می‌شود)."""
    out, changed = [], 0
    seen = {}            # (kind, norm_name, norm_parent_key) -> rec
    lst = items(db)
    for x in lst:
        if x.get('kind') == 'street':
            pk = 'v:' + _norm_loose(x.get('village') or '')
        elif x.get('kind') == 'alley':
            pk = str(x.get('pid') or '') or _norm_loose(x.get('parent') or '')
        else:
            pk = str(x.get('pid') or '') or _norm_loose(x.get('parent') or '')
        k = (x.get('kind'), _norm_loose(x.get('name')), pk)
        base = seen.get(k)
        if base is None:
            seen[k] = x
            out.append(x)
            continue
        changed += 1
        for f in ('label', 'owner_nid', 'hh', 'code'):
            if not base.get(f) and x.get(f):
                base[f] = x.get(f)
        # ارجاع فرزندان تکراری به رکورد اصلی
        child_kind = {'street': 'alley', 'alley': 'plak'}.get(x.get('kind'))
        if child_kind:
            for y in lst:
                if y.get('kind') == child_kind and str(y.get('pid') or '') == str(x.get('id')):
                    y['pid'] = str(base.get('id'))
                elif y.get('kind') == child_kind and not y.get('pid') and \
                        _norm_loose(y.get('parent') or '') == _norm_loose(x.get('name')):
                    y['parent'] = base.get('name') or ''
    if changed:
        db['GEO'] = out
    ensure_codes(db)
    return changed


# ------------------------------------------------------------------ ثبت
def add(db, kind, name, parent='', label='', owner_nid='', hh='', village=''):
    """افزودن موجودیت بدون تکرار بی‌مورد (ماده ۱۵). شناسه رکورد یا None.
    * خیابان: تکرار فقط «در همان روستا» چک می‌شود (اصلاح GE-2).
    * کوچه/پلاک: والد را با شناسه (اگر والد رکورد بانک باشد) ثبت می‌کند (اصلاح GE-3)."""
    name = str(name or '').strip()
    if not name or kind not in KINDS:
        return None
    ensure_list(db)
    village = str(village or '').strip() or village_name(db)
    lst = items(db)
    parent = str(parent or '').strip()
    parent_id, parent_name = '', parent
    if kind in ('alley', 'plak') and parent:
        # رفع اشکال (پلاک زیر ریشه‌ی خیابان): والدِ پلاک می‌تواند کوچه باشد یا خودِ خیابان؛
        # قبلاً فقط کوچه جستجو می‌شد و پلاکِ ثبت‌شده زیر خیابان، بی‌شناسه و ناپدید می‌شد.
        pkinds = [PARENT_OF[kind]] + (['street'] if kind == 'plak' else [])
        pr = None
        for pk in pkinds:
            pr = next((x for x in lst if x.get('kind') == pk and
                       (str(x.get('id')) == parent or _norm_loose(x.get('name') or '') == _norm_loose(parent))), None)
            if pr is not None:
                break
        if pr is not None:
            parent_id, parent_name = str(pr.get('id')), str(pr.get('name') or '')
    # تکرار بی‌مورد ممنوع:
    #   خیابان در همان روستا؛ کوچه زیر همان خیابان (pid)؛ پلاک زیر همان کوچه (pid)
    if kind == 'street':
        # اگر روستای پیش‌فرض در تنظیمات خالی باشد، تکراری‌با هر روستا هم جلوگیری می‌شود تا
        # ثبت از فرم‌ها خیابان موازی نسازد (رفع اشکال بانک معابر)
        if _norm_loose(village):
            scope = [x for x in lst if x.get('kind') == 'street' and
                     _norm_loose(x.get('village') or '') == _norm_loose(village)]
        else:
            scope = [x for x in lst if x.get('kind') == 'street']

        def same_parent_of(x):
            return True
    else:
        scope = [x for x in lst if x.get('kind') == kind]

        def same_parent_of(x):
            if parent_id:
                return str(x.get('pid') or '') == parent_id
            return _norm_loose(x.get('parent') or '') == _norm_loose(parent)
    for x in scope:
        same_name = _norm_loose(x.get('name')) == _norm_loose(name)
        if same_name and same_parent_of(x):
            # اگر مالک/کد خانوار تازه‌ای آمده، همان رکورد کامل می‌شود
            if kind == 'plak':
                if owner_nid and not x.get('owner_nid'):
                    x['owner_nid'] = str(owner_nid).strip()
                if hh and not x.get('hh'):
                    x['hh'] = str(hh).strip()
                if label and not x.get('label'):
                    x['label'] = str(label).strip()
            elif label and not x.get('label'):
                x['label'] = str(label).strip()
            return x.get('id')
    rec = {'id': new_id(), 'kind': kind, 'name': name, 'parent': parent_name,
           'label': str(label or '').strip(), 'code': '', 'hh': str(hh or '').strip(),
           'owner_nid': str(owner_nid or '').strip()}
    if kind == 'street':
        rec['village'] = village
    elif kind == 'alley':
        rec['street_code'] = ''
    if parent_id:
        rec['pid'] = parent_id
        if kind == 'alley':
            pr = find(lst, parent_id)
            if pr and pr.get('code'):
                rec['street_code'] = str(pr['code'])
    elif kind == 'plak' and parent_name:
        # پلاک با والد نامی (مسیر تازه): pid بعد از ثبت کوچه در add_path خودکار می‌شود
        pass
    db['GEO'].append(rec)
    ensure_codes(db)
    return rec['id']


def add_path(db, street='', alley='', plak='', label='', owner_nid='', hh='', village=''):
    """ثبت مسیر کامل خیابان ← کوچه ← پلاک (هر کدام فقط اگر مقدار داشته باشند).
    رفع اشکال (بازخورد بانک معابر): اگر پلاک زیر «ریشه‌ی خیابان» (بدون کوچه) ثبت شود، والد آن
    با شناسه‌ی خیابان ثبت می‌شود تا پلاک در مرور ریشه‌ی همان خیابان نمایش داده شود؛ قبلاً با
    والد خالی ثبت می‌شد و پلاک هیچ‌جا ظاهر نمی‌شد."""
    sid = add(db, 'street', street, village=village) if street else ''
    sname = _name_of(db, sid) if sid else (street or '')
    aid = add(db, 'alley', alley, parent=sname) if alley else ''
    aname = _name_of(db, aid) if aid else (alley or '')
    if plak:
        parent = aname if aname else (sid or sname)      # پلاک زیر کوچه؛ وگرنه زیر ریشه‌ی خیابان
        pid = add(db, 'plak', plak, parent=parent, label=label, owner_nid=owner_nid, hh=hh)
    else:
        pid = ''
    return sid, aid, pid


def _name_of(db, id_):
    x = find(items(db), id_)
    return (x or {}).get('name') or ''


def _parent_name_of(db, id_):
    return _name_of(db, id_)


# ------------------------------------------------------------------ ویرایش (GE-5)
def rename(db, rid, new_name, new_code=None):
    """تغییر نام (و اختیاراً کد) یک موجودیت با به‌روزرسانی فرزندان و نگه‌داشتن پیوند pid (اصلاح GE-5).
    False اگر رکورد نبود یا نام جدید تکراری در همان دامنه باشد."""
    lst = items(db)
    x = find(lst, rid)
    if x is None:
        return False
    new_name = str(new_name or '').strip()
    if not new_name:
        return False
    code_changed = new_code is not None and en(str(new_code)).strip() and en(str(new_code)).strip() != en(str(x.get('code') or '')).strip()
    if _norm_loose(new_name) == _norm_loose(x.get('name')) and not code_changed:
        return True
    # چک تکرار در همان دامنه (بدون خود رکورد)
    if x.get('kind') == 'street':
        scope = [y for y in lst if y.get('kind') == 'street' and str(y.get('id')) != str(x.get('id')) and
                 _norm_loose(y.get('village') or '') == _norm_loose(x.get('village') or '')]
    else:
        scope = [y for y in lst if y.get('kind') == x.get('kind') and str(y.get('id')) != str(x.get('id')) and
                 (str(y.get('pid') or '') == str(x.get('pid') or '') if x.get('pid') else
                  _norm_loose(y.get('parent') or '') == _norm_loose(x.get('parent') or ''))]
    if any(_norm_loose(y.get('name')) == _norm_loose(new_name) for y in scope):
        return False
    old_name = str(x.get('name') or '')
    old_code = en(str(x.get('code') or '')).strip()
    x['name'] = new_name
    if code_changed:
        x['code'] = en(str(new_code)).strip()
    # فرزندان با pid تغییری نمی‌کنند (پیوند شناسه‌ای است)؛ فقط نام نمایشی والد و پیوندهای نامی قدیمی
    for y in lst:
        if str(y.get('pid') or '') == str(x.get('id')):
            y['parent'] = new_name
            if code_changed and x.get('kind') == 'street' and en(str(y.get('street_code') or '')).strip() == old_code:
                y['street_code'] = str(x.get('code') or '')
        elif not y.get('pid') and y.get('kind') in ('alley', 'plak') and \
                _norm_loose(y.get('parent') or '') == _norm_loose(old_name):
            y['parent'] = new_name
    return True


def delete(db, rid):
    """حذف موجودیت با همه‌ی زیرمجموعه‌های واقعی آن — با pid؛ فرزندان نامیِ بدون pid فقط وقتی
    حذف می‌شوند که روستایشان یکی باشد (اصلاح GE-3/GE-4: نشت بین روستاها حذف شد)."""
    lst = items(db)
    x = find(lst, rid)
    if x is None:
        return 0
    kill_ids = {str(x.get('id'))}

    def village_of(rec):
        if rec.get('kind') == 'street':
            return _norm_loose(rec.get('village') or '')
        if rec.get('kind') == 'alley':
            return _norm_loose(rec.get('village') or _village_of_alley(db, rec) or '')
        return ''

    xv = village_of(x)

    def collect(parent_ids, parent_names):
        for y in lst:
            if str(y.get('id')) in kill_ids or y.get('kind') not in ('alley', 'plak'):
                continue
            pid = str(y.get('pid') or '')
            pname = _norm_loose(y.get('parent') or '')
            hit = (pid and pid in parent_ids) or (not pid and pname and pname in parent_names)
            if not hit:
                continue
            # بدون pid: مطمئن شویم هم‌نام در روستای دیگر قربانی نشود (اصلاح GE-4)
            if not pid and xv:
                yv = village_of(y)
                if yv and yv != xv:
                    continue
            kill_ids.add(str(y.get('id')))

    child = {'street': 'alley', 'alley': 'plak'}.get(x.get('kind'))
    if child:
        collect({str(x.get('id'))}, {_norm_loose(x.get('name') or '')})
        # سطح دوم (پلاک‌های زیر کوچه‌های حذف‌شده)
        ids2 = set(kill_ids)
        names2 = {_norm_loose((find(lst, i) or {}).get('name') or '') for i in ids2}
        names2.discard('')
        collect(ids2, names2)
    db['GEO'] = [y for y in lst if str(y.get('id')) not in kill_ids]
    return len(kill_ids)


# ------------------------------------------------------------------ مالکیت پلاک
def _plate_rec(db, plak, alley='', street=''):
    """رکورد پلاک بر اساس شماره پلاک (+ کوچه/خیابان اگر داده شده)."""
    pk = _norm_loose(plak)
    if not pk:
        return None
    cands = [x for x in items(db) if x.get('kind') == 'plak' and _norm_loose(x.get('name')) == pk]
    if alley:
        acands = [a for a in items(db) if a.get('kind') == 'alley' and
                  (str(a.get('id')) == str(alley) or _norm_loose(a.get('name') or '') == _norm_loose(alley))]
        if len(acands) == 1:
            aid = str(acands[0].get('id'))
            narrowed = [x for x in cands if str(x.get('pid') or '') == aid]
            if narrowed:
                cands = narrowed
            else:
                cands = [x for x in cands if _norm_loose(x.get('parent') or '') == _norm_loose(alley)] or cands
        else:
            cands = [x for x in cands if _norm_loose(x.get('parent') or '') == _norm_loose(alley)] or cands
    if street and len(cands) > 1:
        narrow = []
        for x in cands:
            a = None
            pid = str(x.get('pid') or '')
            if pid:
                a = find(items(db), pid)
            if a is None and x.get('parent'):
                a = next((a_ for a_ in alleys_of(db, street) if _norm_loose(a_.get('name') or '') == _norm_loose(x.get('parent') or '')), None)
            if a is not None:
                narrow.append(x)
        if narrow:
            cands = narrow
    return cands[0] if cands else None


def plate_owner(db, plak, alley='', street=''):
    """(نام مالک، کد ملی) ثبت‌شده‌ی پلاک؛ ('', '') یعنی بدون مالک یا پلاک در بانک نیست."""
    r = _plate_rec(db, plak, alley, street)
    if r is None:
        return '', ''
    return str(r.get('label') or ''), str(r.get('owner_nid') or '')


def plate_owner_conflict(db, plak, nid='', owner='', alley='', street=''):
    """اگر پلاک قبلاً مالک دیگری داشته باشد، (رکورد پلاک، نام مالک قبلی) برمی‌گرداند (ماده ۱۵).
    اصلاح GE-6: اگر فقط نام ثبت شده باشد و نام جدید با نام قبلی متفاوت باشد هم تعارض است؛
    فقط وقتی نام جدید با نام قبلی یکی است و کد ملی قبلی خالی است، بدون کد ملیِ جدید تعارض حساب نمی‌شود."""
    r = _plate_rec(db, plak, alley, street)
    if r is None:
        return None
    prev_nid = str(r.get('owner_nid') or '').strip()
    prev_name = str(r.get('label') or '').strip()
    if not prev_nid and not prev_name:
        return None
    nid = str(nid or '').strip()
    owner = str(owner or '').strip()
    if nid and prev_nid:
        return None if nid == prev_nid else (r, prev_name)
    if nid and prev_name and not prev_nid:
        # کد ملی جدید ثبت می‌شود و پلاک فقط با نام قبلی ثبت شده بود؛ اگر نام یکی است تعارض نیست
        return None if (owner and _norm_loose(owner) == _norm_loose(prev_name)) else (r, prev_name)
    if owner and prev_name:
        return None if _norm_loose(owner) == _norm_loose(prev_name) else (r, prev_name)
    return None


def set_plate_owner(db, plak, owner='', nid='', hh='', alley='', street=''):
    """جایگزینی مالک پلاک با تایید کاربر (فراخوانِ پس از تایید). True = تغییر شد."""
    r = _plate_rec(db, plak, alley, street)
    if r is None:
        if not str(plak or '').strip():
            return False
        add_path(db, street=street, alley=alley, plak=plak, label=owner, owner_nid=nid, hh=hh)
        return True
    r['label'] = str(owner or '').strip()
    if str(nid or '').strip():
        r['owner_nid'] = str(nid).strip()
    if str(hh or '').strip():
        r['hh'] = str(hh).strip()
    return True


# ------------------------------------------------------------------ استخراج خودکار
def capture_values(vals):
    """نام‌های خیابان/کوچه/پلاک را از هر دیکشنری مقدار (فرم پروانه یا ملک) بیرون می‌کشد.
    اصلاح GE-1: مقدارها هم با پارسر نشانی تمیز می‌شوند تا کل جمله نام ثبت نشود."""
    raw_street = str(vals.get('خیابان') or vals.get('street') or '').strip()
    raw_alley = str(vals.get('کوچه') or vals.get('alley') or '').strip()
    raw_plak = str(vals.get('پلاک ساختمانی') or vals.get('plak') or '').strip()
    street, alley, plak = parse_address(' '.join(x for x in (raw_street, raw_alley, raw_plak) if x))
    return (street or raw_street.strip()), (alley or raw_alley.strip()), (plak or raw_plak.strip())


def parse_address(text):
    """استخراج خیابان/کوچه/پلاک از متن نشانی — بازنویسی GE-1:
    نام هر بخش روی کلمه‌کلیدی بعدی (کوچه/بن‌بست/پلاک/طبقه/واحد/فاز/ویرگول/خط جدید) متوقف می‌شود؛
    نام کوچه می‌تواند فقط عدد باشد (کوچه ۵) ولی نام خیابان باید حرف داشته باشد."""
    a = str(text or '').strip()
    if not a:
        return '', '', ''

    def grab(kw, allow_digits=False):
        m = re.search(kw + r'\s*([^\n،,]*)', a)
        if not m:
            return ''
        t = m.group(1)
        t = re.split(_STOP_RE, t)[0]
        t = re.sub(r'\s+', ' ', t).strip(' -–—:.')
        has_word = re.search(r'[\u0600-\u06FFa-zA-Z]', t)
        has_digit = re.search(r'\d', en(t))
        if allow_digits:
            return t if t and (has_word or has_digit) else ''
        return t if t and has_word else ''

    street, alley = grab('خیابان'), grab('کوچه', allow_digits=True)
    m = re.search(r'(?:بن\s?بست|بنبست)\s*([^\n،,]*)', a)
    if m:
        bb = re.split(_STOP_RE, m.group(1))[0].strip()
        if bb and re.search(r'[\u0600-\u06FFa-zA-Z\d]', en(bb)):
            alley = alley or bb
    plak = ''
    m = re.search(r'پلاک\s*(?:ثبتی)?\s*([^\n،,\s\-]+)', a)
    if m:
        plak = m.group(1).strip('-').strip()
    return street, alley, plak


def capture(db, vals, owner='', owner_nid='', hh=''):
    """به‌روزرسانی خودکار بانک از مقادیر فرم. تعداد موارد تازه را برمی‌گرداند."""
    street, alley, plak = capture_values(vals or {})
    if not (street or alley or plak):
        return 0
    before = len(items(db))
    add_path(db, street, alley, plak, label=str(owner or '').strip(), owner_nid=owner_nid, hh=hh)
    return len(items(db)) - before


def capture_resident(db, resident):
    """استخراج خیابان/کوچه/پلاک از نشانی فرد در بانک اهالی — با پارسر اصلاح‌شده (GE-1)."""
    street, alley, plak = parse_address((resident or {}).get('address') or '')
    if not (street or alley or plak):
        return 0
    owner = ' '.join(x for x in ((resident or {}).get('name') or '', (resident or {}).get('family') or '') if x)
    nid = (resident or {}).get('nid') or ''
    hh = (resident or {}).get('household_no') or ''
    before = len(items(db))
    add_path(db, street, alley, plak, label=owner, owner_nid=nid, hh=hh)
    return len(items(db)) - before


def extract_from_residents(db, progress=None):
    """اجرای یک‌جا استخراج از همه‌ی اهالی. (تعداد اهالی بررسی‌شده، تعداد موارد تازه)"""
    fresh = 0
    rows = db.get('H') or []
    for r in rows:
        try:
            fresh += capture_resident(db, r)
        except Exception:  # noqa: BLE001
            continue
    return len(rows), fresh


def wipe_all(db):
    """حذف کامل بانک خیابان‌ها/کوچه‌ها/پلاک‌ها — ماده ۹ اصلاحات ۷٫۹. تعداد رکوردهای حذف‌شده."""
    ensure_list(db)
    n = len(items(db))
    db['GEO'] = []
    return n


def purge_legacy(db):
    """پاکسازی رکوردهای بی‌اعتبار نسخه‌های قبل: تکراری‌ها ادغام و کدها بازسازی می‌شوند.
    خروجی: (تعداد ادغام، تعداد کل پس از پاکسازی)."""
    changed = merge_duplicates(db)
    return changed, len(items(db))


def names_for(db, kind, parent=''):
    """فهرست نام‌ها برای تکمیل خودکار ورود (مثلاً نام خیابان‌ها هنگام ثبت ملک)."""
    if kind == 'street':
        pool = streets(db)
    elif kind == 'alley':
        pool = alleys_of(db, parent) if parent else [x for x in items(db) if x.get('kind') == 'alley']
    else:
        pool = plates_of(db, parent) if parent else [x for x in items(db) if x.get('kind') == 'plak']
    out = [x.get('name') for x in pool if x.get('name')]
    return sorted(dict.fromkeys(out))


def row_label(db, rec):
    """عنوان نمایشی رکورد در دیالوگ مدیریت: کد + نام (+ روستا/والد + مالک پلاک)."""
    from .textutil import fa
    code = fa(str(rec.get('code') or ''))
    if rec.get('kind') == 'street':
        base = '%s — %s' % (code, rec.get('name') or '') if code else (rec.get('name') or '')
        v = str(rec.get('village') or '').strip()
        return base + (' (روستای %s)' % v if v else '')
    if rec.get('kind') == 'alley':
        s = street_of(db, rec)
        return ('کد %s — %s (خیابان %s)' % (code, rec.get('name') or '', (s or {}).get('name') or rec.get('parent') or '')) if code else \
               ('%s (خیابان %s)' % (rec.get('name') or '', (s or {}).get('name') or rec.get('parent') or ''))
    extra = ' — مالک: %s' % rec['label'] if rec.get('label') else ''
    hh = ' — کد خانوار %s' % fa(rec['hh']) if rec.get('hh') else ''
    return '%s%s%s' % (rec.get('name') or '', extra, hh)


def sorted_items(db):
    """همه‌ی رکوردها در ترتیب درختی: خیابان‌ها با کد، کوچه‌ها و پلاک‌های زیر هرکدام (ماده ۱۵)."""
    out = []
    for s in streets(db):
        out.append(s)
        for a in alleys_of(db, str(s.get('id'))):
            out.append(a)
            for p_ in plates_of(db, str(a.get('id'))):
                out.append(p_)
    # پلاک‌ها/کوچه‌های بدون خیابان ثبت‌شده (از نسخه‌های قبل) هم نمایش داده می‌شوند
    listed = {id(x) for x in out}
    out.extend([x for x in items(db) if id(x) not in listed])
    return out
