# -*- coding: utf-8 -*-
"""آزمون‌های نسخه ۸٫۲ — اجرای بازخوردهای ۱۹گانه کاربر:
۱ معابر (پلاک خیابان بدون کوچه)، ۲ حذف ارسال زنجیره‌ای، ۳ پیشنهاد هوشمند سرفصل بودجه،
۶/۸/۹ مانده مرخصی و مرخصی ساعتی، ۱۰ فرم مرخصی/ماموریت، ۱۱ پیش‌فرض قالب‌ها، ۱۳ بحران و آتش‌نشانی، ۱۹ پیش‌نویس شورا.
"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['DABIR_DATA'] = tempfile.mkdtemp()

from dabirkhane.config import ensure_dirs
ensure_dirs()

from dabirkhane.domain import budget as BG
from dabirkhane.domain import crisis as CR
from dabirkhane.domain import geos as GEO
from dabirkhane.domain import lm_forms as LM
from dabirkhane.domain import payroll as PR
from dabirkhane.domain import templates as TP
from dabirkhane.domain.schemas import SCHEMAS


def mkdb():
    return {'cfg': {}, 'H': [], 'PS': [], 'AT': [], 'PY': [], 'GEO': [], 'CF': [], 'FI': [], 'dt': [], 'tpl': [],
            'AU': [], 'tomb': []}


class RoadsBank(unittest.TestCase):
    """بازخورد ۱: پلاک‌های خیابان بدون کوچه در مرور آبشاری دیده می‌شود."""

    def test_plates_of_street(self):
        db = mkdb()
        db['GEO'] = [{'id': 's1', 'kind': 'street', 'name': 'امام', 'village': 'روستا', 'code': '1'},
                     {'id': 'p2', 'kind': 'plak', 'name': '۵', 'pid': 's1', 'label': 'احمدی'},
                     {'id': 'p1', 'kind': 'plak', 'name': '۱۲', 'pid': 'a1'}]
        db['GEO'].append({'id': 'a1', 'kind': 'alley', 'name': 'کوچه ۱', 'pid': 's1'})
        names = [x['name'] for x in GEO.plates_of_street(db, 's1')]
        self.assertEqual(names, ['۵'])
        self.assertEqual([x['name'] for x in GEO.plates_of(db, 'a1')], ['۱۲'])


class ChainRemoved(unittest.TestCase):
    """بازخورد ۲: ارسال زنجیره‌ای به اهالی و دفترچه مقاصد کامل حذف شده؛ مقدار قدیمی تنظیمات پاک می‌شود."""

    def test_removed_and_purged(self):
        from dabirkhane.domain import social as SO
        for gone in ('broadcast_chain', 'dm_registry', 'import_dm_registry_text', 'learn_from_updates'):
            self.assertFalse(hasattr(SO, gone), gone)
        db = mkdb()
        db['cfg']['social'] = {'tokens': {'bale': 'T'}, 'dm_registry': {'a': {'name': 'a', 'platforms': {}}}}
        cfg = SO.cfg_social(db)
        self.assertNotIn('dm_registry', cfg)
        self.assertIsNone(db['cfg']['social'].get('dm_registry'))
        self.assertEqual(cfg['tokens'], {'bale': 'T'})


class BudgetSuggest(unittest.TestCase):
    """بازخورد ۳: سرفصل بودجه به‌صورت هوشمند پیشنهاد می‌شود."""

    def test_suggest_payroll_and_purchase(self):
        db = mkdb()
        BG.ensure_defaults(db)
        s = BG.suggest(db, 'پرداخت حقوق مهر ماه پرسنل', kind='هزینه')
        self.assertTrue(s and 'حقوق' in s[0][0], s)
        s2 = BG.suggest(db, 'خرید ملزومات اداری', kind='هزینه')
        self.assertTrue(any('ملزومات' in lab or 'لوازم' in lab for lab, _ in s2), s2)
        self.assertEqual(BG.suggest(db, '', kind='هزینه'), [])

    def test_templates_default_fallback(self):
        """بازخورد ۱۱: پیش‌فرض قالب از tpl_default؛ کلیدهای قدیمی dtd/dtm/dts هم پذیرفته می‌شود."""
        db = mkdb()
        db['dt'] = [{'id': 't1', 'n': 'نامه من', 'cat': 'letter', 'vars': []},
                    {'id': 't2', 'n': 'نامه دوم', 'cat': 'letter', 'vars': []}]
        self.assertEqual(TP.default_tpl(db, 'letter'), 't1')          # خودکار: اولین
        TP.set_default(db, 'letter', 't2')
        self.assertEqual(TP.default_tpl(db, 'letter'), 't2')
        db2 = mkdb()
        db2['dt'] = [{'id': 't9', 'n': 'قدیمی', 'cat': 'letter', 'vars': []}]
        db2['cfg']['dtd'] = 't9'
        self.assertEqual(TP.default_tpl(db2, 'letter'), 't9')          # سازگاری قدیمی
        db2['cfg']['tpl_default'] = {'letter': TP.INTERNAL}
        self.assertEqual(TP.default_tpl(db2, 'letter'), '')            # قالب داخلی برنامه


class HourlyLeave(unittest.TestCase):
    """بازخورد ۹: مرخصی ساعتی به معادل روز در مانده و فیش لحاظ می‌شود."""

    def test_hourly_to_days_and_balance(self):
        per = {'hire_date': '1400/01/01', 'base_salary': '20000000',
               'leaves': [{'type': 'استحقاقی', 'from': '1405/08/10', 'to': '1405/08/10', 'hours': '3.67'},
                          {'type': 'استحقاقی', 'from': '1405/08/01', 'to': '1405/08/02', 'days': '2'}]}
        lv = PR.leave_days_in_month(per, '1405/08')
        self.assertAlmostEqual(lv['days'], 2 + 0.5, places=1)
        bal = PR.leave_balance(per, '1405/08/15')
        self.assertAlmostEqual(bal['taken'], 2.5, places=1)

    def test_hourly_leave_schema_fields(self):
        sub = next(s for s in SCHEMAS['PS'].subs if s.key == 'leaves')
        keys = [f.key for f in sub.fields]
        for k in ('hours', 'from_time', 'to_time'):
            self.assertIn(k, keys)


class LMFormsV82(unittest.TestCase):
    """بازخورد ۱۰ + ۱۱: فرم مرخصی/ماموریت و قالب Word پیش‌فرض."""

    def test_doc_spec_with_word_template(self):
        db = mkdb()
        db['dt'] = [{'id': 'tl', 'n': 'قالب مرخصی من', 'cat': 'leave', 'vars': ['نام و نام خانوادگی']}]
        person = {'name': 'علی', 'family': 'محمدی', 'position': 'نگهبان'}
        row = {'type': 'استحقاقی', 'from': '1405/02/10', 'to': '1405/02/12', 'days': '3'}
        name, spec = LM.doc_spec(db, 'leave_staff', person, row, 'tl')
        self.assertIn('علی محمدی', str(spec['docs'][0]['map']))
        self.assertEqual(spec['docs'][0]['tid'], 'tl')
        self.assertIn('از تاریخ', spec['docs'][0]['need'])


class CrisisSection(unittest.TestCase):
    """بازخورد ۱۳: هسته بحران و حوادث آتش‌نشانی با فرم رسمی."""

    def test_incident_form_and_stats(self):
        db = mkdb()
        db['cfg'] = {'org': 'دهیاری نمونه'}
        db['FI'] = [{'id': '1', 'date': '1405/06/15', 'time': '14:30', 'kind': 'آتش‌سوزی مسکونی',
                     'place': 'محله شمالی', 'damage': '20000000', 'injured': '1', 'deaths': '0',
                     'status': 'ختم حادثه', 'action': 'خاموش‌سازی توسط هسته'}]
        dsl = CR.incident_dsl(db, db['FI'][0])
        self.assertIn('گزارش ثبت حادثه', dsl)
        self.assertIn('آتش‌سوزی', dsl)
        st = CR.incident_stats(db, '1405')
        self.assertEqual(st['count'], 1)
        self.assertEqual(st['damage'], 20000000)
        db['CF'] = [{'name': 'علی', 'family': 'رضایی', 'role': 'فرمانده هسته بحران', 'phone': '0912'}]
        dsl2 = CR.team_dsl(db)
        self.assertIn('فرمانده', dsl2)

    def test_crisis_schemas_registered(self):
        self.assertIn('CF', SCHEMAS)
        self.assertIn('FI', SCHEMAS)
        self.assertEqual(SCHEMAS['CF'].tab, 'crisis')
        self.assertEqual(SCHEMAS['FI'].tab, 'crisis')


class StorePerf(unittest.TestCase):
    """بازخورد ۵: pull بدون تغییر، کل JSON دوباره parse نمی‌کند."""

    def test_get_if_changed(self):
        from dabirkhane.store import Store
        s = Store()
        s.put(0, {'H': [{'id': 1, 'name': 'رضا'}]})
        db, rev = s.get()
        none_db, same_rev = s.get_if_changed(rev)
        self.assertIsNone(none_db)
        self.assertEqual(same_rev, rev)
        db2, rev2 = s.get_if_changed(0)
        self.assertIsNotNone(db2)
        self.assertEqual(rev2, rev)


if __name__ == '__main__':
    unittest.main()
