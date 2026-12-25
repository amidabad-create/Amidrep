# -*- coding: utf-8 -*-
"""آزمون‌های نسخه ۷٫۴: قواعد حقوق مصوب، قالب فیش با حلقه، صورتحساب بانک، مخاطب با احترام و لایه‌بندی امضا/مهر."""
import io, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dabirkhane.domain import bankstmt as BS, chartdata as CD, fish_tpl as FT, orgs as ORG, payroll as PAY
from dabirkhane.domain.payroll import js_round


def mkdb():
    return {'cfg': {'cn': {}, 'pre': {}, 'seq': {}, 'grade': '3'}, 'PS': [], 'PY': [], 'FN': [], 'L': [], 'CP': [],
            'PJ': [], 'CT': [], 'WF': [], 'CU': [], 'BS': []}


ANNUAL = {'min_daily': 340000, 'work_days': 30, 'housing': 500000, 'bon': 300000, 'taahol': 200000,
          'seniority_daily': 25000, 'eid_bases': 2}


class PayrollRules(unittest.TestCase):
    def setUp(self):
        self.db = mkdb()
        self.p = PAY.params(self.db)

    def test_dehyar_grade_percentages(self):
        self.assertEqual(PAY.dehyar_job_pct(1), 10)
        self.assertEqual(PAY.dehyar_job_pct(3), 15)
        self.assertEqual(PAY.dehyar_job_pct(5), 20)
        self.assertEqual(PAY.supervision_pct(1), 10)
        self.assertEqual(PAY.supervision_pct(3), 20)
        self.assertEqual(PAY.supervision_pct(5), 30)
        self.assertEqual(PAY.edu_pct('لیسانس'), 10)
        self.assertEqual(PAY.edu_pct('دکتری و بالاتر'), 20)
        self.assertEqual(PAY.edu_pct('زیر دیپلم'), 0)

    def test_dehyar_allowances_items(self):
        per = {'base_salary': '10000000', 'position': 'دهیار', 'education': 'لیسانس', 'married': '1', 'children': '2',
               'work_type': 'تمام‌وقت', 'insured': '0'}
        e = {'month': '1404/03'}
        c = PAY.calc(per, e, self.p, ANNUAL)
        titles = [t for t, _ in c['items']['earn']]
        # نسخه ۸٫۱ (دستورالعمل ۱۴۰۵): مبنای فوق‌العاده شغل و سرپرستی = «حداقل مزد ماهانه» همان ماه
        self.assertIn('فوق‌العاده شغل (درجه ۳ + تحصیلات)', titles)
        self.assertNotIn('تأثیر تحصیلات (لیسانس)', titles)
        self.assertIn('مزایای سرپرستی', titles)
        mw = 340000 * 31                                          # خرداد ۳۱ روز × حداقل مزد روزانه
        job = dict(c['items']['earn'])
        self.assertEqual(job['فوق‌العاده شغل (درجه ۳ + تحصیلات)'], round(mw * 0.25))   # درجه ۳ (٪۱۵) + لیسانس (٪۱۰)
        self.assertEqual(job['مزایای سرپرستی'], round(mw * 0.20))                     # ماده ۳
        self.assertEqual(job['پاداش بهره‌وری (ماده ۸)'], round(mw * 0.20))             # ماده ۸-الف
        self.assertEqual(job['حق اولاد (عائله‌مندی) — ۲ فرزند'], 2 * 3 * 340000)   # حق اولاد = ۳ × حداقل مزد روزانه

    def test_worker_no_dehyar_items(self):
        per = {'base_salary': '90000000', 'position': 'کارگر خدمات', 'married': '1', 'children': '1', 'insured': '0'}
        c = PAY.calc(per, {'month': '1404/03'}, self.p, ANNUAL)
        titles = [t for t, _ in c['items']['earn']]
        self.assertNotIn('فوق‌العاده شغل', titles)
        self.assertNotIn('مزایای سرپرستی', titles)
        self.assertIn('حق مسکن', titles)
        self.assertIn('حق تأهل', titles)

    def test_overtime_220_and_cap(self):
        per = {'base_salary': '10000000', 'work_type': 'تمام‌وقت', 'insured': '0'}
        # نسخه ۷٫۶: روزهای کارکرد روی فیش قابل تغییر است؛ با ۳۰ روز ثابت، فرمول اضافه‌کاری مستقل از ماه آزمون می‌شود
        # نسخه ۸٫۱: مبنای نرخ ساعتی = مزد ثابت ماهانه (پایه + پایه سنوات ماهانه) ÷ ۲۲۰ (تبصره ۴ ماده ۱۰)
        fixed = 10000000 + 25000 * 30
        c = PAY.calc(per, {'month': '1404/03', 'overtime_hours': '10', 'work_days': '30'}, self.p, ANNUAL)
        self.assertEqual(c['overtime'], js_round(10 * fixed / 220 * 1.4))
        c2 = PAY.calc(per, {'month': '1404/03', 'overtime_hours': '200', 'work_days': '30'}, self.p, ANNUAL)
        self.assertEqual(c2['overtime'], js_round(120 * fixed / 220 * 1.4))   # سقف ۱۲۰ ساعت
        # نیمه‌وقت اضافه‌کاری ندارد
        per2 = dict(per, work_type='نیمه‌وقت')
        c3 = PAY.calc(per2, {'month': '1404/03', 'overtime_hours': '10', 'work_days': '30'}, self.p, ANNUAL)
        self.assertEqual(c3['overtime'], 0)

    def test_firefighter_hardship(self):
        per = {'base_salary': '8000000', 'position': 'آتش‌نشان', 'work_type': 'تمام‌وقت', 'insured': '0'}
        c = PAY.calc(per, {'month': '1404/03'}, self.p, ANNUAL)
        job = dict(c['items']['earn'])
        # نسخه ۸٫۱ (ماده ۹): سختی کار = ٪۱۰ «حداقل مزد» ماهانه (۳۴۰۰۰۰ × ۳۱ روز)
        self.assertEqual(job.get('سختی کار (آتش‌نشانی)'), round(340000 * 31 * 0.10))

    def test_seniority_bahman_and_auto_count(self):
        per = {'base_salary': '10000000', 'hire_date': '1402/05/01', 'insured': '0', 'seniority_bases': ''}
        # سال ۱۴۰۴: سابقه ۲ سال، دریافتی ۰ → دو پایه پرداخت‌نشده
        self.assertEqual(PAY.seniority_due(per, '1404/07'), 2)
        # نسخه ۷٫۵: پایه سنوات ماهانه در مزد هر ماه هست (بدون انتخاب)
        c_non = PAY.calc(per, {'month': '1404/05'}, self.p, ANNUAL)
        self.assertEqual(c_non['seniority'], 25000 * 31)      # مرداد ۳۱ روز
        # بهمن (ماه ۱۱): ماهانه + یک پایه سنوات یکجا برای هر سال سابقه
        c_bah = PAY.calc(per, {'month': '1404/11'}, self.p, ANNUAL)
        self.assertEqual(c_bah['seniority'], 25000 * 30 + 25000 * 365)   # بهمن ۳۰ روز + یک پایه سالانه
        self.assertIn('پایه سنوات', ' '.join(t for t, _ in c_bah['items']['earn']))
        # اگر همه پایه‌ها دریافت شده باشد، بهمن پرداخت یکجا ندارد (ماهانه برقرار است)
        per_full = dict(per, seniority_bases='2')
        c_full = PAY.calc(per_full, {'month': '1404/11'}, self.p, ANNUAL)
        self.assertEqual(c_full['seniority'], 25000 * 30)      # بهمن ۳۰ روز

    def test_training_bonus_esfand(self):
        per = {'base_salary': '10000000', 'insured': '0',
               'training': [{'title': 'ICDL', 'hours': '30', 'date': '1404/05/01'}, {'title': 'حسابداری', 'hours': '40', 'date': '1404/09/01'}]}
        c = PAY.calc(per, {'month': '1404/12'}, self.p, ANNUAL)
        self.assertEqual(c['train_hours'], 50)   # سقف ۵۰ ساعت
        # نسخه ۸٫۱ (ماده ۱۶): پاداش آموزش = ساعت × (حداقل مزد ماهانه ÷ ۱۷۶) — اسفند ۲۹ روز
        self.assertEqual(c['train'], js_round((340000 * 29) / 176 * 50))

    def test_generate_month_records_seniority(self):
        from dabirkhane.domain import records as RC
        from dabirkhane.domain.schemas import SCHEMAS
        db = mkdb()
        db['cfg']['payroll_year'] = {'1404': dict(ANNUAL)}
        a = RC.new_record(db, SCHEMAS['PS'])
        a.update(name='علی', family='دهیار', position='دهیار', hire_date='1402/05/01', base_salary='10000000', insured='0', active='1')
        RC.upsert(db, SCHEMAS['PS'], a)
        PAY.generate_month(db, '1404/11')
        self.assertEqual(str(a.get('seniority_bases')), '2')   # دو سال سابقه ثبت شد

    def test_slip_map_and_word_vars(self):
        """قالب Word فیش حقوقی (مثل قالب نامه) — متغیرها و حساب دهیاری از تنظیمات."""
        db = mkdb()
        db['cfg']['accounts'] = {'dehyari': [{'bank': 'بانک ملت', 'no': '12345'}], 'council': []}
        db['cfg']['dts'] = ''
        db['PS'] = [{'id': 'p1', 'name': 'علی', 'family': 'رضایی', 'code': '101', 'nid': '0012345678',
                     'position': 'دهیار', 'base_salary': '10000000', 'insured': '0', 'married': '1', 'children': '2'}]
        db['PY'] = [{'id': 'y1', 'month': '1404/07', 'person': 'p1', 'overtime_hours': '10', 'notes': 'تست'}]
        pair = PAY.slip_map(db, db['PY'][0])
        self.assertIsNotNone(pair)
        name, m, loops = pair
        self.assertIn('علی رضایی', m['نام و نام خانوادگی'])
        self.assertEqual(m['حساب دهیاری'], 'بانک ملت 12345')
        self.assertIn('خالص پرداختی', ' '.join(v[0] for v in PAY.SLIP_VARS))
        # قالب نمونه فیش برای کاربر
        fname, spec = PAY.starter_slip_spec(db)
        self.assertIn('docs', spec)


class FishTemplate(unittest.TestCase):
    def test_loop_rows_only_existing_items(self):
        html = FT.render_fish({'دهیاری': 'آزمایشی', 'خالص_پرداختی': '۱۰۰'},
                              [('حقوق پایه', 1000), ('حق مسکن', 200)], [('بیمه', 50)], FT.DEFAULT_FISH_HTML)
        self.assertEqual(html.count('حقوق پایه'), 1)
        self.assertEqual(html.count('حق مسکن'), 1)
        self.assertIn('دهیاری آزمایشی', html)
        self.assertNotIn('{{', html)

    def test_user_template_recognized(self):
        db = mkdb()
        self.assertEqual(FT.fish_template(db)['name'], FT.default_template()['name'])
        db['cfg']['fish_tpl'] = {'name': 'قالب من.html', 'html': '<html><body>{{خالص_پرداختی}}</body></html>'}
        self.assertEqual(FT.fish_template(db)['name'], 'قالب من.html')
        # slip_body از قالب فعال کاربر استفاده می‌کند
        db['PS'] = [{'id': 'p1', 'name': 'علی', 'family': 'رضایی', 'code': '101', 'position': 'دهیار',
                     'base_salary': '10000000', 'insured': '0', 'married': '1', 'children': '2'}]
        db['PY'] = [{'id': 'y1', 'month': '1404/07', 'person': 'p1'}]
        body = PAY.slip_body(db, db['PY'][0])
        self.assertIsNotNone(body)


class Charts(unittest.TestCase):
    def test_chartdata_builds(self):
        db = mkdb()
        db['FN'] = [{'date': '1404/03/01', 'kind': 'درآمد', 'amount': '1000'}, {'date': '1404/04/01', 'kind': 'هزینه', 'amount': '500'}]
        db['L'] = [{'date': '1404/03/01', 't': 'in'}]
        db['CP'] = [{'status': 'ثبت شده'}]
        d = CD.finance_month(db, '1404')
        self.assertTrue(d['labels'])
        self.assertEqual(d['series'][0]['values'][2], 1000)   # درآمد خرداد
        self.assertEqual(d['series'][1]['values'][3], 500)    # هزینه تیر
        self.assertTrue(CD.letters_month(db, '1404')['labels'])
        self.assertTrue(CD.payroll_month(db, '1404')['labels'])
        self.assertTrue(CD.complaint_status(db)['labels'])
        self.assertTrue(CD.charts_for(db, 'finance'))
        self.assertTrue(CD.charts_for(db, 'payroll'))


class BankStatement(unittest.TestCase):
    def _xlsx(self, rows):
        from openpyxl import Workbook
        import io as _io
        wb = Workbook()
        ws = wb.active
        for r in rows:
            ws.append(r)
        b = _io.BytesIO()
        wb.save(b)
        return b.getvalue()

    def test_parse_import_reconcile(self):
        from dabirkhane.services import xlsx_import as XI
        data = self._xlsx([['تاریخ', 'زمان', 'شرح', 'مبلغ', 'بستانکار', 'بدهکار'],
                           ['1404/05/01', '10:30', 'واریز عوارض', '', '5000000', ''],
                           ['1404/05/02', '12:00', 'برداشت خرید مصالح', '', '', '2000000']])
        matrix = XI.parse_xlsx_rows(data)
        rows, msgs = BS.from_matrix(matrix)
        self.assertEqual(len(rows), 2)
        self.assertEqual(msgs, [])
        # رکوردهای کامل با make ساخته می‌شوند (id و status دارند)
        recs = [BS.make(**{k: r[k] for k in ('date', 'time', 'desc', 'amount', 'credit', 'debit')}) for r in rows]
        for r in recs:
            r['status'] = 'مغایرت'
        db = mkdb()
        db['FN'] = [{'id': 9, 'date': '1404/05/02', 'kind': 'هزینه', 'amount': '2000000', 'no': '1'}]
        n = BS.auto_match(db, recs)
        self.assertEqual(n, 1)
        st = {r['desc']: r['status'] for r in recs}
        self.assertEqual(st['برداشت خرید مصالح'], 'تطبیق شده')
        self.assertNotEqual(st['واریز عوارض'], 'تطبیق شده')
        # تبدیل ردیف مغایرت به سند مالی
        rec = [r for r in recs if r['desc'] == 'واریز عوارض'][0]
        fn = BS.convert_to_fn(db, rec, {'name': 'admin'})
        self.assertTrue(str(rec.get('match_id')))
        self.assertEqual(len(db['FN']), 2)


class OrgRespect(unittest.TestCase):
    def test_two_line_addressee_with_respect(self):
        org = {'id': 1, 'name': 'بخشداری مرکزی ابهر'}
        c = {'name': 'محمدی', 'salutation': 'جناب آقای', 'position': 'بخشدار', 'respect': 'محترم'}
        self.assertEqual(ORG.addressee(org, c, 'person'), 'جناب آقای محمدی\nبخشدار محترم بخشداری مرکزی ابهر')
        c2 = dict(c, respect='')
        self.assertIn(' محترم ', ORG.addressee(org, c2, 'person').split('\n')[1])


class SigLayers(unittest.TestCase):
    def test_layered_embed_xml(self):
        from dabirkhane.docx import sigimg
        from dabirkhane.docx.letter import build_docx
        jpeg = bytes.fromhex('ffd8ffe000104a46494600010100000100010000ffdb004300ffd9')  # حداقلی
        doc = build_docx([{'p': sigimg.TOKENS['sig'] + '  ' + sigimg.TOKENS['stamp'], 'o': {}},
                          {'p': 'نام', 'o': {}}], '0', {'font': 'B Nazanin', 'fs': 14})
        out = sigimg.embed(doc, {'sig': jpeg, 'stamp': jpeg}, mode='both', name='علی محمدی')
        import zipfile as zf
        doc_xml = zf.ZipFile(io.BytesIO(out)).read('word/document.xml').decode('utf-8')
        self.assertIn('wp:anchor', doc_xml)
        self.assertIn('علی محمدی', doc_xml)
        self.assertNotIn(sigimg.TOKENS['sig'], doc_xml)


if __name__ == '__main__':
    unittest.main()
