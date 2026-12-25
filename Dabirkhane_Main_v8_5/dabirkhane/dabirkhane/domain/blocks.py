"""بلوک‌های ساده‌ی سند Word (پاراگراف، جدول، سربرگ) برای build_docx."""


def P(t, o=None):
    return {'p': str(t), 'o': o or {}}


def PS(t, o=None):
    return [P(line, o) for line in str(t).split('\n')]


def BR():
    return {'br': 1}


def TB(rows):
    return {'tb': rows}


def flat(*parts):
    out = []
    for p in parts:
        if p is None:
            continue
        if isinstance(p, list):
            out.extend(p)
        else:
            out.append(p)
    return out


def header(cfg, lh):
    """سربرگ نامه‌ها (hd در نسخه وب)."""
    lh = str(lh or '0')
    if lh == '0':
        return [P('', {'af': 2400})]
    org, sub = cfg.get('org', ''), cfg.get('sub', '')
    if lh == '1':
        return [P(org, {'b': 1, 'z': 36, 'j': 'center', 'af': 0}),
                P(sub, {'j': 'center', 'af': 240, 'bd': '000000'})]
    if lh == '2':
        return [P(org, {'b': 1, 'z': 36, 'j': 'center', 'af': 0, 'c': '0F4C5C'}),
                P(sub, {'j': 'center', 'af': 240, 'c': '0F4C5C', 'bd': '0F4C5C'})]
    return [P(org, {'b': 1, 'z': 36, 'j': 'center', 'af': 0, 'c': 'FFFFFF', 'sh': '0F4C5C'}),
            P(sub, {'j': 'center', 'af': 240, 'c': 'FFFFFF', 'sh': '0F4C5C'})]


def signature(cfg):
    return (cfg.get('head') or '') + ' ' + (cfg.get('org') or '').replace('دهیاری ', '')
