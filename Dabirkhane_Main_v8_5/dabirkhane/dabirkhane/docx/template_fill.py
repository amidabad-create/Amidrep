"""پر کردن قالب‌های Word کاربر با مارکرهای {{نام}}."""
import io, re, zipfile
from xml.sax.saxutils import escape, unescape
from .letter import ltr_dates

PARTS = re.compile(r'^word/(document|header\d*|footer\d*)\.xml$')
PARA_RE = re.compile(r'<w:p[ >].*?</w:p>', re.S)
TN_RE = re.compile(r'(<w:t(?: [^>]*)?>)(.*?)(</w:t>)', re.S)
MK = '[\u200e\u200f\u202a-\u202e\u2066-\u2069]*'
# هر دو شکل {{نام}} و }}نام{{ (که با کیبورد فارسی تایپ می‌شود) و علامت‌های جهت‌دهی پنهان پذیرفته می‌شود
PH_RE = re.compile('[{}]' + MK + '[{}]' + MK + '([^{}]+?)' + MK + '[{}]' + MK + '[{}]')
MARKS = '\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069'
BRK = '</w:t><w:br/><w:t xml:space="preserve">'

def norm(k):
    k = ''.join(c for c in str(k) if c not in MARKS)
    k = k.replace('ي', 'ی').replace('ك', 'ک')
    return ' '.join(k.split())

TOK_RE = re.compile(r'<w:p[ >]|</w:p>|(<w:t(?: [^>]*)?>)(.*?)(</w:t>)', re.S)
RPR_RE = re.compile(r'<w:rPr>.*?</w:rPr>', re.S)
UNESC = {'&quot;': '"', '&apos;': "'"}

def iter_paragraphs(xml):
    stack, paras = [], []
    for t in TOK_RE.finditer(xml):
        g = t.group(0)
        if g.startswith('</w:p'):
            if stack:
                pp = stack.pop()
                pp['e'] = t.end()
                paras.append(pp)
        elif t.group(1) is None:
            stack.append({'s': t.start(), 'n': []})
        elif stack:
            stack[-1]['n'].append(t)
    return paras

def _bold(r):
    if '<w:b/>' in r or '<w:b ' in r:
        return r
    if not r:
        return '<w:rPr><w:b/><w:bCs/></w:rPr>'
    m = re.search(r'<w:rFonts[^>]*/>', r) or re.search(r'<w:rStyle[^>]*/>', r)
    i = m.end() if m else r.index('<w:rPr>') + 7
    return r[:i] + '<w:b/><w:bCs/>' + r[i:]

def _noltr(r):
    return re.sub(r'<w:rtl(?: [^>]*)?/>', '', r)

def _emit(op, t, rpr, popen, can_split):
    if 'xml:space' not in op:
        op = op[:-1] + ' xml:space="preserve">'
    out, bold, ltr, buf = op, False, False, ''
    def ropen():
        r = rpr
        if bold:
            r = _bold(r)
        if ltr:
            r = _noltr(r)
        return '<w:r>' + r + '<w:t xml:space="preserve">'
    for tk in re.split('([\x00-\x04])', t):
        if tk == '':
            continue
        if tk == '\x00':
            if can_split:
                out += escape(buf) + '</w:t></w:r></w:p>' + popen + ropen()
            else:
                out += escape(buf) + '</w:t><w:br/><w:t xml:space="preserve">'
            buf = ''
        elif tk in ('\x01', '\x02', '\x03', '\x04'):
            out += escape(buf) + '</w:t></w:r>'
            buf = ''
            if tk == '\x01': bold = True
            elif tk == '\x02': bold = False
            elif tk == '\x03': ltr = True
            else: ltr = False
            out += ropen()
        else:
            buf += tk
    return out + escape(buf) + '</w:t>'

def fill_xml(xml, m, found, unf, collect=True):
    edits = []
    for P in iter_paragraphs(xml):
        nodes = P['n']
        if not nodes:
            continue
        texts = [unescape(n.group(2), UNESC) for n in nodes]
        orig = list(texts)
        full = ''.join(texts)
        if not PH_RE.search(full):
            continue
        off, p = [], 0
        for t in texts:
            off.append(p)
            p += len(t)
        ms = [(x.start(), x.end(), norm(x.group(1))) for x in PH_RE.finditer(full)]
        for s_, e_, k in reversed(ms):
            if collect:
                found.add(k)
            val = m.get(k)
            if val is None:
                # ماده ۱۰ اصلاحات ۷٫۹: مارکر با فاصله هم‌ارز زیرخط است (عنوان مزایا ≡ عنوان_مزایا)
                val = m.get(k.replace(' ', '_'))
                if val is None and '_' in k:
                    val = m.get(k.replace('_', ' '))
            if val is None or str(val).strip() == '':
                if k == 'لوگو' or k.replace('_', ' ') == 'لوگو':
                    # ماده ۱۵: اگر لوگو بارگذاری نشده باشد، مارکر آن خالی می‌ماند (نقطه‌چین نمی‌گیرد)
                    val = ''
                elif collect:
                    unf.add(k)
                    val = '...............'  # برای مشخصات واردنشده، جای خالی در فرم Word حفظ می‌شود
                elif val is None:
                    val = ''   # در سطرهای حلقه مقدار ناموجود خالی می‌ماند (مثلاً کسوراتِ ردیف مزایا)
            i0 = i1 = -1
            for j, t in enumerate(texts):
                if i0 < 0 and off[j] <= s_ < off[j] + len(t):
                    i0 = j
                if off[j] < e_ <= off[j] + len(t):
                    i1 = j
            if i0 < 0 or i1 < 0:
                continue
            tx = texts[i0]
            before = tx[:s_ - off[i0]]
            if i0 == i1:
                after = tx[e_ - off[i0]:]
            else:
                after = ''
                for j in range(i0 + 1, i1):
                    texts[j] = ''
                texts[i1] = texts[i1][e_ - off[i1]:]
            texts[i0] = before + '\x00'.join(ltr_dates(val).split('\n')) + after
        pxml = xml[P['s']:P['e']]
        pm = re.match(r'(<w:p(?: [^>]*)?>)(\s*<w:pPr>.*?</w:pPr>)?', pxml, re.S)
        popen = pm.group(1) + (pm.group(2) or '')
        can_split = (not re.search(r'<w:(hyperlink|fldSimple|sdt|ins|del|smartTag)[ >]', pxml)) and '<w:sectPr' not in popen
        for n, t, o in zip(nodes, texts, orig):
            if t == o:
                continue
            rs = max(xml.rfind('<w:r>', 0, n.start()), xml.rfind('<w:r ', 0, n.start()))
            rm = RPR_RE.search(xml, rs, n.start()) if rs >= P['s'] else None
            edits.append((n.start(), n.end(), _emit(n.group(1), t, rm.group(0) if rm else '', popen, can_split)))
    for a, b, new in sorted(edits, reverse=True):
        xml = xml[:a] + new + xml[b:]
    return xml

def template_text(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    out = ''
    for name in z.namelist():
        if PARTS.match(name):
            xml = z.read(name).decode('utf-8')
            for P in iter_paragraphs(xml):
                out += ''.join(unescape(n.group(2), UNESC) for n in P['n']) + '\n'
    return out

TR_RE = re.compile(r'<w:tr[ >].*?</w:tr>', re.S)
ROW_KEY = 'نام حاضر'


def _marker_keys(text):
    """نام مارکرهای {{...}} درون متن یک سطر (نرمال‌شده)؛ فاصله ↔ زیرخط هم‌ارز است
    (ماده ۱۰ اصلاحات ۷٫۹: «عنوان مزایا» با فاصله، همان «عنوان_مزایا» است)."""
    out = set()
    for m_ in PH_RE.finditer(text):
        k = norm(m_.group(1))
        out.add(k)
        out.add(k.replace(' ', '_'))
    return out


def repeat_rows(xml, rows, m, found, unf, loops=None):
    """تکرار سطرهای جدول:
    * سطرهای دارای «نام حاضر» با rows تکرار می‌شوند (حضور و غیاب — رفتار قبلی)؛
    * سطرهای دارای مارکرهای حلقه (مثل عنوان_مزایا/مبلغ_مزایا/عنوان_کسورات/مبلغ_کسورات)
      با سطرهای هر حلقه تکرار می‌شوند — ماده ۱۰ اصلاحات ۷٫۹ (قالب Word فیش حقوقی)."""
    loops = loops or []

    def one(match):
        tr = match.group(0)
        text = ''.join(unescape(n.group(2), UNESC) for n in TN_RE.finditer(tr))
        text = re.sub('[' + MARKS + ']', '', text)
        keys = _marker_keys(text)
        if ROW_KEY in keys and rows:
            return ''.join(fill_xml(tr, {**m, **{norm(k): v for k, v in r.items()}}, found, unf, collect=False) for r in rows)
        for lp in loops:
            lk = {norm(k) for k in lp['keys']}
            if keys & lk and lp['rows']:
                return ''.join(fill_xml(tr, {**m, **{norm(k2): v for k2, v in r.items()}}, found, unf, collect=False)
                               for r in lp['rows'])
        return tr
    return TR_RE.sub(one, xml)

def fill_docx(data, m, rows = None, loops = None):
    found, unf = set(), set()
    if any(norm(k) == 'لوگو' and str(v or '').startswith('IMG:') for k, v in (m or {}).items()):
        # ماده ۱۵ اصلاحات ۸٫۰: مارکر {{لوگو}} در قالب Word با تصویر لوگو جایگزین می‌شود
        img = next(str(v)[4:] for k, v in m.items() if norm(k) == 'لوگو' and str(v or '').startswith('IMG:'))
        data = inject_logo_image(data, img)
    zin = zipfile.ZipFile(io.BytesIO(data))
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, 'w', zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            raw = zin.read(item.filename)
            if PARTS.match(item.filename):
                xml = raw.decode('utf-8')
                if rows or loops:
                    xml = repeat_rows(xml, rows or [], m, found, unf, loops=loops)
                raw = fill_xml(xml, m, found, unf).encode('utf-8')
            zout.writestr(item, raw)
    return bio.getvalue(), found, unf


_IMG_RUN = ('<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
            '<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent l="0" t="0" r="0" b="0"/>'
            '<wp:docPr id="{did}" name="logo{did}"/>'
            '<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"/></wp:cNvGraphicFramePr>'
            '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
            '<pic:nvPicPr><pic:cNvPr id="{did}" name="logo{did}"/><pic:cNvPicPr/></pic:nvPicPr>'
            '<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            '<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData>'
            '</a:graphic></wp:inline></w:drawing></w:r>')


def inject_logo_image(data, image_bytes, height_cm=2.0):
    """قالب Word (ماده ۱۵ اصلاحات ۸٫۰): پاراگراف دارای مارکر {{لوگو}} با تصویر لوگو جایگزین می‌شود.
    چند مارکر (سربرگ/متن) پشتیبانی می‌شود؛ روابط و Content_Types قالب حفظ می‌شوند."""
    import io as _io
    pw = ph = None
    try:
        from .permit_forms import jpeg_size
        pw, ph = jpeg_size(image_bytes)
    except Exception:
        pw = ph = None
    h_cm = max(0.8, min(float(height_cm or 2.0), 4.0))
    cy = int(h_cm * 360000)
    cx = int(cy * pw / ph) if (pw and ph) else int(cy * 1.2)
    zin = zipfile.ZipFile(_io.BytesIO(data))
    buf = _io.BytesIO()
    img_name = 'media/logo.jpg'
    did = 900
    handled_rels = set()
    # تعیین اولیه‌ی Content_Types (فقط یک‌بار نوشته می‌شود — ماده ۱۵)
    new_ct = None
    try:
        _ct = zin.read('[Content_Types].xml').decode('utf-8')
        if 'jpg' not in _ct:
            new_ct = _ct.replace('</Types>', '<Default Extension="jpg" ContentType="image/jpeg"/></Types>')
            handled_rels.add('[Content_Types].xml')
    except KeyError:
        new_ct = None
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            if item.filename in handled_rels:
                continue          # روابط/Content_Types ویرایش‌شده‌ی لوگو در پایان نوشته می‌شوند
            raw = zin.read(item.filename)
            pm = PARTS.match(item.filename)
            if pm and 'لوگو'.encode('utf-8') in raw:
                part = item.filename
                folder = part.rsplit('/', 1)[0] if '/' in part else 'word'
                xml = raw.decode('utf-8')
                hits = []
                for P in iter_paragraphs(xml):
                    txt = ''.join(unescape(n.group(2), UNESC) for n in P['n'])
                    keys = {norm(x.group(1)) for x in PH_RE.finditer(txt)}
                    if 'لوگو' in keys:
                        hits.append(P)
                if hits:
                    rels_path = folder + '/_rels/' + part.split('/')[-1] + '.rels'
                    rels_xml = ''
                    try:
                        rels_xml = zin.read(rels_path).decode('utf-8')
                    except KeyError:
                        rels_xml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                                    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                    '</Relationships>')
                    adds = []
                    # از انتهای متن به ابتدا جایگزینی می‌شود تا مکان‌ها معتبر بمانند
                    for P in reversed(hits):
                        did += 1
                        rid = 'rIdLogo%d' % did
                        pxml = xml[P['s']:P['e']]
                        pm2 = re.match(r'(<w:p(?: [^>]*)?>)(\s*<w:pPr>.*?</w:pPr>)?', pxml, re.S)
                        popen = pm2.group(1) + (pm2.group(2) or '')
                        run = _IMG_RUN.replace('{cx}', str(cx)).replace('{cy}', str(cy)).replace('{did}', str(did)).replace('{rid}', rid)
                        xml = xml[:P['s']] + popen + run + '</w:p>' + xml[P['e']:]
                        adds.append(rid)
                    if adds:
                        rels_xml = rels_xml.replace('</Relationships>', ''.join(
                            '<Relationship Id="%s" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="%s"/>'
                            % (rid, img_name) for rid in adds) + '</Relationships>')
                        raw = xml.encode('utf-8')
                        zout.writestr(item, raw)
                        zout.writestr(rels_path, rels_xml.encode('utf-8'))
                        handled_rels.add(rels_path)
                        continue
            zout.writestr(item, raw)
        if did > 900:
            zout.writestr('word/' + img_name, image_bytes)
            if new_ct is not None:
                zout.writestr('[Content_Types].xml', new_ct.encode('utf-8'))
    return buf.getvalue()

def scan_vars(data):
    z = zipfile.ZipFile(io.BytesIO(data))
    out = []
    for name in z.namelist():
        if not PARTS.match(name):
            continue
        xml = z.read(name).decode('utf-8')
        for P in iter_paragraphs(xml):
            txt = ''.join(unescape(n.group(2), UNESC) for n in P['n'])
            for x in PH_RE.finditer(txt):
                k = norm(x.group(1))
                if k not in out:
                    out.append(k)
    return out
