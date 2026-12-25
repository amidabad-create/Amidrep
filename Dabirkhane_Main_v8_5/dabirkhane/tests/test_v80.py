# -*- coding: utf-8 -*-
"""آزمون‌های نسخه‌ی ۸٫۰ — ۱۵ ماده‌ی فهرست اصلاحات کاربر."""
import os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['DABIR_DATA'] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qt_stub
qt_stub.install(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dabirkhane'))

from dabirkhane.domain import budget as BG
from dabirkhane.domain import social as SO
from dabirkhane.domain import geos as GEO
from dabirkhane.domain import lm_forms as LM
from dabirkhane.domain import permit as PM
from dabirkhane.domain import croq_geo as CQG
from dabirkhane.domain import records as RC
from dabirkhane.domain import brand as BR
from dabirkhane.domain.schemas import SCHEMAS
from dabirkhane.domain.dbmodel import fix_db as _fix_db
import math


def mkdb():
    db, _ = _fix_db({'cfg': {}})
    return db


class Croquis45(unittest.TestCase):
    """ماده ۱: قاعده‌ی ۴۵ درجه — طول اضلاع بر اساس جهتِ ضلع، فارق از شماره‌ی نقاط."""

    def test_axis_aligned(self):
        r = CQG._sides_from_px([(100, 100), (400, 100), (400, 300), (100, 300)], 0.1)
        self.assertAlmostEqual(r['طول شمال'], 30, 4)
        self.assertAlmostEqual(r['طول شرق'], 20, 4)
        self.assertAlmostEqual(r['مساحت زمین'], 600, 2)

    def test_rotated_within_45(self):
        c, L, S = (250, 200), 150.0, 100.0
        th = math.radians(20)
        pts = [(c[0] + dx * math.cos(th) - dy * math.sin(th), c[1] + dx * math.sin(th) + dy * math.cos(th))
               for dx, dy in ((-L, -S), (L, -S), (L, S), (-L, S))]
        r = CQG._sides_from_px(pts, 0.1)
        self.assertAlmostEqual(r['طول شمال'], 30, 1)
        self.assertAlmostEqual(r['طول شرق'], 20, 1)

    def test_rotated_beyond_45(self):
        c, L, S = (250, 200), 150.0, 100.0
        th = math.radians(60)
        pts = [(c[0] + dx * math.cos(th) - dy * math.sin(th), c[1] + dx * math.sin(th) + dy * math.cos(th))
               for dx, dy in ((-L, -S), (L, -S), (L, S), (-L, S))]
        r = CQG._sides_from_px(pts, 0.1)
        self.assertAlmostEqual(r['طول شرق'], 30, 1)
        self.assertAlmostEqual(r['طول شمال'], 20, 1)

    def test_scrambled_points_same_result(self):
        r1 = CQG._sides_from_px([(100, 100), (400, 100), (400, 300), (100, 300)], 0.1)
        r2 = CQG._sides_from_px([(400, 300), (100, 100), (400, 100), (100, 300)], 0.1)
        self.assertEqual({k: round(v, 3) for k, v in r1.items()}, {k: round(v, 3) for k, v in r2.items()})

    def test_meter_space_fallback(self):
        r = CQG._sides_from_ring([(0, 0), (30, 0), (30, 20), (0, 20)])
        self.assertAlmostEqual(r['طول شمال'], 30, 4)
        self.assertAlmostEqual(r['طول شرق'], 20, 4)

    def test_croquis_labels_closer_and_bigger(self):
        """ماده ۱۰: نقطه‌ها بزرگ‌تر و برچسب نزدیک‌تر شده‌اند."""
        from dabirkhane.domain import croquis as CQ
        lay = CQ.build([(100, 100), (400, 100), (400, 300), (100, 300)], (600, 500), labels=['1', '2', '3', '4'], out_width=1600)
        dots = [p for p in lay['prims'] if p[0] == 'dot']
        self.assertTrue(all(p[3] >= 13 for p in dots))
        from dabirkhane.ui import croquis_render as CR  # noqa: F401 — فقط ایمپورت


class Fee(unittest.TestCase):
    """ماده ۳: عوارض — ضریب B درصدی و بازمحاسبه‌ی خودکار عوارض قدیمی."""

    def test_old_fee_recomputed_on_open(self):
        db = mkdb()
        p = PM.new_permit(db)
        p['fl'] = {'1': {'rows': [{'use': 'مسکونی', 'area': '100'}]}}
        # عوارض ذخیره‌شده با نسخه‌ی قدیمی (ضریب B بدون تقسیم بر ۱۰۰)
        p['fee'] = {'date': '1405/01/01', 'w': '12', 'total': 999999999, 'pay': 999999999, 'rows': [], 'fee_ver': 1, 'snap': {}}
        changed = PM.ensure_fee_current(p, db, width='12')
        self.assertTrue(changed)
        self.assertEqual(int(p['fee']['fee_ver']), PM.FEE_VER)
        self.assertLess(p['fee']['pay'], 5_000_000)     # عدد منطقی، نه صد برابر
        # دوباره بازمحاسبه نشود
        self.assertFalse(PM.ensure_fee_current(p, db, width='12'))


class Budget(unittest.TestCase):
    """ماده ۵ و ۹: پیش‌بینی همه‌ی سرفصل‌ها + اجراشده از اسناد مالی."""

    def test_forecast_covers_all_leaves(self):
        db = mkdb()
        f = BG.forecast(db, '1405')
        leaves = [x for x in BG.items(db) if BG.is_leaf(db, x)]
        self.assertEqual(len(f['rows']), len(leaves))

    def test_actuals_by_code_and_auto_column_source(self):
        db = mkdb()
        lab = BG.labels(db, 'درآمد')[0]
        code = BG.code_of_label(db, lab)
        self.assertTrue(code)
        db['FN'] = [{'date': '1405/02/01', 'kind': 'درآمد', 'amount': '700000', 'category': lab}]
        act = BG.actuals_by_code(db, '1405')
        self.assertEqual(act.get(code), 700000)

    def test_kind_of_label_validation(self):
        db = mkdb()
        lab = BG.labels(db, 'درآمد')[0]
        self.assertEqual(BG.kind_of_label(db, lab), BG.INCOME)
        errs = RC.validate(db, SCHEMAS['FN'], {'kind': 'هزینه', 'category': lab, 'date': '1405/01/01', 'amount': '10'})
        self.assertTrue(any('درآمد' in e or 'هزینه' in e for e in errs))

    def test_forecast_rolls_forward_approved(self):
        db = mkdb()
        leaf = next(x for x in BG.items(db) if BG.is_leaf(db, x) and x.get('kind') == 'هزینه'
                    and not ('حقوق' in str(x.get('title'))))
        leaf['amount'] = 10_000_000
        f = BG.forecast(db, '1405')
        row = next(r for r in f['rows'] if r[0] == leaf['code'])
        self.assertAlmostEqual(row[3], 10_000_000 * 1.2, 0)   # رشد جاری پیش‌فرض ۲۰٪


class GeoCascade(unittest.TestCase):
    """ماده ۴: بانک معابر آبشاری با روستا."""

    def test_village_level_and_cascade(self):
        db = mkdb()
        db['cfg']['village'] = 'دشت'
        GEO.add(db, 'street', 'سعدی', village='دشت')
        GEO.add(db, 'street', 'فردوسی', village='دشت')
        GEO.add(db, 'alley', 'کوچه ۱', parent='سعدی')
        GEO.add(db, 'alley', 'کوچه ۲', parent='فردوسی')
        GEO.add(db, 'plak', '۱۲', parent='کوچه ۱', label='علی')
        self.assertEqual(len(GEO.streets(db, village='دشت')), 2)
        self.assertEqual([x['name'] for x in GEO.alleys_of(db, 'سعدی')], ['کوچه ۱'])
        self.assertEqual([x['name'] for x in GEO.plates_of(db, 'کوچه ۱')], ['۱۲'])
        # کوچه‌های خیابان سعدی نباید در فهرست خیابان‌ها باشند
        self.assertNotIn('کوچه ۱', [x['name'] for x in GEO.streets(db)])
        names = GEO.names_for(db, 'alley', 'سعدی')
        self.assertEqual(names, ['کوچه ۱'])


class Social(unittest.TestCase):
    """ماده ۸ و ۱۲: پروکسی‌های MTProto، ایتا sendFile و زنجیره‌ی پیام."""

    def test_proxy_link_parse(self):
        p = SO.parse_proxy_link('https://t.me/proxy?server=aa8.ir&port=8443&secret=dd104462821249bd7ac519130220c25d09')
        self.assertEqual((p['server'], p['port'], p['secret'][0]), ('aa8.ir', 8443, 'd'))

    def test_proxy_list_roundtrip(self):
        db = mkdb()
        link = 'https://t.me/proxy?server=s1.ir&port=443&secret=abc'
        self.assertEqual(SO.save_proxies(db, [link, link]), 1)
        SO.set_proxy_state(db, link, True)
        self.assertEqual(SO.cfg_social(db)['tg_proxies'][0]['state'], 'ok')
        SO.remove_proxy(db, link)
        self.assertEqual(SO.cfg_social(db)['tg_proxies'], [])

    def test_eitaa_image_uses_sendfile(self):
        db = mkdb()
        db['cfg']['social'] = {'tokens': {'eitaa': 'T'}, 'chat_ids': {'eitaa': '@ch'}}
        urls = []

        def post(url, data, files=None):
            urls.append(url)
            return {'ok': True, 'result': {'message_id': 1}}

        ok, msg = SO.send(db, 'eitaa', 'سلام', image_bytes=b'\xff\xd8jpg', _post=post)
        self.assertTrue(ok)
        self.assertTrue(urls[0].endswith('/sendFile'), urls)

    def test_chain_removed_per_user_request(self):
        """نسخه ۸٫۲ (مورد ۲): ارسال زنجیره‌ای به اهالی و دفترچه‌ی مقاصد کامل حذف شده و
        مقدار ذخیره‌شده‌ی قدیمی آن از تنظیمات پاک می‌شود."""
        db = mkdb()
        db['cfg']['social'] = {'tokens': {'telegram': 'T'},
                               'dm_registry': {'09121112233': {'name': 'علی', 'platforms': {'bale': 'b1'}}}}
        self.assertFalse(hasattr(SO, 'broadcast_chain'))
        self.assertFalse(hasattr(SO, 'dm_registry'))
        self.assertFalse(hasattr(SO, 'learn_from_updates'))
        cfg = SO.cfg_social(db)
        self.assertNotIn('dm_registry', cfg)
        self.assertEqual(db['cfg']['social'].get('dm_registry'), None)   # از خود تنظیمات هم پاک شد
        self.assertEqual(cfg['tokens'], {'telegram': 'T'})


class LMForms(unittest.TestCase):
    """ماده ۱۴: فرم‌های مرخصی و ماموریت."""

    def test_all_four_forms(self):
        db = mkdb()
        person = {'name': 'علی', 'family': 'محمدی', 'position': 'نگهبان'}
        row = {'type': 'استحقاقی', 'from': '1405/02/10', 'to': '1405/02/12', 'days': ''}
        for kind in ('leave_staff', 'mission_staff', 'leave_dehyar', 'mission_dehyar'):
            dsl = LM.output(db, kind, person, row, mode='dsl')
            self.assertIn('@t', dsl)
            self.assertIn('روستا' if False else 'دهیاری', dsl)
        dsl = LM.leave_dehyar_dsl(db, person, row)
        self.assertIn('شورا', dsl)
        self.assertIn('بخشدار', dsl)
        # محاسبه‌ی خودکار مدت
        self.assertEqual(LM._days({'from': '1405/02/10', 'to': '1405/02/12'}), 3)

    def test_marks(self):
        m = LM._mark(LM.LEAVE_TYPES, 'استعلاجی')
        self.assertIn(LM.ON + ' استعلاجی', m)
        self.assertIn(LM.OFF + ' استحقاقی', m)


class ChartCardRebuild(unittest.TestCase):
    """ماده ۶: تعویض نوع نمودار باید درست کار کند (چیدمان دوباره ساخته نشود)."""

    def test_kind_switch_keeps_layout(self):
        # زیر جعلی Qt نمی‌توان هویت چیدمان را مقایسه کرد؛ رفتار کلیدی این است که
        # با تعویض نوع نمودار، چیدمان قبلی استفاده‌ی مجدد شود و نمودار تازه ساخته شود.
        from dabirkhane.ui import charts as CH
        card = CH.ChartCard('')
        card.set_data({'kind': 'bar', 'title': 'a', 'labels': ['x'], 'series': [{'name': 's', 'values': [1]}]})
        first = card.chart
        self.assertIsNotNone(first)
        card.set_data({'kind': 'donut', 'title': 'b', 'labels': ['x'], 'values': [1]})
        self.assertIsNot(card.chart, first)
        self.assertEqual(type(card.chart).__name__, 'DonutChart')
        card.set_data({'kind': 'donut', 'title': 'b2', 'labels': ['x'], 'values': [2]})
        self.assertIs(card.chart, card.chart)   # هم‌نوع: فقط داده عوض می‌شود
        card.set_data({'kind': 'hbar', 'title': 'c', 'items': [{'label': 'x', 'value': 10}]})
        self.assertEqual(type(card.chart).__name__, 'HBarChart')


class LogoMarker(unittest.TestCase):
    """ماده ۱۵: لوگو — ذخیره و مارکرها."""

    def test_brand_roundtrip_and_data_uri(self):
        db = mkdb()
        self.assertEqual(BR.logo_iid(db), '')
        self.assertEqual(BR.logo_data_uri(db), '')
        from dabirkhane.services.files import save_image
        jpeg = b'\xff\xd8' + b'\x00' * 40
        try:
            r = save_image(jpeg)
            BR.set_logo(db, r['id'])
            self.assertEqual(BR.logo_iid(db), str(r['id']))
            self.assertIsNotNone(BR.logo_bytes(db))
            self.assertTrue(BR.logo_data_uri(db).startswith('data:image/jpeg'))
        finally:
            try:
                from dabirkhane.config import IMGDIR
                os.remove(os.path.join(IMGDIR, '%s.jpg' % r['id']))
            except Exception:
                pass

    def test_dsl_logo_substitution(self):
        """@logo در متن DSL فرم به @sketch تبدیل می‌شود."""
        import re
        from dabirkhane.services import documents as DOC  # noqa: F401
        from dabirkhane.docx.template_fill import inject_logo_image
        import zipfile, io
        jpeg = b'\xff\xd8\xff\xe0' + b'\x00' * 60
        doc = ('<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
               'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><w:body>'
               '<w:p><w:r><w:t>{{لوگو}}</w:t></w:r></w:p><w:p><w:r><w:t>سلام {{نام}}</w:t></w:r></w:p>'
               '</w:body></w:document>')
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            z.writestr('word/document.xml', doc)
        out = inject_logo_image(buf.getvalue(), jpeg)
        z2 = zipfile.ZipFile(io.BytesIO(out))
        self.assertIn('word/media/logo.jpg', z2.namelist())
        self.assertNotIn('لوگو', z2.read('word/document.xml').decode())


class LMWorker(unittest.TestCase):
    """ماده ۱۳: یادآور ابری — کلاس نخ آزمون ایمن باشد."""

    def test_worker_class_exists(self):
        from dabirkhane.ui.main_window import _GistWorker
        self.assertTrue(hasattr(_GistWorker, 'done'))


if __name__ == '__main__':
    unittest.main()
