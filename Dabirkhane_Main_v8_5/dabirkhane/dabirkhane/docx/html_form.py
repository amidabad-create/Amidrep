"""تبدیل متن فرم‌های پروانه (DSL خطی @r/@h/@s/...) به HTML ساده برای چاپ و PDF با Qt.

HTML عمداً ساده است (جدول، پاراگراف، تصویر) تا موتور متن Qt آن را درست و راست‌به‌چپ رندر کند.
تصاویر با نام کلید (img1, img2, ...) در دیکشنری جداگانه برمی‌گردند.
"""
import re
from xml.sax.saxutils import escape

LINE_RE = re.compile(r'^@([A-Za-z]+|\[|\])(?:\[([\d, .]+)\])? ?(.*)$')
BORDER = '#222222'


def _txt(s):
    """متن با نشانگرهای پررنگ (\\u0001 … \\u0002) به HTML."""
    s = escape(str(s))
    s = s.replace('\u0001', '<b>').replace('\u0002', '</b>')
    return s


def _ratios(w, n):
    try:
        r = [float(x) for x in w.split(',')] if w else []
    except ValueError:
        r = []
    return r if len(r) == n else [1.0] * n


def _table(inner, border=0, bg=None, extra=''):
    b = ' border="%d" bordercolor="%s"' % (border, BORDER) if border else ' border="0"'
    return ('<table width="100%%" dir="rtl" cellspacing="0" cellpadding="4"%s%s style="border-collapse:collapse;%s">%s</table>'
            % (b, (' bgcolor="%s"' % bg) if bg else '', extra, inner))


def _p(text, size, bold=False, align='justify', before=0, after=3):
    return ('<p dir="rtl" align="%s" style="margin-top:%dpx;margin-bottom:%dpx;font-size:%.1fpt;%s">%s</p>'
            % (align, before, after, size, 'font-weight:bold;' if bold else '', _txt(text) if text else '&nbsp;'))


class _Ctx:
    def __init__(self, size, loader):
        self.size, self.loader, self.images = size, loader, {}

    def image(self, iid):
        if not self.loader or not iid:
            return None
        try:
            data = self.loader(int(iid))
        except (TypeError, ValueError):
            return None
        if not data:
            return None
        name = 'img%d' % (len(self.images) + 1)
        self.images[name] = data
        return name


def _render(lines, c):
    out, i, grid, gr = [], 0, [], None
    sz = c.size

    def flush():
        nonlocal grid
        if grid:
            n = len(gr)
            body = ''
            for cells, hdr in grid:
                cells = (cells + [''] * n)[:n]
                body += '<tr>' + ''.join('<td width="%d%%" align="center"%s>%s</td>' % (
                    round(100 * r / sum(gr)), ' bgcolor="#e6edef"' if hdr else '',
                    ('<b>%s</b>' % _txt(x)) if hdr else _txt(x)) for x, r in zip(cells, gr)) + '</tr>'
            out.append(_table(body, 1, extra='font-size:%.1fpt;' % max(sz - 1, 7)) + '<p style="margin:0;font-size:3pt">&nbsp;</p>')
            grid = []

    while i < len(lines):
        ln = lines[i].strip()
        i += 1
        m = LINE_RE.match(ln)
        if not m:
            flush()
            out.append(_p(ln, sz) if ln else '<p style="margin:0;font-size:4pt">&nbsp;</p>')
            continue
        k, w, t = m.group(1), m.group(2), m.group(3).strip()
        if k in ('G', 'g'):
            cells = [x.strip() for x in t.split('|')]
            if k == 'G' or gr is None:
                gr = _ratios(w, len(cells))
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
            out.append(_table('<tr><td>%s</td></tr>' % _render(lines[i:j], c), 1) + '<p style="margin:0;font-size:3pt">&nbsp;</p>')
            i = j + 1
        elif k in (']', 'x', 'sz'):
            if k == 'x' and t.strip():
                out.append(_p(t, max(sz - 2, 7), align='left'))
            continue
        elif k == 'small':
            out.append(_p(t, max(sz - 3, 7)))
        elif k == 'smallcenter':
            out.append(_p(t, max(sz - 3, 7), align='center'))
        elif k == 'pb':
            out.append('<p style="margin:0;page-break-after:always">&nbsp;</p>')
        elif k == 'B':
            out.append(_table('<tr><td align="center"><b>%s</b></td></tr>' % _txt(t), 1, bg='#eef3f5') + '<p style="margin:0;font-size:3pt">&nbsp;</p>')
        elif k == 'k':
            out.append(_table('<tr><td align="center" height="90"><b>%s</b></td></tr>' % _txt(t), 1))
        elif k == 'sf':
            ids = [x.strip() for x in (w or '0').split(',')]
            name = c.image(ids[0] if ids and ids[0].isdigit() else 0)
            out.append(_p(t, sz + 2, True, 'center', after=6))
            if name:
                out.append('<p align="center" style="margin:0"><img src="%s" width="640"/></p>' % name)
        elif k == 'sketch':
            ids = [x.strip() for x in (w or '0').split(',')]
            name = c.image(ids[0] if ids and ids[0].isdigit() else 0)
            left, _, right = t.partition('|')
            # عرض اختیاری به سانتی‌متر (ماده ۱۰ اصلاحات ۷٫۸) — حداکثر ۱۵ سانتی‌متر (۵۶۷px)
            wpx = 330
            if len(ids) > 2:
                try:
                    wpx = min(max(int(float(ids[2].replace('٫', '.')) * 37.8), 150), 567)
                except ValueError:
                    wpx = 330
            img = ('<p align="center" style="margin:0"><img src="%s" width="%d"/></p>' % (name, wpx)) if name else ''
            notes = ''.join('<p dir="rtl" style="margin:0 0 2px 0;font-size:%.1fpt;%s">%s</p>' % (max(sz - 3, 7), 'font-weight:bold;' if n == 0 else '', _txt(x.strip()))
                            for n, x in enumerate(right.split('//')))
            out.append(_table('<tr><td width="66%%"><p align="center" style="margin:0;font-weight:bold;font-size:%.1fpt">%s</p>%s</td><td width="34%%">%s</td></tr>'
                              % (max(sz - 2, 7), _txt(left.strip()), img, notes), 1))
        elif k == 'f':
            out.append(_p(t, 11, True))
        elif k == 't':
            out.append(_p(t, sz + 5, True, 'center', after=8))
        elif k == 'c':
            out.append(_p(t, sz + 2, True, 'center', before=4, after=4))
        elif k == 'h':
            out.append(_p(t, sz, True, before=3, after=2))
        elif k == 'owner':
            a, _, b = t.partition('|')
            out.append(_table('<tr><td align="right">%s</td><td align="left">%s</td></tr>' % (_txt(a.strip()), _txt(b.strip()))))
        elif k in ('r', 's'):
            cells = [x.strip() for x in t.split('|')]
            r = _ratios(w, len(cells))
            tot = sum(r)
            tds = ''.join('<td width="%d%%" align="%s">%s</td>' % (round(100 * x / tot), 'center' if k == 's' else 'right',
                                                                  ('<b>%s</b>' % _txt(cc)) if k == 's' else _txt(cc)) for cc, x in zip(cells, r))
            out.append(_table('<tr>%s</tr>' % tds, 0, extra='font-size:%.1fpt;' % sz) + ('<p style="margin:0;font-size:10pt">&nbsp;</p>' if k == 's' else ''))
        else:
            out.append(_p(t, sz))
    flush()
    return ''.join(out)


def render_html(txt, size_pt=None, image_loader=None, font='B Nazanin'):
    """(html، {نام تصویر: بایت‌ها}). size_pt پیش‌فرض را از «@sz» (نیم‌پوینت Word) می‌خواند."""
    txt = txt.replace('\r', '')
    if size_pt is None:
        m = re.search(r'(?m)^@sz (\d+)', txt)
        half = int(m.group(1)) if m else (28 if len(txt) < 1000 else 26 if len(txt) < 1800 else 24 if len(txt) < 2600 else 22)
        size_pt = half / 2.0
    c = _Ctx(size_pt, image_loader)
    body = _render(txt.split('\n'), c)
    html = ('<html><head><meta charset="utf-8"/></head><body dir="rtl" style="font-family:\'%s\',\'Tahoma\';font-size:%.1fpt">%s</body></html>'
            % (font, size_pt, body))
    return html, c.images
