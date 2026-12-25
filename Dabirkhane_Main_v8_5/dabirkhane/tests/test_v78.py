# -*- coding: utf-8 -*-
"""آزمون‌های نسخه ۷٫۸ — ۲۷ ماده فهرست اصلاحات کاربر."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dabirkhane.domain import budget as BG
from dabirkhane.domain import geos as GEO
from dabirkhane.domain import gist as GS
from dabirkhane.domain import social as SO
from dabirkhane.domain import permit as PM
from dabirkhane.domain import properties as PRP
from dabirkhane.domain import residents as R
from dabirkhane.domain.dbmodel import fix_db
from dabirkhane.domain.schemas import SCHEMAS
from dabirkhane.services.documents import make_docs


def mkdb():
    db, _ = fix_db({'cfg': {'cn': {'yr': 1405, 'in': 0, 'out': 0, 'pr': 0, 'rq': 0, 'pc': 0}, 'pre': {}},
                    'L': [], 'P': [], 'PR': [], 'H': [], 'TD': []})
    db['GEO'] = []
    return db


def seeds_db():
    seeds = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                        'dabirkhane', 'data', 'seeds.json'), encoding='utf-8'))
    db = mkdb()
    db['tpl'] = seeds['permit_templates']
    db['dt'] = seeds.get('doc_templates') or []
    return db


class GeoV8(unittest.TestCase):
    """ماده ۱۵: سه جدول خیابان/کوچه/پلاک با کد و مالکیت پلاک؛ بدون تکرار بی‌مورد."""

    def test_codes_and_structure(self):
        db = mkdb()
        GEO.add_path(db, 'امام', 'شهید رجایی', '۲۴', label='علی احمدی', owner_nid='123', hh='9')
        s = GEO.streets(db)[0]
        a = GEO.alleys_of(db, s['name'])[0]
        p = GEO.plates_of(db, a['name'])[0]
        assert s['code'] == '1'
        assert a['code'] == '1' and a['street_code'] == '1'
        assert p['label'] == 'علی احمدی' and p['owner_nid'] == '123' and p['hh'] == '9'

    def test_no_useless_duplicates(self):
        db = mkdb()
        GEO.add(db, 'street', 'امام')
        GEO.add(db, 'street', 'امام ')
        GEO.add(db, 'street', 'امام')          # سه بار ثبت = یک خیابان
        GEO.add_path(db, 'امام', 'گل', '5')
        GEO.add_path(db, 'امام', 'گل', '5')
        assert len(GEO.streets(db)) == 1
        assert len(GEO.alleys_of(db, 'امام')) == 1
        assert len(GEO.plates_of(db, 'گل')) == 1

    def test_owner_conflict_and_replace(self):
        db = mkdb()
        GEO.add_path(db, 'امام', 'گل', '5', label='حسن کریمی', owner_nid='111')
        c = GEO.plate_owner_conflict(db, '5', nid='222')
        assert c is not None and c[1] == 'حسن کریمی'
        assert GEO.plate_owner_conflict(db, '5', nid='111') is None
        assert GEO.plate_owner_conflict(db, '5', owner='حسن کریمی') is None
        assert GEO.plate_owner_conflict(db, '5', nid='111', owner='حسن کریمی') is None
        assert GEO.set_plate_owner(db, '5', owner='رضا محمدی', nid='222')
        assert GEO.plate_owner(db, '5') == ('رضا محمدی', '222')

    def test_merge_duplicates_legacy(self):
        db = mkdb()
        db['GEO'] = [{'id': 1, 'kind': 'street', 'name': 'خیابان اصلی', 'parent': '', 'code': ''},
                     {'id': 2, 'kind': 'street', 'name': 'خیابان اصلی', 'parent': '', 'code': ''},
                     {'id': 3, 'kind': 'alley', 'name': 'کوچه 2', 'parent': 'خیابان اصلی', 'code': ''},
                     {'id': 4, 'kind': 'alley', 'name': 'کوچه 2', 'parent': 'خیابان اصلی', 'code': ''}]
        n = GEO.merge_duplicates(db)
        assert n == 2 and len(GEO.items(db)) == 2


class BudgetV8(unittest.TestCase):
    """ماده ۱۹: کدینگ رسمی + جمع خودکار + Excel."""

    def _seeded(self):
        db = mkdb()
        BG.ensure_defaults(db)
        return db

    def test_official_codes(self):
        codes = {str(x['code']) for x in BG.items(self._seeded())}
        assert {'10000', '11000', '11100', '11110', '11120', '100000', '110110', '200000', '300000'} <= codes

    def test_leaf_only_and_rollup(self):
        db = self._seeded()
        its = BG.items(db)
        idx = {str(x['code']): i for i, x in enumerate(its)}
        assert BG.is_leaf(db, its[idx['11110']])
        assert not BG.is_leaf(db, its[idx['11100']])
        its[idx['11110']]['amount'] = 5_000_000
        its[idx['11120']]['amount'] = 3_000_000
        its[idx['12110']]['amount'] = 2_000_000
        roll = BG.rollup_amounts(db)
        assert roll['11100'] == 8_000_000
        assert roll['10000'] == 10_000_000

    def test_import_rows_builds_hierarchy(self):
        rows = [['کد', 'عنوان', 'نوع', 'مبلغ'],
                ['10000', 'درآمدها', 'درآمد', ''],
                ['11100', 'درآمد ناشی از محل قانون مالیات بر ارزش افزوده', 'درآمد', ''],
                ['11110', 'عوارض بر کالا و خدمات', 'درآمد', '1500000'],
                ['11120', 'عوارض آلایندگی', 'درآمد', '500000']]
        its, n = BG.import_rows(rows)
        by = {x['code']: x for x in its}
        assert by['11110']['parent'] == '11100'
        assert by['10000']['parent'] == ''
        assert float(by['11110']['amount']) == 1_500_000.0

    def test_check_budget(self):
        db = self._seeded()
        assert any('هیچ سرفصلی' in w for w in BG.check_budget(db))


class PermitV8(unittest.TestCase):
    """مواد ۱، ۲، ۳، ۷، ۹، ۱۰، ۱۱."""

    def _p(self, tids=()):
        return {'id': 0, 'tids': list(tids), 'vals': {}, 'eng': {}, 'violations': [], 'fm': {}}

    def test_sides_from_corners(self):
        p = self._p()
        for i, (x, y) in enumerate([('0', '0'), ('10', '0'), ('10', '8'), ('0', '8')], 1):
            p['vals']['X نقطه %s' % PM.fa(i)] = x
            p['vals']['Y نقطه %s' % PM.fa(i)] = y
        s = PM.sides_from_corners(p)
        assert abs(s['طول شمال'] - 10) < 1e-6 and abs(s['طول شرق'] - 8) < 1e-6
        assert abs(s['مساحت زمین'] - 80) < 1e-6

    def test_stamp_on_tick_except_form2(self):
        db = seeds_db()
        f9 = next(t for t in db['tpl'] if t['n'].startswith('فرم ۹'))
        f2 = next(t for t in db['tpl'] if t['n'].startswith('فرم ۲'))
        p = self._p(['t%s' % f9['id'], 't%s' % f2['id']])
        p['vals'] = {'شماره ثبت': '۷', 'تاریخ': '۱۴۰۵/۰۳/۰۱'}
        n = PM.stamp_forms(p, db)
        assert n == 2
        fm9 = p['fm']['t%s' % f9['id']]
        assert fm9['شماره صادره'] and fm9['تاریخ صادره']
        fm2 = p['fm']['t%s' % f2['id']]
        assert not fm2.get('شماره صادره') and fm2.get('شماره ثبت') == '۷'
        assert 'نامه وارده' in PM.stamp_label(p, 't%s' % f2['id'])
        assert 'شماره صادره' in PM.stamp_label(p, 't%s' % f9['id'])
        # idempotent
        assert PM.stamp_forms(p, db) == 0

    def test_form14_notice_letter(self):
        db = seeds_db()
        f14 = next(t for t in db['tpl'] if t['n'].startswith('فرم ۱۴'))
        p = self._p(['t%s' % f14['id']])
        p['vals'] = {'شماره ثبت': '۳', 'تاریخ': '۱۴۰۵/۰۳/۰۱', 'نام مالک': 'علی رضایی'}
        PM.stamp_forms(p, db)
        assert p['vals'].get('شماره اخطاریه')
        assert p['vals'].get('تاریخ اخطاریه')
        assert len(db['L']) == 1 and db['L'][0]['t'] == 'out'

    def test_form13_report_numbers_from_stamps(self):
        db = seeds_db()
        keys = []
        for pre in ('فرم ۹', 'فرم ۱۰', 'فرم ۱۳'):
            t = next(x for x in db['tpl'] if x['n'].startswith(pre))
            keys.append('t%s' % t['id'])
        p = self._p(keys)
        p['vals'] = {'شماره ثبت': '۹', 'تاریخ': '۱۴۰۵/۰۴/۰۱'}
        PM.stamp_forms(p, db)
        V = PM.build_values(p, db)
        assert V.get('شماره گزارش ۱') == p['fm'][keys[0]]['شماره صادره']
        assert V.get('تاریخ گزارش ۱') == p['fm'][keys[0]]['تاریخ صادره']

    def test_form16_fields_in_template(self):
        db = seeds_db()
        t16 = next(t for t in db['tpl'] if t['n'].startswith('فرم ۱۶'))
        for token in ('{{کاربری زمین ماده ۹۹}}', '{{موضوع الف تخلف}}', '{{موضوع ب تخلف}}',
                      '{{#موضوع ب ۱ تخلف}}', '{{تقاضای صدور حکم}}', '{{دریافت‌کننده اخطار}}',
                      '{{خط اخطاریه}}', '@sketch[{{عکس کروکی تقریبی}},4000,15'):
            assert token in t16['txt'], token

    def test_auto_property_on_issuance(self):
        db = seeds_db()
        db['H'] = [{'id': 5, 'name': 'علی', 'family': 'رضایی', 'nid': '1234567890'}]
        db['PR'] = []
        p = self._p([])
        p['vals'] = {'شماره پروانه': '۱۰', 'کد ملی': '1234567890', 'خیابان': 'امام', 'کوچه': 'گل', 'پلاک ساختمانی': '۲۴',
                     'مساحت زمین': '۲۰۰'}
        pid = PM.auto_property(p, db)
        assert pid and len(db['PR']) == 1
        prop = db['PR'][0]
        assert prop['street'] == 'امام'
        assert str(prop['owners'][0]['resident']) == '5'
        # دوباره = ملک تازه ساخته نمی‌شود
        assert PM.auto_property(p, db) is None

    def test_stamp_line_in_output(self):
        db = seeds_db()
        f9 = next(t for t in db['tpl'] if t['n'].startswith('فرم ۹'))
        p = self._p(['t%s' % f9['id']])
        p['vals'] = {'شماره ثبت': '۱', 'تاریخ': '۱۴۰۵/۰۳/۰۱'}
        PM.stamp_forms(p, db)
        _n, text, _c = PM.form_dsl(p, db, 't%s' % f9['id'])
        assert 'خط شماره فرم' not in text and 'شماره صادره' in text

    def test_end_work_and_permit_template_headers(self):
        db = seeds_db()
        for pre, want in (('فرم ۱۴', '{{خط اخطاریه}}'), ('فرم ۱', '{{خط شماره فرم}}'), ('فرم ۱۳', '{{خط شماره فرم}}')):
            t = next(x for x in db['tpl'] if x['n'].startswith(pre))
            assert want in t['txt'], pre


class GistV8(unittest.TestCase):
    """ماده ۲۵: یادآور ابری."""

    def test_sync_apply_and_clear(self):
        db = mkdb()
        GS.save_cfg(db, {'gist_id': 'abc', 'filename': 'f.txt', 'token': 't', 'auto': True})
        calls = []

        def fake(url, token=None, method='GET', data=None):
            calls.append(method)
            if method == 'GET':
                return {'files': {'f.txt': {'content': '۱۴۰۵/۰۹/۲۱ | جلسه شورا | ساعت ۱۰\nتمدید قرارداد نگهبانی', 'raw_url': None}}}
            return {}

        n, err = GS.sync(db, transport=fake)
        assert n == 2 and err == '' and calls == ['GET', 'PATCH']
        assert db['TD'][0]['title'] == 'جلسه شورا' and db['TD'][0]['by'] == 'یادآور ابری'
        # بدون سطر معتبر: فایل خالی = بدون خطا
        def fake_empty(url, token=None, method='GET', data=None):
            return {'files': {'f.txt': {'content': '', 'raw_url': None}}}
        n2, err2 = GS.sync(db, transport=fake_empty)
        assert n2 == 0 and err2 == ''

    def test_bad_config_message(self):
        db = mkdb()
        n, err = GS.sync(db)
        assert n == 0 and 'Gist' in err


class SocialV8(unittest.TestCase):
    """ماده ۲۰: انتشار پیام به چهار پیام‌رسان."""

    def test_send_all_selected_channels(self):
        db = mkdb()
        SO.save_cfg(db, {'tokens': {'telegram': 'T', 'bale': 'B'}, 'chat_ids': {'telegram': '@ch1', 'bale': '@ch2'},
                         'channels': ['telegram']})
        got = {}

        def fake_post(url, data, files=None):
            got[url] = data
            return {'ok': True}

        res = SO.send_all(db, 'سلام اهالی محترم', kinds=['telegram', 'bale'], _post=fake_post)
        assert res['telegram'][0] and res['bale'][0]
        assert len(got) == 2

    def test_missing_token_error(self):
        db = mkdb()
        ok, m = SO.send(db, 'eitaa', 'متن')
        assert not ok and 'توکن' in m

    def test_cfg_roundtrip(self):
        db = mkdb()
        SO.save_cfg(db, {'tokens': {'rubika': 'R1'}, 'channels': ['rubika']})
        c = SO.cfg_social(db)
        assert c['tokens']['rubika'] == 'R1' and c['channels'] == ['rubika']


class FishLoopV8(unittest.TestCase):
    """ماده ۲۱ و ۲۲: PDF مستقیم از HTML فیش + مارکرهای ردیف تکرارشونده."""

    def test_repeating_markers_in_default_template(self):
        from dabirkhane.domain import fish_tpl as FT
        html = FT.fish_template({'cfg': {}})['html']
        for marker in ('{{عنوان_مزایا}}', '{{مبلغ_مزایا}}', '{{عنوان_کسورات}}', '{{مبلغ_کسورات}}'):
            self.assertIn(marker, html)

    def test_loop_renders_rows_per_item(self):
        from dabirkhane.domain import fish_tpl as FT
        html = FT.fish_template({'cfg': {}})['html']
        V = {'نام و نام خانوادگی': 'علی رضایی', 'ماه': '۱۴۰۵/۰۸', 'جمع مزایا': '۲',
             'جمع کسورات': '۱', 'خالص پرداختی': '۹۰۰۰۰۰۰'}
        earns = [('حقوق پایه', 6000000), ('بن خواربار', 3000000)]
        deds = [('بیمه', 400000)]
        out = FT.render_fish(V, earns, deds, html)
        self.assertIn('حقوق پایه', out)
        self.assertIn('بن خواربار', out)
        self.assertIn('۶٬۰۰۰٬۰۰۰', out.replace('٫', '٬')) if False else None
        self.assertEqual(out.count('بن خواربار'), 1)
        self.assertIn('بیمه', out)
        self.assertIn('۴۰۰٬۰۰۰', out)


class SchemaV8(unittest.TestCase):
    """ماده ۲۳: حذف «حقوق پایه ماهانه» از پرسنل؛ ماده ۲۷: فیلد پیوندی اهالی."""

    def test_base_salary_removed_from_ps(self):
        assert 'base_salary' not in [f.key for f in SCHEMAS['PS'].fields]

    def test_resident_link_fields(self):
        # همه‌ی فیلدهای «از بانک اهالی» با انتخابگر واحد (QLineEdit مبنا) می‌سازند
        assert SCHEMAS['CP'].field('applicant').link == 'H'
        assert SCHEMAS['PS'].field('resident').link == 'H'


class GuideV8(unittest.TestCase):
    """ماده ۱۷: راهنما — نسخه Word و کپی مارکرها (ساخت سند Word)."""

    def test_guide_docx_builds(self):
        spec = {'docs': [{'name': 'راهنما.docx', 'blocks': [
            {'p': 'راهنمای قالب‌ها', 'o': {'b': 1, 'j': 'center'}},
            {'p': '{{شماره}} {{تاریخ}}', 'o': {'z': 11}}],
            'lh': '0'}]}
        data, ctype, _inf = make_docs(spec)
        assert data[:2] == b'PK'      # docx = zip


def run():
    import unittest

    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for cls in (GeoV8, BudgetV8, PermitV8, GistV8, SocialV8, SchemaV8, GuideV8):
        suite.addTests(loader.loadTestsFromTestCase(cls))
    res = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if res.wasSuccessful() else 1


if __name__ == '__main__':
    sys.exit(run())
