"""محاسبات کالیبراسیون نقشه با تبدیل آفین دوبعدی."""


def _solve3(a, b):
    m = [list(map(float, row)) + [float(v)] for row, v in zip(a, b)]
    for col in range(3):
        pivot = max(range(col, 3), key=lambda r: abs(m[r][col]))
        if abs(m[pivot][col]) < 1e-14:
            raise ValueError('نقاط کنترل هم‌خط یا نامعتبر هستند؛ نقاط پراکنده‌تری انتخاب کنید.')
        m[col], m[pivot] = m[pivot], m[col]
        d = m[col][col]
        m[col] = [v / d for v in m[col]]
        for r in range(3):
            if r == col:
                continue
            f = m[r][col]
            m[r] = [m[r][k] - f * m[col][k] for k in range(4)]
    return [m[i][3] for i in range(3)]


def fit_affine(points, source_keys=('px', 'py'), target_keys=('lon', 'lat')):
    """برازش تبدیل آفین؛ هر نقطه شامل px,py,lon,lat است."""
    if len(points) < 3:
        raise ValueError('حداقل سه نقطه کنترل لازم است.')
    rows = [[float(p[source_keys[0]]), float(p[source_keys[1]]), 1.0] for p in points]
    ata = [[sum(r[i] * r[j] for r in rows) for j in range(3)] for i in range(3)]
    result = {}
    for key in target_keys:
        atb = [sum(r[i] * float(p[key]) for r, p in zip(rows, points)) for i in range(3)]
        result[key] = _solve3(ata, atb)
    return result


def apply_affine(model, x, y, key):
    a, b, c = model[key]
    return a * float(x) + b * float(y) + c


def inverse_affine(model, x_value, y_value, target_keys=('lon', 'lat')):
    """معکوس تبدیل آفین؛ برای سازگاری قدیمی lon/lat و مختصات تصویری/پروژکت‌شده X/Y."""
    key_x, key_y = target_keys
    ax, bx, cx = model[key_x]
    ay, by, cy = model[key_y]
    det = ax * by - bx * ay
    if abs(det) < 1e-18:
        raise ValueError('کالیبراسیون معتبر نیست.')
    u, v = float(x_value) - cx, float(y_value) - cy
    return ((u * by - bx * v) / det, (ax * v - u * ay) / det)


def calibration_error(points, model):
    if not points:
        return None
    errors = []
    for p in points:
        lon = apply_affine(model, p['px'], p['py'], 'lon')
        lat = apply_affine(model, p['px'], p['py'], 'lat')
        # خطای تقریبی بر حسب متر؛ برای مختصات جغرافیایی
        dx = (lon - float(p['lon'])) * 111320.0
        dy = (lat - float(p['lat'])) * 110540.0
        errors.append((dx * dx + dy * dy) ** 0.5)
    return (sum(e * e for e in errors) / len(errors)) ** 0.5


def transform_xy(x, y, source_crs, target_crs):
    """تبدیل مختصات بین CRSها؛ در صورت یکسان بودن، بدون وابستگی اضافی برمی‌گرداند."""
    source_crs = str(source_crs or '').strip()
    target_crs = str(target_crs or '').strip()
    if not source_crs or not target_crs:
        raise ValueError('سیستم مختصات مبدأ و مقصد باید در تنظیمات مشخص شوند.')
    if source_crs.casefold() == target_crs.casefold():
        return float(x), float(y)
    try:
        from pyproj import Transformer
    except Exception as exc:
        raise ValueError('برای تبدیل سیستم‌های مختصات، بسته pyproj نصب نیست. برنامه را با requirements به‌روزرسانی کنید.') from exc
    try:
        tr = Transformer.from_crs(source_crs, target_crs, always_xy=True)
        xx, yy = tr.transform(float(x), float(y))
        return float(xx), float(yy)
    except Exception as exc:
        raise ValueError('تبدیل مختصات از %s به %s ممکن نشد: %s' % (source_crs, target_crs, exc))
