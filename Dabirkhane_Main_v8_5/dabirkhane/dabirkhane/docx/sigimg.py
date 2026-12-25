"""درج تصویر امضا و مهر در فایل Word به‌جای نشانه‌های موقت (جایگزین مارکر «امضا» / «مهر»).

حالت «امضا + مهر با هم»: دو تصویر لایه‌گذاری‌شده در یک نقطه — لایه‌ی پایین نام امضاکننده (متن)،
لایه‌ی دوم مهر (تصویر پشت متن) و لایه‌ی بالایی امضا (تصویر روی متن).
"""
import io, re, zipfile
from xml.sax.saxutils import escape
from ..images import jpeg_size

TOKENS = {'sig': '\u2063SIG\u2063', 'stamp': '\u2063STAMP\u2063'}   # نویسه‌ی نامرئی؛ در متن عادی نمی‌آید
EMU_MM = 36000
COLUMN_MM = 174   # عرض ستون متن A4 با حاشیه‌ی معمول؛ برای وسط‌چین کردن لایه‌ها

NS = ('xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')


def _pic(rid, cx, cy, n):
    return ('<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic><pic:nvPicPr>'
            '<pic:cNvPr id="%d" name="layer%d.jpg"/><pic:cNvPicPr/></pic:nvPicPr><pic:blipFill><a:blip r:embed="%s"/>'
            '<a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
            ) % (9000 + n, n, rid, cx, cy)


def _run(rid, cx, cy, n):
    return ('<w:r><w:drawing><wp:inline ' + NS + ' distT="0" distB="0" distL="0" distR="0">'
            '<wp:extent cx="%d" cy="%d"/><wp:docPr id="%d" name="Signature %d"/><wp:cNvGraphicFramePr>'
            '<a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>%s</wp:inline></w:drawing></w:r>'
            ) % (cx, cy, 9000 + n, n, _pic(rid, cx, cy, n))


def _anchor(rid, cx, cy, n, behind, z, offx):
    return ('<w:r><w:drawing><wp:anchor ' + NS + ' distT="0" distB="0" distL="0" distR="0" simplePos="0" '
            'relativeHeight="%d" behindDoc="%d" locked="0" layoutInCell="1" allowOverlap="1">'
            '<wp:simplePos x="0" y="0"/>'
            '<wp:positionH relativeFrom="column"><wp:posOffset>%d</wp:posOffset></wp:positionH>'
            '<wp:positionV relativeFrom="paragraph"><wp:posOffset>0</wp:posOffset></wp:positionV>'
            '<wp:extent cx="%d" cy="%d"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapNone/>'
            '<wp:docPr id="%d" name="Layer %d"/><wp:cNvGraphicFramePr>'
            '<a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>%s</wp:anchor></w:drawing></w:r>'
            ) % (z, 1 if behind else 0, offx, cx, cy, 9000 + n, n, _pic(rid, cx, cy, n))


def _scaled(data, max_w_mm, max_h_mm):
    w, h = jpeg_size(data)
    w, h = (w or 300), (h or 150)
    k = min(max_w_mm / w, max_h_mm / h)
    return int(w * k * EMU_MM), int(h * k * EMU_MM)


_P_RE = re.compile(r'<w:p[ >][\s\S]*?</w:p>', re.S)
_PPR_RE = re.compile(r'^<w:p(?: [^>]*)?>(\s*<w:pPr>[\s\S]*?</w:pPr>)?', re.S)


def embed(docx, images, max_h_mm=28, max_w_mm=45, mode='both', name=''):
    """images: {'sig': jpeg_bytes, 'stamp': jpeg_bytes}؛ نشانه‌ها با تصویر جایگزین می‌شوند و
    نشانه‌ی بدون تصویر پاک می‌شود. mode: both = لایه‌بندی نام/مهر/امضا، sig یا stamp = فقط همان."""
    zin = zipfile.ZipFile(io.BytesIO(docx))
    doc = zin.read('word/document.xml').decode('utf-8')
    if not any(t in doc for t in TOKENS.values()):
        return docx
    media, n = [], 0
    layered = mode == 'both' and images.get('sig') and images.get('stamp')
    if layered:
        # پاراگرافی که نشانه‌ی امضا دارد با لایه‌ها جایگزین می‌شود؛ نشانه‌ی مهر حذف می‌شود
        m = _P_RE.search(doc)
        target = None
        for pm in _P_RE.finditer(doc):
            if TOKENS['sig'] in pm.group(0):
                target = pm
                break
        if target is not None:
            n += 1
            sw, sh = _scaled(images['sig'], 34, 22)
            n += 1
            tw, th = _scaled(images['stamp'], 40, 28)
            pm = _PPR_RE.match(target.group(0))
            ppr = pm.group(1) or ''
            off_s = max(0, (COLUMN_MM * EMU_MM - sw) // 2)
            off_t = max(0, (COLUMN_MM * EMU_MM - tw) // 2)
            rid_s = 'rIdSig%d' % (len(media) + 1)
            media.append((rid_s, images['sig']))
            rid_t = 'rIdSig%d' % (len(media) + 1)
            media.append((rid_t, images['stamp']))
            name_html = ''
            if (name or '').strip():
                name_html = '<w:r><w:rPr><w:b/><w:bCs/></w:rPr><w:t xml:space="preserve">%s</w:t></w:r>' % escape(name.strip())
            repl = ('<w:p>' + ppr + _anchor(rid_t, tw, th, n - 1, True, 1, off_t)
                    + _anchor(rid_s, sw, sh, n, False, 3, off_s) + name_html + '</w:p>')
            doc = doc[:target.start()] + repl + doc[target.end():]
        doc = doc.replace(TOKENS['sig'], '').replace(TOKENS['stamp'], '')
    else:
        for key, tok in TOKENS.items():
            data = images.get(key)
            if mode == 'sig' and key == 'stamp':
                data = None
            if mode == 'stamp' and key == 'sig':
                data = None
            while tok in doc:
                m = re.search(r'(<w:r(?: [^>]*)?>)(<w:rPr>(?:(?!</w:rPr>).)*</w:rPr>)?<w:t(?: [^>]*)?>([^<]*)' + re.escape(tok) + r'([^<]*)</w:t></w:r>', doc, re.S)
                if not m:
                    doc = doc.replace(tok, '', 1)
                    continue
                before, after = m.group(3), m.group(4)
                rp = m.group(2) or ''
                rep = ''
                if before:
                    rep += '%s%s<w:t xml:space="preserve">%s</w:t></w:r>' % (m.group(1), rp, before)
                if data:
                    n += 1
                    cx, cy = _scaled(data, max_w_mm, max_h_mm)
                    rid = 'rIdSig%d' % n
                    media.append((rid, data))
                    rep += _run(rid, cx, cy, n)
                if after:
                    rep += '%s%s<w:t xml:space="preserve">%s</w:t></w:r>' % (m.group(1), rp, after)
                doc = doc[:m.start()] + rep + doc[m.end():]
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, 'w', zipfile.ZIP_DEFLATED) as zout:
        for it in zin.infolist():
            raw = zin.read(it.filename)
            if it.filename == 'word/document.xml':
                raw = doc.encode('utf-8')
            elif it.filename == '[Content_Types].xml' and media and b'Extension="jpeg"' not in raw:
                raw = raw.replace(b'<Default ', b'<Default Extension="jpeg" ContentType="image/jpeg"/><Default ', 1)
            elif it.filename == 'word/_rels/document.xml.rels' and media:
                add = ''.join('<Relationship Id="%s" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/%s.jpeg"/>' % (r, r) for r, _ in media)
                raw = raw.decode('utf-8').replace('</Relationships>', add + '</Relationships>').encode('utf-8')
            zout.writestr(it, raw)
        names = set(zin.namelist())
        if media and 'word/_rels/document.xml.rels' not in names:
            add = ''.join('<Relationship Id="%s" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/%s.jpeg"/>' % (r, r) for r, _ in media)
            zout.writestr('word/_rels/document.xml.rels', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + add + '</Relationships>')
        for r, data in media:
            zout.writestr('word/media/%s.jpeg' % r, data)
    return bio.getvalue()
