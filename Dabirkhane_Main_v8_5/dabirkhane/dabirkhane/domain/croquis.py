"""چیدمان کروکی: برش هوشمند اطراف ملک، اعتبارسنجی نقاط، جای برچسب‌ها، پیکان شمال و نوار مقیاس.

این ماژول فقط هندسه را حساب می‌کند (بدون Qt) و فهرستی از «اشکال» به مختصات تصویر خروجی می‌دهد؛
رندر نهایی با Qt (ui/croquis_render.py) انجام می‌شود. همین فهرست را در آزمون با PIL هم می‌توان کشید.

علت تصاویر سفید/کامل‌نقشه در نسخه‌ی قبل: کل صحنه رندر می‌شد و اگر نقطه‌ای خارج از نقشه می‌افتاد
(مثلاً سیستم مختصات نادرست)، کادر خروجی بسیار بزرگ و تقریباً سفید می‌شد. اینجا نقاط پیش از رندر
اعتبارسنجی می‌شوند و خروجی همیشه به اطراف ملک برش می‌خورد.
"""
import math


class CroquisError(ValueError):
    pass


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _segments_intersect(p1, p2, p3, p4):
    d1, d2 = _cross(p3, p4, p1), _cross(p3, p4, p2)
    d3, d4 = _cross(p1, p2, p3), _cross(p1, p2, p4)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and 0 not in (d1, d2, d3, d4)


def polygon_area(pts):
    return abs(sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))) / 2.0


def validate_points(points, width, height, tolerance=0.02):
    """نقاط (px,py) باید داخل تصویر پایه باشند و چهارضلعی نباید تهی یا ضربدری باشد."""
    if not points:
        raise CroquisError('نقطه‌ای برای ترسیم وجود ندارد.')
    for i, (x, y) in enumerate(points, 1):
        if not (math.isfinite(x) and math.isfinite(y)):
            raise CroquisError('مختصات نقطه %d معتبر نیست.' % i)
        if x < -tolerance * width or x > (1 + tolerance) * width or y < -tolerance * height or y > (1 + tolerance) * height:
            raise CroquisError('نقطه %d خارج از محدوده‌ی نقشه پایه افتاده است. سیستم مختصات نقشه/بنیاد یا نقاط کنترل کالیبراسیون را بررسی کنید.' % i)
    corners = points[:4]
    if len(corners) == 4:
        if polygon_area(corners) < 4.0:
            raise CroquisError('چهار گوشه تقریباً روی هم یا روی یک خط هستند؛ مختصات را بررسی کنید.')
        if _segments_intersect(corners[0], corners[1], corners[2], corners[3]) or _segments_intersect(corners[1], corners[2], corners[3], corners[0]):
            raise CroquisError('ترتیب گوشه‌ها ضربدری است؛ گوشه‌ها را به‌ترتیب دور ملک وارد کنید.')
    return True


def crop_rect(points, width, height, margin=0.9, min_side=None, aspect=4.0 / 3.0):
    """مستطیل برش (x, y, w, h) در پیکسل‌های تصویر پایه؛ ملک حدود یک‌سوم کادر را می‌گیرد."""
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    bw, bh = max(xs) - min(xs), max(ys) - min(ys)
    min_side = min_side or max(60.0, 0.06 * min(width, height))
    pad = max(bw, bh, min_side / 3.0) * margin
    w, h = max(bw + 2 * pad, min_side), max(bh + 2 * pad, min_side)
    if w / h < aspect:
        w = h * aspect
    else:
        h = w / aspect
    w, h = min(w, float(width)), min(h, float(height))
    if w / h > aspect + 1e-6:
        w = h * aspect
    elif w / h < aspect - 1e-6:
        h = w / aspect
    cx, cy = (min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0
    x0 = min(max(cx - w / 2.0, 0.0), width - w)
    y0 = min(max(cy - h / 2.0, 0.0), height - h)
    return x0, y0, w, h


def nice_length(target_m):
    for v in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000):
        if v >= target_m:
            return v
    return 1000


def scale_bar(mpp, view_w_px, fraction=0.22):
    """(طول به متر، طول به پیکسل تصویر پایه) یا None اگر مقیاس نامعلوم است."""
    if not mpp or mpp <= 0:
        return None
    meters = nice_length(view_w_px * mpp * fraction)
    return meters, meters / mpp


def _label_spots(anchor, centroid, size):
    """هشت جای ممکن برچسب، با اولویت جهت دورشونده از مرکز ملک."""
    ax, ay = anchor
    vx, vy = ax - centroid[0], ay - centroid[1]
    n = math.hypot(vx, vy) or 1.0
    base = math.atan2(vy / n, vx / n)
    spots = []
    for k in (0, 1, -1, 2, -2, 3, -3, 4):
        a = base + k * math.pi / 4
        spots.append((ax + math.cos(a) * size, ay + math.sin(a) * size))
    return spots


def place_labels(anchors, centroid, label_w, label_h, offset=16):
    """برای هر لنگر مختصات مرکز برچسب را طوری می‌دهد که برچسب‌ها روی هم نیفتند.
    ماده ۱۰ اصلاحات ۸٫۰: فاصله‌ی پیش‌فرض از نقطه کمتر شد (شماره‌ها نزدیک نقاط می‌نشینند)."""
    placed, out = [], []
    for a, (w, h) in zip(anchors, zip(label_w, label_h)):
        best = None
        for sx, sy in _label_spots(a, centroid, offset):
            r = (sx - w / 2.0, sy - h / 2.0, w, h)
            if not any(r[0] < q[0] + q[2] and q[0] < r[0] + r[2] and r[1] < q[1] + q[3] and q[1] < r[1] + r[3] for q in placed):
                best = (sx, sy, r)
                break
        if best is None:
            sx, sy = _label_spots(a, centroid, offset)[0]
            best = (sx, sy, (sx - w / 2.0, sy - h / 2.0, w, h))
        placed.append(best[2])
        out.append((best[0], best[1]))
    return out


def build(points, base_size, labels=None, kind='exact', mpp=None, north=None, out_width=1600, aspect=4.0 / 3.0,
          fifth_label='موقعیت ملک'):
    """چیدمان کامل.

    points : [(px,py)] چهار گوشه (+ نقطه‌ی پنجم موقعیت ملک برای کروکی دقیق)
    labels : متن زیر/کنار هر نقطه (پیش‌فرض: ۱ تا ۴ و «موقعیت ملک»)
    north  : بردار شمال در فضای پیکسل تصویر پایه (x, y)، یا None
    """
    W, H = base_size
    validate_points(points, W, H)
    x0, y0, cw, ch = crop_rect(points, W, H, aspect=aspect)
    s = out_width / cw
    out_w, out_h = int(round(cw * s)), int(round(ch * s))

    def tr(p):
        return ((p[0] - x0) * s, (p[1] - y0) * s)

    pts = [tr(p) for p in points]
    corners = pts[:4]
    if labels is None:
        labels = [str(i + 1) for i in range(len(corners))] + ([fifth_label] if len(pts) == 5 else [])
    cen = (sum(p[0] for p in corners) / len(corners), sum(p[1] for p in corners) / len(corners))
    # ماده ۱۰ اصلاحات ۸٫۰: برچسب/نقطه‌ها بزرگ‌تر از قبل (قطر نقطه ۹→۱۴ پیکسل، فاصله برچسب کمتر)
    widths = [max(30.0, 19.0 * max(len(l) for l in str(t).split('\n'))) for t in labels]
    heights = [40.0 * len(str(t).split('\n')) for t in labels]
    spots = place_labels(pts, cen, widths, heights)
    color = '#1565c0' if kind == 'exact' else '#d32f2f'
    prims = [('poly', corners, color)]
    for i, p in enumerate(pts):
        prims.append(('dot', p[0], p[1], 14 if i < 4 else 18, color if i < 4 else '#ffeb3b'))
        prims.append(('label', spots[i][0], spots[i][1], str(labels[i]), color if i < 4 else '#111111'))
    if north is not None and (north[0] or north[1]):
        n = math.hypot(*north)
        prims.append(('north', out_w - 90.0, 120.0, north[0] / n * 70.0, north[1] / n * 70.0))
    bar = scale_bar(mpp, cw)
    if bar:
        prims.append(('scalebar', 50.0, out_h - 60.0, bar[1] * s, '%d متر' % bar[0]))
    return {'crop': (x0, y0, cw, ch), 'size': (out_w, out_h), 'scale': s, 'prims': prims}


def looks_blank(samples, threshold=2.5):
    """بررسی سفید/یکنواخت بودن تصویر از روی نمونه‌ی روشنایی پیکسل‌ها (۰ تا ۲۵۵)."""
    if not samples:
        return True
    m = sum(samples) / len(samples)
    var = sum((v - m) ** 2 for v in samples) / len(samples)
    return math.sqrt(var) < threshold


def north_vector(model, kx='x', ky='y'):
    """جهت شمال (به‌صورت بردار پیکسلی) از مدل آفین؛ فقط برای مختصات X/Y (محور Y به سمت شمال)."""
    try:
        ax, bx, cx = model[kx]
        ay, by, cy = model[ky]
    except (KeyError, TypeError, ValueError):
        return None
    det = ax * by - bx * ay
    if abs(det) < 1e-18:
        return None
    # تصویر پیکسلی بردار (0, +1) در مختصات نقشه
    return ((-bx) / det, (ax) / det)


def meters_per_pixel(model, kx='x', ky='y'):
    try:
        ax, bx, _ = model[kx]
        ay, by, _ = model[ky]
    except (KeyError, TypeError, ValueError):
        return None
    return (math.hypot(ax, ay) + math.hypot(bx, by)) / 2.0
