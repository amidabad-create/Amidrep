import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['DABIR_DATA'] = tempfile.mkdtemp()
from dabirkhane.config import ensure_dirs
ensure_dirs()
from dabirkhane.domain import (council as C, finance_report as FR, gsearch, orgs as ORG, permit_outputs as PO,
                               properties as PRP, records as RC, reports as RP)
from dabirkhane.domain.dbmodel import fix_db
from dabirkhane.domain.schemas import SCHEMAS


def db0():
    return fix_db(None)[0]


class FinanceTests(unittest.TestCase):
    def test_cashbox_expense_counted_once(self):
        db = db0()
        db['T'] = [{'id': 1, 'kind': 'fund', 'amount': 1000, 'date': '1405/01/05'},
                   {'id': 2, 'kind': 'expense', 'amount': 300, 'date': '1405/01/06'}]
        db['FN'] = [{'id': 3, 'kind': 'درآمد', 'category': 'کمک دولتی', 'amount': '5000', 'date': '1405/01/02'},
                    {'id': 4, 'kind': 'شارژ تنخواه (انتقال داخلی)', 'amount': '1000', 'date': '1405/01/05'},
                    {'id': 5, 'kind': 'هزینه', 'category': 'اداری و دفتری', 'amount': '200', 'date': '1405/01/07'}]
        t = FR.totals(db)
        self.assertEqual(t['income'], 5000)
        # نسخه ۸٫۱ (FN-1): تنخواه پیش‌فرض «تومان» ثبت می‌شود و در گزارش ×۱۰ به ریال نرمال می‌شود
        self.assertEqual(t['expense'], 3200)           # ۲۰۰ مالی + ۳۰۰×۱۰ تنخواه؛ شارژ ۱۰۰۰ هزینه نیست
        db['cfg']['cashbox_unit'] = 'ریال'
        self.assertEqual(FR.totals(db)['expense'], 500)  # پس از تبدیل واحد، ×۱۰ برداشته می‌شود
        db['cfg']['cashbox_unit'] = 'تومان'
        self.assertEqual(FR.transfer_mismatch(db)[2], 0)
        db['FN'][1]['amount'] = '900'
        self.assertEqual(FR.transfer_mismatch(db)[2], -100)

    def test_range_and_months(self):
        db = db0()
        db['FN'] = [{'id': 1, 'kind': 'هزینه', 'amount': '10', 'date': '1405/02/10'}, {'id': 2, 'kind': 'هزینه', 'amount': '20', 'date': '1404/12/29'}]
        self.assertEqual(FR.totals(db, '1405/01/01', '1405/12/29')['expense'], 10)
        self.assertEqual(FR.by_month(db, 1405)[1][2], 10)


class PropertyTests(unittest.TestCase):
    def test_apply_and_from_permit_roundtrip(self):
        db = db0()
        db['H'].append({'id': 1, 'name': 'رضا', 'family': 'احمدی', 'fullName': 'رضا احمدی', 'nid': '0012345678', 'father': 'علی'})
        prop = RC.new_record(db, SCHEMAS['PR'])
        prop.update(plak='۱۲', x1='365142', y1='425214', area='200', owners=[{'id': 9, 'resident': 1}])
        db['PR'].append(prop)
        p = {'vals': {}}
        PRP.apply_to_permit(p, db, prop)
        self.assertEqual(p['vals']['X نقطه ۱'], '365142')
        self.assertEqual(p['vals']['نام مالک'], 'رضا احمدی')
        self.assertEqual(p['property_id'], prop['id'])
        p2 = {'vals': {'پلاک ساختمانی': '77', 'کد ملی': '0012345678'}}
        np, created = PRP.from_permit(p2, db)
        self.assertTrue(created)
        self.assertEqual(np['owners'][0]['resident'], 1)
        np2, created2 = PRP.from_permit(p2, db)
        self.assertFalse(created2); self.assertIs(np, np2)
        db['P'] = [dict(p, id=5)]
        self.assertEqual(PRP.history(db, prop['id'])[0][0], 'پرونده پروانه')


class OrgTests(unittest.TestCase):
    def test_addressee_forms(self):
        org = {'id': 1, 'name': 'بخشداری مرکزی', 'title': 'ریاست محترم بخشداری مرکزی'}
        c = {'id': 2, 'name': 'محمدی', 'salutation': 'جناب آقای', 'position': 'بخشدار'}
        self.assertEqual(ORG.addressee(org, None), 'ریاست محترم بخشداری مرکزی')
        # نسخه ۷٫۴: گیرنده دو خطی — خط اول نام با خطاب، خط دوم سمت + احترام + نام دستگاه
        self.assertEqual(ORG.addressee(org, c, 'person'), 'جناب آقای محمدی\nبخشدار محترم بخشداری مرکزی')
        self.assertEqual(ORG.addressee({'name': 'اداره آب'}, None), 'اداره آب')


class CouncilTests(unittest.TestCase):
    def test_votes_and_resolution_report(self):
        db = db0()
        db['S'] = [{'id': 1, 'no': '3', 'date': '1405/02/01', 'res': 'احداث پل\nتعمیر چاه', 'votes': [{'text': 'احداث پل', 'yes': '4', 'no': '1', 'abstain': '0'}]}]
        rows = C.resolution_rows(db, '1405/01/01', '1405/12/29')
        self.assertEqual(len(rows), 2)
        self.assertIn('تصویب شد', rows[0]['result']); self.assertEqual(rows[1]['result'], '')
        self.assertEqual(len(C.resolution_rows(db, text='چاه')), 1)
        self.assertTrue(C.validate_votes([{'yes': '9', 'no': '0', 'abstain': '0'}], 5))
        self.assertEqual(C.validate_votes([{'yes': '3', 'no': '1', 'abstain': '1'}], 5), [])


class PermitCompactTests(unittest.TestCase):
    def setUp(self):
        d = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dabirkhane/data/seeds.json'), encoding='utf-8'))
        self.raw = {x['id']: x for x in d['permit_templates']}[117]['txt'].replace('@floors', '')
        self.V = {'شماره پروانه': '۱۲', 'نام مالک': 'علی احمدی', 'نام مهندس ناظر': 'الف', 'شماره پروانه ناظر': '۱۱',
                  'نام مهندس محاسب': 'ب', 'شماره پروانه محاسب': '۲۲', 'نوع مالکیت': 'شش‌دانگ'}

    def test_compact_drops_absent_people_and_keeps_one_signature(self):
        out = PO.compact_text(self.raw, self.V)
        self.assertNotIn('۲- آقای/خانم', out)
        self.assertNotIn('وکیل', out)
        self.assertNotIn('۲- تأسیسات', out)
        self.assertEqual(out.count('امضاء:') >= 1, True)
        self.assertEqual(out.count('امضاء:'), 2)             # ناظر و محاسب
        self.assertLess(len(out.split('\n')), len(PO.full_text(self.raw, self.V).split('\n')))

    def test_compact_keeps_second_supervisor_and_lawyer_when_present(self):
        V = dict(self.V, **{'نام مهندس ناظر ۲': 'ج', '__وکیل': '1', 'نام وکیل': 'اکبر', 'شماره وکالت': '۵'})
        out = PO.compact_text(self.raw, V)
        self.assertIn('۲- آقای/خانم', out); self.assertIn('اکبر', out)

    def test_options_collapse_to_selected_only(self):
        out = PO.compact_text('@r {{@نوع مالکیت}}', {'نوع مالکیت': 'مشاع'})
        self.assertIn('مشاع', out); self.assertNotIn('شش‌دانگ', out)

    def test_full_keeps_everything(self):
        full = PO.full_text('@r نام: {{نام مالک}} | وکیل: {{نام وکیل}}', {'نام مالک': 'علی'})
        self.assertIn('وکیل', full)

    def test_font_estimate_bounds(self):
        self.assertIn(PO.estimate_font('\n'.join(['x' * 50] * 10)), (22,))
        self.assertGreaterEqual(PO.estimate_font('\n'.join(['x' * 100] * 90)), 16)


class ReportAndSearchTests(unittest.TestCase):
    def test_every_report_runs_on_sample_db(self):
        db = db0()
        db['H'].append({'id': 1, 'name': 'الف', 'family': 'ب', 'fullName': 'الف ب', 'nid': '1', 'household_no': '3'})
        for k in ('PR', 'PJ', 'CP', 'CT', 'CU', 'WF'):
            r = RC.new_record(db, SCHEMAS[k]); r.update(title='t', subject='s', name='n'); db[k].append(r)
        for rep in RP.REPORTS:
            res = RP.run(db, rep.key, {'start': '1405/01/01', 'end': '1405/12/29', 'year': '1405', 'days': '90'})
            self.assertEqual(len(res['headers']), len(res['rows'][0]) if res['rows'] else len(res['headers']), rep.key)
        self.assertIn('<table', RP.to_html(RP.run(db, 'projects'), 'x', 'y'))

    def test_global_search(self):
        db = db0()
        db['H'].append({'id': 1, 'name': 'رضا', 'family': 'احمدی', 'fullName': 'رضا احمدی', 'nid': '123456'})
        p = RC.new_record(db, SCHEMAS['PR']); p['plak'] = '4455'; db['PR'].append(p)
        self.assertEqual(gsearch.search(db, 'احمدی')[0][1], 'اهالی')
        self.assertTrue(any(h[1] == 'ملک' for h in gsearch.search(db, '4455')))
        self.assertEqual(gsearch.search(db, 'x'), [])
        self.assertEqual(gsearch.search(db, 'احمدی', allowed=lambda t: False), [])


class XlsxTests(unittest.TestCase):
    def test_roundtrip(self):
        import io, openpyxl, warnings
        from dabirkhane.services.xlsx_export import build_xlsx
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            ws = openpyxl.load_workbook(io.BytesIO(build_xlsx([('a/b', ['ن'], [['۱'], ['متن']])]))).active
        # نسخه ۸٫۱ (FN-8): سلول عددی واقعاً عدد ذخیره می‌شود؛ متن‌ها متن می‌مانند
        self.assertEqual(ws['A2'].value, 1)
        self.assertEqual(ws['A3'].value, 'متن')


if __name__ == '__main__':
    unittest.main()


class TodoTests(unittest.TestCase):
    def test_auto_expire_and_repeat(self):
        from dabirkhane.domain import todo as T
        db = db0()
        db['TD'] = [{'id': 1, 'title': 'جلسه', 'date': '1405/01/10', 'status': 'در انتظار'},
                    {'id': 2, 'title': 'گزارش هفتگی', 'date': '1405/01/10', 'status': 'در انتظار', 'repeat': 'هفتگی'},
                    {'id': 3, 'title': 'آینده', 'date': '1405/02/10', 'status': 'در انتظار'},
                    {'id': 4, 'title': 'انجام‌شده', 'date': '1405/01/01', 'status': 'انجام شد'}]
        n = T.auto_expire(db, '1405/01/20')
        self.assertEqual(n, 2)
        self.assertEqual([r['status'] for r in db['TD'][:4]], ['منقضی شد', 'منقضی شد', 'در انتظار', 'انجام شد'])
        nxt = [r for r in db['TD'] if r.get('title') == 'گزارش هفتگی' and r['status'] == 'در انتظار']
        self.assertEqual(len(nxt), 1)
        self.assertGreater(nxt[0]['date'], '1405/01/20')
        self.assertEqual(T.auto_expire(db, '1405/01/20'), 0)           # دوباره اجرا بی‌اثر است

    def test_complete_postpone_view_alerts(self):
        from dabirkhane.domain import todo as T
        db = db0()
        db['TD'] = [{'id': 1, 'title': 'تماس با آب', 'date': '1405/01/20', 'time': '10:00', 'status': 'در انتظار', 'remind_days': '2'},
                    {'id': 2, 'title': 'بعدی', 'date': '1405/01/25', 'status': 'در انتظار', 'remind_days': '0'},
                    {'id': 3, 'title': 'ماهانه', 'date': '1405/01/20', 'status': 'در انتظار', 'repeat': 'ماهانه'}]
        v = T.view(db, '1405/01/20')
        self.assertEqual(len(v['today']), 2); self.assertEqual(len(v['soon']), 1)
        nxt = T.complete(db, db['TD'][2], '1405/01/20')
        self.assertEqual(nxt['date'], '1405/02/20'); self.assertEqual(db['TD'][2]['status'], 'انجام شد')
        T.postpone(db['TD'][1], 1, '1405/01/20')
        self.assertEqual(db['TD'][1]['date'], '1405/01/26')
        self.assertTrue(any('تماس با آب' in a['text'] for a in RC.alerts(db, '1405/01/18')))      # ۲ روز قبل یادآوری
        self.assertFalse(any('بعدی' in a['text'] for a in RC.alerts(db, '1405/01/18')))
        reopened = {'status': 'منقضی شد', 'date': '1405/01/01'}
        T.reopen(reopened, '1405/01/20'); self.assertEqual((reopened['status'], reopened['date']), ('در انتظار', '1405/01/21'))
