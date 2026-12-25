"""نقشه‌ی پایه‌ی برداری (DXF/DWG واردشده) برای نسخه‌ی وب.

در دسکتاپ، نقاط کنترل و نقاط ملک در «مختصات صحنه» ذخیره می‌شوند (y معکوس‌شده). برای اینکه همان منطق کروکی که روی
تصویر کار می‌کند (domain.croquis / croq_geo) بدون تغییر اجرا شود، یک «فضای پیکسل مجازی» می‌سازیم:
    px = (x_scene - origin_x) * scale ،  py = (y_scene - origin_y) * scale
تصویری ساخته نمی‌شود؛ مرورگر هندسه را مستقیم و با کیفیت کامل می‌کشد.
"""
MAX_VIRTUAL = 40000.0     # بیشینه‌ی ضلع «تصویر مجازی» (پیکسل)
MAX_SCALE = 8.0           # پیکسل مجازی به ازای هر واحد نقشه (متر)


def meta(data):
    x0, y0, x1, y1 = (float(v) for v in (data.get('bounds') or [0, 0, 1, 1]))
    w, h = max(1.0, x1 - x0), max(1.0, y1 - y0)
    s = min(MAX_SCALE, MAX_VIRTUAL / max(w, h))
    # صحنه‌ی دسکتاپ: QRectF(x0, -y1, w, h) (هندسه با y معکوس ذخیره شده است)
    return {'origin': [x0, -y1], 'units': [w, h], 'scale': s, 'size': [w * s, h * s]}


def view_cfg(cfg, m):
    """نسخه‌ای از تنظیمات که نقاط کنترل در فضای پیکسل مجازی‌اند (cfg اصلی دست‌نخورده می‌ماند)."""
    ox, oy = m['origin']
    s = m['scale']
    c = dict(cfg)
    c.pop('map_affine', None)
    c['map_control_points'] = [dict(p, px=(float(p['px']) - ox) * s, py=(float(p['py']) - oy) * s) for p in cfg.get('map_control_points') or []]
    return c


def payload(data, m):
    return dict(m, groups=data.get('groups') or [], texts=data.get('texts') or [])
