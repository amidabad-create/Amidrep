"""ذخیره‌ی تصاویر و قالب‌های Word روی دیسک (معادل endpoint های /api/img و /api/dt)."""
import os
import re
import time

from ..config import IMGDIR, TPLDIR
from ..domain.ids import new_id
from ..docx.template_fill import scan_vars
from ..images import jpeg_size

from ..config import ensure_dirs

ensure_dirs()


def _new_id():
    return new_id()


def save_image(data):
    """data باید JPEG باشد. {'id','w','h'} برمی‌گرداند."""
    if data[:2] != b'\xff\xd8' or len(data) > 12 * 1024 * 1024:
        raise ValueError('تصویر باید از نوع JPEG و حجم آن کمتر از ۱۲ مگابایت باشد.')
    iid = _new_id()
    with open(os.path.join(IMGDIR, '%d.jpg' % iid), 'wb') as f:
        f.write(data)
    w, h = jpeg_size(data)
    return {'id': iid, 'w': w, 'h': h}


def image_path(iid):
    return os.path.join(IMGDIR, '%d.jpg' % int(iid))


def delete_image(iid):
    try:
        os.remove(image_path(iid))
    except (OSError, ValueError, TypeError):
        pass


def add_word_template(data, filename, cat='letter'):
    """قالب docx را ذخیره و ورودی db.dt را برمی‌گرداند.
    نسخه ۷٫۷: دسته «فیش حقوقی» (slip) هم پذیرفته می‌شود — قبلاً به نامه شناسایی می‌شد (ماده ۵)."""
    vs = scan_vars(data)
    tid = _new_id()
    with open(os.path.join(TPLDIR, '%d.docx' % tid), 'wb') as f:
        f.write(data)
    name = re.sub(r'\.docx$', '', filename or 'قالب', flags=re.I)
    return {'id': tid, 'n': name, 'cat': cat if cat in ('letter', 'permit', 'lhead', 'minutes', 'slip') else 'letter', 'vars': vs}


def delete_word_template(tid):
    fn = os.path.join(TPLDIR, '%d.docx' % int(tid))
    if os.path.exists(fn):
        os.remove(fn)
