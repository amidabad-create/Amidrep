#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
دبیرخانه دهیاری و شورا

  python main.py                 رابط دسکتاپ (PySide6 یا PyQt6)
  python main.py server [پورت]   سرور شبکه‌ای با رابط وب (پیش‌فرض ۸۰۸۰؛ فقط localhost)
  python main.py server [پورت] --lan   سرور روی شبکه‌ی محلی (SE-1)
  python main.py --reset-password نام_کاربری رمز_جدید
"""
import sys


def _install_excepthook():
    """اصلاح SE-4: هر خطای مدیریت‌نشده در data/logs/app.log ثبت می‌شود (نه فقط در کنسول)."""
    def hook(tp, val, tb):
        try:
            import traceback as _tb
            _tb.print_exception(tp, val, tb)
            from dabirkhane.domain.log import _write
            _write('error', 'uncaught', '%s: %s' % (tp.__name__, str(val)[:300]),
                   detail=''.join(_tb.format_exception(tp, val, tb))[:1500])
        except Exception:
            pass
    sys.excepthook = hook


_install_excepthook()


def main():
    args = sys.argv[1:]
    if args and args[0] == '--reset-password':
        from dabirkhane.server.run import main as server_main
        sys.argv = [sys.argv[0]] + args
        return server_main()
    if args and args[0] == 'server':
        from dabirkhane.server.run import main as server_main
        sys.argv = [sys.argv[0]] + args[1:]
        return server_main()
    from dabirkhane.ui.app import run
    return run()


if __name__ == '__main__':
    sys.exit(main() or 0)
