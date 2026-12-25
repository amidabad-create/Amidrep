import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dabirkhane.domain import payroll as PR, records as RC
from dabirkhane.domain.schemas import SCHEMAS


def mkdb():
    return {'cfg': {'cn': {}, 'pre': {}, 'seq': {}}, 'PS': [], 'PY': []}


def items_of(c):
    return dict(c['items']['earn'])


class Payroll(unittest.TestCase):
    def setUp(self):
        self.p = dict(PR.DEFAULTS, ins_employee_pct=7, overtime_factor=1.4)
        self.per = {'base_salary': '30000000', 'housing': '3000000', 'food': '0', 'married': '1', 'family_allowance': '500000',
                    'children': '3', 'insured': '1'}

    def test_full_month(self):
        """بدون موقعیت خاص: مزایا = مسکن ۳م + عائله‌مندی قدیمی ۰٫۵م؛ جمع فیش = جمع ردیف‌ها (PY-1)."""
        c = PR.calc(self.per, {}, self.p)
        self.assertEqual(c['allowances'], 3500000)
        self.assertEqual(c['gross'], 33500000)
        self.assertEqual(c['insurance'], round(33500000 * 0.07))
        self.assertEqual(c['net'], c['gross'] - c['insurance'])
        self.assertEqual(c['gross'], sum(v for _t, v in c['items']['earn']))

    def test_days_real_month(self):
        """شهریور ۳۱ روز است (رفع مشکل «همیشه ۳۰ روز»)."""
        c = PR.calc(self.per, {'month': '1405/06'}, self.p)
        self.assertEqual(c['paid_days'], 31)
        c2 = PR.calc(self.per, {'month': '1405/07'}, self.p)
        self.assertEqual(c2['paid_days'], 30)

    def test_min_wage_auto_and_child(self):
        """حداقل مزد ماهانه = روز کاری × حداقل مزد روزانه؛ حق اولاد هر فرزند = ۳ × حداقل مزد روزانه."""
        a = {'min_daily': 700000, 'work_days': 30, 'housing': 0, 'bon': 0, 'taahol': 0}
        per = {'base_salary': '', 'married': '1', 'children': '2'}
        c = PR.calc(per, {'month': '1405/07'}, self.p, a)
        self.assertEqual(c['base_pay'], 21000000)
        child = [v for t, v in c['items']['earn'] if 'حق اولاد' in t][0]
        self.assertEqual(child, 4200000)

    # ------------------------------------------------ دستورالعمل ۱۴۰۵ — ماده ۲ و ۳ و ۸
    def test_dehyar_job_premium_on_min_wage(self):
        """ماده ۲: فوق‌العاده شغل دهیار = (درجه + تحصیلات)٪ × «حداقل مزد» (نه مجموع مزایا)."""
        p = dict(self.p, dehyari_grade='3')
        a = {'min_daily': 700000, 'work_days': 30, 'housing': 0, 'bon': 0, 'taahol': 0}
        per = {'position': 'دهیار', 'education': 'لیسانس', 'insured': '0'}
        c = PR.calc(per, {'month': '1405/07'}, p, a)
        earn = items_of(c)
        mw = 21000000
        self.assertEqual(earn['فوق‌العاده شغل (درجه ۳ + تحصیلات)'], round(mw * 0.25))   # ۱۵٪ درجه + ۱۰٪ لیسانس
        self.assertEqual(earn['مزایای سرپرستی'], round(mw * 0.20))                     # ماده ۳
        self.assertEqual(earn['پاداش بهره‌وری (ماده ۸)'], round(mw * 0.20))             # ماده ۸-الف

    def test_grade_tables_directive(self):
        """جدول‌های رسمی: درجه/مدرک/سرپرستی/بهره‌وری."""
        self.assertEqual(PR.dehyar_job_pct(1), 10.0)
        self.assertEqual(PR.dehyar_job_pct(6), 20.0)
        self.assertEqual(PR.supervision_pct(5), 30.0)
        self.assertEqual(PR.edu_pct('فوق لیسانس'), 15.0)
        self.assertEqual(PR.staff_job_pct(5), 12.0)
        self.assertEqual(PR.staff_job_pct(11), 15.0)
        self.assertEqual(PR.staff_job_pct(25), 20.0)
        self.assertEqual(PR.staff_job_pct(40), 25.0)
        self.assertEqual(PR.parttime_days(150), 17)
        self.assertEqual(PR.parttime_days(350), 19)
        self.assertEqual(PR.parttime_days(550), 21)
        self.assertEqual(PR.parttime_days(700), 24)
        self.assertEqual(PR.parttime_days(900), 27)
        self.assertEqual(PR.parttime_days(2000), 30)   # بالای جدول رسمی = کارکرد کل ماه

    def test_staff_cap_40_percent(self):
        """تبصره ۲ ماده ۲: جمع فوق‌العاده شغل + حق مسئولیت نیروی مالی/فنی ≤ ۴۰٪ حداقل مزد."""
        p = dict(self.p, staff_dehyari_count=40)
        a = {'min_daily': 700000, 'work_days': 30, 'housing': 0, 'bon': 0, 'taahol': 0}
        per = {'position': 'مسئول فنی', 'education': 'دکتری و بالاتر', 'tech_fin': '1', 'insured': '0'}
        c = PR.calc(per, {'month': '1405/07'}, p, a)
        earn = items_of(c)
        mw = 21000000
        job = earn['فوق‌العاده شغل کارکنان (سقف ۴۰٪)']
        tech = earn.get('حق مسئولیت (نیروی مالی/فنی — ۲۰٪)', 0)
        self.assertEqual(round(job + tech), round(mw * 0.40))     # ۲۵+۲۰=۴۵٪ → سقف ۴۰٪

    def test_big_village_supervision(self):
        """تبصره ماده ۳: روستای بالای ۱۰ هزار نفر → +۲۰٪ حداقل مزد سرپرستی."""
        p = dict(self.p, dehyari_grade='1', village_population=12000)
        a = {'min_daily': 700000, 'work_days': 30, 'housing': 0, 'bon': 0, 'taahol': 0}
        per = {'position': 'دهیار', 'insured': '0'}
        c = PR.calc(per, {'month': '1405/07'}, p, a)
        earn = items_of(c)
        mw = 21000000
        self.assertEqual(earn['مزایای سرپرستی'], round(mw * 0.10))
        self.assertEqual(earn['سرپرستی روستای پرجمعیت (بالای ۱۰ هزار نفر)'], round(mw * 0.20))

    def test_overtime_caps_by_population(self):
        """ماده ۱۰: سقف اضافه‌کاری کارکنان بر اساس جمعیت؛ دهیار تا ۱۲۰؛ پاره‌وقت صفر."""
        p = dict(self.p, village_population=7000)
        per = {'position': 'کارگر خدمات', 'base_salary': '20000000'}
        c = PR.calc(per, {'month': '1405/07', 'overtime_hours': '200'}, p)
        self.assertEqual(c['overtime_cap'], 80)
        self.assertEqual(c['overtime_hours_paid'], 80)
        p2 = dict(self.p, village_population=15000)
        c2 = PR.calc(per, {'month': '1405/07', 'overtime_hours': '300'}, p2)
        self.assertEqual(c2['overtime_hours_paid'], 120)     # سقف مطلق تبصره ۳
        dehyar = {'position': 'دهیار', 'base_salary': '20000000'}
        c3 = PR.calc(dehyar, {'month': '1405/07', 'overtime_hours': '150'}, p2)
        self.assertEqual(c3['overtime_hours_paid'], 120)
        part = {'position': 'کارگر خدمات', 'base_salary': '20000000', 'work_type': 'نیمه‌وقت'}
        c4 = PR.calc(part, {'month': '1405/07', 'overtime_hours': '50'}, p2)
        self.assertEqual(c4['overtime_hours_paid'], 0)
        self.assertEqual(c4['overtime'], 0)

    def test_shared_staff_extra_hours(self):
        """تبصره ۲ ماده ۱۰: نیروی مشترک — ۵ ساعت به‌ازای هر دهیاری بالای ۱۰ + ۵ ساعت هر ۱۰ میلیارد بودجه."""
        p = dict(self.p, village_population=1000, prev_year_budget=45 * 10 ** 9)
        per = {'position': 'راننده', 'base_salary': '20000000', 'extra_dehyaris': '3'}
        c = PR.calc(per, {'month': '1405/07', 'overtime_hours': '999'}, p)
        self.assertEqual(c['overtime_cap'], 85)        # 50 + 3×5 + 4×5 = 85 (زیر سقف مطلق ۱۲۰)

    def test_parttime_days_from_directive(self):
        """ماده ۱۷: کارکرد پاره‌وقت خودکار بر اساس جمعیت."""
        self.assertEqual(PR.parttime_days(200), 17)
        self.assertEqual(PR.parttime_days(201), 19)
        self.assertEqual(PR.parttime_days(999), 27)

    def test_eid_counts_in_gross(self):
        """اصلاح PY-1: عیدی و پایه سنوات سالانه داخل «جمع حقوق و مزایا» هستند."""
        a = {'min_daily': 700000, 'work_days': 30, 'eid_bases': 2, 'seniority_daily': 100000}
        per = {'base_salary': '', 'position': 'دهیار', 'insured': '0', 'hire_date': '1403/01/01', 'married': '0', 'children': '0'}
        c = PR.calc(per, {'month': '1405/11'}, self.p, a)
        earn = items_of(c)
        mw = 21000000
        self.assertEqual(earn['عیدی و پایان سال'], 2 * mw)
        self.assertIn('پایه سنوات سالانه', ' | '.join(earn.keys()))
        self.assertEqual(c['gross'], sum(v for _t, v in c['items']['earn']))

    def test_training_formula_176(self):
        """ماده ۱۶: پاداش آموزش = ساعت × (حداقل مزد ماهانه ÷ ۱۷۶)."""
        a = {'min_daily': 700000, 'work_days': 30}
        per = {'base_salary': '', 'insured': '0', 'training': [{'title': 'دوره', 'hours': '20', 'date': '1405/03/01'}]}
        c = PR.calc(per, {'month': '1405/12', 'work_days': '30'}, self.p, a)
        self.assertEqual(c['train_hours'], 20)
        self.assertEqual(c['train'], round((21000000 / 176) * 20))
        self.assertIn('پاداش آموزش', ' | '.join(items_of(c).keys()))

    def test_training_nodate_once(self):
        """اصلاح PY-4: گواهی بدون تاریخ فقط یک بار پرداخت می‌شود."""
        a = {'min_daily': 700000, 'work_days': 30}
        per = {'base_salary': '', 'insured': '0', 'training': [{'title': 'دوره', 'hours': '10'}]}
        c1 = PR.calc(per, {'month': '1405/12'}, self.p, a)
        self.assertGreater(c1['train'], 0)
        per2 = dict(per, train_nodate_year='1405')
        c2 = PR.calc(per2, {'month': '1405/12'}, self.p, a)
        self.assertEqual(c2['train'], 0)
        # سال بعد هم دوباره پرداخت نمی‌شود (هر گواهی یک بار)
        c3 = PR.calc(per2, {'month': '1406/12'}, self.p, {'min_daily': 700000, 'work_days': 30})
        self.assertEqual(c3['train'], 0)

    def test_eval_top_bonus(self):
        """ماده ۸-الف: پاداش ارزیابی برتر (۱۰٪ حداقل مزد) یک بار در پایان سال."""
        a = {'min_daily': 700000, 'work_days': 30}
        per = {'position': 'دهیار', 'insured': '0', 'evals': [{'year': '1405', 'score': '95', 'top': '1'}]}
        c = PR.calc(per, {'month': '1405/12', 'work_days': '30'}, self.p, a)
        earn = items_of(c)
        self.assertEqual(earn['پاداش ارزیابی عملکرد برتر (پایان سال)'], round(21000000 * 0.10))

    def test_omran_bonus(self):
        """ماده ۸-ب: فوق‌العاده عمران = اعتبار × ضریب درجه (در هزار) با سقف ۴ برابر مزد ثابت."""
        p = dict(self.p, dehyari_grade='1')
        a = {'min_daily': 700000, 'work_days': 30}
        per = {'position': 'دهیار', 'insured': '0'}
        c = PR.calc(per, {'month': '1405/12', 'omran_amount': '10000000000'}, p, a)
        self.assertEqual(c['omran'], round(10000000000 * 7.0 / 1000))    # ۷ در هزار درجه یک
        c2 = PR.calc(per, {'month': '1405/12', 'omran_amount': '1000000000000'}, p, a)
        self.assertLessEqual(c2['omran'], round((21000000 * 1.35) * 4))  # سقف ۴ برابر مزد ثابت

    def test_revenue_project_bonus(self):
        """ماده ۸-ج: ۱۰٪ درآمد خالص سال اول، سقف ۷ برابر حداقل مزد."""
        a = {'min_daily': 700000, 'work_days': 30}
        per = {'position': 'دهیار', 'insured': '0'}
        c = PR.calc(per, {'month': '1405/12', 'work_days': '30', 'revenue_income': '500000000'}, self.p, a)
        self.assertEqual(c['revenue'], round(500000000 * 0.10))
        c2 = PR.calc(per, {'month': '1405/12', 'work_days': '30', 'revenue_income': '100000000000'}, self.p, a)
        self.assertEqual(c2['revenue'], round(21000000 * 7))

    def test_seniority_both_shapes(self):
        """پایه سنوات: ماهانه همیشه + یک پایه سالانه با بهمن (انتخابی نیست)."""
        a = {'seniority_daily': 100000}
        per = {'base_salary': '30000000', 'hire_date': '1403/01/01'}
        c = PR.calc(per, {'month': '1405/07'}, self.p, a)
        earn = items_of(c)
        self.assertEqual(earn['پایه سنوات روزانه (ماهانه)'], 100000 * 30)
        c2 = PR.calc(per, {'month': '1405/11'}, self.p, a)
        earn2 = items_of(c2)
        self.assertEqual(earn2['پایه سنوات روزانه (ماهانه)'], 100000 * 30)
        yearly = [v for t, v in c2['items']['earn'] if t.startswith('پایه سنوات سالانه')][0]
        self.assertEqual(yearly, 100000 * 365)

    def test_eid_bases(self):
        """عیدی = تعداد پایه (۱ تا ۳) × حداقل مزد ماهانه."""
        a = {'min_daily': 700000, 'work_days': 30, 'eid_bases': 3}
        c = PR.calc(self.per, {'month': '1405/11'}, self.p, a)
        earn = items_of(c)
        self.assertEqual(earn['عیدی و پایان سال'], 3 * 21000000)

    def test_hardship_on_min_wage(self):
        """ماده ۹: سختی کار آتش‌نشان = ۱۰٪ حداقل مزد (مبنای قانونی)."""
        p = dict(self.p, hardship_pct=10)
        a = {'min_daily': 700000, 'work_days': 30, 'housing': 0, 'bon': 0, 'taahol': 0}
        per = {'base_salary': '', 'position': 'آتش‌نشان'}
        c = PR.calc(per, {'month': '1405/07'}, p, a)
        earn = items_of(c)
        self.assertEqual(earn['سختی کار (آتش‌نشانی)'], round(21000000 * 0.10))

    def test_absence_and_late_single_hourly_rate(self):
        """اصلاح PY-3: نرخ ساعتی جریمه = مزد ثابت ماهانه ÷ ۲۲۰ (تبصره ۴ ماده ۱۰)."""
        e = {'absence_days': '3', 'late_minutes': '120', 'unpaid_days': '0'}
        p = dict(self.p, absence_extra_factor=1.0, late_factor=1.0)
        c = PR.calc(self.per, e, p)
        self.assertEqual(c['paid_days'], 27)
        daily = 30000000 / 30
        self.assertEqual(c['absence_penalty'], round(3 * daily))
        hourly = 30000000 / 220
        self.assertEqual(c['late_penalty'], round(2 * hourly))
        self.assertEqual(c['penalties'], round(3 * daily + 2 * hourly))

    def test_rewards_penalties_overtime(self):
        e = {'overtime_hours': '10', 'adjust': [{'kind': 'تشویقی', 'amount': '2000000'}, {'kind': 'تنبیهی', 'amount': '500000'}]}
        c = PR.calc(self.per, e, self.p)
        self.assertEqual(c['rewards'], 2000000)
        self.assertEqual(c['manual_penalties'], 500000)
        self.assertEqual(c['overtime'], PR.js_round(10 * 30000000 / 220 * 1.4))  # مزد ÷ ۲۲۰ × ۱٫۴

    def test_tax_brackets(self):
        br = [{'upto': 10000000, 'pct': 0}, {'upto': 20000000, 'pct': 10}, {'upto': 0, 'pct': 20}]
        self.assertEqual(PR._tax(25000000, br), 1000000 + 1000000)
        self.assertEqual(PR._tax(5000000, br), 0)
        self.assertEqual(PR._tax(1, []), 0)

    def test_tax_base_includes_all_earnings(self):
        """اصلاح PY-2: مبنای مالیات همه‌ی مزایای فیش است (عیدی هم)."""
        a = {'min_daily': 700000, 'work_days': 30, 'eid_bases': 2}
        per = {'base_salary': '', 'insured': '1', 'married': '0', 'children': '0'}
        p = dict(self.p, ins_employee_pct=0, tax_brackets=[{'upto': 0, 'pct': 10}])
        c = PR.calc(per, {'month': '1405/11'}, p, a)
        self.assertEqual(c['tax'], round(c['gross'] * 0.10))       # بیمه صفر → مالیات روی کل ناخالص

    def test_uninsured_and_no_pay_negative(self):
        per = dict(self.per, insured='0')
        self.assertEqual(PR.calc(per, {}, self.p)['insurance'], 0)
        c = PR.calc(self.per, {'unpaid_days': '30'}, self.p)
        self.assertEqual(c['gross'], 0)

    def test_leave_prefill_and_balance(self):
        """اصلاح PY-5: مرخصی‌ها به فیش و مانده مرخصی وصل می‌شوند."""
        per = {'base_salary': '20000000', 'hire_date': '1400/01/01',
               'leaves': [{'type': 'استحقاقی', 'from': '1405/08/01', 'to': '1405/08/02', 'days': '2'}]}
        lv = PR.leave_days_in_month(per, '1405/08')
        self.assertEqual(lv['esthaqiqi'], 2)
        bal = PR.leave_balance(per, '1405/08/15')
        self.assertGreater(bal['earned'], 0)
        db = mkdb()
        db['PS'].append(dict(per, id='p9', active='1'))
        entry = {'month': '1405/08', 'person': 'p9'}
        PR.attendance_prefill(db, entry)
        self.assertEqual(entry.get('overtime_hours', ''), '')       # غیبت نیست؛ چیزی پر نمی‌شود

    def test_records_flow(self):
        db = mkdb()
        sp, sy = SCHEMAS['PS'], SCHEMAS['PY']
        a = RC.new_record(db, sp)
        a.update(name='علی', family='رضایی', base_salary='20000000', insured='1')
        self.assertEqual(RC.validate(db, sp, a), [])
        RC.upsert(db, sp, a)
        db['cfg']['payroll'] = {'ins_employee_pct': 7}
        n = PR.generate_month(db, '1405/08')
        self.assertEqual(n, 1)
        self.assertEqual(PR.generate_month(db, '1405/08'), 0)
        y = db['PY'][0]
        self.assertEqual(y['net'], str(round(20000000 - 20000000 * 0.07)))
        dup = RC.new_record(db, sy)
        dup.update(person=a['id'], month='۱۴۰۵/۰۸')
        self.assertTrue(any('قبلاً' in e for e in RC.validate(db, sy, dup)))
        bad = RC.new_record(db, sy)
        bad.update(person=a['id'], month='1405/13')
        self.assertTrue(any('ماه حقوق' in e for e in RC.validate(db, sy, bad)))
        rows, tot = PR.month_report(db, '1405/08')
        self.assertEqual(tot['net'], int(y['net']))
        self.assertTrue(RC.summary_lines(db, sy, y))

    def test_records_flow_nid_checksum(self):
        """اصلاح SE-3: کد ملی با checksum غلط در پرسنل پذیرفته نمی‌شود."""
        db = mkdb()
        sp = SCHEMAS['PS']
        a = RC.new_record(db, sp)
        a.update(name='تست', family='کنترل', nid='0012345678', insured='1')
        self.assertTrue(any('کنترل' in e for e in RC.validate(db, sp, a)))
        a['nid'] = '0012345679'
        self.assertEqual(RC.validate(db, sp, a), [])

    def test_slip_vars_month_name(self):
        db = mkdb()
        sp = SCHEMAS['PS']
        a = RC.new_record(db, sp)
        a.update(name='علی', family='رضایی', base_salary='20000000', insured='1')
        RC.upsert(db, sp, a)
        e = {'month': '1405/06', 'person': a['id']}
        V, items, per = PR.slip_vars(db, e)
        self.assertEqual(V['ماه_سال'], 'شهریور ۱۴۰۵')
        self.assertEqual(V['عنوان_فیش'], 'فیش حقوقی شهریور ۱۴۰۵')
        # مبنای درصدی جدید = حداقل مزد ماهانه (دستورالعمل ۱۴۰۵)؛ حداقل مزد ثبت نشده → صفر
        self.assertEqual(int(V['مبنای_درصدی'] or '۰'.replace('۰', '0') or 0) if V['مبنای_درصدی'] else 0, 0)


if __name__ == '__main__':
    unittest.main()
