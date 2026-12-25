"""Qt جعلی برای «دودآزمون» کدهای رابط: فقط خطاهای پایتونی (نام ناشناخته، کلید غلط، ...) را پیدا می‌کند،
نه رفتار واقعی Qt را. PySide6 در محیط ساخت نصب نیست."""
import os, re, sys, types


class _Meta(type):
    def __getattr__(cls, name):
        if name.startswith('__'):
            raise AttributeError(name)
        return Any()

    def __or__(cls, other):
        return Any()

    __ror__ = __or__


class Any(metaclass=_Meta):
    def __init__(self, *a, **k):
        pass

    def __getattr__(self, name):
        if name.startswith('__'):
            raise AttributeError(name)
        return Any()

    def __call__(self, *a, **k):
        return Any()

    def __or__(self, o):
        return Any()
    __ror__ = __or__
    __and__ = __or__

    def __iter__(self):
        return iter(())

    def _arith(self, o):
        return Any()
    __add__ = __radd__ = __sub__ = __rsub__ = __mul__ = __rmul__ = __truediv__ = __rtruediv__ = __floordiv__ = _arith

    def __lt__(self, o):
        return False
    __gt__ = __le__ = __ge__ = __lt__

    def __bool__(self):
        return True

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def __len__(self):
        return 0

    def __int__(self):
        return 0

    def __index__(self):
        return 0

    def __float__(self):
        return 0.0

    def __str__(self):
        return ''


def install(root):
    names = {'Qt', 'Signal'}
    for dp, _, fs in os.walk(root):
        for f in fs:
            if f.endswith('.py'):
                names |= set(re.findall(r'\bQ[A-Za-z0-9]+\b', open(os.path.join(dp, f), encoding='utf-8').read()))
    names |= {'QUrl', 'QSize', 'QSizeF', 'QRectF', 'QPointF', 'QMarginsF', 'QBuffer', 'QIODevice', 'QImage', 'QPixmap', 'QColor'}
    ns = {n: type(n, (Any,), {}) for n in names}
    # همه‌ی ماژول‌های همه‌ی اتصال‌ها جعلی می‌شوند تا اگر Qt واقعی روی محیط ساخت نصب بود،
    # کتابخانه‌ی واقعی به جعلی نشت نکند (مثل QtSvg که نام آن در فایل‌ها هست ولی اینجا ثبت نمی‌شد).
    mods = ['PySide6', 'PySide6.QtCore', 'PySide6.QtGui', 'PySide6.QtWidgets', 'PySide6.QtPrintSupport', 'PySide6.QtSvg',
            'PyQt6', 'PyQt6.QtCore', 'PyQt6.QtGui', 'PyQt6.QtWidgets', 'PyQt6.QtPrintSupport', 'PyQt6.QtSvg',
            'PySide2', 'PySide2.QtCore', 'PySide2.QtGui', 'PySide2.QtWidgets', 'PySide2.QtPrintSupport', 'PySide2.QtSvg',
            'PyQt5', 'PyQt5.QtCore', 'PyQt5.QtGui', 'PyQt5.QtWidgets', 'PyQt5.QtPrintSupport', 'PyQt5.QtSvg']
    for mod in mods:
        m = types.ModuleType(mod)
        m.__dict__.update(ns)
        m.__all__ = list(ns)
        m.__path__ = []
        sys.modules[mod] = m
