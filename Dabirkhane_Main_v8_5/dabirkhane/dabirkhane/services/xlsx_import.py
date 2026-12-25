"""خواندن فایل Excel (xlsx) بدون وابستگی خارجی: برگه‌ی اول یا برگه‌ی انتخابی به ماتریس متنی.

خروجی: [[cell, ...], ...] با همه‌ی سلول‌ها به شکل رشته. اعداد با فرمت بانک (۱٬۲۳۴٬۵۶۷.۸۹،
اعشار، اعداد فارسی) همین‌طور که هست برمی‌گردند و در domain/bankstmt نرمال می‌شوند."""
import io
import re
import zipfile
from xml.etree import ElementTree as ET
from xml.sax.saxutils import unescape

NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
NS_R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
_ENT = {'&quot;': '"', '&apos;': "'", 'lt': '<', 'gt': '>', 'amp': '&'}


def _unescape_text(t):
    if t is None:
        return ''
    return unescape(t, _ENT)


def _col_index(ref):
    """'BC12' → شماره ستون صفر-مبنا."""
    n = 0
    for ch in ref:
        if ch.isdigit():
            break
        if 'A' <= ch <= 'Z':
            n = n * 26 + (ord(ch) - 64)
        elif 'a' <= ch <= 'z':
            n = n * 26 + (ord(ch) - 96)
    return max(n - 1, 0)


def _shared_strings(z):
    out = []
    try:
        root = ET.fromstring(z.read('xl/sharedStrings.xml'))
    except KeyError:
        return out
    for si in root.findall('%ssi' % NS):
        txt = []
        for t in si.iter('%st' % NS):
            txt.append(t.text or '')
        out.append(_unescape_text(''.join(txt)))
    return out


def _cell_text(c, shared):
    t = c.get('t')
    v = c.find('%sv' % NS)
    if t == 'inlineStr':
        is_el = c.find('%sis' % NS)
        if is_el is not None:
            return _unescape_text(''.join(x.text or '' for x in is_el.iter('%st' % NS)))
        return ''
    if t == 's':
        try:
            return shared[int(v.text)]
        except (ValueError, TypeError, IndexError):
            return ''
    if t == 'str' or t is None:
        return _unescape_text(v.text) if v is not None and v.text is not None else ''
    return v.text if v is not None and v.text is not None else ''


def parse_xlsx_rows(data, sheet_name=None):
    """برگه‌ی اول (یا برگه‌ی با نام داده‌شده) را به فهرست ردیف‌های متنی تبدیل می‌کند."""
    z = zipfile.ZipFile(io.BytesIO(data))
    shared = _shared_strings(z)
    wb = ET.fromstring(z.read('xl/workbook.xml'))
    sheets = [(s.get('name') or '', s.get('%sid' % NS_R)) for s in wb.iter('%ssheet' % NS)]
    target = None
    if sheet_name:
        for nm, rid in sheets:
            if nm == sheet_name:
                target = rid
                break
    if target is None:
        target = sheets[0][1] if sheets else None
    # rId → مسیر برگه
    path = None
    if target:
        try:
            rels = ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
            for rel in rels:
                if rel.get('Id') == target:
                    p = rel.get('Target') or ''
                    if p.startswith('/'):
                        path = p[1:]
                    else:
                        path = 'xl/' + p
                    break
        except KeyError:
            path = None
    if not path or not z.namelist().__contains__(path):
        path = 'xl/worksheets/sheet1.xml'
    ws = ET.fromstring(z.read(path))
    rows = []
    maxc = 0
    cells_by_row = {}
    for row in ws.iter('%srow' % NS):
        cells = []
        for c in row.findall('%sc' % NS):
            ref = c.get('r') or ''
            idx = _col_index(ref) if ref else len(cells)
            cells.append((idx, _cell_text(c, shared)))
            maxc = max(maxc, idx + 1)
        cells_by_row[int(row.get('r') or len(cells_by_row) + 1)] = cells
    for rn in sorted(cells_by_row):
        line = [''] * maxc
        for idx, val in cells_by_row[rn]:
            if 0 <= idx < maxc:
                line[idx] = val
        rows.append(line)
    return rows


def parse_csv_rows(data):
    """CSV با جداکننده‌ی , یا ; و پشتیبانی از BOM و UTF-8/UTF-8-BOM."""
    if isinstance(data, bytes):
        text = data.decode('utf-8-sig', errors='replace')
    else:
        text = str(data)
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    lines = [ln for ln in text.split('\n')]
    rows = []
    import csv as _csv
    sniffer = _csv.Sniffer()
    sample = '\n'.join(lines[:5])
    try:
        dialect = sniffer.sniff(sample, delimiters=',;\t')
    except _csv.Error:
        dialect = _csv.excel
    for ln in _csv.reader([ln for ln in lines if ln.strip() != ''], dialect):
        rows.append([c.strip() for c in ln])
    width = max((len(r) for r in rows), default=0)
    for r in rows:
        r += [''] * (width - len(r))
    return rows


def parse_table(data, name=''):
    """xlsx یا csv را تشخیص و به ماتریس تبدیل می‌کند. خطا با ValueError فارسی."""
    if isinstance(data, bytes) and data[:2] == b'PK':
        try:
            return parse_xlsx_rows(data)
        except (zipfile.BadZipFile, KeyError, ET.ParseError, ValueError) as e:
            raise ValueError('فایل Excel خوانده نشد: %s' % e)
    try:
        return parse_csv_rows(data)
    except Exception as e:
        raise ValueError('فایل جدولی خوانده نشد: %s' % e)


def header_map(headers):
    """نگاشت عنوان ستون‌ها به کلید استاندارد؛ نام‌های رایج بانک‌ها پذیرفته می‌شود."""
    from ..domain.textutil import norm_key
    SYNONYMS = {
        'date': ('تاریخ', 'تاریخ عملیات', 'تاریخ تراکنش', 'تاریخ واریز'),
        'time': ('زمان', 'ساعت', 'زمان عملیات', 'ساعت تراکنش'),
        'desc': ('شرح', 'شرح تراکنش', 'توضیحات', 'شرح عملیات', 'بابت', 'شرح مبلغ'),
        'amount': ('مبلغ', 'مبلغ تراکنش', 'مبلغ (ریال)', 'مبلغ (تومان)', 'ارزش'),
        'credit': ('بستانکار', 'واریز', 'بستانکار (ریال)', 'واریزی', 'اعتبار'),
        'debit': ('بدهکار', 'برداشت', 'بدهکار (ریال)', 'برداشت‌ها', 'بدهی'),
        'ref': ('شماره پیگیری', 'شماره سند', 'ارجع', 'شماره ارجاع', 'پیگیری'),
        'balance': ('مانده', 'مانده حساب', 'موجودی'),
    }
    out = {}
    for j, h in enumerate(headers):
        k = norm_key(h)
        for key, names in SYNONYMS.items():
            if any(norm_key(n) == k for n in names):
                out[key] = j
                break
    return out
