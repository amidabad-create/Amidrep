"""ساخت فایل Excel (xlsx) فقط با کتابخانه‌ی استاندارد؛ برگه‌ها راست‌به‌چپ هستند.
اصلاح FN-8: سلول‌های عددی واقعاً عدد ذخیره می‌شوند (جمع‌پذیر در Excel)؛
اعدادی که با صفر شروع می‌شوند (کد/تلفن) و متن‌ها مثل کدهای ترکیبی «ح-۱۴۰۵/۱» متن می‌مانند."""
import io
import re
import zipfile
from xml.sax.saxutils import escape

_BAD = re.compile('[\x00-\x08\x0b\x0c\x0e-\x1f]')

_NUM_RE = re.compile(r'^-?\d+(\.\d+)?$')


def _numeric(v):
    """اگر مقدار واقعاً عددی قابل ذخیره است، float برمی‌گرداند؛ وگرنه None.
    اعداد با صفر ابتدایی (کد ملی، تلفن، کد پستی) عدد نمی‌شوند تا صفرشان نپرد؛
    ارقام فارسی و جداکننده‌ی هزار «٬» هم پذیرفته می‌شوند."""
    t = str(v if v is not None else '').strip()
    if not t or len(t) > 15:
        return None
    from ..domain.textutil import en as _en
    t = _en(re.sub(r'[٬,]', '', t))
    if '/' in t or ('-' in t and not _NUM_RE.match(t)):
        return None
    if not _NUM_RE.match(t):
        return None
    if re.match(r'^0\d', t):
        return None                     # صفر ابتدایی: کد/تلفن است، متن بماند
    try:
        return float(t)
    except ValueError:
        return None


def _col(i):
    s = ''
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _sheet_xml(headers, rows, notes=()):
    out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
           '<sheetViews><sheetView rightToLeft="1" workbookViewId="0"><pane ySplit="%d" topLeftCell="A%d" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
           % (1, 2)]
    widths = [max([len(str(headers[j]))] + [len(str(r[j])) if j < len(r) else 0 for r in rows[:200]]) for j in range(len(headers))]
    out.append('<cols>' + ''.join('<col min="%d" max="%d" width="%d" customWidth="1"/>' % (j + 1, j + 1, min(max(w + 3, 10), 60)) for j, w in enumerate(widths)) + '</cols>')
    out.append('<sheetData>')

    def cell(ref, v, style):
        v = _BAD.sub('', str(v if v is not None else ''))
        n = _numeric(v)
        if n is not None:
            return '<c r="%s" s="%d"><v>%s</v></c>' % (ref, style, repr(int(n)) if n == int(n) else repr(n))
        return '<c r="%s" t="inlineStr" s="%d"><is><t xml:space="preserve">%s</t></is></c>' % (ref, style, escape(v))

    out.append('<row r="1">' + ''.join(cell('%s1' % _col(j), h, 1) for j, h in enumerate(headers)) + '</row>')
    n = 1
    for r in rows:
        n += 1
        out.append('<row r="%d">' % n + ''.join(cell('%s%d' % (_col(j), n), r[j] if j < len(r) else '', 0) for j in range(len(headers))) + '</row>')
    for note in notes:
        n += 2 if note is notes[0] else 1
        out.append('<row r="%d">' % n + cell('A%d' % n, note, 1) + '</row>')
    out.append('</sheetData></worksheet>')
    return ''.join(out)


def build_xlsx(sheets):
    """sheets: [(عنوان برگه، سرستون‌ها، ردیف‌ها[، یادداشت‌ها])]"""
    bio = io.BytesIO()
    names = []
    for s in sheets:
        t = re.sub(r'[\[\]:*?/\\]', '-', str(s[0]))[:31] or 'Sheet'
        while t in names:
            t = t[:28] + '_%d' % len(names)
        names.append(t)
    with zipfile.ZipFile(bio, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>' +
                   ''.join('<Override PartName="/xl/worksheets/sheet%d.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' % (i + 1) for i in range(len(names))) + '</Types>')
        z.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr('xl/workbook.xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>' +
                   ''.join('<sheet name="%s" sheetId="%d" r:id="rId%d"/>' % (escape(n, {'"': '&quot;'}), i + 1, i + 1) for i, n in enumerate(names)) + '</sheets></workbook>')
        z.writestr('xl/_rels/workbook.xml.rels', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' +
                   ''.join('<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet%d.xml"/>' % (i + 1, i + 1) for i in range(len(names))) +
                   '<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>' % (len(names) + 1))
        z.writestr('xl/styles.xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><fonts count="2"><font><sz val="11"/><name val="Tahoma"/></font><font><b/><sz val="11"/><name val="Tahoma"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FFDDE9EC"/></patternFill></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs><cellXfs count="2"><xf xfId="0" fontId="0" fillId="0" borderId="0" applyAlignment="1"><alignment horizontal="right" vertical="top" wrapText="1"/></xf><xf xfId="0" fontId="1" fillId="2" borderId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment horizontal="right" vertical="top" wrapText="1"/></xf></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')
        for i, s in enumerate(sheets):
            z.writestr('xl/worksheets/sheet%d.xml' % (i + 1), _sheet_xml(list(s[1]), [list(r) for r in s[2]], list(s[3]) if len(s) > 3 else []))
    return bio.getvalue()


def csv_bytes(headers, rows):
    import csv
    sio = io.StringIO()
    w = csv.writer(sio)
    w.writerow(headers)
    w.writerows(rows)
    return ('\ufeff' + sio.getvalue()).encode('utf-8')
