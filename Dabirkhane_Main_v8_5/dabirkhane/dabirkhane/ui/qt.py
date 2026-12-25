"""لایه‌ی سازگاری بین کتابخانه‌های Qt: PySide6 / PyQt6 (ویندوز ۱۰) و PySide2 / PyQt5 (ویندوز ۷).

ترتیب انتخاب: PySide6 → PyQt6 → PySide2 → PyQt5. برای اجرای دسکتاپ روی ویندوز ۷ کافی است
Python 3.8.10 و PyQt5 (>=5.15) نصب باشد؛ بقیه‌ی برنامه بدون تغییر کار می‌کند."""
import os
import sys

_binding = None
try:
    from PySide6.QtCore import *  # noqa: F401,F403
    from PySide6.QtGui import *  # noqa: F401,F403
    from PySide6.QtWidgets import *  # noqa: F401,F403
    from PySide6.QtCore import Signal  # noqa: F401
    BINDING = 'PySide6'
except ImportError:
    try:
        from PyQt6.QtCore import *  # noqa: F401,F403
        from PyQt6.QtGui import *  # noqa: F401,F403
        from PyQt6.QtWidgets import *  # noqa: F401,F403
        from PyQt6.QtCore import pyqtSignal as Signal  # noqa: F401
        BINDING = 'PyQt6'
    except ImportError:
        try:
            from PySide2.QtCore import *  # noqa: F401,F403
            from PySide2.QtGui import *  # noqa: F401,F403
            from PySide2.QtWidgets import *  # noqa: F401,F403
            from PySide2.QtCore import Signal  # noqa: F401
            BINDING = 'PySide2'
        except ImportError:
            from PyQt5.QtCore import *  # noqa: F401,F403
            from PyQt5.QtGui import *  # noqa: F401,F403
            from PyQt5.QtWidgets import *  # noqa: F401,F403
            from PyQt5.QtCore import pyqtSignal as Signal  # noqa: F401
            BINDING = 'PyQt5'


class _EnumNS(object):
    """نام‌هایScoped مثل Qt.AlignmentFlag.AlignRight را روی Qt5 به همان مقدار معنی می‌کند؛
    در Qt5 نام عضو Scoped همان نام کلاسیک است (Qt.AlignRight)."""

    def __init__(self, holder):
        self._holder = holder

    def __getattr__(self, name):
        return getattr(self._holder, name)


def _qt5_compat():
    """برای اتصال Qt5: بازنویسی نام‌های Scoped و alias یک‌سره‌ی exec → exec_."""
    ns = _EnumNS(Qt)
    for enum_name in ('AlignmentFlag', 'LayoutDirection', 'MatchFlag', 'CaseSensitivity', 'ItemDataRole',
                      'ItemFlag', 'PenCapStyle', 'PenStyle', 'BrushStyle', 'Orientation', 'ScrollBarPolicy',
                      'CursorShape', 'MouseButton', 'CheckState', 'Edge', 'TextFormat', 'TextInteractionFlag',
                      'WindowState', 'WidgetAttribute', 'ContextMenuPolicy', 'FocusPolicy', 'Key',
                      'KeyboardModifier', 'Modifier', 'ImageConversionFlag', 'GlobalColor', 'ArrowType',
                      'AspectRatioMode', 'TransformationMode'):
        if not hasattr(Qt, enum_name):
            try:
                setattr(Qt, enum_name, ns)
            except (AttributeError, TypeError):
                pass
    for cls_name, attrs in ((QHeaderView, ('ResizeMode',)), (QAbstractItemView, ('EditTrigger', 'SelectionBehavior', 'SelectionMode', 'ScrollHint')),
                            (QComboBox, ('InsertPolicy', 'SizeAdjustPolicy')), (QCompleter, ('CompletionMode',)),
                            (QLineEdit, ('ActionPosition', 'EchoMode')), (QAbstractSpinBox, ('ButtonSymbols',)),
                            (QFrame, ('Shape', 'Shadow')), (QMessageBox, ('Icon', 'ButtonRole', 'StandardButton')),
                            (QGraphicsView, ('DragMode', 'ViewportAnchor')), (QGraphicsItem, ('GraphicsItemFlag',)),
                            (QPainter, ('RenderHint',)), (QImage, ('Format',)),
                            (QPageLayout, ('Orientation', 'Unit')), (QPageSize, ('PageSizeId',)),
                            (QTextDocument, ('ResourceType', 'StackSize')), (QSizePolicy, ('Policy',)),
                            (QDialogButtonBox, ('StandardButton',))):
        for attr in attrs:
            if not hasattr(cls_name, attr):
                try:
                    setattr(cls_name, attr, _EnumNS(cls_name))
                except (AttributeError, TypeError):
                    pass
    # این کلاس‌ها در Qt5 فقط با ماژول QtPrintSupport در دسترس‌اند؛ اگر import شده باشند پatch می‌شوند
    for cls_name in (g for g in ('QPrinter',) if g in globals()):
        cls = globals()[cls_name]
        for attr in (('PrinterMode',)):
            if not hasattr(cls, attr):
                try:
                    setattr(cls, attr, _EnumNS(cls))
                except (AttributeError, TypeError):
                    pass
    # exec() در Qt5 با نام exec_ وجود دارد؛ همه‌جا exec صدا زده می‌شود
    for cls in (QDialog, QApplication, QMenu, QTimer):
        if cls is not None and not hasattr(cls, 'exec') and hasattr(cls, 'exec_'):
            cls.exec = cls.exec_


if BINDING in ('PySide2', 'PyQt5'):
    _qt5_compat()


# ---------------------------------------------------------------- راست‌چین بودن ورودی‌های متنی
# مکان‌نما و متن در همه‌ی کادرها از سمت راست شروع شود (مستقل از زبان کیبورد)
_RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignAbsolute

_BaseLineEdit = QLineEdit


class QLineEdit(_BaseLineEdit):  # noqa: F811
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setAlignment(_RIGHT | Qt.AlignmentFlag.AlignVCenter)


_BasePlainTextEdit = QPlainTextEdit


class QPlainTextEdit(_BasePlainTextEdit):  # noqa: F811
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        opt = self.document().defaultTextOption()
        opt.setTextDirection(Qt.LayoutDirection.RightToLeft)
        opt.setAlignment(_RIGHT)
        self.document().setDefaultTextOption(opt)


try:  # آیکون‌های SVG (اختیاری)
    try:
        from PySide6.QtSvg import QSvgRenderer  # noqa: F401
    except ImportError:
        try:
            from PyQt6.QtSvg import QSvgRenderer  # noqa: F401
        except ImportError:
            try:
                from PySide2.QtSvg import QSvgRenderer  # noqa: F401
            except ImportError:
                from PyQt5.QtSvg import QSvgRenderer  # noqa: F401
except ImportError:  # pragma: no cover
    QSvgRenderer = None


def binding_name():
    """نام اتصال Qt برای نمایش در نوار وضعیت (مثلاً برای عیب‌یابی روی ویندوز ۷)."""
    return BINDING
