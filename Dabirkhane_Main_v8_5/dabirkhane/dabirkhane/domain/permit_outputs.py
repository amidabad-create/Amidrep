"""خروجی‌های پروانه: «نسخه‌ی کامل» (آرشیو PDF) و «نسخه‌ی فشرده‌ی چاپی».

نسخه‌ی فشرده همان قالب فرم است ولی:
  * ردیف/ستونی که همه‌ی مقادیرش خالی است حذف می‌شود (مثلاً مهندس دوم یا تأسیسات، وکیل)؛
    محل نام و امضای او هم با همان ستون حذف می‌شود، ولی حداقل یک محل امضا در هر بلوک می‌ماند؛
  * به‌جای فهرست همه‌ی گزینه‌ها فقط گزینه‌ی انتخاب‌شده چاپ می‌شود؛
  * شکست صفحه‌ها برداشته می‌شود، فاصله‌ها کم می‌شود و اندازه‌ی قلم از روی حجم محتوا طوری انتخاب می‌شود
    که خوانایی حفظ شود (حداقل ۸ و پیش‌فرض ۱۰ تا ۱۱ پوینت)؛
  * اگر کروکی ندارد، کادر کروکی حذف می‌شود.
نسخه‌ی کامل هیچ اطلاعاتی را حذف نمی‌کند.
"""
import re

from .textutil import norm_key
from .variables import _VAR_RE, apply_conditions, fill

_ROW_RE = re.compile(r'^@([rg])(\[[\d, .]+\])? ?(.*)$')
_SIG = 'امضاء'


def _placeholders(cell):
    return [m.group(1).strip() for m in _VAR_RE.finditer(cell)]


def _empty_cell(cell, V):
    """True اگر سلول متغیر دارد و همه‌ی متغیرهایش بی‌مقدار است."""
    keys = _placeholders(cell)
    return bool(keys) and all(not str(V.get(k) or '').strip() for k in keys)


def _is_sig(cell):
    return cell.strip().startswith(_SIG) and not _placeholders(cell)


def _split(line):
    m = _ROW_RE.match(line)
    if not m:
        return None
    cells = [c.strip() for c in m.group(3).split('|')]
    return m.group(1), m.group(2), cells


def _join(kind, weights, cells):
    ws = ''
    if weights:
        parts = [x.strip() for x in weights[1:-1].split(',')]
        ws = weights
    return '@%s%s %s' % (kind, ws, ' | '.join(cells))


def _prune_rows(lines, V):
    """حذف سلول‌های بی‌مقدار، همگام‌سازی ستون‌ها در هر بلوک پیوسته‌ی @r و حذف ردیف‌های تهی."""
    out, i = [], 0
    while i < len(lines):
        if _ROW_RE.match(lines[i]) and lines[i].startswith('@r'):
            j = i
            block = []
            while j < len(lines) and lines[j].startswith('@r') and _ROW_RE.match(lines[j]):
                block.append(_split(lines[j]))
                j += 1
            out.extend(_prune_block(block, V))
            i = j
        elif lines[i].startswith('@g') or lines[i].startswith('@G'):
            j = i
            grid = []
            while j < len(lines) and (lines[j].startswith('@g') or lines[j].startswith('@G')):
                grid.append(lines[j])
                j += 1
            out.extend(_prune_grid(grid, V))
            i = j
        else:
            out.append(lines[i])
            i += 1
    return out


def _prune_block(block, V):
    """هر ردیف جداگانه: سلول‌های بی‌مقدار حذف می‌شوند؛ ستونِ کاملاً بی‌مقدار، سلول‌های ثابتش
    (مثل محل امضا) را هم از بلوک می‌برد. اگر هیچ محل امضایی نماند، یکی به آخرین ردیف برمی‌گردد."""
    n = len(block[0][2])
    same = all(len(b[2]) == n for b in block) and n > 1
    dead = set()
    if same:
        for c in range(n):
            holders = [b[2][c] for b in block if _placeholders(b[2][c])]
            if holders and all(_empty_cell(h, V) for h in holders):
                dead.add(c)
    had_sig = any(_is_sig(x) for b in block for x in b[2])
    rows = []
    for kind, weights, cells in block:
        keep = []
        for k, c in enumerate(cells):
            if _empty_cell(c, V):
                continue
            if k in dead and not _placeholders(c):
                continue
            keep.append(c)
        had_values = any(_placeholders(c) for c in cells)
        if not keep or (had_values and not any(_placeholders(c) for c in keep) and not any(_is_sig(c) for c in keep)):
            continue
        rows.append(('r', weights if len(keep) == len(cells) else None, keep))
    if had_sig and rows and not any(_is_sig(x) for r in rows for x in r[2]):
        k, w, cells = rows[-1]
        rows[-1] = (k, None, cells + [_SIG + ':'])
    return [_join(k, w, c) for k, w, c in rows]


def _prune_grid(grid, V):
    header = [g for g in grid if g.startswith('@G')]
    body = [g for g in grid if g.startswith('@g')]
    kept = []
    for g in body:
        m = _ROW_RE.match(g)
        cells = [c.strip() for c in m.group(3).split('|')]
        holders = [c for c in cells if _placeholders(c)]
        if holders and all(_empty_cell(c, V) for c in holders):
            continue
        kept.append(g)
    return (header + kept) if kept else []


_OPT_PH = re.compile(r'\{\{@([^}]+)\}\}')


def option_values(txt, V):
    """{{@k}} را به {{k}} تبدیل می‌کند و مقدار گزینه‌ی انتخاب‌شده را در V2 می‌گذارد (تا حذف ردیف‌های بی‌مقدار کار کند)."""
    V2 = dict(V)

    def rep(m):
        k = m.group(1).strip()
        val = str(V.get(k) or '').strip()
        if val == 'سایر' and V.get(k + ' سایر'):
            val = 'سایر: ' + str(V[k + ' سایر'])
        V2[k] = val
        return '{{%s}}' % k
    return _OPT_PH.sub(rep, txt), V2


def compact_template(txt, V, has_croquis=False):
    """متن DSL فشرده‌شده؛ V مقادیر نهایی فرم است. خروجی هنوز {{متغیر}} دارد و باید fill شود."""
    txt = apply_conditions(txt, V)
    txt, V = option_values(txt, V)
    # ارجاع به گزینه‌ها بعد از selected_options متن ساده است؛ سطرهای بی‌مقدار آن را کنار می‌گذارد
    lines = [l.rstrip() for l in txt.replace('\r', '').split('\n')]
    lines = [l for l in lines if not re.match(r'^@(pb|sz)\b', l)]
    if not has_croquis:
        lines = [l for l in lines if not re.match(r'^@(sketch|sf)\[', l)]
    else:
        lines = [re.sub(r'^(@sketch\[[^,\]]*),\d+\]', r'\1,3800]', l) for l in lines]
    lines = _prune_rows(lines, V)
    out = []
    for l in lines:
        if l.strip() == '':
            continue
        if not l.startswith('@'):
            keys = _placeholders(l)
            if keys and all(not str(V.get(k) or '').strip() for k in keys):
                continue
        elif l.startswith(('@h ', '@B ', '@small')) and _placeholders(l) and all(not str(V.get(k) or '').strip() for k in _placeholders(l)):
            continue
        out.append(l)
    # ردیف‌های تهیِ «برچسب: » که فقط مقدار خالی داشتند قبلاً حذف شده‌اند؛ عنوان‌های بی‌محتوا و کادرهای خالی را هم حذف کن
    changed = True
    while changed:
        changed = False
        res = []
        for k, l in enumerate(out):
            nxt = out[k + 1] if k + 1 < len(out) else '@]'
            if l.startswith('@h ') and (nxt.startswith(('@h ', '@]', '@s', '@t', '@c')) or k + 1 >= len(out)):
                changed = True
                continue
            if l.startswith('@[') and nxt.startswith('@]'):
                changed = True
                continue
            res.append(l)
        out = [l for k, l in enumerate(res) if not (l.startswith('@]') and (k == 0 or res[k - 1].startswith('@[') and False))]
        # حذف «@]» یتیم بعد از حذف «@[»
        depth, cleaned = 0, []
        for l in out:
            if l.startswith('@['):
                depth += 1
            elif l.startswith('@]'):
                if depth == 0:
                    changed = True
                    continue
                depth -= 1
            cleaned.append(l)
        out = cleaned
    return '\n'.join(out)


def _dedupe_headers(t):
    """سرصفحه‌ی تکراری «شماره: …» که با حذف شکست صفحه پشت‌سرهم آمده فقط یک‌بار می‌ماند."""
    seen, out = set(), []
    for l in t.split('\n'):
        if l.startswith('@r شماره:'):
            if l in seen:
                continue
            seen.add(l)
        out.append(l)
    return '\n'.join(out)


def estimate_font(txt):
    """اندازه‌ی قلم (به واحد نیم‌پوینت Word) بر اساس شمار خطوط و طول متن؛ ۲۲ = ۱۱ پوینت."""
    rows = [l for l in txt.split('\n') if l.strip()]
    weight = len(rows) + sum(len(l) for l in rows) / 120.0
    if weight <= 30:
        return 22
    if weight <= 42:
        return 20
    if weight <= 54:
        return 18
    return 16


def full_text(raw, V):
    """نسخه‌ی کامل: همه‌ی گزینه‌ها و ردیف‌ها حفظ می‌شود (جاهای خالی نقطه‌چین)."""
    return fill(raw, V, blank=True, bold=True)


def compact_text(raw, V, has_croquis=False):
    t = compact_template(raw, V, has_croquis)
    _, V2 = option_values(apply_conditions(raw, V), V)
    t = fill(t, V2, blank=True, bold=True)
    t = _dedupe_headers(t)
    t = re.sub(r'\n{2,}', '\n', t)
    return '@sz %d\n%s' % (estimate_font(t), t)
