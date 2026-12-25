# -*- coding: utf-8 -*-
"""آزمون‌های نسخه ۷٫۹ — ۱۵ ماده اصلاحات کاربر."""
import io
import os
import sys
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dabirkhane.domain import budget as BG
from dabirkhane.domain import croq_geo as CG
from dabirkhane.domain import gist as GS
from dabirkhane.domain import geos as GEO
from dabirkhane.domain import payroll as PAY
from dabirkhane.domain import permit as PM
from dabirkhane.domain import social as SO
from dabirkhane.domain import tariffs as TR
from dabirkhane.domain import dbmodel as DM
from dabirkhane.domain.textutil import num


def mkdb():
    from dabirkhane.domain.seeds import default_db
    db = default_db()
    DM.fix_db(db)
    return db


class Item1Sides(unittest.TestCase):
    """ماده ۱: ابعاد و مساحت از کروکی فرم ۱ — بالای نقشه شمال، راست شرق."""

    def test_sides_from_px_directions(self):
        # نقشه: بالای تصویر = شمال. چهار گوشه یک مربع ۱۰×۲۰ متر با mpp=0.1
        # مربع: بالا (شمال) عرض 100px=10m، راست (شرق) ارتفاع 200px=20m
        pts = [(0, 0), (100, 0), (100, 200), (0, 200)]
        s = CG._sides_from_px(pts, 0.1)
        self.assertAlmostEqual(s['طول شمال'], 10.0, places=6)
        self.assertAlmostEqual(s['طول جنوب'], 10.0, places=6)
        self.assertAlmostEqual(s['طول شرق'], 20.0, places=6)
        self.assertAlmostEqual(s['طول غرب'], 20.0, places=6)
        self.assertAlmostEqual(s['مساحت زمین'], 200.0, places=3)

    def test_north_is_top_edge_not_max_y_of_corners(self):
        # ناهم‌متقارن: ضلع بالایی کوتاه‌تر از ضلع پایینی — شمال باید ضلع بالایی باشد (my کمترین)
        pts = [(0, 0), (50, 0), (150, 200), (0, 200)]
        s = CG._sides_from_px(pts, 1.0)
        self.assertAlmostEqual(s['طول شمال'], 50.0, places=6)
        self.assertAlmostEqual(s['طول جنوب'], 150.0, places=6)

    def test_sides_from_map_with_approx_fields(self):
        p = {'vals': {'X تقریبی نقطه ۱': '100', 'Y تقریبی نقطه ۱': '500',
                      'X تقریبی نقطه ۲': '120', 'Y تقریبی نقطه ۲': '500',
                      'X تقریبی نقطه ۳': '120', 'Y تقریبی نقطه ۳': '490',
                      'X تقریبی نقطه ۴': '100', 'Y تقریبی نقطه ۴': '490'}}
        s = CG.sides_from_map(p, {})
        self.assertIsNotNone(s)
        # شمال = ضلع با y بیشتر (500) → طول ۲۰ متر
        self.assertAlmostEqual(s['طول شمال'], 20.0, places=6)
        self.assertAlmostEqual(s['مساحت زمین'], 200.0, places=3)

    def test_editor_has_no_calc_button(self):
        src = open('dabirkhane/ui/permit_editor.py', encoding='utf-8').read()
        self.assertNotIn('محاسبه ابعاد و مساحت از مختصات کروکی', src)


class Item2Engineers(unittest.TestCase):
    """ماده ۲: مشخصات مهندسین زیر فرم ۵/۶/۷ نمایش داده می‌شود."""

    def test_role_fields_placed_under_forms(self):
        db = mkdb()
        p = PM.new_permit(db)
        for k, _lbl in PM.form_choices(db):
            o = PM.order_name((PM.pk(db, k) or {}).get('n') or '')
            if o in (5, 6, 7):
                p['tids'].append(k)
        from dabirkhane.domain.seeds import ROLES
        allv = PM.field_list(p, db)
        role_fields = [k for fs in ROLES.values() for k in fs]
        eng = [k for k in allv if k in role_fields]
        self.assertTrue(any('معمار' in k for k in eng), 'فیلدهای معمار باید در فهرست فیلدهای فرم ۵ باشند')


class Item8Fee(unittest.TestCase):
    """ماده ۸: ضریب B درصدی است و عوارض دیگر صد برابر نمی‌شود."""

    def test_fee_uses_b_percent(self):
        db = mkdb()
        p = PM.new_permit(db)
        p['fl'] = {'1': {'rows': [{'use': 'مسکونی', 'area': '100', 'units': '2'}]}}
        f = db['cfg']['fee']
        fee = PM.fee_calc(p, db, '15')
        expect = 100 * (f['B']['مسکونی'][1] / 100.0) * (f['pr']['مسکونی'] * f['red'] / 100)
        self.assertAlmostEqual(fee['rows'][0]['amt'], round(expect), delta=2)


class Item9Geos(unittest.TestCase):
    """ماده ۹: پاکسازی و حذف کامل بانک معابر."""

    def test_purge_and_wipe(self):
        db = mkdb()
        GEO.add(db, 'street', 'امام')
        GEO.add(db, 'street', 'امام')   # تکرار بی‌مورد
        GEO.add(db, 'street', ' امام ')  # املای نزدیک
        self.assertEqual(len(GEO.streets(db)), 1)
        changed, total = GEO.purge_legacy(db)
        self.assertGreaterEqual(len(GEO.streets(db)), 1)
        n = GEO.wipe_all(db)
        self.assertEqual(n, 1)
        self.assertEqual(len(GEO.items(db)), 0)


class Item10FishWord(unittest.TestCase):
    """ماده ۱۰: مارکرهای حلقه فیش در قالب Word پر می‌شوند."""

    def _docx(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            z.writestr('word/document.xml',
                       '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
                       '<w:tbl><w:tr><w:tc><w:p><w:r><w:t>{{عنوان_مزایا}} - {{مبلغ_مزایا}} - {{عنوان کسورات}} - '
                       '{{مبلغ کسورات}} - {{پرسنلی کسورات}}</w:t></w:r></w:p></w:tc></w:tr></w:tbl></w:body></w:document>')
        return buf.getvalue()

    def test_loops_fill_and_no_unfilled(self):
        from dabirkhane.docx import template_fill as TF
        loops = [{'keys': ('عنوان_مزایا', 'مبلغ_مزایا', 'عنوان_کسورات', 'مبلغ_کسورات'),
                  'rows': [{'عنوان_مزایا': 'حقوق پایه', 'مبلغ_مزایا': '۱۰۰', 'عنوان_کسورات': 'بیمه', 'مبلغ_کسورات': '۷۰'}]}]
        out, found, unf = TF.fill_docx(self._docx(), {'پرسنلی کسورات': '۹۹'}, loops=loops)
        xml = zipfile.ZipFile(io.BytesIO(out)).read('word/document.xml').decode('utf-8')
        self.assertIn('حقوق پایه', xml)
        self.assertIn('بیمه', xml)
        self.assertIn('۹۹', xml)
        self.assertEqual(unf, set())
        self.assertNotIn('None', xml)

    def test_slip_map_provides_loop_rows(self):
        db = mkdb()
        db['PS'] = [{'id': 'p1', 'name': 'علی', 'family': 'رضایی', 'code': '1', 'nid': '', 'position': '',
                     'base_salary': '5000000', 'insured': '0', 'married': '0', 'children': '0'}]
        db['PY'] = [{'id': 'y1', 'month': '1404/07', 'person': 'p1'}]
        name, m, loops = PAY.slip_map(db, db['PY'][0])
        self.assertTrue(loops and loops[0]['rows'])
        row = loops[0]['rows'][0]
        self.assertIn('عنوان_مزایا', row)
        self.assertIn('مبلغ_کسورات', row)


class Item11Budget(unittest.TestCase):
    """ماده ۱۱: ذخیره بودجه بدون خطا + والد خودکار + جمع خودکار."""

    def test_rollup_and_parent(self):
        db = mkdb()
        items = BG.items(db)
        self.assertTrue(any(x['code'] == '11110' for x in items))
        self.assertEqual(BG.parent_of('11110'), '11100')
        roll = BG.rollup_amounts(db)
        self.assertIsInstance(roll.get('10000'), float)

    def test_budget_page_uses_BG(self):
        src = open('dabirkhane/ui/budget_page.py', encoding='utf-8').read()
        self.assertNotIn('BG_DEF', src)


class Item12Tariffs(unittest.TestCase):
    """ماده ۱۲: تعرفه‌ها در جای درست ذخیره و خوانده می‌شوند."""

    def test_save_and_items_roundtrip(self):
        db = mkdb()
        TR.save(db, [{'name': 'حفاری', 'unit': 'مترمکعب', 'price': 150000}])
        self.assertEqual(TR.items(db)[0]['name'], 'حفاری')
        self.assertEqual(TR.price_of(db, 'حفاری'), 150000.0)

    def test_nested_legacy_migration(self):
        db = mkdb()
        db['cfg'].pop('tariffs', None)
        db['cfg']['cfg'] = {'tariffs': [{'id': 1, 'name': 'حمل نخاله', 'unit': 'سرویس', 'price': 90000}]}
        self.assertEqual(TR.items(db)[0]['name'], 'حمل نخاله')
        self.assertIn('tariffs', db['cfg'])
        self.assertNotIn('cfg', db['cfg'])


class Item13Gist(unittest.TestCase):
    """ماده ۱۳: خالی‌کردن فایل بدون 422 + ساعت + نوع/وضعیت ثابت."""

    def test_clear_file_writes_marker_not_empty(self):
        db = mkdb()
        GS.save_cfg(db, {'gist_id': 'abc123', 'token': 'tok'})
        seen = {}

        def fake(url, token=None, method='GET', data=None):
            seen[method] = data
            return {}

        GS.clear_file(db, transport=fake)
        content = seen['PATCH']['files']['dabirkhane-reminders.txt']['content']
        self.assertTrue(content.strip())
        self.assertEqual(GS.parse(content), [])

    def test_parse_time_line(self):
        rows = GS.parse('۱۴۰۵/۰۹/۲۱ | جلسه بخشداری | ۱۰:۳۰ | با حضور اعضا')
        self.assertEqual(rows[0]['time'], '۱۰:۳۰')
        self.assertEqual(rows[0]['note'], 'با حضور اعضا')
        rows = GS.parse('۱۴۰۵/۰۹/۲۲ | بدون ساعت | توضیح')
        self.assertEqual(rows[0]['time'], '')
        self.assertEqual(rows[0]['note'], 'توضیح')

    def test_apply_sets_type_and_status(self):
        db = mkdb()
        n = GS.apply_to_todo(db, [{'date': '1405/09/21', 'title': 'تست', 'time': '۱۰:۳۰', 'note': ''}])
        self.assertEqual(n, 1)
        rec = db['TD'][0]
        self.assertEqual(rec['type'], 'یادآور')
        self.assertEqual(rec['status'], 'در انتظار')
        self.assertEqual(rec['time'], '۱۰:۳۰')


class Item14BudgetPicker(unittest.TestCase):
    """ماده ۱۴: سرفصل بودجه با کد تفضیلی قابل انتخاب است."""

    def test_label_for_code(self):
        db = mkdb()
        lab = BG.label_for(db, '11110')
        self.assertIn('11110', lab)
        self.assertIn('کالا و خدمات', lab)


class Item15Social(unittest.TestCase):
    """ماده ۱۵: نشانی API مطابق راهنما + JSON + پروکسی."""

    def test_api_urls_match_guide(self):
        self.assertEqual(SO._api('rubika', 'TK'), 'https://botapi.rubika.ir/v3/TK')
        self.assertEqual(SO._api('bale', 'TK'), 'https://tapi.bale.ai/botTK')
        self.assertEqual(SO._api('eitaa', 'TK'), 'https://eitaayar.ir/api/TK')
        self.assertEqual(SO._api('telegram', 'TK'), 'https://api.telegram.org/botTK')

    def test_send_json_and_chat_id(self):
        db = mkdb()
        SO.save_cfg(db, {'tokens': {'telegram': 'T'}, 'chat_ids': {'telegram': '@chan'}})
        got = {}

        def fake_post(url, data, files=None, proxy_url=''):
            got['url'] = url
            got['data'] = data
            return {'ok': True}

        ok, msg = SO.send(db, 'telegram', 'سلام', _post=fake_post)
        self.assertTrue(ok)
        self.assertIn('/botT/sendMessage', got['url'])
        self.assertEqual(got['data']['chat_id'], '@chan')

    def test_rubika_status_ok(self):
        db = mkdb()
        SO.save_cfg(db, {'tokens': {'rubika': 'R'}, 'chat_ids': {'rubika': 'c1'}})

        def fake_post(url, data, files=None, proxy_url=''):
            return {'status': 'OK', 'data': {'message_id': '1'}}

        ok, _msg = SO.send(db, 'rubika', 'متن', _post=fake_post)
        self.assertTrue(ok)

    def test_proxy_scope(self):
        db = mkdb()
        SO.save_cfg(db, {'tokens': {}, 'proxy': {'mode': 'telegram', 'url': 'socks5://127.0.0.1:1080'}})
        self.assertEqual(SO._proxy_for(db, 'telegram'), 'socks5://127.0.0.1:1080')
        self.assertEqual(SO._proxy_for(db, 'bale'), '')

    def test_missing_chat_error(self):
        db = mkdb()
        SO.save_cfg(db, {'tokens': {'telegram': 'T'}, 'chat_ids': {}})
        ok, msg = SO.send(db, 'telegram', 'سلام')
        self.assertFalse(ok)
        self.assertIn('شناسه کانال', msg)


class Item6EndWork(unittest.TestCase):
    """ماده ۶: سربرگ گواهی پایان ساخت شماره و تاریخ صادره دارد."""

    def test_seed_template_has_stamp(self):
        from dabirkhane.domain.seeds import permit_templates
        t = next(x for x in permit_templates() if x.get('id') == 118)
        self.assertIn('@x {{خط شماره فرم}}', t['txt'])

    def test_migration_adds_stamp(self):
        db = mkdb()
        t = next(x for x in db['tpl'] if x.get('id') == 118)
        t['txt'] = t['txt'].replace('@x {{خط شماره فرم}}\n', '')
        changed = DM.fix_db(db)[1]
        self.assertTrue(changed)
        self.assertIn('@x {{خط شماره فرم}}', t['txt'])

    def test_stamp_forms_assigns_end_work(self):
        db = mkdb()
        p = PM.new_permit(db)
        for k, _lbl in PM.form_choices(db):
            if PM.order_name((PM.pk(db, k) or {}).get('n') or '') == 17:
                p['tids'].append(k)
        n = PM.stamp_forms(p, db)
        self.assertEqual(n, 1)
        fm = list(p['fm'].values())[0]
        self.assertTrue(str(fm.get('شماره صادره') or '').strip())


if __name__ == '__main__':
    unittest.main()
