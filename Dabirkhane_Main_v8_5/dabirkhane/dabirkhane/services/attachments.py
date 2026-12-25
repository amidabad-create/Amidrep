"""پیوست‌های رکوردها (PDF، تصویر، Word، Excel و ...)؛ هر فایل با شناسه‌ی یکتا ذخیره می‌شود."""
import glob
import os
import re

from ..config import ATTDIR, ensure_dirs
from ..domain.ids import new_id

ensure_dirs()
ALLOWED = {'.pdf', '.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.tif', '.tiff', '.doc', '.docx', '.xls', '.xlsx',
           '.csv', '.txt', '.json', '.zip', '.html', '.htm', '.ppt', '.pptx', '.odt', '.ods'}
MAX_BYTES = 40 * 1024 * 1024


def _ext(name):
    return os.path.splitext(str(name or ''))[1].lower()


def save(data, filename):
    ext = _ext(filename)
    if ext not in ALLOWED:
        raise ValueError('این نوع فایل برای پیوست مجاز نیست (%s).' % (ext or 'بدون پسوند'))
    if not data or len(data) > MAX_BYTES:
        raise ValueError('فایل خالی است یا بزرگ‌تر از ۴۰ مگابایت است.')
    aid = new_id()
    with open(os.path.join(ATTDIR, '%d%s' % (aid, ext)), 'wb') as f:
        f.write(data)
    return {'id': aid, 'name': re.sub(r'[\\/:*?"<>|]', '-', os.path.basename(str(filename))), 'size': len(data)}


def path(aid):
    hits = glob.glob(os.path.join(ATTDIR, '%d.*' % int(aid)))
    return hits[0] if hits else ''


def delete(aid):
    try:
        for f in glob.glob(os.path.join(ATTDIR, '%d.*' % int(aid))):
            os.remove(f)
    except (OSError, ValueError, TypeError):
        pass
