# -*- coding: utf-8 -*-
"""آزمون‌های نسخه ۷٫۷ — مواد ۱ تا ۲۲ فهرست اصلاحات کاربر (بخش قابل آزمون بدون رابط)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from dabirkhane.domain import budget as BG  # noqa: E402
from dabirkhane.domain import clearance as CL  # noqa: E402
from dabirkhane.domain import dbmodel  # noqa: E402
from dabirkhane.domain import geos as GEO  # noqa: E402
from dabirkhane.domain import installments as INS  # noqa: E402
from dabirkhane.domain import permit as PM  # noqa: E402
from dabirkhane.domain import tariffs as TR  # noqa: E402
from dabirkhane.services import files as SVFILES  # noqa: E402


def mkdb():
    from dabirkhane.domain.dbmodel import fix_db
    db, _ = fix_db(None)
    db['P'], db['L'], db['SV'], db['GEO'] = [], [], [], []
    return db


class Installments(unittest.TestCase):
    """ماده ۱: تولید خودکار اقساط با مثال متن ماده."""

    def test_example_of_item(self):
        # ۱۰ میلیون، ماهانه در روز ۲۸، ۶ قسط، قسط اول ۲٫۵ میلیون → پنج قسط ۱٫۵ میلیونی با چک سریالی
        rows = INS.plan('10000000', '6', '2500000', '1405/09/20', 'ماهانه در روز', '28', '1025')
        self.assertEqual([int(r['amount']) for r in rows], [2500000] + [1500000] * 5)
        self.assertEqual([r['check_no'] for r in rows], ['1025', '1026', '1027', '1028', '1029', '1030'])
        self.assertEqual(rows[1]['due'], '1405/10/28')
        self.assertEqual(rows[5]['due'], '1406/02/28')
        self.assertTrue(all(r['status'] == 'در انتظار پرداخت' for r in rows))

    def test_quarterly(self):
        rows = INS.plan(12000000, 4, 3000000, '1405/10/15', 'فصلی', '', '550')
        self.assertEqual([r['due'] for r in rows], ['1405/10/15', '1406/01/15', '1406/04/15', '1406/07/15'])

    def test_day_clamp_in_short_months(self):
        rows = INS.plan(6000000, 3, 2000000, '1405/11/30', 'monthly', '30', '')
        self.assertEqual(rows[1]['due'], '1405/12/29')   # اسفند معمولی ۲۹ روز است

    def test_last_installment_adjusts_remainder(self):
        rows = INS.plan(10000001, 6, 2500000, '1405/09/20', 'monthly', '28', '')
        amounts = [int(r['amount']) for r in rows]
        self.assertEqual(sum(amounts), 10000001)


class Tariffs(unittest.TestCase):
    """ماده ۲۱: تعرفه خدمات."""

    def test_defaults_ensured(self):
        db = mkdb()
        self.assertTrue(len(TR.items(db)) >= 8)
        names = TR.names(db)
        self.assertIn('حفاری و خاک‌برداری', names)

    def test_price_and_unit_lookup(self):
        db = mkdb()
        TR.save(db, [{'name': 'حفاری', 'unit': 'مترمکعب', 'price': 450000}])
        self.assertEqual(TR.price_of(db, 'حفاری'), 450000)
        self.assertEqual(TR.unit_of(db, 'حفاری'), 'مترمکعب')
        self.assertEqual(TR.price_of(db, 'نامعلوم'), 0.0)


class GeoBank(unittest.TestCase):
    """ماده ۱۸: بانک خیابان/کوچه/پلاک با سلسله‌مراتب."""

    def test_hierarchy_and_dedupe(self):
        db = mkdb()
        GEO.add_path(db, 'امام', 'شهید رجایی', '24', label='علی احمدی')
        GEO.add_path(db, 'امام', 'شهید رجایی', '24', label='علی احمدی')   # تکراری نیست
        self.assertEqual(len(GEO.items(db)), 3)
        kinds = [x['kind'] for x in GEO.sorted_items(db)]
        self.assertEqual(kinds, ['street', 'alley', 'plak'])
        self.assertEqual(GEO.names_for(db, 'alley', parent='امام'), ['شهید رجایی'])

    def test_capture_from_permit_vals(self):
        db = mkdb()
        n = GEO.capture(db, {'خیابان': 'ولایت', 'کوچه': 'گلستان', 'پلاک ساختمانی': '۱۲'}, owner='حسین رضایی')
        self.assertEqual(n, 3)
        self.assertEqual(GEO.names_for(db, 'street'), ['ولایت'])

    def test_extract_from_residents(self):
        db = mkdb()
        db['H'] = [{'id': 1, 'name': 'علی', 'family': 'کریمی', 'address': 'خیابان امام، کوچه شهید رجایی، پلاک ۲۴'}]
        checked, fresh = GEO.extract_from_residents(db)
        self.assertEqual(checked, 1)
        self.assertEqual(fresh, 3)
        plak = [x for x in GEO.items(db) if x['kind'] == 'plak']
        self.assertTrue(plak and plak[0].get('label') == 'علی کریمی')

    def test_delete_cascade(self):
        db = mkdb()
        GEO.add_path(db, 'امام', 'رجایی', '10')
        sid = GEO.items(db)[0]['id']
        GEO.delete(db, sid)
        self.assertEqual(len(GEO.items(db)), 0)


class ClearanceServices(unittest.TestCase):
    """ماده ۲۲: خدمات تسویه‌نشده در مفاصاحساب."""

    def _resident(self):
        return {'id': 7, 'name': 'زهرا', 'family': 'موسوی', 'nid': '1234567890', 'father': 'رضا'}

    def test_unpaid_service_blocks_clearance(self):
        db = mkdb()
        r = self._resident()
        db['SV'] = [{'id': 1, 'resident': '7', 'kind': 'حفاری و خاک‌برداری', 'amount': 900000,
                     'pay_status': 'در انتظار پرداخت', 'date': '1405/08/10'}]
        rows = CL.dues_rows(db, r)
        self.assertTrue(any('خدمت دهیاری' == c[0] for c in rows))
        html = CL.html(db, r)
        self.assertIn('خدمات', html)

    def test_paid_service_clears(self):
        db = mkdb()
        r = self._resident()
        db['SV'] = [{'id': 1, 'resident': '7', 'kind': 'حمل نخاله', 'amount': 500000,
                     'pay_status': 'پرداخت‌شده', 'date': '1405/08/10'}]
        html = CL.html(db, r)
        self.assertIn('حساب تسویه‌شده', html)

    def test_account_html_contains_services(self):
        db = mkdb()
        r = self._resident()
        db['SV'] = [{'id': 1, 'resident': '7', 'kind': 'کارکرد لودر', 'qty': 3, 'price': 250000,
                     'amount': 750000, 'pay_status': 'در انتظار پرداخت'}]
        html = CL.account_html(db, r)
        self.assertIn('کارکرد لودر', html)


class BudgetUpgrade(unittest.TestCase):
    """ماده ۴: ساختار کل/تفضیلی مطابق جدول بودجه دهیاری‌ها."""

    def test_default_tree_two_levels(self):
        db = mkdb()
        codes = {x['code'] for x in BG.items(db)}
        parents = {x.get('parent') for x in BG.items(db) if x.get('parent')}
        self.assertTrue(parents <= codes)   # همه والد‌ها موجودند
        # نسخه ۷٫۸: کدینگ رسمی — چهار سرفصل کل (درآمد ۱۰۰۰۰، جاری ۱۰۰۰۰۰، عمرانی ۲۰۰۰۰۰، مالی ۳۰۰۰۰۰)
        roots = [x for x in BG.items(db) if not x.get('parent')]
        self.assertGreaterEqual(len(roots), 4)
        self.assertTrue({'10000', '100000', '200000', '300000'} <= codes)
        # چند سطحی: 11110 زیر 11100 زیر 11000 زیر 10000
        parent_of = {str(x['code']): str(x.get('parent') or '') for x in BG.items(db)}
        self.assertEqual(parent_of.get('11110'), '11100')
        self.assertEqual(parent_of.get('11100'), '11000')
        self.assertEqual(parent_of.get('11000'), '10000')

    def test_upgrade_from_v76_keeps_amounts(self):
        db = mkdb()
        # شبیه‌سازی بودجه نسخه ۷٫۶ (کد قدیمی ۷-۱): ارتقا به کدینگ رسمی + بایگانی نسخه قبلی (ماده ۱۹)
        old = BG.seed_items()
        for x in old:
            if x['code'] == '۷-۱':
                x['amount'] = 1200000
        db['cfg']['budget_items'] = old
        db['cfg'].pop('budget_ver', None)
        self.assertTrue(BG.ensure_defaults(db))
        self.assertTrue(db['cfg'].get('budget_backup'))            # نسخه قبلی بایگانی شده است
        self.assertTrue({'10000', '100000'} <= {x['code'] for x in BG.items(db)})

    def test_check_budget_capital_share(self):
        db = mkdb()
        items = BG.seed_items()
        for it in items:
            if it['code'] == '110110':      # جاری (نسخه ۷٫۸)
                it['amount'] = 9000000
            if it['code'] == '210100':      # عمرانی
                it['amount'] = 1000000
        BG.save_items(db, items)
        warns = BG.check_budget(db)
        self.assertTrue(any('۴۰٪' in w for w in warns))


class PermitV77(unittest.TestCase):
    """مواد ۱۷، ۲: شرح تخلف، شماره‌های خودکار، اختصاص فرم‌ها."""

    def _p(self, tids=()):
        return {'id': 0, 'tids': list(tids), 'vals': {}, 'eng': {}, 'violations': [], 'fm': {}}

    def test_violation_text(self):
        p = self._p()
        p['violations'] = ['بدون مجوز', 'رعایت ضوابط']
        self.assertEqual(PM.violation_text(p), 'بدون مجوز و بدون رعایت ضوابط')
        p['violations'] = ['پروانه ساختمانی']
        self.assertEqual(PM.violation_text(p), 'بدون پروانه ساختمانی')

    def test_form_overrides(self):
        p = self._p()
        p['fm'] = {'t5': {'شماره ثبت': 'و-1405/3', 'تاریخ': '1405/05/01'}}
        self.assertEqual(PM.form_overrides(p, 't5')['شماره ثبت'], 'و-1405/3')
        self.assertEqual(PM.form_overrides(p, 't6'), {})

    def test_editor_hides_auto_fields(self):
        db = mkdb()
        p = self._p()
        self.assertFalse(PM.editor_hide(p, 'تاریخ شروع', db))
        self.assertTrue(PM.editor_hide(p, 'شماره برگه تعهد نظارت', db))
        self.assertTrue(PM.editor_hide(p, 'شماره گزارش ۲', db))
        self.assertFalse(PM.editor_hide(p, 'شماره اخطاریه', db))   # فرم ۱۵ نیست
        tpl15 = next(t for t in db['tpl'] if t.get('n', '').startswith('فرم ۱۵'))
        p['tids'] = ['t%s' % tpl15['id']]
        self.assertTrue(PM.editor_hide(p, 'شماره اخطاریه', db))    # با فرم ۱۵ خودکار می‌آید

    def test_editor_hide_only_true_when_needed(self):
        p = self._p()
        p['tids'] = ['tx']
        # فرم نامعلوم → فرم ۱۵ نیست → اخطاریه دستی می‌ماند
        self.assertFalse(PM.editor_hide(p, 'تاریخ اخطاریه'))

    def test_end_work_assignment(self):
        db = mkdb()
        p = self._p()
        p['vals']['__پایان کار'] = '1'
        changed = PM.assign_end_work(db, p)
        self.assertIn('شماره گواهی پایان ساخت', changed)
        self.assertIn('تاریخ گواهی پایان ساخت', changed)
        self.assertTrue(str(p['vals']['شماره گواهی پایان ساخت']).strip())
        # بار دوم شماره تازه نمی‌گیرد
        self.assertEqual(PM.assign_end_work(db, p), [])

    def test_violation_letter_auto_created(self):
        db = mkdb()
        tpl = next(t for t in db['tpl'] if t.get('n', '').startswith('فرم ۱۵'))
        p = self._p(tids=['t%s' % tpl['id']])
        p['vals']['نام مالک'] = 'تست مالک'
        db['P'] = []
        PM.assign_violation_letter(db, p)
        self.assertTrue(str(p['vals'].get('شماره اخطاریه') or '').strip())
        self.assertTrue(any(l.get('t') == 'out' for l in db['L']))

    def test_floors_summary_one_line(self):
        p = self._p()
        p['fl'] = {'1': {'rows': [{'use': 'مسکونی', 'area': 120, 'units': 2}]},
                   '2': {'rows': [{'use': 'راه‌پله', 'area': 12, 'units': 0}, {'use': 'مسکونی', 'area': 108, 'units': 2}]}}
        s = PM.floors_summary(p, 'fl')
        self.assertIn('همکف', s)
        self.assertIn('۱۲۰ متر', s)

    def test_form_choices_no_matni(self):
        db = mkdb()
        for _k, label in PM.form_choices(db):
            self.assertNotIn('(متنی)', label)


class FishTemplateCat(unittest.TestCase):
    """ماده ۵: قالب Word فیش با دسته slip شناسایی می‌شود (قبلاً نامه می‌شد)."""

    def test_slip_cat_accepted(self):
        import io
        import zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w') as z:
            z.writestr('[Content_Types].xml', '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
            z.writestr('word/document.xml', '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body/></w:document>')
        entry = SVFILES.add_word_template(buf.getvalue(), 'fish.docx', 'slip')
        self.assertEqual(entry['cat'], 'slip')


class SchemaRegistration(unittest.TestCase):
    """ماده ۲۰: ماژول خدمات ثبت‌شده."""

    def test_sv_schema_registered(self):
        from dabirkhane.domain.schemas import SCHEMAS, NEW_LISTS
        self.assertIn('SV', SCHEMAS)
        self.assertIn('SV', NEW_LISTS)
        s = SCHEMAS['SV']
        self.assertEqual(s.tab, 'services')
        keys = [f.key for f in s.fields]
        for k in ('kind', 'customer_kind', 'resident', 'org', 'qty', 'price', 'amount', 'pay_status'):
            self.assertIn(k, keys)

    def test_lists_constant(self):
        from dabirkhane.constants import LISTS, TAB_LISTS, SECTIONS
        self.assertIn('SV', LISTS)
        self.assertIn('GEO', LISTS)
        self.assertEqual(TAB_LISTS.get('services'), ('SV',))
        self.assertIn(('services', 'خدمات و کارکرد ماشین‌آلات'), SECTIONS)


if __name__ == '__main__':
    unittest.main()
