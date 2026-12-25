"""ساخت نامه‌های Word از بلوک‌های ساده (سربرگ، پاراگراف، جدول)."""
import io, re, zipfile
from xml.sax.saxutils import escape, unescape

HEX = re.compile(r'^[0-9A-Fa-f]{6}$')
DATE_RE = re.compile('(?<![\\d۰-۹])([\\d۰-۹]{2,4}[/\\-.][\\d۰-۹]{1,2}[/\\-.][\\d۰-۹]{1,4})(?![\\d۰-۹])')

_DATE_RE = re.compile(r'[0-9۰-۹]{1,4}(?:/[0-9۰-۹]{1,4}){2}')


def ltr_dates(s):
    """تاریخ شمسی را بین دو علامت LRM (\\u200e) می‌گذارد تا Word سال/ماه/روز را از چپ به راست و بدون به‌هم‌ریختن
    بقیه‌ی متن نشان دهد (روش تست‌شده در Word)."""
    return _DATE_RE.sub(lambda m: '\u200e' + m.group(0) + '\u200e', str(s))


def rich_runs(text, mk_rp, brk=False):
    out, bold, ltr, buf = [], False, False, ''
    def flush():
        nonlocal buf
        if buf == '':
            return
        parts = buf.split('//') if brk else [buf]
        if len(parts) > 1:
            parts = [x.rstrip() if i == 0 else x.lstrip() if i == len(parts) - 1 else x.strip() for i, x in enumerate(parts)]
        body = '</w:t><w:br/><w:t xml:space="preserve">'.join(escape(x) for x in parts)
        out.append('<w:r><w:rPr>%s</w:rPr><w:t xml:space="preserve">%s</w:t></w:r>' % (mk_rp(bold, ltr), body))
        buf = ''
    for tk in re.split('([\x01-\x04])', ltr_dates(text)):
        if tk == '\x01' or tk == '\x02' or tk == '\x03' or tk == '\x04':
            flush()
            if tk == '\x01': bold = True
            elif tk == '\x02': bold = False
            elif tk == '\x03': ltr = True
            else: ltr = False
        else:
            buf += tk
    flush()
    return ''.join(out)

PAPER = {'A4': (210, 297), 'A5': (148, 210), 'A3': (297, 420), 'Letter': (216, 279)}

def mm(v):
    return int(round(float(v) * 56.693))

def para(t, o, font, fs):
    z = int(o.get('z') or fs * 2)
    pp = ''
    bd = o.get('bd')
    if bd and HEX.match(bd):
        pp += '<w:pBdr><w:bottom w:val="single" w:sz="12" w:space="4" w:color="%s"/></w:pBdr>' % bd
    sh = o.get('sh')
    if sh and HEX.match(sh):
        pp += '<w:shd w:val="clear" w:color="auto" w:fill="%s"/>' % sh
    pp += '<w:bidi/><w:spacing w:before="%d" w:after="%d" w:line="360" w:lineRule="auto"/>' % (
        int(o.get('bf', 0)), int(o.get('af', 120)))
    if o.get('j') in ('center', 'both', 'right', 'left'):
        pp += '<w:jc w:val="%s"/>' % o['j']
    c = o.get('c')
    def mk(bold, ltr):
        rp = '<w:rFonts w:ascii="%s" w:hAnsi="%s" w:cs="%s"/>' % (font, font, font)
        if o.get('b') or bold:
            rp += '<w:b/><w:bCs/>'
        if c and HEX.match(c):
            rp += '<w:color w:val="%s"/>' % c
        rp += '<w:sz w:val="%d"/><w:szCs w:val="%d"/>' % (z, z)
        return rp + ('' if ltr else '<w:rtl/>')
    return '<w:p><w:pPr>%s</w:pPr>%s</w:p>' % (pp, rich_runs(str(t), mk))

def table(rows, font, fs):
    n = max(len(r) for r in rows)
    bd = ''.join('<w:%s w:val="single" w:sz="4" w:space="0" w:color="000000"/>' % s
                 for s in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'))
    x = '<w:tbl><w:tblPr><w:bidiVisual/><w:tblW w:w="5000" w:type="pct"/><w:tblBorders>%s</w:tblBorders></w:tblPr>' % bd
    x += '<w:tblGrid>' + '<w:gridCol w:w="2000"/>' * n + '</w:tblGrid>'
    for i, r in enumerate(rows):
        x += '<w:tr>'
        for c in r:
            o = {'af': 40}
            if i == 0:
                o.update({'b': 1, 'j': 'center'})
            x += '<w:tc><w:tcPr><w:tcW w:w="0" w:type="auto"/></w:tcPr>%s</w:tc>' % para(c, o, font, fs)
        x += '</w:tr>'
    return x + '</w:tbl>' + para('', {}, font, fs)

def build_docx(blocks, lh, cfg):
    font = escape(str(cfg.get('font') or 'B Nazanin'), {'"': '&quot;'})
    fs = int(cfg.get('fs') or 14)
    body = ''
    for b in blocks:
        if 'p' in b:
            body += para(b['p'], b.get('o') or {}, font, fs)
        elif 'tb' in b:
            body += table(b['tb'], font, fs)
        elif 'br' in b:
            body += '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'
    sz = cfg.get('sz') or 'A4'
    if sz == 'custom':
        w, h = float(cfg.get('cw') or 210), float(cfg.get('ch') or 297)
    else:
        w, h = PAPER.get(sz, PAPER['A4'])
    m = mm(cfg.get('margin')) if cfg.get('margin') else (mm(22) if str(lh) == '2' else mm(18))
    pb = ''
    if str(lh) == '2':
        pb = '<w:pgBorders w:offsetFrom="page">' + ''.join(
            '<w:%s w:val="double" w:sz="12" w:space="24" w:color="0F4C5C"/>' % s
            for s in ('top', 'left', 'bottom', 'right')) + '</w:pgBorders>'
    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>%s'
           '<w:sectPr><w:pgSz w:w="%d" w:h="%d"/><w:pgMar w:top="%d" w:right="%d" w:bottom="%d" w:left="%d" '
           'w:header="720" w:footer="720" w:gutter="0"/>%s<w:bidi/></w:sectPr></w:body></w:document>'
           ) % (body, mm(w), mm(h), m, m, m, m, pb)
    H = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', H + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr('_rels/.rels', H + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr('word/document.xml', doc)
    return bio.getvalue()
