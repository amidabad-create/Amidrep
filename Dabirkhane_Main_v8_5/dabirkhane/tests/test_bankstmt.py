"""آزمون صورتحساب بانکی: خواندن اکسل، نرمال‌سازی، مغایرت‌گیری و تبدیل به سند مالی."""
import unittest

from dabirkhane.domain import bankstmt as BS
from dabirkhane.domain.dbmodel import fix_db
from dabirkhane.services.xlsx_export import build_xlsx
from dabirkhane.services.xlsx_import import header_map, parse_table


def sample_matrix():
    return [['تاریخ', 'زمان', 'شرح', 'مبلغ', 'بستانکار', 'بدهکار'],
            ['1404/08/05', '10:25', 'واریز عوارض', '150,000,000', '150,000,000', ''],
            ['1404-08-07', '14:02:33', 'برداشت ملزومات', '4,500,000', '', '4,500,000'],
            ['۱۴۰۴/۰۸/۰۹', '08:00', 'واریز ناشناس', '8000000', '8000000', '']]


class XlsxImport(unittest.TestCase):
    def test_roundtrip(self):
        rows = sample_matrix()
        data = build_xlsx([('صورتحساب', rows[0], rows[1:])])
        matrix = parse_table(data)
        self.assertEqual(matrix[0], rows[0])
        self.assertEqual(len(matrix), 4)

    def test_header_synonyms(self):
        idx = header_map(['تاریخ عملیات', 'ساعت', 'شرح تراکنش', 'واریز', 'برداشت'])
        self.assertEqual(idx['date'], 0)
        self.assertEqual(idx['time'], 1)
        self.assertEqual(idx['desc'], 2)
        self.assertEqual(idx['credit'], 3)
        self.assertEqual(idx['debit'], 4)


class BankStmt(unittest.TestCase):
    def test_from_matrix(self):
        rows, msgs = BS.from_matrix(sample_matrix())
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]['date'], '1404/08/05')
        self.assertEqual(rows[0]['time'], '10:25')
        self.assertEqual(rows[1]['date'], '1404/08/07')       # 1404-08-07 هم نرمال می‌شود
        self.assertEqual(rows[1]['time'], '14:02')            # ثانیه حذف می‌شود
        self.assertEqual(rows[2]['date'], '1404/08/09')       # ارقام فارسی
        self.assertEqual(rows[2]['credit'], 8000000.0)
        self.assertEqual(msgs, [])

    def test_no_header_six_columns(self):
        rows, msgs = BS.from_matrix([sample_matrix()[1]])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['credit'], 150000000.0)

    def test_make_net_and_totals(self):
        r = BS.make(date='1404/08/05', credit='1500', debit='')
        self.assertEqual(BS.net(r), 1500.0)
        r2 = BS.make(date='1404/08/05', debit='500')
        t = BS.totals([r, r2])
        self.assertEqual(t['credit'], 1500.0)
        self.assertEqual(t['debit'], 500.0)
        self.assertEqual(t['net'], 1000.0)

    def db(self):
        db = {'cfg': {'org': 'دهیاری آزمون'}, 'FN': [{'id': 'f1', 'no': 'ح-1404/1', 'date': '1404/08/06', 'kind': 'درآمد',
                                                     'category': 'عوارض ساخت‌وساز', 'amount': '150000000'}],
              'BS': []}
        db, _ = fix_db(db)
        return db

    def test_auto_match(self):
        db = self.db()
        rec = BS.make(date='1404/08/07', desc='واریز عوارض', credit='150000000')
        rec['status'] = 'مغایرت'
        db['BS'].append(rec)
        n = BS.auto_match(db, db['BS'])
        self.assertEqual(n, 1)
        self.assertEqual(rec['status'], 'تطبیق شده')
        self.assertEqual(rec['match_id'], 'f1')

    def test_unmatch_and_convert(self):
        db = self.db()
        rec = BS.make(date='1404/08/07', desc='واریز عوارض', credit='150000000')
        rec['status'] = 'مغایرت'
        db['BS'].append(rec)
        BS.auto_match(db, db['BS'])
        BS.unmatch(rec)
        self.assertEqual(rec['status'], 'ثبت شده')
        r = BS.convert_to_fn(db, rec, {'name': 'دهیار'})
        self.assertEqual(r['kind'], 'درآمد')
        self.assertEqual(r['amount'], '150000000')
        self.assertEqual(rec['match_id'], str(r['id']))
        # مبلغ صفر اجازه‌ی تبدیل نیست (کنترل «شرح خالی» در رابط کاربری و API انجام می‌شود)
        rec2 = BS.make(date='1404/08/07')
        with self.assertRaises(ValueError):
            BS.convert_to_fn(db, rec2, {'name': 'دهیار'})

    def test_match_with_missing_fn(self):
        db = self.db()
        rec = BS.make(date='1404/08/07', credit='1000')
        with self.assertRaises(ValueError):
            BS.match_with(db, rec, 'nope')


if __name__ == '__main__':
    unittest.main()
