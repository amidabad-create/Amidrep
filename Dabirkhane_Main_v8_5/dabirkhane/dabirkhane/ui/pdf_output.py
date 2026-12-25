"""ساخت PDF و چاپ از HTML فرم با موتور متن Qt (بدون نیاز به نصب Word)."""
from ..backends import files
from ..docx.html_form import render_html
from .qt import QBuffer, QIODevice, QImage, QMarginsF, QPageLayout, QPageSize, QPdfWriter, QSizeF, QTextDocument, QUrl


def _image_loader(iid):
    path = files.image_path(iid)
    if not path:
        return None
    try:
        with open(path, 'rb') as f:
            return f.read()
    except OSError:
        return None


def _document(html, images, page='A4'):
    from .qt import Qt
    doc = QTextDocument()
    # ماده ۷ اصلاحات ۸٫۰: همه‌ی پیش‌نمایش‌ها و خروجی‌های PDF راست‌به‌چپ باشند
    doc.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    for name, data in images.items():
        img = QImage()
        if img.loadFromData(data):
            doc.addResource(QTextDocument.ResourceType.ImageResource, QUrl(name), img)
    doc.setHtml(html)
    doc.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
    return doc


def _print(doc, device):
    """چاپ QTextDocument روی هر دو نام‌گذاری Qt6/Qt5 (print / print_) با پیام خطای روشن (بازخورد ۱۲)."""
    fn = None
    for name in ('print_', 'print'):
        fn = getattr(doc, name, None)
        if fn is not None:
            break
    if fn is None:
        raise RuntimeError('چاپ در این نسخه‌ی Qt در دسترس نیست (QTextDocument.print یافت نشد).')
    fn(device)


def html_for(dsl_text, size_pt=None):
    return render_html(dsl_text, size_pt, _image_loader)


def to_pdf_bytes(dsl_text, size_pt=None, margin_mm=12):
    """متن DSL فرم را به بایت‌های PDF (A4) تبدیل می‌کند."""
    html, images = html_for(dsl_text, size_pt)
    doc = _document(html, images)
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    writer = QPdfWriter(buf)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(margin_mm, margin_mm, margin_mm, margin_mm), QPageLayout.Unit.Millimeter)
    writer.setResolution(150)
    _print(doc, writer)
    data = bytes(buf.data())
    buf.close()
    if data[:4] != b'%PDF' or len(data) < 800:
        raise ValueError('ساخت PDF ناموفق بود.')
    return data


def _print_support():
    """ماژول چاپ برای هر دو اتصال Qt6 و Qt5 (ویندوز ۷)."""
    from .qt import BINDING
    mod = {'PySide6': 'PySide6.QtPrintSupport', 'PyQt6': 'PyQt6.QtPrintSupport',
           'PySide2': 'PySide2.QtPrintSupport', 'PyQt5': 'PyQt5.QtPrintSupport'}[BINDING]
    try:
        return __import__(mod, fromlist=['QPrinter', 'QPrintPreviewDialog'])
    except ImportError:
        return None


def preview_and_print(parent, dsl_text, size_pt=None, margin_mm=10):
    """پیش‌نمایش چاپ (با امکان انتخاب چاپگر یا ذخیره PDF). اگر ماژول چاپ نبود یا خطا داد False برمی‌گرداند."""
    ps = _print_support()
    if ps is None:
        return False
    try:
        QPrinter, QPrintPreviewDialog = ps.QPrinter, ps.QPrintPreviewDialog
        html, images = html_for(dsl_text, size_pt)
        doc = _document(html, images)
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        printer.setPageMargins(QMarginsF(margin_mm, margin_mm, margin_mm, margin_mm), QPageLayout.Unit.Millimeter)
        dlg = QPrintPreviewDialog(printer, parent)
        dlg.setWindowTitle('پیش‌نمایش نسخه‌ی فشرده')
        dlg.paintRequested.connect(lambda pr: _print(doc, pr))
        dlg.resize(900, 760)
        dlg.exec()
        return True
    except Exception:
        return False


def preview_html(parent, html, landscape=False, margin_mm=10):
    """پیش‌نمایش و چاپ یک HTML آماده (مثل گزارش‌ها)؛ در نبود ماژول چاپ یا هر خطای چاپ False برمی‌گرداند
    تا فراخواننده به «ذخیره PDF» بریزد (بازخورد ۱۲: دیگر خطای خام دیده نمی‌شود)."""
    ps = _print_support()
    if ps is None:
        return False
    try:
        QPrinter, QPrintPreviewDialog = ps.QPrinter, ps.QPrintPreviewDialog
        doc = _document(html, {})
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        if landscape:
            printer.setPageOrientation(QPageLayout.Orientation.Landscape)
        printer.setPageMargins(QMarginsF(margin_mm, margin_mm, margin_mm, margin_mm), QPageLayout.Unit.Millimeter)
        dlg = QPrintPreviewDialog(printer, parent)
        dlg.setWindowTitle('پیش‌نمایش چاپ')
        dlg.paintRequested.connect(lambda pr: _print(doc, pr))
        dlg.resize(900, 760)
        dlg.exec()
        return True
    except Exception:
        return False


def preview_or_pdf(parent, html, name='خروجی', landscape=False, margin_mm=10):
    """مسیر یکپارچه‌ی همه‌ی خروجی‌های چاپی (بازخورد ۱۲):
    ۱) پیش‌نمایش چاپگر  ۲) اگر نبود/خطا داد: ذخیره‌ی مستقیم فایل PDF  ۳) اگر آن هم نشد: باز کردن HTML در مرورگر.
    همیشه به یک خروجی قابل استفاده می‌رسد و پیام خطای خام نشان نمی‌دهد."""
    if preview_html(parent, html, landscape=landscape, margin_mm=margin_mm):
        return
    try:
        data = html_to_pdf_bytes(html, margin_mm=margin_mm)
        from .helpers import save_bytes
        save_bytes(parent, data, name + '.pdf', 'PDF (*.pdf)')
        return
    except Exception:
        pass
    from .helpers import open_html
    open_html(html, name)


def html_to_pdf_bytes(html, margin_mm=12):
    """HTML آماده (مثل صفحه‌ی فیش حقوقی) را مستقیم به PDF تبدیل می‌کند — بدون رد شدن از
    رندرکننده‌ی DSL (علیت خروجی خراب فیش — ماده ۲۱ اصلاحات ۷٫۸)."""
    doc = _document(html, {})
    doc.setDefaultFont(doc.defaultFont())
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    writer = QPdfWriter(buf)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(QMarginsF(margin_mm, margin_mm, margin_mm, margin_mm), QPageLayout.Unit.Millimeter)
    writer.setResolution(150)
    _print(doc, writer)
    data = bytes(buf.data())
    buf.close()
    if data[:4] != b'%PDF' or len(data) < 800:
        raise ValueError('ساخت PDF ناموفق بود.')
    return data
