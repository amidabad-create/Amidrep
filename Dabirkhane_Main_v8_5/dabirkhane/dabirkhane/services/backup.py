"""پشتیبان‌گیری و بازیابی — نسخه ۸٫۱:
  * اسنپ‌شات قبل از بازیابی (اصلاح SE-2): پیش از هر restore، وضعیت فعلی در data/backup/snapshot-…
    ذخیره می‌شود تا بازیابی اشتباه برگشت‌پذیر باشد.
  * پشتیبان میان‌روزی: store._backup فقط روزانه بود؛ اینجا make_backup همیشه zip کامل می‌سازد
    و آخرین zipها نگه‌داری می‌شوند تا نقطه‌ی بازگشت میان‌روزی هم باشد.
  * توکن‌های رمزی (پیام‌رسان/پیامک/gist) از پشتیبان JSON حذف می‌شوند (اصلاح SM-5/SE-2)."""
import io, json, os, zipfile
from datetime import datetime
from ..config import ATTDIR, BKDIR, DATA, IMGDIR, TPLDIR
from ..state import store

from ..config import ensure_dirs

ensure_dirs()

# کلیدهای تنظیمات که در فایل پشتیبان ثبت نمی‌شوند (کلیدهای رمزی)
SECRET_CFG_KEYS = ('social', 'sms', 'gist')


def _clean_db(db):
    """کپی بدون کلیدهای رمزی برای خروجی پشتیبان."""
    import copy as _copy
    d = _copy.deepcopy(db or {})
    cfg = d.get('cfg')
    if isinstance(cfg, dict):
        for k in SECRET_CFG_KEYS:
            if k in cfg:
                cfg[k] = {}
    return d


def make_backup():
    db, _ = store.get()
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('db.json', json.dumps(_clean_db(db), ensure_ascii=False))
        for fn in os.listdir(TPLDIR):
            z.write(os.path.join(TPLDIR, fn), 'templates/' + fn)
        for fn in os.listdir(IMGDIR):
            z.write(os.path.join(IMGDIR, fn), 'images/' + fn)
        for fn in os.listdir(ATTDIR):
            z.write(os.path.join(ATTDIR, fn), 'attachments/' + fn)
    return bio.getvalue()


def snapshot_before_restore():
    """اسنپ‌شات وضعیت فعلی پیش از بازیابی (اصلاح SE-2): json کامل در data/backup + zip کامل.
    مسیر فایل اسنپ‌شات json را برمی‌گرداند."""
    db, _ = store.get()
    stamp = datetime.now().strftime('%Y%m%d-%H%M%S')
    fn = os.path.join(BKDIR, 'snapshot-%s.json' % stamp)
    try:
        with open(fn, 'w', encoding='utf-8') as f:
            json.dump(db or {}, f, ensure_ascii=False)
    except OSError:
        pass
    try:
        zpath = os.path.join(BKDIR, 'snapshot-%s.zip' % stamp)
        with open(zpath, 'wb') as f:
            f.write(make_backup())
        # نگه‌داشتن ۱۰ اسنپ‌شات آخر
        snaps = sorted(x for x in os.listdir(BKDIR) if x.startswith('snapshot-'))
        for old in snaps[:-20]:
            try:
                os.remove(os.path.join(BKDIR, old))
            except OSError:
                pass
    except Exception:  # noqa: BLE001
        pass
    return fn


def restore_backup(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    db = json.loads(z.read('db.json').decode('utf-8'))
    if not isinstance(db, dict) or 'cfg' not in db:
        raise ValueError('bad backup')
    # اصلاح SE-2: پیش از هر بازیابی، وضعیت فعلی اسنپ‌شات می‌شود تا بازگشت‌پذیر باشد
    snapshot_before_restore()
    # کلیدهای رمزی پشتیبان خالی‌اند؛ توکن‌های فعلی حفظ می‌شوند تا کانال‌ها قطع نشوند
    cur, _ = store.get()
    cur_cfg = (cur or {}).get('cfg') or {}
    for k in SECRET_CFG_KEYS:
        if isinstance(cur_cfg.get(k), dict) and cur_cfg.get(k):
            db.setdefault('cfg', {})[k] = cur_cfg[k]
    for fn in os.listdir(TPLDIR):
        os.remove(os.path.join(TPLDIR, fn))
    for fn in os.listdir(IMGDIR):
        os.remove(os.path.join(IMGDIR, fn))
    for fn in os.listdir(ATTDIR):
        os.remove(os.path.join(ATTDIR, fn))
    for n in z.namelist():
        if n.startswith('attachments/') and '/' not in n[12:] and n[12:]:
            with open(os.path.join(ATTDIR, os.path.basename(n)), 'wb') as f:
                f.write(z.read(n))
        if n.startswith('images/') and n.endswith('.jpg') and '/' not in n[7:]:
            with open(os.path.join(IMGDIR, os.path.basename(n)), 'wb') as f:
                f.write(z.read(n))
        if n.startswith('templates/') and n.endswith('.docx') and '/' not in n[10:]:
            with open(os.path.join(TPLDIR, os.path.basename(n)), 'wb') as f:
                f.write(z.read(n))
    store.replace(db)
