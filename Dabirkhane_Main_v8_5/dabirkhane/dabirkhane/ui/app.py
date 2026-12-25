"""نقطه‌ی ورود رابط دسکتاپ (PySide6 / PyQt6)."""
import sys
import traceback

from .. import backends
from .helpers import APP_TITLE
from .login import authenticate, logout
from .main_window import MainWindow
from .qt import QApplication, QFont, QMessageBox, Qt
from .theme import STYLE


def _install_excepthook():
    """خطاهای پیش‌بینی‌نشده (مثلاً قطع ارتباط با سرور) را به‌جای بسته شدن برنامه نمایش می‌دهد."""
    def hook(exc_type, exc, tb):
        if exc_type is KeyboardInterrupt:
            sys.__excepthook__(exc_type, exc, tb)
            return
        print(''.join(traceback.format_exception(exc_type, exc, tb)), file=sys.stderr)
        msg = getattr(exc, 'message', None) or str(exc) or exc_type.__name__
        QMessageBox.warning(None, APP_TITLE, 'خطا: %s' % msg)
    sys.excepthook = hook


def run():
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    app.setOrganizationName('Dabirkhane')
    app.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    font = QFont()
    font.setFamilies(['Vazirmatn', 'B Nazanin', 'Tahoma', 'Segoe UI'])
    font.setPointSize(9)          # بازخورد ۸ (نسخه ۸٫۵): قلم پایه کوچک‌تر تا فرم‌ها فشرده شوند
    app.setFont(font)
    app.setStyleSheet(STYLE)
    _install_excepthook()

    while True:
        user = authenticate()
        if not user:
            return 0
        try:
            repo = backends.current().make_repo(user)
            repo.load()
        except Exception as e:
            QMessageBox.warning(None, APP_TITLE, 'بارگذاری اطلاعات ممکن نشد: %s' % e)
            logout()
            continue
        win = MainWindow(repo)
        win.show()
        app.exec()
        if win.logout_requested:
            logout()
            continue
        return 0
