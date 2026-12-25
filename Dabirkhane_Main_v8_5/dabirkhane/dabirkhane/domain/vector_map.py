"""ورود نقشه‌های CAD و تبدیل آن‌ها به هندسه برداری سبک و مستقل از CAD."""
import json
import math
import os
import shutil
import subprocess
import tempfile


def find_oda_converter(configured=''):
    candidates = [configured, shutil.which('ODAFileConverter'), shutil.which('ODAFileConverter.exe')]
    roots = [os.environ.get('ProgramFiles', ''), os.environ.get('ProgramFiles(x86)', '')]
    for root in roots:
        if root:
            for name in ('ODA/ODAFileConverter', 'ODAFileConverter'):
                candidates.append(os.path.join(root, name, 'ODAFileConverter.exe'))
    for path in candidates:
        if path and os.path.isfile(path):
            return path
    return ''


def dwg_to_dxf(path, converter=''):
    """تبدیل DWG به DXF با ODA File Converter؛ فایل اصلی هرگز دستکاری نمی‌شود."""
    exe = find_oda_converter(converter)
    if not exe:
        raise ValueError('برای ورود مستقیم DWG، ابزار رایگان ODA File Converter باید نصب باشد. می‌توانید فعلاً فایل را در اتوکد با فرمت DXF ذخیره کنید.')
    with tempfile.TemporaryDirectory(prefix='dabir_cad_in_') as in_dir, \
            tempfile.TemporaryDirectory(prefix='dabir_cad_out_') as out_dir:
        # فقط فایل انتخاب‌شده به پوشه ورودی می‌رود تا ODA فایل‌های دیگر پوشه را تبدیل نکند.
        staged = os.path.join(in_dir, os.path.basename(path))
        shutil.copyfile(path, staged)
        cmd = [exe, in_dir, out_dir, 'ACAD2013', 'DXF', '0', '1']
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180)
        candidates = [os.path.join(out_dir, os.path.splitext(os.path.basename(path))[0] + '.dxf')]
        candidates += [os.path.join(out_dir, n) for n in os.listdir(out_dir) if n.lower().endswith('.dxf')]
        result = next((p for p in candidates if os.path.isfile(p) and os.path.getsize(p) > 0), None)
        if proc.returncode != 0 or not result:
            detail = (proc.stderr or proc.stdout).decode('utf-8', 'ignore')[-500:]
            raise ValueError('تبدیل DWG به DXF ناموفق بود. %s' % detail)
        # خروجی را قبل از حذف پوشه موقت در مسیر موقت پایدار کپی می‌کنیم.
        fd, stable = tempfile.mkstemp(suffix='.dxf')
        os.close(fd)
        shutil.copyfile(result, stable)
        return stable


def _rgb(aci):
    try:
        from ezdxf.colors import aci2rgb
        idx = int(aci or 7)
        if idx == 7:
            return '#333333'
        c = aci2rgb(idx)
        return '#%02x%02x%02x' % (c.r, c.g, c.b)
    except Exception:
        return '#555555'


def _entity_color(entity, layer_map):
    try:
        if entity.dxf.hasattr('true_color'):
            c = entity.dxf.true_color
            return '#%06x' % int(c)
        layer = entity.dxf.layer
        return layer_map.get(layer, '#555555')
    except Exception:
        return '#555555'


def _flatten_entity(entity, distance=0.8):
    """مسیر منحنی/چندخطی را به نقاط تبدیل می‌کند؛ فاصله با واحد نقشه است."""
    try:
        from ezdxf.path import make_path
        path = make_path(entity)
        pts = [(float(v.x), float(v.y)) for v in path.flattening(distance=distance, segments=8)]
        if len(pts) >= 2:
            return pts
    except Exception:
        pass
    return []


def convert_dxf(path, output_path=None, flatten_tolerance=0.05):
    """DXF را به JSON برداری فشرده تبدیل می‌کند؛ هندسه با مختصات اصلی متر حفظ می‌شود."""
    try:
        import ezdxf
    except Exception as exc:
        raise ValueError('کتابخانه ezdxf نصب نیست؛ وابستگی‌های برنامه را به‌روزرسانی کنید.') from exc
    try:
        doc = ezdxf.readfile(path)
        msp = doc.modelspace()
    except Exception as exc:
        raise ValueError('فایل DXF قابل خواندن نیست: %s' % exc)

    layers = {}
    for layer in doc.layers:
        layers[layer.dxf.name] = {'color': _rgb(layer.dxf.color), 'visible': not layer.is_off() and not layer.is_frozen()}
    layer_colors = {k: v['color'] for k, v in layers.items()}
    grouped = {}
    texts = []
    bounds = [float('inf'), float('inf'), float('-inf'), float('-inf')]
    entity_count = 0

    def add_path(layer, color, pts, closed=False):
        nonlocal entity_count
        if len(pts) < 2:
            return
        arr = [[round(x, 4), round(-y, 4)] for x, y in pts]
        for x, y in pts:
            bounds[0] = min(bounds[0], x); bounds[1] = min(bounds[1], y)
            bounds[2] = max(bounds[2], x); bounds[3] = max(bounds[3], y)
        grouped.setdefault(layer, {'color': color, 'paths': []})['paths'].append({'p': arr, 'c': bool(closed)})
        entity_count += 1

    def process(e, depth=0):
        nonlocal entity_count
        if depth > 3:
            return
        typ = e.dxftype()
        layer = getattr(e.dxf, 'layer', '0')
        if layer not in layers or not layers[layer]['visible']:
            return
        color = _entity_color(e, layer_colors)
        if typ in ('TEXT', 'MTEXT', 'ATTRIB', 'ATTDEF'):
            try:
                text = e.dxf.text if typ != 'MTEXT' else e.text
                ins = e.dxf.insert
                height = float(getattr(e.dxf, 'height', 2.0) or 2.0)
                rot = float(getattr(e.dxf, 'rotation', 0) or 0)
                x, y = float(ins.x), float(ins.y)
                texts.append({'t': str(text), 'x': round(x, 4), 'y': round(-y, 4), 'h': max(0.3, min(height, 100)), 'r': rot, 'color': color, 'layer': layer})
                bounds[0] = min(bounds[0], x); bounds[1] = min(bounds[1], y)
                bounds[2] = max(bounds[2], x); bounds[3] = max(bounds[3], y)
            except Exception:
                pass
            return
        if typ == 'INSERT':
            try:
                for virtual in e.virtual_entities():
                    process(virtual, depth + 1)
            except Exception:
                pass
            return
        if typ == 'HATCH':
            try:
                for boundary in e.paths:
                    if hasattr(boundary, 'vertices') and boundary.vertices:
                        pts = [(float(v[0]), float(v[1])) for v in boundary.vertices]
                        add_path(layer, color, pts, True)
                    elif hasattr(boundary, 'edges'):
                        for edge in boundary.edges:
                            try:
                                from ezdxf.path import make_path
                                pts = [(float(v.x), float(v.y)) for v in make_path(edge).flattening(distance=flatten_tolerance, segments=8)]
                                add_path(layer, color, pts, getattr(edge, 'is_closed', False))
                            except Exception:
                                pass
            except Exception:
                pass
            return
        pts = _flatten_entity(e, flatten_tolerance)
        if pts:
            closed = bool(getattr(e, 'closed', False))
            add_path(layer, color, pts, closed)

    for entity in msp:
        process(entity)
    if bounds[0] == float('inf'):
        raise ValueError('در فایل DXF عارضه قابل نمایش پیدا نشد.')
    result = {
        'format': 'dabir-vector-map-v1',
        'source': os.path.basename(path),
        'units': 'meter',
        'dxf_insunits': int(doc.header.get('$INSUNITS', 0) or 0),
        'bounds': [round(v, 4) for v in bounds],
        'layers': layers,
        'groups': [{'layer': k, 'color': v['color'], 'paths': v['paths']} for k, v in grouped.items()],
        'texts': texts,
        'stats': {'source_entities': len(msp), 'rendered_paths': entity_count, 'texts': len(texts), 'layers': len(layers)}
    }
    if output_path:
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, separators=(',', ':'))
    return result


def load_vector(path):
    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    if data.get('format') != 'dabir-vector-map-v1' or not data.get('groups'):
        raise ValueError('فایل نقشه برداری معتبر نیست.')
    return data
