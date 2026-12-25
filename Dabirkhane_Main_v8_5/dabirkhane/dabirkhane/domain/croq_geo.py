"""محاسبه‌ی نقاط پیکسلی کروکی از تنظیمات نقشه و مختصات پرونده (بدون Qt؛ برای نسخه‌ی وب و آزمون)."""
import math

from . import croquis as CQ
from .mapgeo import fit_affine, inverse_affine, transform_xy
from .textutil import en, fa, num


def model_of(cfg):
    """(model, keys) از نقاط کنترل ذخیره‌شده در تنظیمات؛ (None, None) اگر کالیبره نشده باشد."""
    pts = cfg.get('map_control_points') or []
    if len(pts) < 3:
        return None, None
    keys = ('x', 'y') if all('x' in p and 'y' in p for p in pts) else ('lon', 'lat')
    try:
        return fit_affine(pts, target_keys=keys), keys
    except Exception:
        return None, None


def exact_points(cfg, vals):
    """پنج نقطه (چهار گوشه + موقعیت ملک) از مختصات فرم پروانه به پیکسل نقشه."""
    model, keys = model_of(cfg)
    if not model or keys != ('x', 'y'):
        raise CQ.CroquisError('نقشه در بخش تنظیمات (نسخه‌ی دسکتاپ) با مختصات X/Y کالیبره نشده است.')
    out = []
    for i in range(1, 6):
        xk, yk = ('X نقطه %s' % fa(i), 'Y نقطه %s' % fa(i)) if i <= 4 else ('X نقطه موقعیت ملک', 'Y نقطه موقعیت ملک')
        xv, yv = en(str(vals.get(xk) or '')).strip(), en(str(vals.get(yk) or '')).strip()
        if not xv or not yv:
            raise CQ.CroquisError('مختصات X و Y هر چهار گوشه و نقطه موقعیت ملک را در فرم پروانه تکمیل کنید.\nفیلد ناقص: %s / %s' % (xk, yk))
        x, y = float(xv.replace(',', '.')), float(yv.replace(',', '.'))
        mx, my = transform_xy(x, y, cfg.get('foundation_crs'), cfg.get('map_crs'))
        px, py = inverse_affine(model, mx, my, target_keys=keys)
        out.append((px, py))
    return out


def approx_coords(cfg, pixel_pts):
    """مختصات واقعی (در سیستم مختصات پاسخ بنیاد) چهار گوشه‌ی تقریبی که روی نقشه انتخاب شده‌اند.
    نقشه باید با مختصات X/Y کالیبره باشد؛ در غیر این صورت CroquisError."""
    from .mapgeo import apply_affine
    model, keys = model_of(cfg)
    if not model or keys != ('x', 'y'):
        raise CQ.CroquisError('برای تعیین مختصات، نقشه باید در تنظیمات با مختصات X/Y کالیبره شده باشد.')
    out = []
    for px, py in pixel_pts:
        mx, my = apply_affine(model, px, py, 'x'), apply_affine(model, px, py, 'y')
        out.append(transform_xy(mx, my, cfg.get('map_crs'), cfg.get('foundation_crs')))
    return out


def fill_vals(vals, coords, overwrite_center=False, target='exact'):
    """مختصات چهار گوشه را در فیلدهای فرم می‌نویسد.
    target='exact': فیلدهای دقیق X/Y نقطه ۱ تا ۴ (پاسخ بنیاد — ماده ۱۷-ای)
    target='approx': فیلدهای «X/Y تقریبی نقطه» برای فرم استعلام (کروکی فرم ۱)؛
    مختصات تقریبی نباید در فیلدهای دقیق نوشته شود (ماده ۲).
    نقطه‌ی موقعیت ملک (مرکز) در صورت خالی بودن از میانگین چهار گوشه پر می‌شود (فقط در حالت دقیق).
    فهرست نام فیلدهای تغییرکرده را برمی‌گرداند."""
    if len(coords) != 4:
        raise CQ.CroquisError('دقیقاً چهار گوشه لازم است.')
    changed = []
    fmt = lambda v: ('%.2f' % v)  # noqa: E731
    xp = ('X تقریبی نقطه %s' if target == 'approx' else 'X نقطه %s')
    yp = ('Y تقریبی نقطه %s' if target == 'approx' else 'Y نقطه %s')
    for i, (x, y) in enumerate(coords, 1):
        for k, v in ((xp % fa(i), x), (yp % fa(i), y)):
            vals[k] = fmt(v)
            changed.append(k)
    if target != 'approx':
        cx, cy = sum(c[0] for c in coords) / 4, sum(c[1] for c in coords) / 4
        for k, v in (('X نقطه موقعیت ملک', cx), ('Y نقطه موقعیت ملک', cy)):
            if overwrite_center or not str(vals.get(k) or '').strip():
                vals[k] = fmt(v)
                changed.append(k)
    return changed


def sides_from_map(p, cfg):
    """ابعاد و مساحت ملک از چهار گوشه‌ی کروکی فرم ۱ (نقاط انتخاب‌شده روی نقشه پایه) — ماده ۱ اصلاحات ۷٫۹.

    قاعده‌ی جهت‌ها (درخواست کاربر): همیشه «بالای نقشه = شمال» و «راست نقشه = شرق» —
    یعنی در فضای پیکسل تصویر پایه: ضلع بالایی (کمترین میانگین py) شمال، ضلع راستی
    (بیشترین میانگین px) شرق است؛ کالیبراسیون جهت جغرافیایی را تغییر نمی‌دهد.
    طول‌ها با مقیاس کالیبراسیون (متر بر پیکسل) به متر تبدیل می‌شوند؛ اگر نقشه کالیبره
    نباشد، مختصات تقریبی «X/Y نقطه» فرم با قرارداد +Y شمال و +X شرق استفاده می‌شود.
    خروجی: dict «طول شمال/جنوب/شرق/غرب/مساحت زمین» یا None."""
    import math
    pts = [tuple(q) for q in ((p.get('map') or {}).get('approx') or [])]
    if len(pts) == 4:
        mpp = None
        model, keys = model_of(cfg or {})
        if model and keys == ('x', 'y') and metric_crs(cfg or {}):
            mpp = CQ.meters_per_pixel(model)
        if mpp:
            return _sides_from_px(pts, mpp)
    # جایگزین: مختصات تقریبی ثبت‌شده در خود فرم (متر؛ +Y شمال، +X شرق)
    vals = p.get('vals') or {}
    out = []
    for i in (1, 2, 3, 4):
        xv, yv = vals.get('X تقریبی نقطه %s' % fa(i)), vals.get('Y تقریبی نقطه %s' % fa(i))
        if not (str(xv or '').strip() and str(yv or '').strip()):
            return None
        out.append((num(xv), num(yv)))
    if len(out) != 4:
        return None
    cx = sum(q[0] for q in out) / 4.0
    cy = sum(q[1] for q in out) / 4.0
    out = sorted(out, key=lambda q: math.atan2(q[1] - cy, q[0] - cx))
    return _sides_from_ring(out)


def _ring_ordered(pts):
    """چهار گوشه در ترتیب دورِ زمین (حلقه‌ی بسته) بر اساس زاویه حول مرکز."""
    import math
    cx = sum(q[0] for q in pts) / 4.0
    cy = sum(q[1] for q in pts) / 4.0
    return sorted(pts, key=lambda q: math.atan2(q[1] - cy, q[0] - cx))


def _classify_sides(ring, lengths, north='up'):
    """قاعده‌ی ۴۵ درجه‌ی کاربر (اصلاحات ۸٫۰ — ماده ۱):
    هر ضلع (خط واصل دو نقطه‌ی متوالی، فارق از شماره‌ی نقاط) بر اساس نرمالِ بیرونی‌اش
    نسبت به شمال طبقه‌بندی می‌شود:
      * تا ۴۵ درجه از شمال → طول شمال؛
      * بیش از ۴۵ درجه چرخش به سمت شرق (تا ۱۳۵) → طول شرق؛
      * بیش از ۱۳۵ درجه → طول جنوب؛
      * چرخش به سمت غرب (بین ۱۳۵− تا ۴۵−) → طول غرب.
    north='up'  : فضای پیکسل تصویر (Y به پایین) — شمال یعنی بالای نقشه؛
    north='+'   : فضای متر مختصات (Y به سمت شمال).
    طول چند ضلع در یک جهت جمع می‌شود؛ خروجی dict «طول شمال/جنوب/شرق/غرب» + مساحت."""
    # ترتیب حلقه باید پادساعتگرد ریاضی باشد (مساحق مثبت) تا نرمال بیرونی درست باشد
    area2 = sum(ring[i][0] * ring[(i + 1) % 4][1] - ring[(i + 1) % 4][0] * ring[i][1] for i in range(4))
    if area2 < 0:
        ring = list(reversed(ring))
        lengths = list(reversed(lengths))
    north_v = (0.0, -1.0) if north == 'up' else (0.0, 1.0)
    east_v = (1.0, 0.0)
    acc = {'شمال': 0.0, 'جنوب': 0.0, 'شرق': 0.0, 'غرب': 0.0}
    for i in range(4):
        a, b = ring[i], ring[(i + 1) % 4]
        dx, dy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(dx, dy)
        if n < 1e-9:
            continue
        nx, ny = dy / n, -dx / n           # نرمال بیرونی برای حلقه‌ی پادساعتگرد ریاضی
        # زاویه‌ی نرمال نسبت به شمال (مثبت = چرخش به سمت شرق)
        dot_n = nx * north_v[0] + ny * north_v[1]
        dot_e = nx * east_v[0] + ny * east_v[1]
        phi = math.degrees(math.atan2(dot_e, dot_n))
        if -45.0 <= phi <= 45.0:
            acc['شمال'] += lengths[i]
        elif 45.0 < phi <= 135.0:
            acc['شرق'] += lengths[i]
        elif -135.0 <= phi < -45.0:
            acc['غرب'] += lengths[i]
        else:
            acc['جنوب'] += lengths[i]
    return acc


def _poly_area(ring):
    return abs(sum(ring[i][0] * ring[(i + 1) % 4][1] - ring[(i + 1) % 4][0] * ring[i][1] for i in range(4))) / 2.0


def _sides_from_px(pts, mpp):
    """ابعاد/مساحت از نقاط پیکسلی با قاعده‌ی ۴۵ درجه (ماده ۱ اصلاحات ۸٫۰)."""
    ring = _ring_ordered(pts)
    lens = [math.hypot(ring[(i + 1) % 4][0] - ring[i][0], ring[(i + 1) % 4][1] - ring[i][1]) * mpp for i in range(4)]
    return _sides_result(_classify_sides(ring, lens, north='up'), _poly_area(ring) * mpp * mpp)


def _sides_from_ring(ring):
    """ابعاد/مساحت از چهار نقطه‌ی متر (قرارداد +Y شمال و +X شرق) با قاعده‌ی ۴۵ درجه."""
    ring = _ring_ordered(ring)
    lens = [math.hypot(ring[(i + 1) % 4][0] - ring[i][0], ring[(i + 1) % 4][1] - ring[i][1]) for i in range(4)]
    return _sides_result(_classify_sides(ring, lens, north='+'), _poly_area(ring))


def _sides_result(acc, area):
    """خروجی استاندارد ابعاد: dict طول چهار جهت + مساحت."""
    return {'طول شمال': acc['شمال'], 'طول جنوب': acc['جنوب'], 'طول شرق': acc['شرق'], 'طول غرب': acc['غرب'],
            'مساحت زمین': area}


def metric_crs(cfg):
    try:
        from pyproj import CRS
        unit = (CRS.from_user_input(cfg.get('map_crs')).axis_info[0].unit_name or '').lower()
        return 'metre' in unit or 'meter' in unit
    except Exception:
        return False


def layout(cfg, points, kind, base_size):
    """چیدمان برش‌خورده (همان خروجی domain.croquis.build) با مقیاس و شمال نقشه."""
    model, keys = model_of(cfg)
    mpp = north = None
    if model and keys == ('x', 'y') and metric_crs(cfg):
        mpp, north = CQ.meters_per_pixel(model), CQ.north_vector(model)
    labels = None if kind == 'exact' else [str(i + 1) for i in range(len(points))]
    return CQ.build(points, base_size, labels=labels, kind=kind, mpp=mpp, north=north)


# ----------------------------------------------------------------------------- کالیبراسیون و نمایش روی نقشه
def projected_error(points, model, keys=('x', 'y')):
    """خطای RMS باقیمانده‌ی کالیبراسیون بر حسب واحد مختصات نقشه."""
    from .mapgeo import apply_affine
    errs = []
    for p in points:
        dx = apply_affine(model, p['px'], p['py'], keys[0]) - float(p[keys[0]])
        dy = apply_affine(model, p['px'], p['py'], keys[1]) - float(p[keys[1]])
        errs.append(dx * dx + dy * dy)
    return (sum(errs) / len(errs)) ** 0.5 if errs else None


def calibration_state(cfg):
    """وضعیت کالیبراسیون برای نمایش: نقاط، مدل، خطا و پیام راهنما."""
    pts = cfg.get('map_control_points') or []
    model, keys = model_of(cfg)
    st = {'points': pts, 'calibrated': False, 'error': None, 'message': ''}
    if len(pts) < 3:
        st['message'] = 'حداقل سه نقطه کنترل غیرهم‌خط لازم است (اکنون %d).' % len(pts)
    elif not model:
        st['message'] = 'سه نقطه‌ی غیرهم‌خط ثبت کنید؛ نقاط فعلی کالیبراسیون معتبر نمی‌دهند.'
    elif keys != ('x', 'y'):
        st['message'] = 'نقاط کنترل قدیمی با مختصات جغرافیایی‌اند؛ آن‌ها را پاک و با مختصات X/Y ثبت کنید.'
    elif not (cfg.get('map_crs') and cfg.get('foundation_crs')):
        st['message'] = 'سیستم مختصات نقشه پایه و پاسخ بنیاد را جداگانه مشخص کنید؛ نباید حدس زده شود.'
    else:
        st.update(calibrated=True, error=projected_error(pts, model, keys))
        st['message'] = 'کالیبراسیون معتبر است.'
    return st


def property_polygons(cfg, properties, base_size=None):
    """چندضلعی ملک‌های دارای مختصات کامل روی تصویر نقشه: [{id, pts, pos}] (ملک‌های ناقص یا خارج از نقشه کنار گذاشته می‌شوند)."""
    st = calibration_state(cfg)
    model, keys = model_of(cfg)
    if not st['calibrated']:
        return []
    out = []
    for p in properties:
        try:
            pts = []
            for i in range(1, 5):
                x, y = str(p.get('x%d' % i) or '').strip(), str(p.get('y%d' % i) or '').strip()
                if not x or not y:
                    raise ValueError
                mx, my = transform_xy(float(en(x).replace(',', '.')), float(en(y).replace(',', '.')), cfg.get('foundation_crs'), cfg.get('map_crs'))
                pts.append(list(inverse_affine(model, mx, my, target_keys=keys)))
            if base_size:
                CQ.validate_points([tuple(q) for q in pts], base_size[0], base_size[1], tolerance=0.0)
            out.append({'id': p['id'], 'pts': pts})
        except (ValueError, CQ.CroquisError, KeyError):
            continue
    return out
