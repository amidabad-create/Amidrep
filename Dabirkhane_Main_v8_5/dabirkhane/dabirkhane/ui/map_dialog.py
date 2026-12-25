"""مدیریت نقشه پایه، کالیبراسیون و دو نوع کروکی پرونده."""
import json
import os
import tempfile

from ..backends import files
from ..domain.mapgeo import fit_affine, inverse_affine, calibration_error
from .helpers import button, fit_dialog, hint, pick_open, save_bytes, warn
from .qt import (QAbstractItemView,QDialog, QFrame, QFont, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QScrollArea, QTableWidget,
                 QTableWidgetItem, QHeaderView, QGraphicsView, QGraphicsScene,
                 QGraphicsPixmapItem, QGraphicsPolygonItem, QGraphicsEllipseItem,
                 QGraphicsTextItem, QGraphicsItem, QGraphicsPathItem, QPainterPath, QPen, QBrush, QColor, QPolygonF, QPointF, QRectF,
                 QPixmap, QImage, QPainter, QBuffer, QIODevice, QFileDialog, QInputDialog, Qt, QWidget)


class MapCanvas(QGraphicsView):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.scene_map = QGraphicsScene(self)
        self.setScene(self.scene_map)
        self.setMinimumHeight(390)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self._has_fitted = False
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.pixmap_item = None
        self.vector_data = None
        self.vector_items = []
        self.capture = None
        self.points = []
        self.polygons = []
        self.labels = []
        self._tags = []
        self.on_click = None

    @property
    def has_map(self):
        return self.pixmap_item is not None or self.vector_data is not None

    def set_map(self, path):
        self.scene_map.clear()
        self.pixmap_item = None
        self.vector_data = None
        self.vector_items = []
        pm = QPixmap(path)
        if pm.isNull():
            return False
        self.pixmap_item = self.scene_map.addPixmap(pm)
        self.scene_map.setSceneRect(self.pixmap_item.boundingRect())
        self.fitInView(self.scene_map.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
        self._has_fitted = True
        self.points, self.polygons, self.labels = [], [], []
        self._tags = []
        return True

    def set_vector_map(self, path):
        from ..domain.vector_map import load_vector
        data = load_vector(path)
        self.scene_map.clear()
        self.pixmap_item = None
        self.vector_items = []
        self.vector_data = data
        for group in data.get('groups', []):
            path_obj = QPainterPath()
            for item in group.get('paths', []):
                pts = item.get('p') or []
                if len(pts) < 2:
                    continue
                path_obj.moveTo(float(pts[0][0]), float(pts[0][1]))
                for x, y in pts[1:]:
                    path_obj.lineTo(float(x), float(y))
                if item.get('c'):
                    path_obj.closeSubpath()
            if not path_obj.isEmpty():
                pen = QPen(QColor(group.get('color') or '#555555'))
                pen.setWidthF(0.65)
                pen.setCosmetic(True)
                item = QGraphicsPathItem(path_obj)
                item.setPen(pen)
                item.setBrush(QBrush(Qt.BrushStyle.NoBrush))
                self.scene_map.addItem(item)
                self.vector_items.append(item)
        # نوشته‌ها در مقیاس واقعی نقشه قرار می‌گیرند و با بزرگ‌نمایی خوانا می‌شوند.
        for t in data.get('texts', []):
            item = self.scene_map.addText(str(t.get('t') or ''))
            font = item.font()
            font.setPointSizeF( max(4.0, min(12.0, float(t.get('h') or 1.5) * 2.0)) )
            item.setFont(font)
            item.setDefaultTextColor(QColor(t.get('color') or '#333333'))
            item.setPos(float(t.get('x', 0)), float(t.get('y', 0)))
            # متن از نظر ظاهری وارونه نشود؛ مختصات هندسه با Y معکوس ذخیره شده‌اند.
            self.vector_items.append(item)
        b = data.get('bounds') or [0, 0, 1, 1]
        x0, y0, x1, y1 = map(float, b)
        rect = QRectF(x0, -y1, max(1.0, x1-x0), max(1.0, y1-y0))
        self.scene_map.setSceneRect(rect)
        self.fitInView(rect, Qt.AspectRatioMode.KeepAspectRatio)
        self._has_fitted = True
        self.points, self.polygons, self.labels = [], [], []
        self._tags = []
        return True

    def render_crop(self, points, out_width=1800):
        if len(points) < 3:
            raise ValueError('برای برش کروکی حداقل سه نقطه لازم است.')
        xs = [float(p[0]) for p in points]; ys = [float(p[1]) for p in points]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
        w, h = max(x1-x0, 1.0), max(y1-y0, 1.0)
        margin = max(w, h) * 0.55
        source = QRectF(x0-margin, y0-margin, w+2*margin, h+2*margin)
        ratio = source.height() / max(source.width(), 1e-9)
        out_h = max(900, min(2600, int(out_width*ratio)))
        image = QImage(out_width, out_h, QImage.Format.Format_RGB32)
        if image.isNull():
            raise ValueError('ساخت تصویر کروکی ممکن نشد.')
        image.fill(QColor('white'))
        painter = QPainter(image)
        if not painter.isActive():
            raise ValueError('شروع رندر کروکی ممکن نشد.')
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            self.scene_map.render(painter, QRectF(0, 0, out_width, out_h), source)
            # مرز ملک روی نقشه با خط پررنگ نمایش داده می‌شود.
            sx = out_width / source.width(); sy = out_h / source.height()
            poly = QPolygonF([QPointF((x-source.x())*sx, (y-source.y())*sy) for x,y in points[:4]])
            painter.setPen(QPen(QColor('#d32f2f'), max(3, out_width/500)))
            painter.setBrush(QBrush(QColor(255, 210, 0, 35)))
            painter.drawPolygon(poly)
            painter.setPen(QPen(QColor('#d32f2f'), max(4, out_width/350)))
            painter.setBrush(QBrush(QColor('#d32f2f')))
            for i, pt in enumerate(points[:4]):
                q = QPointF((pt[0]-source.x())*sx, (pt[1]-source.y())*sy)
                painter.drawEllipse(q, max(5,out_width/180), max(5,out_width/180))
                painter.drawText(q + QPointF(12,-12), str(i+1))
            if len(points) > 4:
                q = QPointF((points[4][0]-source.x())*sx, (points[4][1]-source.y())*sy)
                painter.setBrush(QBrush(QColor('#1565c0'))); painter.setPen(QPen(QColor('#1565c0'), 3))
                painter.drawEllipse(q, max(7,out_width/150), max(7,out_width/150))
                painter.drawText(q + QPointF(12,-12), 'موقعیت ملک')
            painter.setPen(QPen(QColor('#111111'), max(3, out_width/500)))
            painter.drawText(QRectF(out_width-190, 25, 165, 45), Qt.AlignmentFlag.AlignRight, 'شمال  ↑')
        finally:
            painter.end()
        return image

    def resizeEvent(self, event):
        super().resizeEvent(event)
        # با تغییر اندازه پنجره، بزرگ‌نمایی کاربر را به حالت اولیه برنگردان.
        if self.has_map and not self._has_fitted:
            self.fitInView(self.scene_map.sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)
            self._has_fitted = True
        self._refit_tags()

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        if not delta:
            event.ignore()
            return
        factor = 1.25 if delta > 0 else 0.8
        current = self.transform().m11()
        # ماده ۱۱ اصلاحات ۸٫۰: بزرگ‌نمایی حداکثر از ۱۲ به ۵۰ برابر رسید (بازبینی ریز نقاط و پلاک‌ها)
        if (factor > 1 and current < 50) or (factor < 1 and current > 0.05):
            self.scale(factor, factor)
            self._refit_tags()
        event.accept()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.has_map:
            p = self.mapToScene(event.position().toPoint())
            if self.scene_map.sceneRect().contains(p) and self.on_click:
                self.on_click(p.x(), p.y())
        super().mousePressEvent(event)

    def draw_polygon(self, coords, color='#d32f2f', labels=None):
        if len(coords) < 3:
            return
        poly = QPolygonF([QPointF(float(x), float(y)) for x, y in coords])
        # ماده ۷: ضخامت خط و قطر نقاط با بزرگ‌نمایی ثابت می‌ماند (قلم cosmetic + آیتم‌های بدون تبدیل)
        pen = QPen(QColor(color), 3)
        pen.setCosmetic(True)
        item = self.scene_map.addPolygon(poly, pen, QBrush(QColor(255, 210, 0, 45)))
        self.polygons.append(item)
        for i, (x, y) in enumerate(coords):
            # ماده ۱۰ اصلاحات ۸٫۰: نقاط روی نقشه بزرگ‌تر (۱۴ پیکسل با حاشیه‌ی سفید)
            dot = self.scene_map.addEllipse(x - 7, y - 7, 14, 14, QPen(QColor('#ffffff'), 2), QBrush(QColor(color)))
            dot.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations, True)
            dot.setZValue(5)
            self.labels.append(dot)
            if labels and i < len(labels):
                t = self.scene_map.addText(str(labels[i]))
                t.setDefaultTextColor(QColor(color))
                t.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
                t.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations, True)
                self._tag(t, x, y, 12, -14)

    def draw_point(self, x, y, label):
        dot = self.scene_map.addEllipse(x - 8, y - 8, 16, 16, QPen(QColor('#ffffff'), 2), QBrush(QColor('#1565c0')))
        dot.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations, True)
        dot.setZValue(5)
        t = self.scene_map.addText(label)
        t.setDefaultTextColor(QColor('#111111'))
        t.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        t.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations, True)
        self._tag(t, x, y, 12, -14)

    def _tag(self, item, ax, ay, dx, dy):
        """ثبت برچسب با لنگر (ax, ay) و آفستِ ثابتِ صفحه (dx, dy) — ماده ۱۰ اصلاحات ۸٫۰:
        شماره‌ها همیشه نزدیک نقطه می‌مانند و با بزرگ‌نمایی از آن دور نمی‌شوند
        (قبلاً آفست در مختصات صحنه بود و با زوم دور می‌شد)."""
        item.setZValue(6)
        self._tags.append((item, ax, ay, dx, dy))
        self._refit_tags()

    def _refit_tags(self):
        """بازچینش برچسب‌ها با بزرگ‌نمایی فعلی تا فاصله‌یشان از نقطه در صفحه ثابت بماند."""
        try:
            z = float(self.transform().m11()) or 1.0
        except Exception:
            return
        for item, ax, ay, dx, dy in getattr(self, '_tags', []):
            item.setPos(ax + dx / z, ay + dy / z)

    def _render_map_image(self, max_pixels=8_000_000):
        """نقشه را با اندازه امن رندر می‌کند؛ از ساخت QImage بسیار بزرگ جلوگیری می‌شود."""
        rect = self.scene_map.itemsBoundingRect().adjusted(-20, -20, 20, 20)
        sw, sh = max(float(rect.width()), 1.0), max(float(rect.height()), 1.0)
        scale = min(1.0, (max_pixels / (sw * sh)) ** 0.5, 4000.0 / max(sw, sh))
        width, height = max(1, int(round(sw * scale))), max(1, int(round(sh * scale)))
        image = QImage(width, height, QImage.Format.Format_RGB32)
        if image.isNull():
            raise ValueError('ساخت تصویر کروکی ممکن نشد؛ اندازه نقشه بیش از حد بزرگ است.')
        image.fill(QColor('white'))
        painter = QPainter()
        if not painter.begin(image):
            raise ValueError('آغاز رندر تصویر کروکی ممکن نشد.')
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
            self.scene_map.render(painter, target=QRectF(0, 0, width, height), source=rect)
        finally:
            if painter.isActive():
                painter.end()
        return image

    def jpeg_bytes(self):
        # زیر سقف ۱۲ مگابایت سرویس ذخیره تصویر باقی می‌مانیم؛ کیفیت در صورت نیاز تدریجی کم می‌شود.
        for pixels, quality in ((8_000_000, 84), (7_000_000, 80), (5_500_000, 76), (4_000_000, 72)):
            image = self._render_map_image(pixels)
            buffer = QBuffer()
            if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
                raise ValueError('ساخت بافر تصویر کروکی ممکن نشد.')
            if not image.save(buffer, 'JPG', quality):
                raise ValueError('تبدیل کروکی به JPEG ناموفق بود.')
            data = bytes(buffer.data())
            buffer.close()
            if data[:2] == b'\xff\xd8' and len(data) < 10 * 1024 * 1024:
                return data
        raise ValueError('حجم تصویر کروکی پس از فشرده‌سازی همچنان زیاد است؛ نقشه را کوچک‌تر کنید.')

    def export_png(self, path):
        image = self._render_map_image(10_000_000)
        return image.save(path, 'PNG')


class MapDialog(QDialog):
    def __init__(self, ctx, permit=None, parent=None, mode='both', pick=False):
        super().__init__(parent)
        self.pick = pick      # فقط انتخاب چهار گوشه برای گرفتن مختصات (مثلاً بانک املاک)، بدون ذخیره‌ی کروکی
        self.ctx, self.permit = ctx, (permit if permit is not None else {})
        self.settings_mode = permit is None
        self.mode = mode
        self.cfg = ctx.repo.db.setdefault('cfg', {})
        self.approx = []
        self.exact = []
        self.model = None
        self.setWindowTitle('انتخاب ملک از روی نقشه' if pick else 'نقشه و کروکی ملک')
        fit_dialog(self, 1050, 760)
        # همه‌ی پنجره‌های بلند قابل اسکرول باشند (مخصوصاً تنظیم نقشه پایه روی نمایشگرهای کوچک)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll, 1)
        root = QVBoxLayout(content)
        root.setContentsMargins(10, 8, 10, 10)
        root.addWidget(hint(('نقشه پایه و نقاط کنترل را در سیستم مختصات نقشه وارد کنید. سیستم مختصات پاسخ بنیاد را جداگانه تعیین کنید؛ اگر یکسان‌اند، کد یکسان بنویسید. در صورت تفاوت، تبدیل خودکار انجام می‌شود.' if self.settings_mode else 'برای کروکی استعلام، دقیقاً چهار گوشه تقریبی را روی نقشه انتخاب کنید. برای کروکی پروانه، مختصات X/Y از فیلدهای همین پرونده خوانده می‌شوند و دوباره وارد نمی‌شوند.')))
        self.canvas = MapCanvas()
        root.addWidget(self.canvas, 1)
        self.status = QLabel('')
        root.addWidget(self.status)
        self.crs_edit = QLineEdit(self.cfg.get('map_crs') or '')
        self.crs_edit.setPlaceholderText('سیستم مختصات نقشه پایه؛ مثلاً EPSG:32638')
        self.foundation_crs_edit = QLineEdit(self.cfg.get('foundation_crs') or '')
        self.foundation_crs_edit.setPlaceholderText('سیستم مختصات پاسخ بنیاد؛ کد EPSG یا تعریف CRS')
        if self.settings_mode:
            crs_row = QHBoxLayout()
            crs_row.addWidget(QLabel('سیستم مختصات X/Y:'))
            crs_row.addWidget(self.crs_edit, 1)
            root.addLayout(crs_row)
            fcrs_row = QHBoxLayout()
            fcrs_row.addWidget(QLabel('سیستم مختصات پاسخ بنیاد:'))
            fcrs_row.addWidget(self.foundation_crs_edit, 1)
            root.addLayout(fcrs_row)
            tabs = QHBoxLayout()
            tabs.addWidget(button('ورود نقشه DWG / DXF', 'secondary', self.load_base))
            tabs.addWidget(button('افزودن نقطه کنترل', 'secondary', self.add_control))
            tabs.addWidget(button('بررسی و ذخیره کالیبراسیون', 'secondary', self.check_calibration))
            tabs.addStretch(1)
            root.addLayout(tabs)
            # فهرست نقاط کنترل: دیدن، ویرایش مختصات و حذف بعد از ثبت
            root.addWidget(QLabel('نقاط کنترل ثبت‌شده (دوبار کلیک: ویرایش مختصات):'))
            self.pts_table = QTableWidget(0, 6)
            self.pts_table.setHorizontalHeaderLabels(['#', 'X', 'Y', 'px', 'py', 'خطا'])
            self.pts_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
            self.pts_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            self.pts_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            self.pts_table.setMinimumHeight(280)
            self.pts_table.cellDoubleClicked.connect(lambda r, c: self.edit_control(r))
            root.addWidget(self.pts_table)
            prow = QHBoxLayout()
            prow.addWidget(button('ویرایش مختصات', 'secondary', lambda: self.edit_control(self.pts_table.currentRow())))
            prow.addWidget(button('جابجایی روی نقشه', 'secondary', lambda: self.move_control(self.pts_table.currentRow())))
            prow.addWidget(button('حذف نقطه', 'danger', lambda: self.delete_control(self.pts_table.currentRow())))
            prow.addStretch(1)
            root.addLayout(prow)
        else:
            row = QHBoxLayout()
            if mode in ('both', 'approx'):
                row.addWidget(button('شروع ترسیم محدوده تقریبی', 'secondary', self.start_approx))
                row.addWidget(button('پایان ترسیم', 'secondary', self.finish_approx))
            if mode in ('both', 'exact'):
                row.addWidget(button('نمایش کروکی دقیق از مختصات پرونده', 'secondary', self.show_exact_from_form))
            row.addWidget(button('پاک‌کردن نمایش', 'secondary', self.clear_overlay))
            row.addWidget(button('جابجایی نوشته‌ها', 'secondary', self.toggle_label_move))
            root.addLayout(row)
        row2 = QHBoxLayout()
        if not self.settings_mode and not self.pick:
            row2.addWidget(button('خروجی تصویر کروکی', on_click=self.export))
            row2.addWidget(button('ذخیره در پرونده', on_click=self.save_case))
        row2.addStretch(1)
        row2.addWidget(button('ذخیره تنظیمات' if self.settings_mode else 'بستن', on_click=self.save_settings if self.settings_mode else self.accept))
        if self.settings_mode:
            row2.addWidget(button('بستن', 'secondary', self.accept))
        root.addLayout(row2)
        self._load_saved()
        if self.settings_mode:
            self.refresh_points()

    # ---------------------------------------------------------------- فهرست نقاط کنترل
    def refresh_points(self):
        pts = self.cfg.get('map_control_points') or []
        errs = {}
        if self.model and len(pts) >= 3 and all('x' in p and 'y' in p for p in pts):
            from ..domain.mapgeo import apply_affine
            for i, p in enumerate(pts):
                dx = apply_affine(self.model, p['px'], p['py'], 'x') - float(p['x'])
                dy = apply_affine(self.model, p['px'], p['py'], 'y') - float(p['y'])
                errs[i] = (dx * dx + dy * dy) ** 0.5
        self.pts_table.setRowCount(len(pts))
        for i, p in enumerate(pts):
            vals = ['%d' % (i + 1), '%.3f' % float(p.get('x', p.get('lon', 0))), '%.3f' % float(p.get('y', p.get('lat', 0))),
                    '%.0f' % p['px'], '%.0f' % p['py'], ('%.2f' % errs[i]) if i in errs else '—']
            for j, v in enumerate(vals):
                self.pts_table.setItem(i, j, QTableWidgetItem(v))

    def _points(self, row):
        pts = self.cfg.get('map_control_points') or []
        if row is None or row < 0 or row >= len(pts):
            warn(self, 'ابتدا یک نقطه را از فهرست انتخاب کنید.')
            return None
        return pts

    def _after_points_change(self, msg):
        self.cfg.pop('map_affine', None)
        self._fit_model()          # با کمتر از سه نقطه مدل پاک می‌شود
        self._redraw()
        self.refresh_points()
        self.ctx.repo.save()
        self.status.setText(msg)

    def edit_control(self, row):
        pts = self._points(row)
        if pts is None:
            return
        p = pts[row]
        xv, ok1 = QInputDialog.getDouble(self, 'مختصات X', 'مقدار X نقطه %d:' % (row + 1), float(p.get('x', 0)), -1e12, 1e12, 3)
        if not ok1:
            return
        yv, ok2 = QInputDialog.getDouble(self, 'مختصات Y', 'مقدار Y نقطه %d:' % (row + 1), float(p.get('y', 0)), -1e12, 1e12, 3)
        if not ok2:
            return
        p['x'], p['y'] = xv, yv
        p.pop('lon', None)
        p.pop('lat', None)
        self._after_points_change('مختصات نقطه %d ویرایش شد؛ «بررسی و ذخیره کالیبراسیون» را بزنید.' % (row + 1))

    def delete_control(self, row):
        pts = self._points(row)
        if pts is None:
            return
        pts.pop(row)
        self._after_points_change('نقطه حذف شد؛ %d نقطه باقی مانده است (حداقل سه نقطه لازم است).' % len(pts))

    def move_control(self, row):
        pts = self._points(row)
        if pts is None:
            return
        self.canvas.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.status.setText('روی محل درست نقطه %d در نقشه کلیک کنید.' % (row + 1))

        def clicked(x, y):
            pts[row]['px'], pts[row]['py'] = x, y
            self.canvas.on_click = None
            self.canvas.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
            self._after_points_change('محل نقطه %d روی نقشه اصلاح شد.' % (row + 1))
        self.canvas.on_click = clicked

    def _load_saved(self):
        iid = self.cfg.get('map_image_id')
        vid = self.cfg.get('map_vector_attachment_id')
        # نقشه آماده عمیدآباد همراه بسته نصب است؛ فقط یک‌بار در مخزن مشترک سرور ثبت می‌شود.
        if not vid and self.settings_mode:
            from ..config import BASE
            bundled = os.path.join(BASE, 'dabirkhane', 'data', 'maps', 'amidabad_vector.json')
            if os.path.isfile(bundled):
                try:
                    with open(bundled, 'rb') as f:
                        saved = files.save_attachment(f.read(), 'amidabad-vector-map.json')
                    vid = saved['id']
                    self.cfg['map_vector_attachment_id'] = vid
                    self.cfg.pop('map_image_id', None)
                    self.cfg['map_vector_source'] = 'amid2.dxf'
                    self.cfg['map_vector_stats'] = {'source_entities': 5531, 'rendered_paths': 4236, 'texts': 311, 'layers': 61}
                    self.cfg['map_units'] = 'meter'
                    self.ctx.repo.save()
                    if iid:
                        files.delete_image(iid)
                    iid = None
                except Exception as exc:
                    self.status.setText('ثبت نقشه آماده روی مخزن انجام نشد: %s' % exc)
        if vid:
            path = files.attachment_path(vid)
            if path:
                self.canvas.set_vector_map(path)
            else:
                self.status.setText('فایل نقشه برداری در مخزن پیدا نشد؛ نقشه را دوباره از تنظیمات وارد کنید.')
        elif iid:
            self.canvas.set_map(files.image_path(iid))
        elif not self.settings_mode:
            self.status.setText('نقشه پایه هنوز در تنظیمات بارگذاری نشده است؛ از مسئول برنامه بخواهید آن را در تنظیمات آماده کند.')
        saved_map = self.permit.get('map') or {}
        same_base = (str(saved_map.get('base_image_id') or '') == str(iid or '') and
                     str(saved_map.get('base_vector_id') or '') == str(vid or ''))
        self.approx = list(saved_map.get('approx') or []) if same_base else []
        self.exact = list(saved_map.get('exact') or [])
        if not same_base:
            for point in self.exact:
                point.pop('px', None)
                point.pop('py', None)
        self._fit_model()
        self._redraw()

    def save_settings(self):
        self.cfg['map_crs'] = self.crs_edit.text().strip()
        self.cfg['foundation_crs'] = self.foundation_crs_edit.text().strip()
        self.ctx.repo.save()
        self.status.setText('تنظیمات نقشه پایه ذخیره شد.')

    def load_base(self):
        path, _ = QFileDialog.getOpenFileName(self, 'انتخاب نقشه پایه روستا', '', 'نقشه CAD و تصویر (*.dwg *.dxf *.jpg *.jpeg *.png *.bmp *.webp);;DWG (*.dwg);;DXF (*.dxf);;تصویر (*.jpg *.jpeg *.png *.bmp *.webp)')
        if not path:
            return
        temp_dxf = None
        temp_json = None
        try:
            if path.lower().endswith(('.jpg', '.jpeg', '.png', '.bmp', '.webp')):
                from .helpers import image_file_to_jpeg
                res = files.save_image(image_file_to_jpeg(path, 4500, 88))
                old_vector = self.cfg.get('map_vector_attachment_id')
                old_image = self.cfg.get('map_image_id')
                self.cfg['map_image_id'] = res['id']
                self.cfg.pop('map_vector_attachment_id', None)
                self.cfg.pop('map_vector_source', None)
                self.cfg.pop('map_vector_stats', None)
                self.cfg.setdefault('map_control_points', [])
                self.cfg['map_control_points'] = []
                self.cfg.pop('map_affine', None)
                self.model = None; self.approx = []
                for point in self.exact:
                    point.pop('px', None); point.pop('py', None)
                self.ctx.repo.save()
                self.canvas.set_map(files.image_path(res['id']))
                if old_vector and old_vector != res['id']:
                    files.delete_attachment(old_vector)
                if old_image and old_image != res['id']:
                    files.delete_image(old_image)
                self.status.setText('تصویر نقشه پایه ذخیره شد؛ برای استفاده از مختصات واقعی، نقاط کنترل را دوباره ثبت کنید.')
                return
            from ..domain.vector_map import dwg_to_dxf, convert_dxf, find_oda_converter
            source = path
            if path.lower().endswith('.dwg'):
                converter = find_oda_converter(self.cfg.get('oda_converter_path') or '')
                if not converter:
                    converter, _ = QFileDialog.getOpenFileName(self, 'انتخاب ODAFileConverter.exe', '', 'ODA File Converter (ODAFileConverter.exe)')
                    if not converter:
                        raise ValueError('برای تبدیل DWG، مسیر ODA File Converter لازم است. می‌توانید فایل را به DXF تبدیل و دوباره انتخاب کنید.')
                    self.cfg['oda_converter_path'] = converter
                temp_dxf = dwg_to_dxf(path, converter)
                source = temp_dxf
            fd, temp_json = tempfile.mkstemp(suffix='.json', prefix='dabir_vector_')
            os.close(fd)
            data = convert_dxf(source, temp_json)
            with open(temp_json, 'rb') as f:
                saved = files.save_attachment(f.read(), 'amidabad-vector-map.json')
            old_vector = self.cfg.get('map_vector_attachment_id')
            old_image = self.cfg.get('map_image_id')
            self.cfg['map_vector_attachment_id'] = saved['id']
            self.cfg['map_vector_source'] = os.path.basename(path)
            self.cfg['map_vector_stats'] = data.get('stats') or {}
            self.cfg['map_units'] = 'meter'
            self.cfg.pop('map_image_id', None)
            self.cfg.setdefault('map_control_points', [])
            self.cfg['map_control_points'] = []
            self.cfg.pop('map_affine', None)
            self.model = None
            self.approx = []
            for point in self.exact:
                point.pop('px', None); point.pop('py', None)
            self.ctx.repo.save()
            self.canvas.set_vector_map(files.attachment_path(saved['id']))
            if old_vector and old_vector != saved['id']:
                files.delete_attachment(old_vector)
            if old_image:
                files.delete_image(old_image)
            st = data.get('stats') or {}
            self.status.setText('نقشه برداری وارد شد: %s عارضه، %s لایه و %s نوشته. واحد مختصات: متر. اکنون نقاط کنترل را ثبت کنید.' % (st.get('rendered_paths', 0), st.get('layers', 0), st.get('texts', 0)))
            if int(data.get('dxf_insunits') or 0) == 1:
                self.status.setText(self.status.text() + ' توجه: واحد داخلی DXF اینچ است؛ طبق تأیید شما مختصات نقشه متر تفسیر شده و هیچ ضریب مقیاسی اعمال نشده است.')
        except Exception as e:
            warn(self, 'ورود نقشه انجام نشد: %s' % e)
        finally:
            for p in (temp_dxf, temp_json):
                if p and os.path.exists(p):
                    try: os.remove(p)
                    except OSError: pass

    def add_control(self):
        if not self.canvas.has_map:
            warn(self, 'ابتدا تصویر پایه را بارگذاری کنید.')
            return
        old_points = self.cfg.get('map_control_points') or []
        if old_points and not all('x' in p and 'y' in p for p in old_points):
            self.cfg['map_control_points'] = []
            self.cfg.pop('map_affine', None)
            self.model = None
            self._redraw()
            self.status.setText('نقاط کنترل قدیمی با مختصات جغرافیایی بودند؛ برای کالیبراسیون X/Y از ابتدا ثبت می‌شوند.')
        self.canvas.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.status.setText('روی محل یک نقطه مشخص و قابل تشخیص در نقشه کلیک کنید.')
        def clicked(x, y):
            xv, ok1 = QInputDialog.getDouble(self, 'مختصات X', 'مقدار X نقطه کنترل:', decimals=3)
            if not ok1:
                return
            yv, ok2 = QInputDialog.getDouble(self, 'مختصات Y', 'مقدار Y نقطه کنترل:', decimals=3)
            if not ok2:
                return
            pts = self.cfg.setdefault('map_control_points', [])
            pts.append({'px': x, 'py': y, 'x': xv, 'y': yv})
            self.canvas.draw_point(x, y, 'کنترل %d' % len(pts))
            self.ctx.repo.save()
            self.refresh_points()
            self.canvas.on_click = None
            self.canvas.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
            self.status.setText('نقطه کنترل ثبت شد؛ برای کالیبراسیون حداقل سه نقطه غیرهم‌خط لازم است.')
        self.canvas.on_click = clicked

    def _fit_model(self):
        pts = self.cfg.get('map_control_points') or []
        self.model = None
        if len(pts) >= 3:
            try:
                # سازگاری با تنظیمات قدیمی lon/lat؛ نقاط جدید با X/Y ذخیره می‌شوند.
                keys = ('x', 'y') if all('x' in p and 'y' in p for p in pts) else ('lon', 'lat')
                self.coord_keys = keys
                self.model = fit_affine(pts, target_keys=keys)
                self.cfg['map_affine'] = self.model
                for point in self.exact:
                    if point.get('x') is not None and point.get('y') is not None and keys == ('x', 'y'):
                        from ..domain.mapgeo import transform_xy
                        mx, my = transform_xy(point['x'], point['y'], self.cfg.get('foundation_crs'), self.cfg.get('map_crs'))
                        point['map_x'], point['map_y'] = mx, my
                        point['px'], point['py'] = inverse_affine(self.model, mx, my, target_keys=keys)
                    elif point.get('lon') is not None and point.get('lat') is not None and keys == ('lon', 'lat'):
                        point['px'], point['py'] = inverse_affine(self.model, point['lon'], point['lat'])
            except Exception:
                self.model = None
                self.cfg.pop('map_affine', None)

    def check_calibration(self):
        self._fit_model()
        pts = self.cfg.get('map_control_points') or []
        if len(pts) < 3 or not self.model:
            warn(self, 'کالیبراسیون ممکن نیست. سه نقطه کنترل غیرهم‌خط یا بیشتر ثبت کنید.')
            return
        if not self.crs_edit.text().strip() or not self.foundation_crs_edit.text().strip():
            warn(self, 'سیستم مختصات نقشه پایه و پاسخ بنیاد را جداگانه مشخص کنید؛ نباید آن‌ها را حدس زد.')
            return
        self.cfg['map_crs'] = self.crs_edit.text().strip()
        self.cfg['foundation_crs'] = self.foundation_crs_edit.text().strip()
        err = calibration_error(pts, self.model) if self.coord_keys == ('lon', 'lat') else self._projected_error(pts)
        self.ctx.repo.save()
        self.status.setText('کالیبراسیون ذخیره شد · خطای باقیمانده: %.2f واحد مختصات · تعداد نقاط: %s' % (err or 0, len(pts)))

    def start_approx(self):
        if not self.canvas.has_map:
            warn(self, 'ابتدا تصویر پایه را بارگذاری کنید.')
            return
        self.mode, self.approx = 'approx', []
        self.canvas.setDragMode(QGraphicsView.DragMode.NoDrag)
        self.canvas.on_click = lambda x, y: self._add_approx(x, y)
        self.status.setText('با کلیک چپ گوشه‌های محدوده تقریبی ملک را مشخص کنید؛ سپس «پایان ترسیم» را بزنید.')

    def _add_approx(self, x, y):
        if len(self.approx) >= 4:
            self.status.setText('چهار گوشه انتخاب شده‌اند؛ برای اصلاح، ترسیم را دوباره شروع کنید.')
            return
        self.approx.append([x, y])
        self.canvas.draw_point(x, y, str(len(self.approx)))

    def finish_approx(self):
        self.canvas.on_click = None
        self.canvas.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        if len(self.approx) != 4:
            warn(self, 'برای کروکی فرم شماره یک دقیقاً چهار گوشه تقریبی ملک را انتخاب کنید.')
            return
        self.canvas.draw_polygon(self.approx, '#d32f2f')
        # مختصات تقریبی چهار گوشه فقط در فیلدهای «تقریبی» فرم استعلام ثبت می‌شود؛
        # مختصات دقیق پاسخ بنیاد دست‌نخورده می‌ماند (ماده ۲ و ۱۷-ه)
        try:
            from ..domain import croq_geo
            vals = self.permit.setdefault('vals', {})
            coords = croq_geo.approx_coords(self.cfg, self.approx)
            croq_geo.fill_vals(vals, coords, target='approx')
            self.status.setText('کروکی تقریبی آماده است و مختصات تقریبی چهار گوشه در فرم استعلام ثبت شد (گوشه ۱: X %.2f، Y %.2f). '
                                'پیش از استفاده‌ی رسمی، دقت آن را بررسی کنید.' % coords[0])
        except Exception as e:  # noqa: BLE001 - نقشه کالیبره نیست یا pyproj نصب نیست
            self.status.setText('کروکی تقریبی آماده است، ولی مختصات محاسبه نشد: %s' % e)

    def _projected_error(self, pts):
        from ..domain.mapgeo import apply_affine
        errors = []
        for p in pts:
            dx = apply_affine(self.model, p['px'], p['py'], self.coord_keys[0]) - float(p[self.coord_keys[0]])
            dy = apply_affine(self.model, p['px'], p['py'], self.coord_keys[1]) - float(p[self.coord_keys[1]])
            errors.append((dx * dx + dy * dy) ** 0.5)
        return (sum(x*x for x in errors) / len(errors)) ** 0.5 if errors else 0

    def _read_form_exact(self):
        from ..domain.textutil import en
        vals = self.permit.get('vals') or {}
        from ..domain.mapgeo import transform_xy
        points = []
        for i in range(1, 6):
            if i <= 4:
                from ..domain.textutil import fa
                xkey, ykey = 'X نقطه %s' % fa(i), 'Y نقطه %s' % fa(i)
            else:
                xkey, ykey = 'X نقطه موقعیت ملک', 'Y نقطه موقعیت ملک'
            xv, yv = en(str(vals.get(xkey) or '')).strip(), en(str(vals.get(ykey) or '')).strip()
            if not xv or not yv:
                raise ValueError('مختصات X و Y هر چهار گوشه و نقطه موقعیت ملک را در فرم پروانه تکمیل کنید.\nفیلد ناقص: %s / %s' % (xkey, ykey))
            x, y = float(xv.replace(',', '.')), float(yv.replace(',', '.'))
            from ..domain.mapgeo import transform_xy
            mx, my = transform_xy(x, y, self.cfg.get('foundation_crs'), self.cfg.get('map_crs'))
            px, py = inverse_affine(self.model, mx, my, target_keys=('x', 'y'))
            points.append({'x': x, 'y': y, 'map_x': mx, 'map_y': my, 'px': px, 'py': py})
        return points

    def show_exact_from_form(self):
        self._fit_model()
        if not self.model:
            warn(self, 'نقشه در بخش تنظیمات کالیبره نشده است.'); return
        try:
            from ..domain import croquis as CQ
            exact = self._read_form_exact()
            rect = self.canvas.scene_map.sceneRect()
            if self.cfg.get('map_vector_attachment_id'):
                if not all(rect.contains(QPointF(p['px'], p['py'])) for p in exact):
                    raise ValueError('یکی از نقاط ملک خارج از محدوده نقشه برداری است؛ سیستم مختصات و نقاط کنترل را بررسی کنید.')
            else:
                CQ.validate_points([(p['px'], p['py']) for p in exact], rect.width(), rect.height())
            self.exact = exact
        except Exception as exc:
            warn(self, str(exc)); return
        self._redraw()
        self.status.setText('کروکی دقیق از همان مختصات ثبت‌شده در فرم پروانه ترسیم شد؛ نیازی به ورود دوباره مختصات نیست.')

    def _redraw(self):
        if not self.canvas.has_map:
            return
        if self.cfg.get('map_vector_attachment_id'):
            self.canvas.set_vector_map(files.attachment_path(self.cfg['map_vector_attachment_id']))
        elif self.cfg.get('map_image_id'):
            self.canvas.set_map(files.image_path(self.cfg['map_image_id']))
        else:
            return
        for i, cp in enumerate(self.cfg.get('map_control_points') or []):
            self.canvas.draw_point(cp['px'], cp['py'], 'کنترل %d' % (i + 1))
        if len(self.approx) == 4:
            self.canvas.draw_polygon(self.approx, '#d32f2f', [str(i+1) for i in range(4)])
        if len(self.exact) == 5 and all(p.get('px') is not None and p.get('py') is not None for p in self.exact):
            corner_labels = ['گوشه %d\nX %.3f\nY %.3f' % (i + 1, p.get('x', p.get('lon', 0)), p.get('y', p.get('lat', 0))) for i, p in enumerate(self.exact[:4])]
            self.canvas.draw_polygon([[p['px'], p['py']] for p in self.exact[:4]], '#1565c0', corner_labels)
            p = self.exact[4]
            self.canvas.draw_point(p['px'], p['py'], 'موقعیت ملک\nX %.3f\nY %.3f' % (p.get('x', p.get('lon', 0)), p.get('y', p.get('lat', 0))))
        rect = self.canvas.scene_map.sceneRect()
        if self.model:
            controls = self.cfg.get('map_control_points') or []
            kx, ky = getattr(self, 'coord_keys', ('x', 'y'))
            x0c = sum(float(p.get(kx, p.get('lon', 0))) for p in controls) / max(len(controls), 1)
            y0c = sum(float(p.get(ky, p.get('lat', 0))) for p in controls) / max(len(controls), 1)
            nx, ny = inverse_affine(self.model, x0c, y0c + 1, target_keys=(kx, ky))
            ox, oy = inverse_affine(self.model, x0c, y0c, target_keys=(kx, ky))
            vx, vy = nx - ox, ny - oy
            norm = (vx * vx + vy * vy) ** 0.5 or 1.0
            vx, vy = vx * 55 / norm, vy * 55 / norm
            x0, y0 = rect.right() - 75, rect.top() + 85
            self.canvas.scene_map.addLine(x0, y0, x0 + vx, y0 + vy, QPen(QColor('#111111'), 3))
            north = self.canvas.scene_map.addText('شمال')
            north.setPos(x0 + vx - 12, y0 + vy - 25)
        else:
            north = self.canvas.scene_map.addText('جهت شمال پس از کالیبراسیون')
            north.setPos(rect.right() - 220, rect.top() + 18)
        north.setDefaultTextColor(QColor('#111111'))
        north.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.canvas.labels.append(north)
        # نوار مقیاس تقریبی از ضریب کالیبراسیون محاسبه می‌شود.
        metric_crs = False
        if self.model and getattr(self, 'coord_keys', ('x', 'y')) == ('x', 'y'):
            try:
                from pyproj import CRS
                unit = (CRS.from_user_input(self.cfg.get('map_crs')).axis_info[0].unit_name or '').lower()
                metric_crs = 'metre' in unit or 'meter' in unit
            except Exception:
                metric_crs = False
        if self.model and metric_crs:
            import math
            ax, ay = self.model['x'], self.model['y']
            mpp = (math.hypot(ax[0], ay[0]) + math.hypot(ax[1], ay[1])) / 2.0
            if mpp > 0:
                meters = 20 if 20 / mpp < rect.width() / 3 else 5
                length = meters / mpp
                y = rect.bottom() - 45
                x = rect.left() + 40
                self.canvas.scene_map.addLine(x, y, x + length, y, QPen(QColor('#111111'), 5))
                scale_label = self.canvas.scene_map.addText('%s متر' % meters)
                scale_label.setDefaultTextColor(QColor('#111111'))
                scale_label.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
                scale_label.setPos(x, y - 30)
                self.canvas.labels.append(scale_label)
        if self.canvas.pixmap_item:
            self.canvas.setSceneRect(self.canvas.pixmap_item.boundingRect())

    def toggle_label_move(self):
        moving = self.canvas.dragMode() == QGraphicsView.DragMode.ScrollHandDrag
        self.canvas.setDragMode(QGraphicsView.DragMode.NoDrag if moving else QGraphicsView.DragMode.ScrollHandDrag)
        self.status.setText('حالت جابجایی نوشته‌ها فعال شد؛ برای بازگشت به جابجایی نقشه دوباره همین دکمه را بزنید.' if moving else 'حالت جابجایی نقشه فعال شد.')

    def clear_overlay(self):
        self.approx, self.exact = [], []
        self.canvas.on_click = None
        self._redraw()
        self.status.setText('نمایش کروکی پاک شد؛ اطلاعات ذخیره‌شده تا زمان ذخیره پرونده تغییر نمی‌کند.')

    def _layout_args(self, kind):
        """نقاط پیکسلی، برچسب‌ها، مقیاس و شمال را برای رندر برش‌خورده آماده می‌کند."""
        from ..domain import croquis as CQ
        if kind == 'approx':
            pts = [(float(x), float(y)) for x, y in self.approx]
            labels = [str(i + 1) for i in range(len(pts))]
        else:
            pts = [(float(p['px']), float(p['py'])) for p in self.exact]
            labels = [str(i + 1) for i in range(4)] + ['موقعیت ملک']
        mpp = north = None
        if self.model and getattr(self, 'coord_keys', ('x', 'y')) == ('x', 'y') and self._metric_crs():
            mpp = CQ.meters_per_pixel(self.model)
            north = CQ.north_vector(self.model)
        return pts, labels, mpp, north

    def _metric_crs(self):
        try:
            from pyproj import CRS
            unit = (CRS.from_user_input(self.cfg.get('map_crs')).axis_info[0].unit_name or '').lower()
            return 'metre' in unit or 'meter' in unit
        except Exception:
            return False

    def _render_crop(self, kind):
        from . import croquis_render as CR
        pts, labels, mpp, north = self._layout_args(kind)
        if self.cfg.get('map_vector_attachment_id'):
            return self.canvas.render_crop(pts)
        return CR.render(files.image_path(self.cfg['map_image_id']), pts, kind=kind, labels=labels, mpp=mpp, north=north)

    def export(self):
        kind = 'exact' if len(self.exact) == 5 else 'approx' if len(self.approx) >= 3 else None
        if not kind:
            warn(self, 'ابتدا کروکی تقریبی را ترسیم یا کروکی دقیق را از مختصات پرونده نمایش دهید.'); return
        path, _ = QFileDialog.getSaveFileName(self, 'ذخیره کروکی', 'کروکی-ملک.png', 'PNG (*.png)')
        if not path: return
        if not path.lower().endswith('.png'): path += '.png'
        try:
            ok = self._render_crop(kind).save(path, 'PNG')
        except Exception as e:
            warn(self, 'ساخت تصویر کروکی ناموفق بود: %s' % e); return
        if not ok:
            warn(self, 'ذخیره تصویر ناموفق بود.'); return
        self.status.setText('تصویر کروکی (برش‌خورده اطراف ملک) ذخیره شد: ' + os.path.basename(path))

    def save_case(self):
        """کروکی‌ها فقط پس از رندر موفق و اعتبارسنجی (نقاط داخل نقشه، تصویر غیرخالی) در پرونده ذخیره می‌شوند."""
        from . import croquis_render as CR
        saved = []
        try:
            new_ids = {}
            if len(self.approx) >= 3:
                new_ids['croq1'] = files.save_image(CR.to_jpeg(self._render_crop('approx')))['id']
                saved.append('کروکی تقریبی (فرم استعلام)')
            if len(self.exact) == 5 and all(p.get('px') is not None and p.get('py') is not None for p in self.exact):
                new_ids['croq'] = files.save_image(CR.to_jpeg(self._render_crop('exact')))['id']
                saved.append('کروکی دقیق (پروانه)')
        except Exception as e:
            for iid in new_ids.values():
                files.delete_image(iid)
            warn(self, 'ذخیره کروکی در پرونده انجام نشد و پرونده تغییری نکرد:\n%s' % e)
            return
        if not saved:
            warn(self, 'کروکی‌ای برای ذخیره نیست. ابتدا چهار گوشه تقریبی را ترسیم کنید یا «نمایش کروکی دقیق از مختصات پرونده» را بزنید.')
            return
        for key, iid in new_ids.items():
            old = self.permit.get(key)
            self.permit[key] = iid
            other = self.permit.get('croq' if key == 'croq1' else 'croq1')
            if old and old != other:
                files.delete_image(old)
        self.permit['map'] = {'approx': self.approx, 'exact': self.exact, 'base_image_id': self.cfg.get('map_image_id'), 'base_vector_id': self.cfg.get('map_vector_attachment_id')}
        # ماده ۱ اصلاحات ۷٫۹: با «ذخیره در پرونده»، ابعاد و مساحت ملک خودکار از همین کروکی
        # محاسبه و در جای خودشان (طول شمال/جنوب/شرق/غرب و مساحت زمین) قرار می‌گیرند؛
        # بالای نقشه همیشه شمال و راست نقشه همیشه شرق در نظر گرفته می‌شود.
        sides_note = ''
        try:
            from ..domain.croq_geo import sides_from_map
            from ..domain.textutil import fnum, fmt as _fmt
            s = sides_from_map(self.permit, self.cfg)
            if s:
                v = self.permit.setdefault('vals', {})
                for k, val in s.items():
                    v[k] = _fmt(val) if k == 'مساحت زمین' else fnum(val)
                sides_note = ' ابعاد و مساحت ملک هم از مختصات همین کروکی محاسبه و در فرم ۱ قرار گرفت.'
        except Exception:
            pass
        self.status.setText('ذخیره شد: %s.%s برای ثبت نهایی، «ذخیره پرونده» را بزنید.' % ('، '.join(saved), sides_note))
