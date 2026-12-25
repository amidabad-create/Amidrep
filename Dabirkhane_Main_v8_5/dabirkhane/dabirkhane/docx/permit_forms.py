"""رندر فرم‌های پروانه (DSL خطی @r/@h/@s/...) داخل قالب سربرگ Word."""
import io, os, re, zipfile
from xml.sax.saxutils import escape, unescape
from .lh_permit_data import LH_PERMIT_B64
from .letter import rich_runs, ltr_dates, mm, PAPER, build_docx
from .template_fill import PARTS, fill_xml, norm
from ..config import IMGDIR
from ..images import jpeg_size

FORM_FONT = None
_IMGS = []

def _runs(text, sz, bold):
    def mk(b, ltr):
        fnt = ('<w:rFonts w:ascii="%s" w:hAnsi="%s" w:cs="%s"/>' % (FORM_FONT, FORM_FONT, FORM_FONT)) if FORM_FONT else ''
        return (fnt + ('<w:b/><w:bCs/>' if (bold or b) else '') + '<w:sz w:val="%d"/><w:szCs w:val="%d"/>' % (sz, sz)
                + ('' if ltr else '<w:rtl/>') + '<w:lang w:bidi="fa-IR"/>')
    return rich_runs(text, mk, True)

def _para(text, sz, bold=False, jc=None, before=0, after=100, keep=False, exact=None):
    pp = '<w:keepNext/>' if keep else ''
    pp += '<w:bidi/>'
    if exact:
        pp += '<w:spacing w:before="0" w:after="0" w:line="%d" w:lineRule="exact"/>' % exact
    else:
        pp += '<w:spacing w:before="%d" w:after="%d" w:line="240" w:lineRule="auto"/>' % (before, after)
    if jc:
        pp += '<w:jc w:val="%s"/>' % jc
    return '<w:p><w:pPr>%s</w:pPr>%s</w:p>' % (pp, _runs(text, sz, bold) if text else '')

def _row(cells, ratios, sz, bold, jc, before):
    tot = float(sum(ratios))
    grid = ''.join('<w:gridCol w:w="%d"/>' % int(10200 * r / tot) for r in ratios)
    nb = ''.join('<w:%s w:val="nil"/>' % x for x in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'))
    x = ('<w:tbl><w:tblPr><w:bidiVisual/><w:tblW w:w="5000" w:type="pct"/><w:tblBorders>%s</w:tblBorders>'
         '<w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>%s</w:tblGrid><w:tr>') % (nb, grid)

    for i, (c, r) in enumerate(zip(cells, ratios)):
        align = jc[i] if isinstance(jc, list) else jc
        x += '<w:tc><w:tcPr><w:tcW w:w="%d" w:type="pct"/></w:tcPr>%s</w:tc>' % (
            int(5000 * r / tot), _para(c, sz, bold, align, before if before else 0, 40))

    x += '</w:tr></w:tbl>'
    return x + _para('', sz, exact=60)

LINE_RE = re.compile(r'^@([A-Za-z]+|\[|\])(?:\[([\d, .]+)\])? ?(.*)$')

def _bd(v='single'):
    return ''.join('<w:%s w:val="%s" w:sz="6" w:space="0" w:color="000000"/>' % (x, v)
                   for x in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'))

def _spacer():
    return '<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="60" w:lineRule="exact"/></w:pPr></w:p>'

def _grid(rows, ratios, sz):
    n = len(ratios)
    tot = float(sum(ratios))
    grid = ''.join('<w:gridCol w:w="%d"/>' % int(10200 * r / tot) for r in ratios)
    x = ('<w:tbl><w:tblPr><w:bidiVisual/><w:tblW w:w="5000" w:type="pct"/><w:tblBorders>%s</w:tblBorders>'
         '<w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>%s</w:tblGrid>') % (_bd(), grid)
    for cells, hdr in rows:
        cells = (cells + [''] * n)[:n]
        x += '<w:tr><w:trPr><w:cantSplit/></w:trPr>'
        for c, r in zip(cells, ratios):
            shd = '<w:shd w:val="clear" w:color="auto" w:fill="E6EDEF"/>' if hdr else ''
            x += '<w:tc><w:tcPr><w:tcW w:w="%d" w:type="pct"/>%s<w:vAlign w:val="center"/></w:tcPr>%s</w:tc>' % (
                int(5000 * r / tot), shd, _para(c, sz, hdr, 'center', after=30))
        x += '</w:tr>'
    return x + '</w:tbl>' + _spacer()

def _box(inner, sz, height=None, bd='single', shade=None):
    tr = '<w:trPr><w:trHeight w:val="%d" w:hRule="exact"/></w:trPr>' % height if height else ''
    return ('<w:tbl><w:tblPr><w:bidiVisual/><w:tblW w:w="5000" w:type="pct"/><w:tblBorders>%s</w:tblBorders>'
            '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:top w:w="60" w:type="dxa"/><w:left w:w="110" w:type="dxa"/>'
            '<w:bottom w:w="60" w:type="dxa"/><w:right w:w="110" w:type="dxa"/></w:tblCellMar></w:tblPr>'
            '<w:tblGrid><w:gridCol w:w="10200"/></w:tblGrid><w:tr>%s<w:tc><w:tcPr><w:tcW w:w="5000" w:type="pct"/>%s</w:tcPr>%s%s</w:tc></w:tr></w:tbl>%s'
            ) % (_bd(bd), tr, ('<w:shd w:val="clear" w:color="auto" w:fill="%s"/>' % shade) if shade else '', inner, _para('', sz, exact=40), _spacer())

def _img_xml(rid, cx, cy, idn):
    return ('<w:r><w:drawing><wp:inline xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
            'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" distT="0" distB="0" distL="0" distR="0">'
            '<wp:extent cx="%d" cy="%d"/><wp:docPr id="%d" name="Sketch %d"/><wp:cNvGraphicFramePr>'
            '<a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr><a:graphic>'
            '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr>'
            '<pic:cNvPr id="%d" name="sketch%d.jpg"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="%s"/>'
            '<a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>'
            ) % (cx, cy, idn, idn, idn, idn, rid, cx, cy)

def _sketch_full(w, t, sz):
    """کروکی تمام‌عرض در صفحه مستقل A4."""
    ids = [x.strip() for x in (w or '0').split(',')]
    iid = int(ids[0]) if ids and ids[0].isdigit() else 0
    height = int(ids[1]) if len(ids) > 1 and ids[1].isdigit() else 13500
    fn = os.path.join(IMGDIR, '%d.jpg' % iid) if iid else ''
    out = _para(t.strip(), sz + 3, True, 'center', after=180)
    if fn and os.path.exists(fn):
        with open(fn, 'rb') as f:
            data = f.read()
        pw, ph = jpeg_size(data)
        if pw and ph:
            maxw, maxh = 17.8, min(max(height / 567.0, 6), 16.0)   # ارتفاع مفید صفحه‌ی سربرگ‌دار حدود ۲۰٫۵ سانتی‌متر است
            sc = min(maxw / pw, maxh / ph)
            cx, cy = int(pw * sc * 360000), int(ph * sc * 360000)
            rid = 'rIdMapImg%d' % (len(_IMGS) + 1)
            _IMGS.append((rid, data))
            out += '<w:p><w:pPr><w:bidi/><w:spacing w:before="0" w:after="0"/><w:jc w:val="center"/></w:pPr>%s</w:p>' % _img_xml(rid, cx, cy, len(_IMGS))
    return out

def _sketch(w, t, sz):
    ids = [x.strip() for x in (w or '0').split(',')]
    iid = int(ids[0]) if ids[0].isdigit() else 0
    height = int(ids[1]) if len(ids) > 1 and ids[1].isdigit() else 5600
    # عرض اختیاری به سانتی‌متر (ماده ۱۰ اصلاحات ۷٫۸: کروکی فرم ۱۶ حداکثر ۱۵×۷ سانتی‌متر)
    maxw_cm = 10.6
    if len(ids) > 2:
        try:
            maxw_cm = min(max(float(ids[2].replace('٫', '.')), 4.0), 15.0)
        except ValueError:
            pass
    left, _, right = t.partition('|')
    inner = _para(left.strip(), sz - 2, True, 'center', after=60)
    fn = os.path.join(IMGDIR, '%d.jpg' % iid) if iid else ''
    if fn and os.path.exists(fn):
        with open(fn, 'rb') as f:
            data = f.read()
        pw, ph = jpeg_size(data)
        if pw and ph:
            maxw, maxh = maxw_cm, max(height / 567.0 - 1.6, 3)
            sc = min(maxw / pw, maxh / ph)
            cx, cy = int(pw * sc * 360000), int(ph * sc * 360000)
            rid = 'rIdMapImg%d' % (len(_IMGS) + 1)
            _IMGS.append((rid, data))
            inner += '<w:p><w:pPr><w:bidi/><w:spacing w:before="0" w:after="0"/><w:jc w:val="center"/></w:pPr>%s</w:p>' % _img_xml(rid, cx, cy, len(_IMGS))
    rc = ''.join(_para(x.strip(), sz - 3, bool(i == 0), after=40) for i, x in enumerate(right.split('//')))
    nb = ''.join('<w:%s w:val="single" w:sz="6" w:space="0" w:color="000000"/>' % x for x in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'))
    # ماده ۵ اصلاحات ۷٫۹: اگر ستون شرح (سمت چپ کادر) خالی باشد، کادر تصویر تمام‌عرض می‌شود
    # تا کروکی تا سقف ۱۵ سانتی‌متر کامل جا بگیرد (مثل فرم ۱۶).
    if not right.strip():
        return ('<w:tbl><w:tblPr><w:bidiVisual/><w:tblW w:w="5000" w:type="pct"/><w:tblBorders>%s</w:tblBorders><w:tblLayout w:type="fixed"/>'
                '<w:tblCellMar><w:top w:w="60" w:type="dxa"/><w:left w:w="100" w:type="dxa"/><w:bottom w:w="60" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tblCellMar></w:tblPr>'
                '<w:tblGrid><w:gridCol w:w="10200"/></w:tblGrid><w:tr><w:trPr><w:trHeight w:val="%d" w:hRule="atLeast"/></w:trPr>'
                '<w:tc><w:tcPr><w:tcW w:w="5000" w:type="pct"/></w:tcPr>%s%s</w:tc></w:tr></w:tbl>%s'
                ) % (nb, height, inner, _para('', sz, exact=40), _spacer())
    return ('<w:tbl><w:tblPr><w:bidiVisual/><w:tblW w:w="5000" w:type="pct"/><w:tblBorders>%s</w:tblBorders><w:tblLayout w:type="fixed"/>'
            '<w:tblCellMar><w:top w:w="60" w:type="dxa"/><w:left w:w="100" w:type="dxa"/><w:bottom w:w="60" w:type="dxa"/><w:right w:w="100" w:type="dxa"/></w:tblCellMar></w:tblPr>'
            '<w:tblGrid><w:gridCol w:w="6900"/><w:gridCol w:w="3300"/></w:tblGrid><w:tr><w:trPr><w:trHeight w:val="%d" w:hRule="atLeast"/></w:trPr>'
            '<w:tc><w:tcPr><w:tcW w:w="3400" w:type="pct"/></w:tcPr>%s%s</w:tc><w:tc><w:tcPr><w:tcW w:w="1600" w:type="pct"/></w:tcPr>%s%s</w:tc></w:tr></w:tbl>%s'
            ) % (nb, height, inner, _para('', sz, exact=40), rc, _para('', sz, exact=40), _spacer())

def render_lines(lines, sz):
    out, grid, gr = '', [], None
    def flush():
        nonlocal out, grid
        if grid:
            out += _grid(grid, gr, max(sz - 2, 20))
            grid = []
    i = 0
    while i < len(lines):
        ln = lines[i].strip()
        i += 1
        m = LINE_RE.match(ln)
        if not m:
            flush()
            out += _para(ln, sz, jc='both') if ln else _para('', sz, exact=140)
            continue
        k, w, t = m.group(1), m.group(2), m.group(3).strip()
        if k in ('G', 'g'):
            cells = [c.strip() for c in t.split('|')]
            if k == 'G' or gr is None:
                gr = [float(x) for x in w.split(',')] if w else [1.0] * len(cells)
            grid.append((cells, k == 'G'))
            continue
        flush()
        if k == '[':
            depth, j = 1, i
            while j < len(lines):
                tt = lines[j].strip()
                if tt.startswith('@['):
                    depth += 1
                elif tt.startswith('@]'):
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            out += _box(render_lines(lines[i:j], sz), sz)
            i = j + 1
        elif k == ']' or k in ('sz',):
            continue
        elif k == 'x':
            # ماده ۶/۱۱ اصلاحات ۷٫۹: خط «@x …» (شماره و تاریخ صادره فرم) در خروجی Word هم
            # مثل خروجی PDF نمایش داده می‌شود (قبلاً در Word حذف می‌شد).
            if t.strip():
                out += _para(t.strip(), max(sz - 2, 8), True, 'left', after=40)
            continue
        elif k == 'small':
            out += _para(t, int(w) if w else max(sz - 4, 16), jc='both')
        elif k == 'smallcenter':
            out += _para(t, int(w) if w else max(sz - 4, 16), jc='center')
        elif k == 'pb':
            out += '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'
        elif k == 'B':
            out += _box(_para(t, sz, True, 'center', after=40), sz, shade='EEF3F5')
        elif k == 'sketch':
            out += _sketch(w, t, sz)
        elif k == 'sf':
            out += _sketch_full(w, t, sz)
        elif k == 'k':
            out += _box(_para(t, sz, True, 'center', after=40), sz, height=int(w.split(',')[0]) if w else 5600)
        elif k == 'f':
            out += _para(t, 22, True, after=60)
        elif k == 't':
            out += _para(t, sz + 6, True, 'center', after=200)
        elif k == 'c':
            out += _para(t, sz + 2, True, 'center', before=120, after=100, keep=True)
        elif k == 'h':
            out += _para(t, sz, True, before=60, after=60, keep=True)
        elif k == 'owner':
            out += (
                '<w:p><w:pPr><w:bidi/>'
                '<w:tabs><w:tab w:val="right" w:pos="10000"/></w:tabs>'
                '<w:spacing w:after="100"/></w:pPr>'
                '<w:r>%s</w:r>'
                '<w:r><w:tab/></w:r>'
                '<w:r>%s</w:r></w:p>'
                % (
                    _runs(t.split('|')[0].strip(), sz, False),
                    _runs(t.split('|')[1].strip(), sz, False)
                )
            )
        elif k in ('r', 's'):
            cells = [c.strip() for c in t.split('|')]
            ratios = [float(x) for x in w.split(',')] if w else [1.0] * len(cells)
            if len(ratios) != len(cells):
                ratios = [1.0] * len(cells)
            aligns = ['right', 'left'] if k == 'r' and len(cells) == 2 and 'نام مالک:' in cells[0] else None
            out += _row(cells, ratios, sz, k == 's', 'center' if k == 's' else aligns, 200 if k == 's' else 0)
        else:
            out += _para(t, sz, jc='both')
    flush()
    return out

def render_form(txt, size=None):
    n = len(txt)
    sz = 28 if n < 1000 else 26 if n < 1800 else 24 if n < 2600 else 22
    mm_ = re.search(r'(?m)^@sz (\d+)', txt)
    if mm_:
        sz = int(mm_.group(1))
    if size:
        sz = int(size)
    return render_lines(txt.replace('\r', '').split('\n'), sz)

def inject_form(base, txt, m, font=None, size=None):
    global FORM_FONT, _IMGS
    FORM_FONT = font
    _IMGS = []
    nm = {norm(k): v for k, v in m.items()}
    zin = zipfile.ZipFile(io.BytesIO(base))
    bio = io.BytesIO()
    body = render_form(txt, size)
    imgs = list(_IMGS)
    FORM_FONT = None
    seen_rels = False
    with zipfile.ZipFile(bio, 'w', zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            raw = zin.read(item.filename)
            if item.filename == 'word/document.xml':
                x = raw.decode('utf-8')
                a = x.index('<w:body>') + len('<w:body>')
                b = x.rindex('<w:sectPr')
                raw = (x[:a] + body + x[b:]).encode('utf-8')
            elif item.filename == '[Content_Types].xml' and imgs:
                x = raw.decode('utf-8')
                if 'Extension="jpeg"' not in x:
                    x = x.replace('<Default ', '<Default Extension="jpeg" ContentType="image/jpeg"/><Default ', 1)
                raw = x.encode('utf-8')
            elif item.filename == 'word/_rels/document.xml.rels' and imgs:
                seen_rels = True
                x = raw.decode('utf-8')
                add = ''.join('<Relationship Id="%s" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/%s.jpeg"/>' % (r, r) for r, _ in imgs)
                raw = x.replace('</Relationships>', add + '</Relationships>').encode('utf-8')
            elif PARTS.match(item.filename):
                raw = fill_xml(raw.decode('utf-8'), nm, set(), set()).encode('utf-8')
            zout.writestr(item, raw)
        if imgs:
            if not seen_rels:
                add = ''.join('<Relationship Id="%s" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/%s.jpeg"/>' % (r, r) for r, _ in imgs)
                zout.writestr('word/_rels/document.xml.rels', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + add + '</Relationships>')
            for r, data in imgs:
                zout.writestr('word/media/%s.jpeg' % r, data)
    return bio.getvalue()
