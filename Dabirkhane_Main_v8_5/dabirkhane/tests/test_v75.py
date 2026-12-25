# -*- coding: utf-8 -*-
"""آزمون‌های نسخه ۷٫۵: سطل بازیافت، بودجه و پیش‌بینی، مفاصاحساب، گزارش ماهانه، خانوارها و پیام‌های سیستمی."""
import os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dabirkhane.domain import budget as BG, clearance as CL, monthly_report as MR, recycle as RB, records as RC
from dabirkhane.domain.dbmodel import fix_db
from dabirkhane.domain.jalali import today
from dabirkhane.domain.schemas import SCHEMAS
from dabirkhane.domain.textutil import num


def mkdb():
    db, _ = fix_db({'cfg': {}})
    return db


class Recycle(unittest.TestCase):
    def test_move_restore_purge(self):
        db = mkdb()
        s = SCHEMAS['FN']
        r = RC.new_record(db, s)
        r.update(kind='هزینه', amount='1000', date='1405/01/01')
        RC.upsert(db, s, r)
        RC.delete(db, s, r['id'], 'مهدی')
        self.assertEqual(db['FN'], [])
        self.assertEqual(len(db['BIN']), 1)
        b = db['BIN'][0]
        self.assertEqual(b['key'], 'FN')
        self.assertIn('هزینه', b['title'])
        ok, msg = RB.restore(db, b['id'])
        self.assertTrue(ok)
        self.assertEqual(len(db['FN']), 1)
        # حذف قطعی
        RC.delete(db, s, db['FN'][0]['id'])
        atts, ok = RB.purge(db, db['BIN'][0]['id'])
        self.assertTrue(ok)
        self.assertEqual(db['BIN'], [])


class Budget(unittest.TestCase):
    def test_defaults_and_labels(self):
        db = mkdb()
        self.assertTrue(len(BG.items(db)) >= 30)
        # نسخه ۷٫۸: کدینگ رسمی سامانه بودجه (سرفصل کل/تفضیلی ۵ و ۶ رقمی) — سازگار با فهرست اصلاحات ماده ۱۹
        joined = ' '.join(BG.labels(db, 'هزینه'))
        self.assertIn('100000', joined)
        self.assertIn('110110', joined)
        self.assertTrue(any('درآمدها' in x for x in BG.labels(db, 'درآمد')))
        self.assertTrue(any('11110' in x for x in BG.labels(db, 'درآمد')))

    def test_forecast_personnel_30pct(self):
        """مثال کاربر: ۵ پرسنل با حدود ۲٫۶ میلیارد هزینه‌ی سالانه → پیشنهاد ۳٫۳۸ میلیارد (رشد ٪۳۰)."""
        db = mkdb()
        db['PY'] = [{'month': '1405/%02d/01' % m, 'gross': '200000000', 'employer_insurance': '33000000'} for m in range(1, 6)]
        f = BG.forecast(db, '1405')
        base = 5 * (200000000 + 33000000)
        self.assertEqual(f['personnel_base'], base)
        self.assertEqual(f['personnel_prop'], base * 1.3)
        self.assertEqual(f['total_prop'], f['personnel_prop'])   # هزینه‌ی دیگر ثبت نشده

    def test_forecast_with_plans_and_income(self):
        db = mkdb()
        # ماده ۵ اصلاحات ۸٫۰: پیش‌بینی روی همه‌ی برگ‌های درخت اعمال می‌شود؛ برنامه‌ی شورا باید به یک
        # سرفصل تفضیلیِ آخر (برگ) وصل شود تا در هزینه‌ی همان کد جمع شود.
        it = next(x for x in BG.items(db) if BG.is_leaf(db, x) and x.get('kind') == 'هزینه')
        db['PL'] = [{'title': 'جشن', 'budget': it['id'], 'amount': '50000000', 'status': 'مصوب شورا'}]
        db['FN'] = [{'date': '1405/02/01', 'kind': 'درآمد', 'amount': '1000000000', 'category': 'عوارض ساخت‌وساز'}]
        f = BG.forecast(db, '1405')
        self.assertEqual(f['income_prop'], 1100000000)
        self.assertEqual(f['total_prop'], 50000000)      # برنامه مصوب وزن کامل (FN-7)
        self.assertEqual(f['balance'], 1050000000)
        # برنامه «حذف شده» از پیش‌بینی کنار می‌رود (FN-7)
        db['PL'][0]['status'] = 'حذف شده'
        f2 = BG.forecast(db, '1405')
        self.assertEqual(f2['total_prop'], 0)

    def test_finance_category_from_budget(self):
        db = mkdb()
        labels = BG.labels(db, 'هزینه')
        r = RC.new_record(db, SCHEMAS['FN'])
        r.update(kind='هزینه', category=labels[0], amount='100', date='1405/01/01')
        self.assertEqual(RC.validate(db, SCHEMAS['FN'], r), [])


class Clearance(unittest.TestCase):
    def test_html_and_permits_of(self):
        db = mkdb()
        db['H'].append({'id': 'h1', 'nid': '123', 'name': 'علی', 'family': 'محمدی', 'fullName': 'علی محمدی', 'father': 'حسن'})
        db['P'].append({'id': 'p1', 'vals': {'شماره پروانه': 'پ-1', 'نام مالک': 'علی محمدی', 'کد ملی': '123'},
                        'pays': [{'amount': '100', 'status': 'پرداخت‌شده'}]})
        rows = CL.dues_rows(db, db['H'][0])
        self.assertTrue(rows)
        self.assertIn('پرونده پروانه', rows[0][0])
        html = CL.html(db, db['H'][0])
        self.assertIn('مفاصاحساب', html)
        self.assertIn('علی محمدی', html)
        self.assertIn('تسویه', html)


class MonthlyReport(unittest.TestCase):
    def test_sections_and_html(self):
        db = mkdb()
        db['DL'].append({'id': 1, 'date': '1405/06/02', 'time': '09:30', 'kind': 'پیگیری', 'title': 'تماس با آب منطقه‌ای'})
        rep = MR.build(db, '1405', '06')
        titles = [s[0] for s in rep['sections']]
        self.assertEqual(len(titles), 7)
        self.assertTrue(any('اقدامات' in t for t in titles))
        self.assertEqual(rep['sections'][0][2][0][3], 'تماس با آب منطقه‌ای')
        html = MR.html(db, '1405', '06')
        self.assertIn('گزارش عملکرد', html)
        self.assertIn('شهریور', html)


class Households(unittest.TestCase):
    def test_seed_from_residents(self):
        db = mkdb()
        db['H'].append({'id': 'h1', 'nid': '1', 'name': 'علی', 'family': 'محمدی', 'fullName': 'علی محمدی',
                        'household_no': '12', 'relation': 'سرپرست'})
        db2, changed = fix_db(db)
        self.assertTrue(changed)
        self.assertEqual(len(db2['HH']), 1)
        self.assertEqual(str(db2['HH'][0]['no']), '12')
        self.assertEqual(str(db2['HH'][0]['head']), 'h1')
        # خانوار تکراری ساخته نمی‌شود
        db3, changed = fix_db(db2)
        self.assertEqual(len(db3['HH']), 1)


class Alerts(unittest.TestCase):
    def test_permit_dues_reminders(self):
        db = mkdb()
        db['P'].append({'id': 'p1', 'vals': {'شماره پروانه': 'پ-1', 'نام مالک': 'علی'},
                        'pays': [{'amount': '50000000', 'due': '1405/06/10', 'status': 'در انتظار پرداخت'}]})
        # یک روز قبل و همان روز و بعد از سررسید (تا پرداخت‌شدن) نمایش داده می‌شود
        for d, expect in (('1405/06/09', 'فردا'), ('1405/06/10', 'امروز'), ('1405/06/12', 'گذشته')):
            msgs = [a['text'] for a in RC.alerts(db, d) if 'قسط' in a['text']]
            self.assertTrue(any(expect in m for m in msgs), (d, msgs))
        # پس از پرداخت‌شده شدن، پیام قطع می‌شود
        db['P'][0]['pays'][0]['status'] = 'پرداخت‌شده'
        msgs = [a['text'] for a in RC.alerts(db, '1405/06/12') if 'قسط' in a['text']]
        self.assertEqual(msgs, [])

    def test_counts_new_keys(self):
        db = mkdb()
        c = RC.counts(db)
        for k in ('households', 'personnel', 'daily_actions', 'plans'):
            self.assertIn(k, c)


if __name__ == '__main__':
    unittest.main()
