"""خواندن فایل Excel/CSV اهالی و بانک معابر با کتابخانه‌های استاندارد."""
import io, re, zipfile
import xml.etree.ElementTree as ET


def _read_table(data):
    """خواندن خام فایل Excel (xlsx) یا CSV به‌صورت فهرست سطرها (فهرست فهرست‌ها)."""
    import csv
    rows = []
    if data[:2] == b'PK':
        z = zipfile.ZipFile(io.BytesIO(data))
        ns = {'a': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main',
              'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'}
        shared = []
        try:
            root = ET.fromstring(z.read('xl/sharedStrings.xml'))
            for si in root.findall('a:si', ns):
                shared.append(''.join(t.text or '' for t in si.findall('.//a:t', ns)))
        except KeyError:
            pass
        sheet_name = 'xl/worksheets/sheet1.xml'
        if sheet_name not in z.namelist():
            sheets = [n for n in z.namelist() if re.match(r'xl/worksheets/sheet\d+\.xml$', n)]
            if not sheets:
                raise ValueError('برگه‌ای در فایل Excel پیدا نشد.')
            sheet_name = sheets[0]
        root = ET.fromstring(z.read(sheet_name))
        for row in root.findall('.//a:sheetData/a:row', ns):
            vals = []
            for cell in row.findall('a:c', ns):
                ref = cell.attrib.get('r', '')
                letters = re.match(r'([A-Z]+)', ref)
                col = 0
                if letters:
                    for ch in letters.group(1):
                        col = col * 26 + ord(ch) - 64
                    col -= 1
                while len(vals) <= col:
                    vals.append('')
                typ = cell.attrib.get('t')
                v = cell.find('a:v', ns)
                if typ == 'inlineStr':
                    value = ''.join(t.text or '' for t in cell.findall('.//a:t', ns))
                elif v is None:
                    value = ''
                else:
                    value = v.text or ''
                    if typ == 's':
                        try: value = shared[int(value)]
                        except (ValueError, IndexError): value = ''
                vals[col] = value
            rows.append(vals)
    else:
        try:
            txt = data.decode('utf-8-sig')
        except UnicodeDecodeError:
            txt = data.decode('cp1256', errors='replace')
        rows = list(csv.reader(io.StringIO(txt)))
    return rows


def _norm_head(x):
    x = str(x or '').strip().replace('ي', 'ی').replace('ك', 'ک')
    return re.sub(r'[\s‌_\-]+', '', x).lower()


def _map_columns(heads, aliases, required=()):
    """ستون‌ها را بر اساس نام‌های جایگزین به کلیدهای استاندارد نگاشت می‌کند."""
    heads_n = [_norm_head(x) for x in heads]
    indexes = {}
    for key, names in aliases.items():
        for j, h in enumerate(heads_n):
            if h in names:
                indexes[key] = j
                break
    for req in required:
        if req not in indexes:
            raise ValueError('ستون «%s» در فایل شناسایی نشد.' % {'street': 'خیابان'}.get(req, req))
    return indexes


def parse_resident_import(data):
    """خواندن فایل Excel (xlsx) یا CSV اهالی با کتابخانه‌های استاندارد پایتون."""
    rows = _read_table(data)
    if not rows:
        return []
    aliases = {
        'nid': ['شمارهملی', 'کدملی', 'ملی', 'nationalid', 'nid'],
        'name': ['نام', 'firstname', 'name'],
        'family': ['نامخانوادگی', 'خانوادگی', 'نامفامیل', 'lastname', 'family'],
        'father': ['نامپدر', 'پدر', 'father'],
        'birth': ['تاریختولد', 'تولّد', 'birthdate', 'birth'],
        'mobile': ['شمارههمراه', 'همراه', 'موبایل', 'تلفنهمراه', 'mobile', 'phone'],
        'postal': ['کدپستی', 'postalcode', 'postal'],
        'household_no': ['شمارهخانوار', 'کدخانوار', 'خانوار', 'householdno', 'householdid'],
        'relation': ['نسبتباسرپرست', 'نسبت', 'relation'],
        'gender': ['جنسیت', 'gender', 'sex'],
        'edu': ['تحصیلات', 'مدرک', 'آخرینمدرکتحصیلی', 'education'],
        'address': ['نشانی', 'آدرس', 'address'],
    }
    indexes = _map_columns(rows[0], aliases, required=('name', 'family'))
    out = []
    for row in rows[1:]:
        obj = {}
        for key, j in indexes.items():
            obj[key] = str(row[j]).strip() if j < len(row) else ''
        if obj.get('nid') or obj.get('name') or obj.get('family'):
            out.append(obj)
    return out


def parse_geo_import(data):
    """ورود بانک معابر از Excel/CSV (بازخورد کاربر): ستون‌های روستا، خیابان، کوچه، پلاک،
    مالک/متعلق به و کد خانوار — همه اختیاری جز «خیابان»؛ ردیف‌های خالی نادیده گرفته می‌شوند.
    اگر ستون کوچه خالی باشد، پلاک زیر ریشه‌ی خیابان ثبت می‌شود."""
    rows = _read_table(data)
    if not rows:
        return []
    aliases = {
        'village': ['روستا', 'دهستان', 'روستا/دهستان', 'village'],
        'street': ['خیابان', 'معبر', 'نامخیابان', 'street'],
        'alley': ['کوچه', 'نامکوچه', 'کوچهفرعی', 'alley', 'lane'],
        'plak': ['پلاک', 'پلاک ساختمانی', 'شمارهپلاک', 'plak', 'plate'],
        'label': ['مالک', 'متعلقبه', 'مالک/متعلقبه', 'مالک/متعلق', 'owner', 'label'],
        'hh': ['کدخانوار', 'شمارهخانوار', 'خانوار', 'householdno', 'hh'],
    }
    indexes = _map_columns(rows[0], aliases, required=('street',))
    out = []
    for row in rows[1:]:
        obj = {}
        for key, j in indexes.items():
            obj[key] = str(row[j]).strip() if j < len(row) else ''
        if obj.get('street'):
            out.append(obj)
    if not out:
        raise ValueError('هیچ ردیفی با «خیابان» پر شده پیدا نشد.')
    return out
