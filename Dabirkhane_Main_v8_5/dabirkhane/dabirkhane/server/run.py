"""اجرای سرور شبکه‌ای."""
import os, socket, sys, threading, webbrowser
from http.server import ThreadingHTTPServer
from ..config import DATA
from ..state import store
from .http_handler import H

def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('10.255.255.255', 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return '127.0.0.1'

def sms_tick():
    """یک دور ارسال پیامک‌های خودکار (تولد/یادآور): برنامه‌ریزی و ثبت زیر قفل، ارسال شبکه‌ای بیرون از قفل."""
    from datetime import datetime
    from ..domain import sms
    from ..domain.dbmodel import fix_db
    from ..domain.jalali import today
    now = datetime.now().strftime('%H:%M')
    with store.lock:
        db, _ = store.get()
        db, _ = fix_db(db)
        if not db or not sms.conf(db)['enabled']:
            return 0
        msgs, c = sms.plan(db, today(), now), sms.conf(db)
    if not msgs:
        return 0
    results = [(m,) + tuple(sms.send(c, m['to'], m['text'])) for m in msgs]
    with store.lock:
        db, rev = store.get()
        sms.record(db, results, today())
        store.put(rev, db)
    return len(results)


def sms_loop(period=60):
    import time
    while True:
        try:
            sms_tick()
        except Exception as e:  # noqa: BLE001 - حلقه‌ی پس‌زمینه هرگز نباید بمیرد
            print('SMS scheduler error:', e)
        time.sleep(period)


def main():
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    if len(sys.argv) >= 4 and sys.argv[1] == '--reset-password':
        ok = store.reset_password(sys.argv[2], sys.argv[3])
        print('Password changed.' if ok else 'User not found.')
        return
    port = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 8080
    # اصلاح SE-1: پیش‌فرض فقط روی این رایانه (localhost) گوش می‌دهد؛ برای شبکه‌ی محلی
    # صریحاً باید فعال شود (متغیر محیطی DABIR_LAN=1 یا کلید --lan) — داده‌ی اهالی حساس است.
    host = '0.0.0.0' if (os.environ.get('DABIR_LAN') == '1' or '--lan' in sys.argv) else '127.0.0.1'
    srv = ThreadingHTTPServer((host, port), H)
    print('=' * 50)
    print(' Dabirkhane server is running')
    print(' Bind          : %s:%d %s' % (host, port, '(شبکه‌ی محلی)' if host == '0.0.0.0' else '(فقط این رایانه)'))
    print(' This computer : http://localhost:%d' % port)
    if host == '0.0.0.0':
        print(' Other PCs     : http://%s:%d' % (lan_ip(), port))
    else:
        print(' LAN           : خاموش — برای شبکه‌ی محلی با DABIR_LAN=1 یا کلید --lan اجرا کنید')
    print(' Data folder   : %s' % DATA)
    print(' Press Ctrl+C to stop')
    print('=' * 50)
    if not os.environ.get('DABIR_NOBROWSER'):
        try:
            threading.Timer(1.0, lambda: webbrowser.open('http://localhost:%d' % port)).start()
        except Exception:
            pass
    threading.Thread(target=sms_loop, daemon=True).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass

