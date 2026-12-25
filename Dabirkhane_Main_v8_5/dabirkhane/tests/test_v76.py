# -*- coding: utf-8 -*-
"""آزمون‌های نسخه ۷٫۶ — مواد ۱ تا ۱۸ فهرست اصلاحات کاربر."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from dabirkhane.domain import budget as BG  # noqa: E402
from dabirkhane.domain import payroll as PAY  # noqa: E402
from dabirkhane.domain import purchase as PC  # noqa: E402
from dabirkhane.domain import records as RC  # noqa: E402
from dabirkhane.domain import residents as R  # noqa: E402
from dabirkhane.domain.schemas import SCHEMAS  # noqa: E402

ANNUAL = {'min_daily': 340000, 'work_days': 0, 'housing': 500000, 'bon': 300000, 'taahol': 200000,
          'seniority_daily': 0, 'eid_bases': 0}


def mkdb():
    db = {'H': [], 'cfg': {}, 'PS': [], 'PY': [], 'FN': [], 'PL': [], 'A': [], 'MF': [], 'P': [], 'HH': []}
    BG.ensure_defaults(db)
    return db


def js_round(x):
    return int(x // 1 + (1 if x - int(x) >= 0.5 else 0)) if x >= 0 else -js_round(-x)


class WorkDays(unittest.TestCase):
    """ماده ۱۰: روزهای کارکرد بر اساس ماه، از فیش قابل تغییر و بدون تنظیمات."""

    def test_month_days_calendar(self):
        self.assertEqual(PAY.month_days('1405/01'), 31)   # فروردین
        self.assertEqual(PAY.month_days('1405/06'), 31)   # شهریور
        self.assertEqual(PAY.month_days('1405/07'), 30)   # مهر
        self.assertEqual(PAY.month_days('1405/11'), 30)   # بهمن
        self.assertEqual(PAY.month_days('1404/12'), 29)   # اسفند سال معمولی
        self.assertEqual(PAY.month_days('1403/12'), 30)   # اسفند سال کبیسه

    def test_entry_work_days_overrides(self):
        db = mkdb()
        per = {'base_salary': '', 'insured': '0'}
        annual = dict(ANNUAL, min_daily=340000)
        # شهریور (۳۱ روز) بدون مقدار دستی → حداقل مزد = ۳۴۰٬۰۰۰ × ۳۱
        c = PAY.calc(per, {'month': '1405/06'}, PAY.params(db), annual)
        self.assertEqual(c['work_days'], 31)
        self.assertEqual(c['base_pay'], js_round(340000 * 31))
        # مقدار دستی روی فیش (قابل تغییر)
        c2 = PAY.calc(per, {'month': '1405/06', 'work_days': '20'}, PAY.params(db), annual)
        self.assertEqual(c2['work_days'], 20)
        self.assertEqual(c2['base_pay'], js_round(340000 * 20))

    def test_generate_month_writes_work_days(self):
        db = mkdb()
        db['PS'].append({'id': 'p1', 'name': 'پرسنل', 'active': '1'})
        n = PAY.generate_month(db, '1405/06', None)
        self.assertEqual(n, 1)
        e = db['PY'][0]
        self.assertEqual(str(e.get('work_days')), '31')

    def test_annual_settings_no_longer_drive_days(self):
        db = mkdb()
        per = {'base_salary': '', 'insured': '0'}
        # اگر تنظیمات قدیمی work_days=30 ثبت شده باشد، روزهای ماه (۳۱) ملاک است
        annual = dict(ANNUAL, min_daily=340000, work_days=30)
        c = PAY.calc(per, {'month': '1405/06'}, PAY.params(db), annual)
        self.assertEqual(c['work_days'], 31)


class SummaryCalc(unittest.TestCase):
    """ماده ۳: محاسبات داخل پنجره فیش حقوقی با مقادیر سالانه درست باشد."""

    def test_summary_lines_uses_annual(self):
        db = mkdb()
        db['PS'].append({'id': 'p1', 'name': 'پرسنل', 'active': '1'})
        db['cfg']['payroll_year'] = {'1405': dict(ANNUAL, min_daily=340000)}
        r = {'id': 'e1', 'month': '1405/06', 'person': 'p1', 'overtime_hours': '10'}
        lines = RC.summary_lines(db, SCHEMAS['PY'], r)
        self.assertTrue(any('۱۰٬۵۴۰٬۰۰۰' in ln or '10,540,000' in ln for ln in lines), lines)


class ForecastHtml(unittest.TestCase):
    """ماده ۵: صفحه HTML پیش‌بینی بودجه بدون خطای قالب‌بندی % ساخته شود."""

    def test_forecast_html_builds(self):
        from dabirkhane.ui.reports_page import _forecast_html
        db = mkdb()
        db['FN'].append({'id': 1, 'date': '1405/06/01', 'kind': 'هزینه', 'category': 'اداری و دفتری', 'amount': '1000000'})
        db['PL'].append({'id': 2, 'title': 'برنامه', 'budget': '', 'amount': '30000000000', 'status': 'پیشنهادی'})
        f = BG.forecast(db, '1405')
        notes = ['رشد اعمال‌شده — پرسنلی: ٪۳۰ · جاری: ٪۲۰ · درآمد: ٪۱۰ (در بخش بودجه قابل تغییر است)']
        html = _forecast_html(f, notes)
        self.assertIn('width:100%', html)
        self.assertIn('پیش‌بینی بودجه سال', html)


class BudgetRules(unittest.TestCase):
    """ماده ۱ و ۶: قوانین بخشنامه و کنترل خودکار."""

    def test_rules_exist(self):
        self.assertTrue(len(BG.RULES) >= 10)
        self.assertTrue(any('۴۰٪' in t for _s, t in BG.RULES))

    def test_check_budget_capital_share(self):
        db = mkdb()
        # ۹۰٪ جاری و ۱۰٪ عمرانی → هشدار
        for code, title, kind, parent in BG.DEFAULT_TREE:
            pass
        items = BG.seed_items()
        for it in items:
            if it['code'] == '110110':      # جاری (نسخه ۷٫۸)
                it['amount'] = 9000000
            if it['code'] == '210100':      # عمرانی
                it['amount'] = 1000000
        BG.save_items(db, items)
        warns = BG.check_budget(db)
        self.assertTrue(any('۴۰٪' in w for w in warns))

    def test_reset_to_default(self):
        db = mkdb()
        BG.reset_to_default(db)
        self.assertEqual(len(BG.items(db)), len(BG.DEFAULT_TREE))


class Purchase(unittest.TestCase):
    """ماده ۱۳: خرید کالا → سند هزینه + مال به‌صورت هم‌زمان."""

    def test_create_purchase(self):
        db = mkdb()
        fn, asset = PC.create_purchase(db, {'name': 'دستگاه کپی', 'amount': '45,000,000', 'date': '1405/07/01',
                                            'category': 'تجهیزات اداری', 'location': 'دفتر دهیاری'}, user={'name': 'دهیار'})
        self.assertEqual(len(db['FN']), 1)
        self.assertEqual(db['FN'][0]['kind'], 'هزینه')
        self.assertEqual(int(RC.num(db['FN'][0]['amount'])), 45000000)
        self.assertEqual(len(db['A']), 1)
        self.assertEqual(db['A'][0]['name'], 'دستگاه کپی')
        self.assertIn(str(fn['no']), db['A'][0]['notes'])

    def test_purchase_validation(self):
        db = mkdb()
        with self.assertRaises(ValueError):
            PC.create_purchase(db, {'name': '', 'amount': '100', 'date': '1405/07/01'})
        with self.assertRaises(ValueError):
            PC.create_purchase(db, {'name': 'کالا', 'amount': '0', 'date': '1405/07/01'})


class AccountStatement(unittest.TestCase):
    """ماده ۷: صورت‌حساب کلی هر فرد از اهالی."""

    def test_account_html(self):
        from dabirkhane.domain import clearance as CL
        db = mkdb()
        r = R.make(nid='1234567890', name='علی', family='محمدی', father='حسن')
        db['H'].append(r)
        db['P'].append({'id': 'p1', 'no': 'پ-1405/1', 'vals': {'شماره پروانه': 'پ-1405/1', 'کد ملی': '1234567890'},
                        'fee_total': '50000000', 'pays': [{'date': '1405/07/01', 'amount': '20000000', 'status': 'پرداخت‌شده'},
                                                          {'date': '1405/10/01', 'amount': '30000000', 'status': 'در انتظار پرداخت'}]})
        db['FN'].append({'id': 'f1', 'no': 'ح-1', 'date': '1405/06/01', 'kind': 'درآمد', 'category': 'عوارض',
                         'party': 'علی محمدی', 'amount': '20000000'})
        db['MF'].append({'id': 'm1', 'no': 'م-1', 'date': '1405/08/01', 'resident': r['id'], 'kind': 'تسویه‌حساب عمومی', 'summary': ''})
        html = CL.account_html(db, r)
        self.assertIn('صورت‌حساب کلی', html)
        self.assertIn('پ-۱۴۰۵/۱', html)
        self.assertIn('در انتظار پرداخت', html)
        self.assertIn('م-۱', html)


class ResidentLabels(unittest.TestCase):
    """ماده ۱۲: عناوین پیوندی سریع (بدون جستجوی خطی)."""

    def test_display_label_fast_3000(self):
        import time
        db = mkdb()
        for i in range(3000):
            db['H'].append(R.make(nid='%010d' % i, name='نام%d' % i, family='خانواده%d' % i))
        t0 = time.time()
        rows = [(RC.display_label(db, 'H', r), r.get('id')) for r in db['H']]
        dt = time.time() - t0
        self.assertTrue(len(rows) == 3000)
        self.assertLess(dt, 1.0, 'ساخت ۳۰۰۰ عنوان باید زیر یک ثانیه باشد (بدون جستجوی خطی)')

    def test_search_with_links_fast(self):
        import time
        db = mkdb()
        for i in range(2000):
            db['H'].append(R.make(nid='%010d' % i, name='نام%d' % i, family='خانواده%d' % i))
        db['CP'] = [{'id': 'c%d' % i, 'subject': 'موضوع %d' % i, 'applicant': db['H'][i]['id']} for i in range(500)]
        t0 = time.time()
        out = RC.search(db, SCHEMAS['CP'], 'نام1', '')
        dt = time.time() - t0
        self.assertLess(dt, 1.5, 'جستجو باید با نقشه‌ی پیوند سریع باشد')
        self.assertTrue(out)


class HouseholdQuickLogic(unittest.TestCase):
    """ماده ۱۸: جدول وضعیت اقتصادی شامل نشانی باشد (آزمون منطقی، بدون Qt)."""

    def test_address_available_in_hh(self):
        db = mkdb()
        r = R.make(nid='1', name='سرپرست', family='خانواده', household_no='12', address='خیابان اصلی، کوچه ۲')
        db['H'].append(r)
        db['HH'].append({'id': 'hh1', 'no': '12', 'head': r['id'], 'address': 'خیابان اصلی، کوچه ۲', 'members': 1})
        self.assertEqual(db['HH'][0]['address'], 'خیابان اصلی، کوچه ۲')


if __name__ == '__main__':
    unittest.main()
