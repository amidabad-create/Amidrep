"""ساخت فایل‌های Word (نامه، قالب کاربر، فرم‌های پروانه)."""
import base64, io, os, re, zipfile
from ..config import TPLDIR, DOCX_MIME
from ..docx.letter import build_docx
from ..docx import sigimg
from ..domain import signers as SG
from ..config import IMGDIR
from ..docx.template_fill import fill_docx, template_text, norm
from ..docx.permit_forms import inject_form
from ..docx.lh_permit_data import LH_PERMIT_B64
from ..state import store

from ..config import ensure_dirs

ensure_dirs()

def safe(name):
    return re.sub(r'[\\/:*?"<>|]', '-', str(name))

def _signer_info(db, d):
    """امضاکننده‌ی انتخاب‌شده‌ی یک سند: (نام، سمت، {'sig': بایت‌ها, 'stamp': بایت‌ها}) یا None."""
    if d.get('signer_id') in (None, '', 'none'):
        return None
    sg = SG.get(db or {}, d['signer_id'])
    if not sg:
        return None
    imgs = {}
    for key in ('sig', 'stamp'):
        iid = sg.get(key)
        fn = os.path.join(IMGDIR, '%s.jpg' % iid) if iid else ''
        if fn and os.path.exists(fn):
            with open(fn, 'rb') as fh:
                imgs[key] = fh.read()
    return sg.get('name') or '', sg.get('title') or '', imgs


def make_docs(spec):
    db, _ = store.get()
    cfg = (db or {}).get('cfg') or {}
    outs = []
    info = {'unfilled': [], 'notfound': []}
    for d in spec.get('docs', []):
        name = safe(d.get('name') or 'doc.docx')
        if d.get('tid'):
            fn = os.path.join(TPLDIR, '%d.docx' % int(d['tid']))
            with open(fn, 'rb') as f:
                raw = f.read()
            mp = dict(d.get('map') or {})
            # ماده ۱۵ اصلاحات ۸٫۰: مارکر {{لوگو}} در قالب‌های Word با تصویر لوگو درج می‌شود
            try:
                from ..domain import brand as _brand
                lb = _brand.logo_bytes(db)
                if lb and ('لوگو' in template_text(raw) or 'لوگو' in ' '.join(mp.keys())):
                    mp['لوگو'] = 'IMG:' + lb
            except Exception:
                pass
            sgi = _signer_info(db, d)
            if sgi:
                mp['امضا'] = sigimg.TOKENS['sig'] if 'sig' in sgi[2] else ' '.join(x for x in (sgi[0], sgi[1]) if x)
                mp['مهر'] = sigimg.TOKENS['stamp']
                mp['نام امضا کننده'], mp['سمت امضا کننده'] = sgi[0], sgi[1]
            body = str(mp.get('متن') or '')
            if body.lstrip().startswith('با سلام و احترام') and 'با سلام' in template_text(raw):
                # قالب خودش «با سلام و احترام» دارد؛ تکرار آن در متن حذف می‌شود
                lines = body.lstrip().split('\n')
                mp['متن'] = '\n'.join(lines[1:]).lstrip('\n')
            data, found, unf = fill_docx(raw, {norm(k): v for k, v in mp.items()}, d.get('rows'), loops=d.get('loops'))
            for k in sorted(unf):
                if k not in info['unfilled']:
                    info['unfilled'].append(k)
            for k in d.get('need') or []:
                if norm(k) not in found and k not in info['notfound']:
                    info['notfound'].append(k)
            if sgi:
                imgs = dict(sgi[2])
                data = sigimg.embed(data, imgs, mode=d.get('sig_mode') or 'both', name=sgi[0])
                if norm('امضا') not in found and imgs.get('sig'):
                    info.setdefault('hints', []).append('مارکر {{امضا}} در قالب Word پیدا نشد؛ برای درج تصویر امضا آن را در قالب بگذارید.')
        elif d.get('form'):
            f = d['form']
            # ماده ۱۵ اصلاحات ۸٫۰: مارکر @logo در متن DSL فرم‌ها → کادر تصویر لوگوی بارگذاری‌شده
            try:
                from ..domain import brand as _brand
                logo_lh = _brand.logo_iid(db)
                if logo_lh:
                    txt0 = str(f.get('txt') or '')
                    txt0 = re.sub(r'@logo\[([^\]]*)\]', lambda mm: '@sketch[%s,%d]' % (
                        logo_lh, int(float((mm.group(1) or '7').replace('٫', '.')) * 567) if (mm.group(1) or '').strip() else 4000), txt0)
                    txt0 = txt0.replace('@logo', '@sketch[%s,4000,10.6]' % logo_lh)
                    f['txt'] = txt0
            except Exception:
                pass
            fn = os.path.join(TPLDIR, '%d.docx' % int(f['lhid'])) if f.get('lhid') and f.get('lhid') != -1 else ''
            if f.get('lhid') == -1:
                base = build_docx([], '0', dict(cfg, sz=f.get('paper') or cfg.get('sz'), margin=f.get('margin')))
            elif fn and os.path.exists(fn):
                with open(fn, 'rb') as fh:
                    base = fh.read()
            else:
                base = base64.b64decode(LH_PERMIT_B64)
            plain = f.get('lhid') == -1
            # نسخه ۷٫۷ (ماده ۱۷-ز): فرم‌های بلند (۴ تا ۷) با فونت کوچک‌تر (fz قالب) داخل سربرگ دهیاری جا می‌شوند
            if plain:
                fsz = int(f.get('size') or cfg.get('pfs') or 13) * 2
            elif f.get('fz'):
                fsz = int(f.get('fz')) * 2
            else:
                fsz = None
            data = inject_form(base, f.get('txt', ''), f.get('map') or {}, (cfg.get('pfont') or cfg.get('font') or 'B Nazanin') if plain else None, fsz)
        else:
            blocks = list(d.get('blocks') or [])
            sgi = _signer_info(db, d)
            if sgi:
                _mode = d.get('sig_mode') or 'both'
                layered = _mode == 'both' and sgi[2].get('sig') and sgi[2].get('stamp')
                blocks.append({'p': '', 'o': {}})
                blocks.append({'p': sigimg.TOKENS['sig'] + '  ' + sigimg.TOKENS['stamp'], 'o': {'j': 'left', 'bf': 120}})
                if not layered:
                    blocks.append({'p': '\x01%s\x02' % sgi[0], 'o': {'j': 'left'}})
                    if sgi[1]:
                        blocks.append({'p': sgi[1], 'o': {'j': 'left'}})
            data = build_docx(blocks, d.get('lh', '0'), cfg)
            if sgi:
                data = sigimg.embed(data, sgi[2], mode=d.get('sig_mode') or 'both', name=sgi[0])
        outs.append((name, data))
    if len(outs) == 1:
        return outs[0][1], DOCX_MIME, info
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, 'w', zipfile.ZIP_DEFLATED) as z:
        seen = set()
        for n, data in outs:
            while n in seen:
                n = '_' + n
            seen.add(n)
            z.writestr(n, data)
    return bio.getvalue(), 'application/zip', info
