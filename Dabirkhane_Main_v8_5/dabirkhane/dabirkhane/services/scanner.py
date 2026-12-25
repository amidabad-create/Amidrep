"""اسکن مستقیم با WIA (فقط ویندوز، با PowerShell)."""
import os
import platform
import subprocess
import tempfile
import time

from ..config import IMGDIR
from ..domain.ids import new_id
from ..images import jpeg_size

from ..config import ensure_dirs

ensure_dirs()

PS_SCRIPT = r"""$ErrorActionPreference='Stop'; $dm=New-Object -ComObject WIA.DeviceManager; if($dm.DeviceInfos.Count -lt 1){throw 'No WIA scanner found'}; $dev=$dm.DeviceInfos.Item(1).Connect(); $it=$dev.Items.Item(1); foreach($p in $it.Properties){if($p.PropertyID -eq 6147 -or $p.PropertyID -eq 6148){try{$p.Value=150}catch{}}}; $img=$it.Transfer('{B96B3CAB-0728-11D3-9D7B-0000F81EF32E}'); $img.SaveFile($env:SCAN_OUT)"""


def scan_to_jpeg():
    """یک تصویر ۱۵۰ DPI از اسکنر می‌گیرد و ذخیره می‌کند. {'id','w','h','dpi'} برمی‌گرداند."""
    if platform.system() != 'Windows':
        raise ValueError('اسکن مستقیم فقط روی رایانه ویندوزی میزبان برنامه و با درایور WIA امکان‌پذیر است.')
    fd, tmp = tempfile.mkstemp(suffix='.jpg')
    os.close(fd)
    env = os.environ.copy()
    env['SCAN_OUT'] = tmp
    try:
        cp = subprocess.run(['powershell', '-NoProfile', '-STA', '-ExecutionPolicy', 'Bypass', '-Command', PS_SCRIPT],
                            capture_output=True, text=True, timeout=180, env=env)
        if cp.returncode != 0 or not os.path.exists(tmp) or os.path.getsize(tmp) < 100:
            raise ValueError((cp.stderr or cp.stdout or 'اسکنر WIA شناسایی نشد').strip()[-700:])
        with open(tmp, 'rb') as f:
            data = f.read()
        if data[:2] != b'\xff\xd8':
            raise ValueError('خروجی اسکنر JPEG نیست؛ از گزینه بارگذاری تصویر استفاده کنید.')
        iid = new_id()
        with open(os.path.join(IMGDIR, '%d.jpg' % iid), 'wb') as f:
            f.write(data)
        w, h = jpeg_size(data)
        return {'id': iid, 'w': w, 'h': h, 'dpi': 150}
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
