import io, os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dabirkhane.domain import payroll as PR, personnel_io as PIO, records as RC
from dabirkhane.domain.schemas import SCHEMAS


class PayslipImport(unittest.TestCase):
    def db(self):
        return {'cfg': {'cn': {}, 'pre': {}, 'seq': {}, 'org': 'دهیاری آزمایشی'}, 'PS': [], 'PY': []}

    def test_sample_roundtrip(self):
        db = self.db()
        data = PIO.sample_xlsx()
        parsed, errs = PIO.parse_xlsx(data)
        self.assertEqual((len(parsed), errs), (2, []))
        added, msgs = PIO.import_into(db, parsed)
        self.assertEqual((added, msgs), (2, []))
        self.assertEqual(db['PS'][0]['name'], 'علی')
        self.assertEqual(db['PS'][0]['married'], '1')
        self.assertEqual(db['PS'][1]['married'], '0')
        self.assertTrue(db['PS'][0]['code'])
        added2, msgs2 = PIO.import_into(db, parsed)
        self.assertEqual(added2, 0)
        self.assertEqual(len(msgs2), 2)

    def test_bad_files(self):
        with self.assertRaises(ValueError):
            PIO.parse_xlsx(b'not an xlsx')
        from openpyxl import Workbook
        wb = Workbook(); ws = wb.active
        ws.append(['نام', 'نام خانوادگی', 'نوع استخدام']); ws.append(['الف', '', 'قراردادی']); ws.append(['ب', 'ج', 'نامعلوم'])
        b = io.BytesIO(); wb.save(b)
        parsed, errs = PIO.parse_xlsx(b.getvalue())
        self.assertEqual(len(parsed), 1)
        self.assertEqual(len(errs), 2)
        wb2 = Workbook(); wb2.active.append(['x', 'y']); b2 = io.BytesIO(); wb2.save(b2)
        with self.assertRaises(ValueError):
            PIO.parse_xlsx(b2.getvalue())

    def test_slip(self):
        db = self.db()
        PIO.import_into(db, PIO.parse_xlsx(PIO.sample_xlsx())[0])
        PR.generate_month(db, '1405/08')
        e = db['PY'][0]
        e['adjust'] = [{'kind': 'تنبیهی', 'reason': 'تأخیر <زیاد>', 'amount': '500000'}]
        PR.apply(db, e)
        html = PR.slips_html(db, PR.month_entries(db, '1405/08'))
        self.assertIn('دهیاری آزمایشی', html)
        self.assertIn('خالص پرداختی', html)
        self.assertIn('&lt;زیاد&gt;', html)
        self.assertEqual(html.count('class="slip"'), 2)
        self.assertIsNone(PR.slips_html(db, []))


if __name__ == '__main__':
    unittest.main()
