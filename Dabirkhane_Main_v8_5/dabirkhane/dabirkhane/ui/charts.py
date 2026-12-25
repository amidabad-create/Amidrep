"""ویجت‌های نموداری سبک (بدون وابستگی خارجی) با QPainter: میله‌ای، دونات، خطی و نوار پیشرفت.

همه‌ی نمودارها راست‌به‌چپ رسم می‌شوند (اولین برچسب سمت راست) و اعداد فارسی دارند.
داده از domain/chartdata.py می‌آید و شکل مشترک {'kind','labels','series'|'values','center','total'} دارد.
"""
from .qt import QColor, QFont, QPainter, QPainterPath, QPen, QRectF, Qt, QWidget
from ..domain.textutil import fa


def _fa_num(rv):
    """عدد محور: صحیح یا یک اعشار فارسی."""
    rv = float(rv)
    if abs(rv - round(rv)) < 0.05:
        return fa(int(round(rv)))
    s = ('%.1f' % rv).rstrip('0').rstrip('.')
    return fa(s)


GRID = '#c7d8ee'
AXIS = '#8aa4c4'
TEXT = '#1e3a5f'
MUTED = '#64748b'

# نام کوتاه ماه‌ها برای محور نمودارهای ماهانه (وقتی جا کم است)
SHORT_MONTHS = {'فروردین': 'فرور', 'اردیبهشت': 'ارد', 'خرداد': 'خرد', 'تیر': 'تیر', 'مرداد': 'مرد',
                'شهریور': 'شهر', 'مهر': 'مهر', 'آبان': 'آبان', 'آذر': 'آذر', 'دی': 'دی', 'بهمن': 'بهمن', 'اسفند': 'اسفند'}


def compact(v):
    """عدد به شکل خوانا با واحد کامل: ۱٫۲ میلیارد / ۲۵۰ میلیون / ۹۰ هزار (برای محورها)."""
    v = float(v or 0)
    a = abs(v)
    try:
        if a >= 1e9:
            return fa('%.1f' % (v / 1e9)).rstrip('۰').rstrip('.') + ' میلیارد'
        if a >= 1e6:
            return fa('%.0f' % (v / 1e6)) + ' میلیون'
        if a >= 1e3:
            return fa('%.0f' % (v / 1e3)) + ' هزار'
    except Exception:
        pass
    return fa(int(v))


def unit_scale(mx):
    """مقیاس و واحد محور بر اساس بیشینه‌ی داده."""
    mx = float(mx or 0)
    if mx >= 1e9:
        return 1e9, 'میلیارد'
    if mx >= 1e6:
        return 1e6, 'میلیون'
    if mx >= 1e3:
        return 1e3, 'هزار'
    return 1, ''


def _pen(color, w=2):
    p = QPen(QColor(color))
    p.setWidth(w)
    p.setCapStyle(Qt.PenCapStyle.RoundCap)
    return p


def _labels_color():
    return QColor(TEXT)


class _ChartBase(QWidget):
    """قالب مشترک: پس‌زمینه‌ی سفید، برچسب عنوان کوچک بالای نمودار جا نمی‌دهد (عنوان بیرون گذاشته می‌شود)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(190)
        self.legend = []          # [(نام، رنگ)]
        self._tip = ''

    def set_data(self, d):
        self._apply(d)
        self.update()

    def _apply(self, d):
        raise NotImplementedError

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        # نسخه ۸٫۲ (بازخورد ۱۴ و ۱۸): هیچ نموداری اجازه‌ی رسم بیرون از کادر خودش را ندارد
        p.setClipRect(self.rect())
        try:
            self._draw(p)
        except Exception:
            pass
        p.end()

    def _draw(self, p):
        raise NotImplementedError

    # ------------------------------------------------------------- ابزار رسم
    def _legend_h(self):
        return 26 if self.legend else 8

    def draw_legend(self, p, w):
        if not self.legend:
            return
        f = QFont()
        f.setPointSize(9)
        p.setFont(f)
        x = w - 14
        y = 16
        for name, color in self.legend:
            fm = p.fontMetrics()
            tw = fm.horizontalAdvance(str(name)) if hasattr(fm, 'horizontalAdvance') else fm.width(str(name))
            p.setBrush(QColor(color))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(QRectF(x - 10, y - 7, 10, 10), 3, 3)
            p.setPen(QColor(TEXT))
            p.drawText(QRectF(x - 16 - tw, y - 9, tw + 4, 16), int(Qt.AlignmentFlag.AlignVCenter), str(name))
            x -= tw + 26
            if x < w * 0.25:
                break


class BarChart(_ChartBase):
    """نمودار میله‌ای گروهی (یک یا دو سری)؛ راست‌به‌چپ با خطوط شبکه و محور عمودی."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.labels, self.series = [], []
        self.unit = ''
        self.title = ''

    def _apply(self, d):
        self.title = d.get('title', '')
        self.labels = list(d.get('labels') or [])
        self.series = [{'name': s.get('name') or '', 'values': list(s.get('values') or []), 'color': s.get('color') or '#2563eb'}
                       for s in (d.get('series') or [])]
        self.unit = d.get('unit', '')
        self.legend = [(s['name'], s['color']) for s in self.series if s['name']]

    def _draw(self, p):
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor('#ffffff'))
        self.draw_legend(p, w)
        top = self._legend_h() + 6
        bottom = h - 34
        left = 52
        right = w - 14
        plot_w = right - left
        if not self.labels or bottom <= top + 10 or plot_w <= 10:
            return
        mx = max([max(s['values'], default=0) for s in self.series] + [1])
        nice = mx * 1.08
        scale, unit = unit_scale(nice)
        p.setFont(QFont())
        p.setPen(QPen(QColor(MUTED)))
        f = QFont()
        f.setPointSize(8)
        p.setFont(f)
        # خطوط شبکه + برچسب محور عمودی
        for i in range(5):
            yy = bottom - (bottom - top) * i / 4.0
            pen = QPen(QColor(GRID))
            pen.setStyle(Qt.PenStyle.DotLine)
            p.setPen(pen)
            p.drawLine(int(left), int(yy), int(right), int(yy))
            p.setPen(QColor(MUTED))
            rv = nice * i / 4 / scale
            lab = _fa_num(rv)
            p.drawText(QRectF(0, yy - 9, left - 6, 18), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), lab)
        if unit:
            p.drawText(QRectF(6, top - 4, 150, 16), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), '(' + unit + ')')
        slot = plot_w / len(self.labels)
        bar_w = min(slot / (len(self.series) + 1.4), 26)
        f.setPointSize(8)
        p.setFont(f)
        short = slot < 74
        for i, lab in enumerate(self.labels):
            cx = right - slot * (i + 0.5)          # راست‌به‌چپ
            for si, s in enumerate(self.series):
                v = s['values'][i] if i < len(s['values']) else 0
                bh = (bottom - top) * (v / nice) if nice else 0
                bw = bar_w
                off = (si - (len(self.series) - 1) / 2.0) * (bar_w + 2)
                x = cx + off - bw / 2
                if bh > 0.5:
                    path = QPainterPath()
                    path.addRoundedRect(QRectF(x, bottom - bh, bw, bh), 3, 3)
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QColor(s['color']))
                    p.drawPath(path)
            text = str(fa(lab))
            if short:
                text = str(fa(SHORT_MONTHS.get(str(lab), str(lab)[:4])))
            p.setPen(QColor(TEXT))
            p.drawText(QRectF(cx - slot / 2, bottom + 4, slot, 20), int(Qt.AlignmentFlag.AlignCenter), text)


class LineChart(_ChartBase):
    """نمودار خطی مقایسه‌ای (مثل مقایسه‌ی درآمد و هزینه دو سال)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.labels, self.series = [], []
        self.title = ''

    def _apply(self, d):
        self.title = d.get('title', '')
        self.labels = list(d.get('labels') or [])
        self.series = [{'name': s.get('name') or '', 'values': list(s.get('values') or []), 'color': s.get('color') or '#2563eb'}
                       for s in (d.get('series') or [])]
        self.legend = [(s['name'], s['color']) for s in self.series if s['name']]

    def _draw(self, p):
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor('#ffffff'))
        self.draw_legend(p, w)
        top = self._legend_h() + 6
        bottom = h - 34
        left, right = 52, w - 14
        plot_w = right - left
        n = len(self.labels)
        if not n or bottom <= top + 10 or plot_w <= 10:
            return
        mx = max([max(s['values'], default=0) for s in self.series] + [1]) * 1.1
        scale, unit = unit_scale(mx)
        f = QFont()
        f.setPointSize(8)
        p.setFont(f)
        for i in range(5):
            yy = bottom - (bottom - top) * i / 4.0
            pen = QPen(QColor(GRID))
            pen.setStyle(Qt.PenStyle.DotLine)
            p.setPen(pen)
            p.drawLine(int(left), int(yy), int(right), int(yy))
            p.setPen(QColor(MUTED))
            lab = fa('{:,}'.format(int(round(mx * i / 4 / scale))).replace(',', '٬'))
            p.drawText(QRectF(0, yy - 9, left - 6, 18), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), lab)
        if unit:
            p.drawText(QRectF(6, top - 4, 150, 16), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), '(' + unit + ')')
        step = plot_w / max(n - 1, 1)
        for s in self.series:
            pts = []
            for i, v in enumerate(s['values'][:n]):
                x = right - step * i
                y = bottom - (bottom - top) * (v / mx if mx else 0)
                pts.append((x, y))
            if pts:
                path = QPainterPath()
                path.moveTo(pts[0][0], pts[0][1])
                for x, y in pts[1:]:
                    path.lineTo(x, y)
                p.setPen(_pen(s['color'], 2))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPath(path)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(s['color']))
                for x, y in pts:
                    p.drawEllipse(QRectF(x - 3, y - 3, 6, 6))
        p.setFont(f)
        for i, lab in enumerate(self.labels[:n]):
            x = right - step * i
            p.setPen(QColor(TEXT))
            p.drawText(QRectF(x - step / 2, bottom + 4, step, 20), int(Qt.AlignmentFlag.AlignCenter), str(fa(lab)))


class DonutChart(_ChartBase):
    """دونات وضعیت با متن مرکز و راهنمای کنار (مثل «وضعیت پروژه‌ها»)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.labels, self.values = [], []
        self.center = ''
        self.total_text = ''

    def _apply(self, d):
        self.labels = list(d.get('labels') or [])
        self.values = [float(v or 0) for v in (d.get('values') or [])]
        self.center = str(d.get('center') or '')
        self.total_text = str(d.get('total') or '')
        self.unit = str(d.get('unit') or '')
        self.legend = []

    def _draw(self, p):
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor('#ffffff'))
        total = sum(self.values)
        f2 = QFont()
        f2.setPointSize(8.5)
        p.setFont(f2)
        fm = p.fontMetrics()
        # عرضِ راهنما بر اساس متن واقعی محاسبه می‌شود تا همیشه داخل کادر جا شود (ماده ۱۹)
        # ماده ۱۶ نسخه ۷٫۸: اعداد نمودار اهالی به «نفر» (بدون خلاصه‌سازی هزار) نمایش داده می‌شود
        self.unit = str(getattr(self, 'unit', '') or '')

        def _num(v):
            if self.unit == 'نفر':
                return fa(int(v)) + ' نفر'
            return compact(v)

        # نسخه ۸٫۲ (بازخورد ۱۴) + نسخه ۸٫۴: تعداد سطرهای راهنما به ارتفاع کادر مقید می‌شود؛
        # آیتم‌های اضافه به «سایر» جمع می‌شوند تا هیچ سطری از کادر بیرون نزند.
        labels, values = list(self.labels), list(self.values)
        m0 = 12
        max_rows = max(1, int((h - 2 * m0 - 8) // 22))
        if len(labels) > max_rows:
            keep = max(1, max_rows - 1)
            rest_v = sum(values[keep:]) if len(values) > keep else 0
            labels = labels[:keep] + ['سایر']
            values = values[:keep] + [rest_v]
        legend_items = [str('%s · %s' % (fa(lab), _num(values[i] if i < len(values) else 0)))
                        for i, lab in enumerate(labels)]
        legend_w = max([fm.horizontalAdvance(t) for t in legend_items] + [0]) + 30 if values else 0
        legend_w = min(legend_w, max(w * 0.55, 110), max(w - 70, 80))
        n = len(labels)
        if total > 0:
            # دونات سمت چپ، راهنما سمت راست؛ هر دو کاملاً داخل کادر با حاشیه‌ی امن ۱۲ پیکسل
            m = 12
            avail_h = h - 2 * m
            avail_w = w - legend_w - 3 * m
            if avail_h < 10 or avail_w < 10:
                avail_h, avail_w = max(10, avail_h), max(10, avail_w)
            R = max(12.0, min(avail_h, avail_w) / 2.0)
            if R * 2 > avail_h:
                R = avail_h / 2.0
            cx = m + R
            cy = h / 2.0
            r = R * 0.58
            rect = QRectF(cx - R, cy - R, R * 2, R * 2)
            ang = 90 * 16
            span_all = 360 * 16
            for i, v in enumerate(values):
                span = int(span_all * (v / total))
                color = QColor(PALETTE_[i % len(PALETTE_)])
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(color)
                p.drawPie(rect, ang, -span)
                ang -= span
            # سوراخ وسط
            p.setBrush(QColor('#ffffff'))
            p.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))
            # متن مرکز: اندازه‌ی قلم طوری انتخاب می‌شود که متن همیشه داخل سوراخ دونات بماند (نسخه ۸٫۴)
            center_txt = str(self.center or '')
            f = QFont()
            f.setPointSize(13 if R < 70 else 15)
            f.setBold(True)
            p.setFont(f)
            if center_txt:
                fmc = p.fontMetrics()
                while f.pointSize() > 7 and fmc.horizontalAdvance(center_txt) > r * 2 * 0.92:
                    f.setPointSize(f.pointSize() - 1)
                    p.setFont(f)
                    fmc = p.fontMetrics()
            p.setPen(QColor(TEXT))
            p.drawText(rect, int(Qt.AlignmentFlag.AlignCenter), center_txt)
            # راهنمای سمت راست: مربع رنگ + برچسب و مقدار (مبلغ‌ها به شکل خوانا) — متن کوتاه‌شده در کادر باریک
            p.setFont(f2)
            y = cy - n * 11 + 11
            y = max(m + 11, min(y, h - n * 22 - m + 11))
            x_color = w - 24
            x_text = x_color - 12 - legend_w
            for i, lab in enumerate(labels):
                v = values[i]
                p.setBrush(QColor(PALETTE_[i % len(PALETTE_)]))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawRoundedRect(QRectF(x_color, y - 5, 12, 12), 3, 3)
                text = legend_items[i]
                while fm.horizontalAdvance(text) > legend_w - 4 and len(text) > 6:
                    text = text[:-2] + '…'
                p.setPen(QColor(TEXT))
                p.drawText(QRectF(x_text, y - 10, legend_w, 20),
                           int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), text)
                y += 22
        else:
            p.setPen(QColor(MUTED))
            p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter), 'داده‌ای ثبت نشده است')


PALETTE_ = ['#2563eb', '#f59e0b', '#10b981', '#8b5cf6', '#14b8a6', '#eab308', '#ef4444', '#1d4ed8', '#ec4899', '#0ea5e9']


class HBarChart(_ChartBase):
    """نوارهای افقی پیشرفت (پروژه‌ها)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.items = []

    def _apply(self, d):
        self.items = [{'label': it.get('label') or '—', 'value': float(it.get('value') or 0)} for it in (d.get('items') or [])]
        self.legend = []

    def _draw(self, p):
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor('#ffffff'))
        n = max(len(self.items), 1)
        row_h = min(30, (h - 16) / n)
        # نسخه ۸٫۲ (بازخورد ۱۸): عرض برچسب به عرض کادر مقید می‌شود تا نمودار از کادر بیرون نزند
        lab_w = max(60, min(200, w * 0.35))
        f = QFont()
        f.setPointSize(9)
        p.setFont(f)
        y = 10
        for it in self.items[:int((h - 10) / row_h)] if row_h else []:
            lab = str(it['label'])
            v = max(0.0, min(100.0, it['value']))
            p.setPen(QColor(TEXT))
            p.drawText(QRectF(w - lab_w - 10, y, lab_w, row_h), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), fa(lab))
            bar_x, bar_w = 44, max(10, w - lab_w - 10 - 44 - 56)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor('#e5eef9'))
            p.drawRoundedRect(QRectF(bar_x, y + row_h / 2 - 7, bar_w, 14), 7, 7)
            color = QColor('#10b981') if v >= 90 else QColor('#2563eb') if v >= 25 else QColor('#f59e0b')
            p.setBrush(color)
            if v > 0:
                p.drawRoundedRect(QRectF(bar_x + bar_w * (1 - v / 100.0), y + row_h / 2 - 7, bar_w * v / 100.0, 14), 7, 7)
            p.setPen(QColor(TEXT))
            p.drawText(QRectF(4, y, 36, row_h), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), fa(round(v)) + '٪')
            y += row_h
        if not self.items:
            p.setPen(QColor(MUTED))
            p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter), 'پروژه‌ای ثبت نشده است')


class ChartCard(QWidget):
    """کارت سفید با عنوان و آیکون که یک نمودار را نگه می‌دارد؛ سازگار با kind های chartdata."""

    def __init__(self, title='', icon_name=None, parent=None):
        super().__init__(parent)
        self.setObjectName('card')
        self.title, self.icon_name = title, icon_name
        self.chart = None
        self._kind = None
        self._body_lay = None

    def _clear_body(self):
        """پاک‌سازی محتوای کارت (الگوی range تا در آزمون دود هم امن باشد)."""
        lay = self.layout()
        if lay is None:
            return
        for _ in range(lay.count()):
            it = lay.takeAt(0)
            w = it.widget() if it is not None else None
            if w is not None:
                w.setParent(None)
                w.deleteLater()

    def set_data(self, d):
        """ساخت/به‌روزرسانی نمودار داخلی بر اساس نوع داده.
        ماده ۶ اصلاحات ۸٫۰: علت «نمودار تحلیلی درست کار نمی‌کرد» همین‌جا بود — با تغییر نوع نمودار
        یک QVBoxLayout تازه روی ویجتی که از قبل layout داشت ساخته می‌شد؛ Qt چیدمان تازه را نادیده
        می‌گرفت و نمودار جدید هرگز نمایش داده نمی‌شد. حالا چیدمان موجود استفاده‌ی مجدد می‌شود."""
        kind = d.get('kind', 'bar')
        if self.chart is None or kind != self._kind:
            self._clear_body()
            self._kind = kind
            self.chart = self._build(d, kind)
            return
        self.chart.set_data(d)

    def _build(self, d, kind):
        from .icons import icon as svg_icon
        from .qt import QHBoxLayout, QLabel, QVBoxLayout
        from .theme import PRIMARY
        # ماده ۶ اصلاحات ۸٫۰: چیدمان موجود (در ساخت دوم و بعدتر) دوباره استفاده می‌شود
        lay = self.layout()
        if lay is None:
            lay = QVBoxLayout(self)
            lay.setContentsMargins(10, 8, 10, 10)
        head = QHBoxLayout()
        ic = svg_icon(self.icon_name or 'list', PRIMARY)
        if ic is not None:
            lab = QLabel()
            lab.setPixmap(ic.pixmap(18, 18))
            head.addWidget(lab)
        t = QLabel(d.get('title') or self.title)
        t.setObjectName('sectionTitle')
        head.addWidget(t)
        head.addStretch(1)
        lay.addLayout(head)
        cls = {'bar': BarChart, 'line': LineChart, 'donut': DonutChart, 'hbar': HBarChart}.get(kind, BarChart)
        chart = cls()
        chart.setMinimumHeight(200)
        lay.addWidget(chart, 1)
        chart.set_data(d)
        return chart

    def minimumSizeHint(self):
        from .qt import QSize
        return QSize(240, 240)
