"""رندر کروکی با Qt از روی چیدمان domain/croquis.py: برش اطراف ملک، اعتبارسنجی و بررسی خالی‌نبودن."""
from ..domain import croquis as CQ
from .qt import (QBuffer, QBrush, QColor, QFont, QImage, QIODevice, QPainter, QPen, QPointF, QPolygonF, QRectF, Qt)


def _sample_gray(image, n=24):
    w, h = image.width(), image.height()
    out = []
    for i in range(n):
        for j in range(n):
            c = QColor(image.pixel(min(w - 1, int((i + 0.5) * w / n)), min(h - 1, int((j + 0.5) * h / n))))
            out.append(int(0.3 * c.red() + 0.59 * c.green() + 0.11 * c.blue()))
    return out


def render(base_path, points, kind='exact', labels=None, mpp=None, north=None, out_width=1600):
    """تصویر برش‌خورده‌ی کروکی (QImage) را برمی‌گرداند؛ در خطا CroquisError/ValueError."""
    base = QImage(base_path)
    if base.isNull():
        raise CQ.CroquisError('تصویر نقشه پایه خوانده نشد؛ نقشه را دوباره در تنظیمات بارگذاری کنید.')
    lay = CQ.build(points, (base.width(), base.height()), labels=labels, kind=kind, mpp=mpp, north=north, out_width=out_width)
    x0, y0, cw, ch = lay['crop']
    ow, oh = lay['size']
    out = QImage(ow, oh, QImage.Format.Format_RGB32)
    if out.isNull():
        raise CQ.CroquisError('ساخت تصویر کروکی ممکن نشد.')
    out.fill(QColor('white'))
    p = QPainter()
    if not p.begin(out):
        raise CQ.CroquisError('آغاز رندر کروکی ممکن نشد.')
    try:
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        p.drawImage(QRectF(0, 0, ow, oh), base, QRectF(x0, y0, cw, ch))
        font = QFont()
        font.setFamilies(['Vazirmatn', 'B Nazanin', 'Tahoma'])
        # ماده ۱۰ اصلاحات ۸٫۰: شماره‌ها بزرگ‌تر از قبل (حداقل ۲۶ پیکسل، متناسب با عرض خروجی)
        font.setPixelSize(max(26, int(ow / 40)))
        font.setBold(True)
        p.setFont(font)
        for prim in lay['prims']:
            k = prim[0]
            if k == 'poly':
                p.setPen(QPen(QColor(prim[2]), max(4, ow / 300)))
                p.setBrush(QBrush(QColor(255, 210, 0, 45)))
                p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in prim[1]]))
            elif k == 'dot':
                p.setPen(QPen(QColor('#ffffff'), max(3, ow / 500)))
                p.setBrush(QBrush(QColor(prim[4])))
                p.drawEllipse(QPointF(prim[1], prim[2]), prim[3], prim[3])
            elif k == 'label':
                text = str(prim[3])
                rect = QRectF(prim[1] - 170, prim[2] - 24 * (text.count('\n') + 1), 340, 48 * (text.count('\n') + 1))
                # هاله‌ی سفید برای خوانایی روی تصویر هوایی
                p.setPen(QColor(255, 255, 255, 230))
                for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                    p.drawText(rect.translated(dx, dy), Qt.AlignmentFlag.AlignCenter, text)
                p.setPen(QColor(prim[4]))
                p.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)
            elif k == 'north':
                x, y, vx, vy = prim[1:5]
                p.setPen(QPen(QColor('#111111'), max(4, ow / 300)))
                p.drawLine(QPointF(x, y), QPointF(x + vx, y + vy))
                p.setBrush(QBrush(QColor('#111111')))
                tip = QPointF(x + vx, y + vy)
                nx, ny = -vy / 70.0, vx / 70.0
                p.drawPolygon(QPolygonF([tip, QPointF(x + vx * 0.7 + nx * 10, y + vy * 0.7 + ny * 10), QPointF(x + vx * 0.7 - nx * 10, y + vy * 0.7 - ny * 10)]))
                p.setPen(QColor('#111111'))
                p.drawText(QRectF(x + vx - 40, y + vy - 38, 80, 30), Qt.AlignmentFlag.AlignCenter, 'شمال')
            elif k == 'scalebar':
                x, y, length, text = prim[1:5]
                p.setPen(QPen(QColor('#111111'), max(5, ow / 250)))
                p.drawLine(QPointF(x, y), QPointF(x + length, y))
                p.setPen(QColor('#111111'))
                p.drawText(QRectF(x, y - 40, max(length, 120), 32), Qt.AlignmentFlag.AlignLeft, text)
    finally:
        if p.isActive():
            p.end()
    if CQ.looks_blank(_sample_gray(out)):
        raise CQ.CroquisError('تصویر کروکی خالی/سفید شد؛ نقشه پایه یا مختصات را بررسی کنید.')
    return out


def to_jpeg(image, quality=88):
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buf, 'JPG', quality):
        raise CQ.CroquisError('تبدیل کروکی به JPEG ناموفق بود.')
    data = bytes(buf.data())
    buf.close()
    if data[:2] != b'\xff\xd8':
        raise CQ.CroquisError('خروجی JPEG معتبر نیست.')
    return data
