"""بانک دستگاه‌ها و سازمان‌ها: ساخت عنوان مخاطب نامه."""
from .dbmodel import find


def active_contacts(org):
    return [c for c in org.get('contacts') or [] if str(c.get('active', '1')) not in ('0', 'False', '')]


def org_chain(db, org, limit=4):
    out, seen = [], set()
    while org and org['id'] not in seen and len(out) < limit:
        out.append(org)
        seen.add(org['id'])
        org = find(db.get('OR'), org.get('parent')) if org.get('parent') else None
    return out


def addressee(org, contact=None, mode='auto'):
    """عنوان مخاطب نامه.

    mode='person': دو خطی — «جناب آقای محمدی
بخشدار محترم بخشداری مرکزی ابهر» (سمت + احترام + نام دستگاه)
    mode='org'   : فقط عنوان سازمانی («ریاست محترم …» یا نام دستگاه)
    mode='auto'  : اگر مسئول انتخاب شده باشد شخص، وگرنه سازمان.
    """
    org_text = (org.get('title') or '').strip() or (org.get('name') or '').strip()
    if mode == 'org' or not contact or not (contact.get('name') or '').strip():
        return org_text
    sal = (contact.get('salutation') or '').strip()
    person = ' '.join(x for x in (sal, contact['name'].strip()) if x)
    pos = (contact.get('position') or '').strip()
    respect = (contact.get('respect') or '').strip() or 'محترم'
    unit = (contact.get('unit') or '').strip()
    org_name = (org.get('name') or '').strip()
    # ترتیب روی نامه: سمت + احترام + (واحد) + نام دستگاه
    tail = ' '.join(x for x in (pos, respect) if x)
    if unit:
        tail = ' '.join([tail, unit])
    if org_name and org_name not in tail:
        tail = (tail + ' ' + org_name).strip()
    return '%s\n%s' % (person, tail) if tail else person


def sender_text(org, contact=None):
    """متن «فرستنده» برای نامه‌ی وارده: نام دستگاه، یا «نام مسئول (سمت) – دستگاه»."""
    name = (org.get('name') or '').strip()
    if not contact or not (contact.get('name') or '').strip():
        return name
    pos = (contact.get('position') or contact.get('unit') or '').strip()
    who = contact['name'].strip() + ((' (%s)' % pos) if pos else '')
    return '%s – %s' % (who, name) if name else who


def options(db):
    """[(برچسب، org_id، contact_id یا None، متن عنوان)] برای انتخاب در فرم نامه."""
    out = []
    for o in sorted(db.get('OR') or [], key=lambda x: x.get('name') or ''):
        out.append((o.get('name') or 'بدون نام', o['id'], None, addressee(o, None, 'org'), sender_text(o)))
        for c in active_contacts(o):
            out.append(('%s ← %s (%s)' % (o.get('name') or '', c.get('name') or '', c.get('position') or c.get('unit') or 'مسئول'),
                        o['id'], c.get('id'), addressee(o, c, 'person'), sender_text(o, c)))
    return out
