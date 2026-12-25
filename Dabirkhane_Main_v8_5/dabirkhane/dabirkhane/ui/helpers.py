"""ابزارهای مشترک رابط: پیام‌ها، دکمه‌ها، ذخیره‌ی فایل Word، تبدیل تصویر."""
import os
import re

from .. import backends
from .icons import icon, icon_for_text
from .theme import PRIMARY
from .qt import (QApplication, QBuffer, QColor, QPainter, QDesktopServices, QFileDialog, QFrame, QHBoxLayout, QIODevice, QImage, QLabel,
                 QGuiApplication, QMessageBox, QPushButton, QSettings, QSize, Qt, QUrl, QVBoxLayout, QWidget)

APP_TITLE = 'دبیرخانه دهیاری و شورا'
_last_dir = {'path': os.path.expanduser('~')}


def html_browser():
    """QTextBrowser راست‌به‌چپ برای پیش‌نمایش HTML (ماده ۷ اصلاحات ۸٫۰):
    همه‌ی پیش‌نمایش‌های HTML داخل برنامه (فیش حقوقی، عوارض، صورت‌حساب و ...) باید راست‌به‌چپ
    دیده شوند؛ QTextDocument جهت صفحه را از dir="rtl" تگ html نمی‌گیرد و باید صریح ست شود."""
    from .qt import QTextBrowser
    br = QTextBrowser()
    _rtl_browser(br)
    return br


def _rtl_browser(br):
    try:
        from .qt import Qt
        br.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        doc = br.document()
        if doc is not None:
            doc.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        orig = br.setHtml

        def set_html(html, *_a, **_kw):
            orig(html, *_a, **_kw)
            d = br.document()
            if d is not None:
                d.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
            br.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        br.setHtml = set_html
    except Exception:
        pass
    return br


def settings():
    return QSettings('Dabirkhane', 'DabirkhaneApp')


def _msg(parent, icon, text):
    """پیام با دکمه‌ی فارسی (به‌جای OK انگلیسی ویندوز — ماده ۱۶ اصلاحات)."""
    box = QMessageBox(parent)
    box.setIcon(icon)
    box.setWindowTitle(APP_TITLE)
    box.setText(text)
    box.addButton('باشه', QMessageBox.ButtonRole.AcceptRole)
    box.exec()


def info(parent, text):
    _msg(parent, QMessageBox.Icon.Information, text)


def warn(parent, text):
    _msg(parent, QMessageBox.Icon.Warning, text)


def confirm(parent, text, yes='بله', no='خیر'):
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Question)
    box.setWindowTitle(APP_TITLE)
    box.setText(text)
    y = box.addButton(yes, QMessageBox.ButtonRole.YesRole)
    box.addButton(no, QMessageBox.ButtonRole.NoRole)
    box.exec()
    return box.clickedButton() is y


def button(text, kind='primary', on_click=None, icon_name=None):
    """دکمه با آیکون خودکار (بر اساس نام دکمه) یا آیکون مشخص."""
    color = '#ffffff' if kind in ('primary', 'danger') else PRIMARY
    ic = icon(icon_name, color) if icon_name else icon_for_text(text, color)
    label = text.lstrip('+ ').strip() if (ic is not None and text.strip().startswith('+')) else text
    b = QPushButton(label)
    if ic is not None:
        b.setIcon(ic)
        b.setIconSize(QSize(18, 18))
    if kind != 'primary':
        b.setProperty('kind', kind)
    if on_click:
        b.clicked.connect(lambda *_: on_click())
    return b


def icon_button(icon_name, tooltip='', kind='secondary', on_click=None, size=32):
    """دکمه‌ی کوچک فقط-آیکون (مثلاً حذف یک ردیف)."""
    b = QPushButton()
    color = '#ffffff' if kind in ('primary', 'danger') else PRIMARY
    ic = icon(icon_name, color)
    if ic is not None:
        b.setIcon(ic)
        b.setIconSize(QSize(16, 16))
    else:
        b.setText('×')
    b.setToolTip(tooltip)
    b.setFixedSize(size, size)
    b.setStyleSheet('padding: 0;')
    if kind != 'primary':
        b.setProperty('kind', kind)
    if on_click:
        b.clicked.connect(lambda *_: on_click())
    return b


def fit_dialog(dlg, width, height):
    """اندازه پنجره را از اندازه‌ی صفحه‌ی نمایش بیشتر نمی‌گیرد."""
    scr = QGuiApplication.primaryScreen()
    if scr is not None:
        g = scr.availableGeometry()
        width, height = min(width, g.width() - 40), min(height, g.height() - 90)
    dlg.resize(width, height)


def hint(text):
    lab = QLabel(text)
    lab.setObjectName('hint')
    lab.setWordWrap(True)
    return lab


def title(text):
    lab = QLabel(text)
    lab.setObjectName('title')
    return lab


def card(layout=None):
    f = QFrame()
    f.setObjectName('card')
    f.setLayout(layout or QVBoxLayout())
    f.layout().setContentsMargins(8, 8, 8, 8)
    return f


def hbox(*widgets, stretch=False):
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    for x in widgets:
        lay.addWidget(x)
    if stretch:
        lay.addStretch(1)
    return w


def clear_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.setParent(None)
            w.deleteLater()
        elif item.layout() is not None:
            clear_layout(item.layout())


def safe_filename(name):
    return re.sub(r'[\\/:*?"<>|]', '-', str(name))


def pick_open(parent, caption, filters):
    path, _ = QFileDialog.getOpenFileName(parent, caption, _last_dir['path'], filters)
    if path:
        _last_dir['path'] = os.path.dirname(path)
    return path


def open_html(html, name='page'):
    """یک صفحه‌ی HTML را در مرورگر پیش‌فرض باز می‌کند (برای نمایش و چاپ/ذخیره‌ی PDF)."""
    import tempfile
    fd, path = tempfile.mkstemp(prefix='dabir_%s_' % name, suffix='.html')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(html)
    QDesktopServices.openUrl(QUrl.fromLocalFile(path))
    return path


def save_bytes(parent, data, default_name, filters):
    path, _ = QFileDialog.getSaveFileName(parent, 'ذخیره فایل', os.path.join(_last_dir['path'], safe_filename(default_name)), filters)
    if not path:
        return None
    _last_dir['path'] = os.path.dirname(path)
    with open(path, 'wb') as f:
        f.write(data)
    return path


def save_docx(parent, default_name, spec):
    """spec را با make_docs به Word (یا zip) تبدیل و با دیالوگ ذخیره می‌کند."""
    try:
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            data, ctype, inf = backends.current().make_docs(spec)
        finally:
            QApplication.restoreOverrideCursor()
    except Exception as e:  # خطای قالب/فایل/سرور
        warn(parent, 'ساخت فایل ناموفق بود: %s' % e)
        return None
    is_zip = ctype == 'application/zip'
    base = re.sub(r'\.(docx|zip)$', '', default_name, flags=re.I) + ('.zip' if is_zip else '.docx')
    path = save_bytes(parent, data, base, 'ZIP (*.zip)' if is_zip else 'Word (*.docx)')
    if not path:
        return None
    msgs = []
    if inf.get('notfound'):
        msgs.append('در قالب Word شما این مارکرها پیدا نشد (باید به شکل {{نام}} نوشته شوند): ' + '، '.join(inf['notfound']))
    if inf.get('unfilled'):
        msgs.append('این موارد در قالب بدون مقدار ماند: ' + '، '.join(inf['unfilled'][:15]))
    if msgs:
        warn(parent, '\n'.join(msgs))
    if confirm(parent, 'فایل ذخیره شد. باز شود؟', 'باز کن', 'نه'):
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))
    return path


def image_file_to_jpeg(path, max_side=1800, quality=88):
    """هر تصویری را به JPEG کوچک‌شده تبدیل می‌کند و بایت‌ها را برمی‌گرداند."""
    img = QImage(path)
    if img.isNull():
        raise ValueError('فایل تصویر خوانده نشد.')
    m = max(img.width(), img.height())
    if m > max_side:
        img = img.scaled(max_side, max_side, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    if img.hasAlphaChannel():       # PNG شفاف (امضا/مهر) روی زمینه‌ی سفید؛ وگرنه JPEG زمینه‌ی سیاه می‌گیرد
        flat = QImage(img.width(), img.height(), QImage.Format.Format_RGB32)
        flat.fill(QColor('white'))
        pt = QPainter(flat)
        pt.drawImage(0, 0, img)
        pt.end()
        img = flat
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, 'JPG', quality)
    return bytes(buf.data())


def pick_year_month(parent, title='انتخاب ماه'):
    """دیالوگ انتخاب سال + نام ماه؛ (سال، ماه) یا None. در گزارش ماهانه و حقوق استفاده می‌شود."""
    from .jdate import today
    from ..domain.jalali import MONTHS
    from ..domain.textutil import fa, en
    from .qt import QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit

    dlg = QDialog(parent)
    dlg.setWindowTitle(title)
    dlg.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    root = QVBoxLayout(dlg)
    row = QHBoxLayout()
    row.addWidget(QLabel('سال:'))
    year = QLineEdit(fa(str(today())[:4]))
    year.setMaximumWidth(90)
    row.addWidget(year)
    row.addWidget(QLabel('ماه:'))
    month = QComboBox()
    month.addItems(list(MONTHS))
    month.setCurrentIndex(int(str(today())[5:7]) - 1)
    row.addWidget(month)
    root.addLayout(row)
    btn = QHBoxLayout()
    ok = QPushButton('تأیید')
    cancel = QPushButton('انصراف')
    btn.addWidget(ok)
    btn.addWidget(cancel)
    btn.addStretch(1)
    root.addLayout(btn)
    ok.clicked.connect(dlg.accept)
    cancel.clicked.connect(dlg.reject)
    if dlg.exec():
        y = en(year.text()).strip()
        if y.isdigit() and len(y) == 4:
            return int(y), month.currentIndex() + 1
        warn(parent, 'سال را به شکل ۱۴۰۵ وارد کنید.')
    return None


def save_word_html(parent, html, default_name='سند'):
    """خروجی Word برای خروجی‌های چاپی HTML (بازخورد: خروجی چاپ سند بجز اکسل برای ورد هم باشد).
    HTML را با مارکرهای سازگاری Word ذخیره می‌کند؛ فایل .doc در Word/LibreOffice راست‌به‌چپ باز می‌شود."""
    doc = ('<!doctype html><html xmlns:o="urn:schemas-microsoft-com:office:office" '
           'xmlns:w="urn:schemas-microsoft-com:office:word" dir="rtl"><head><meta charset="utf-8">'
           '<!--[if gte mso 9]><xml><w:WordDocument><w:View>Print</w:View></w:WordDocument></xml><![endif]-->'
           '<style>body{font-family:Tahoma,"Noto Naskh Arabic",sans-serif;direction:rtl;}</style></head>'
           '<body>' + str(html or '').split('<body>', 1)[-1].rsplit('</body>', 1)[0] + '</body></html>')
    from ..domain.textutil import en as _en
    data = doc.encode('utf-8')
    return save_bytes(parent, data, (default_name or 'سند') + '.doc', 'Word (*.doc)')
