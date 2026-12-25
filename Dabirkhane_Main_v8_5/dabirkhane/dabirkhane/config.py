"""مسیرها. پوشه‌ها فقط وقتی لازم شوند ساخته می‌شوند (کلاینت Qt که به سرور وصل است پوشه‌ی داده نمی‌سازد)."""
import os

from .constants import DOCX_MIME, LISTS, ROLE_NAMES  # noqa: F401

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.environ.get('DABIR_DATA') or os.path.join(BASE, 'data')
TPLDIR = os.path.join(DATA, 'templates')
BKDIR = os.path.join(DATA, 'backup')
IMGDIR = os.path.join(DATA, 'images')
ATTDIR = os.path.join(DATA, 'attachments')


def ensure_dirs():
    for d in (DATA, TPLDIR, BKDIR, IMGDIR, ATTDIR):
        os.makedirs(d, exist_ok=True)
