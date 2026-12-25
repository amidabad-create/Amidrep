import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TMP = tempfile.mkdtemp()
os.environ['DABIR_DATA'] = TMP

from dabirkhane.config import ensure_dirs
ensure_dirs()
from dabirkhane.domain import audit, jalali as J, records as RC
from dabirkhane.domain.dbmodel import fix_db
from dabirkhane.domain.repository import Repo
from dabirkhane.domain.schemas import SCHEMAS
from dabirkhane.store import Store


def fresh_db():
    db, _ = fix_db(None)
    return db


class RecordTests(unittest.TestCase):
    def test_numbering_per_year_and_unique(self):
        db = fresh_db()
        a, b = RC.next_seq(db, 'cp', 'ش-'), RC.next_seq(db, 'cp', 'ش-')
        self.assertNotEqual(a, b)
        self.assertTrue(a.startswith('ش-') and a.endswith('/1') and b.endswith('/2'))

    def test_new_record_and_validation(self):
        db = fresh_db()
        s = SCHEMAS['CP']
        r = RC.new_record(db, s, {'name': 'علی'})
        self.assertTrue(r['no'].startswith('ش-'))
        self.assertTrue(RC.validate(db, s, r))            # موضوع خالی
        r['subject'] = 'چراغ خیابان'
        r['due'] = '1405/13/40'
        self.assertTrue(any('تاریخ' in e for e in RC.validate(db, s, r)))
        r['due'] = '1405/02/10'
        self.assertEqual(RC.validate(db, s, r), [])

    def test_fn_category_matches_kind(self):
        db = fresh_db()
        s = SCHEMAS['FN']
        r = RC.new_record(db, s)
        r.update(kind='هزینه', category='کمک دولتی', amount='1000')
        self.assertTrue(RC.validate(db, s, r))
        r.update(category='اداری و دفتری')
        self.assertEqual(RC.validate(db, s, r), [])
        r['amount'] = '-5'
        self.assertTrue(RC.validate(db, s, r))

    def test_project_stats(self):
        r = {'amount': '1000', 'funding': [{'amount': '600'}, {'amount': '300'}],
             'statements': [{'amount': '500', 'paid': '400'}, {'amount': '500', 'paid': '100'}],
             'progress': [{'date': '1405/01/10', 'physical': '20'}, {'date': '1405/03/10', 'physical': '55'}]}
        s = RC.project_stats(r)
        self.assertEqual((s['funding'], s['paid'], s['physical']), (900.0, 500.0, 55.0))
        self.assertAlmostEqual(s['financial'], 50.0)

    def test_contract_expiry_and_amendment(self):
        today = '1405/06/01'
        c = {'status': 'فعال', 'end': '1405/06/20', 'alert_days': '30', 'amount': '100', 'amendments': []}
        self.assertEqual(RC.contract_alert(c, today), 'expiring')
        c['amendments'] = [{'date': '1405/06/05', 'new_end': '1406/06/20', 'delta': '50'}]
        self.assertEqual(RC.contract_alert(c, today), '')
        self.assertEqual(RC.contract_stats(c, today)['amount'], 150.0)
        c2 = {'status': 'فعال', 'end': '1405/05/01'}
        self.assertEqual(RC.contract_alert(c2, today), 'expired')
        self.assertEqual(RC.contract_alert({'status': 'تمام‌شده', 'end': '1300/01/01'}, today), '')

    def test_search_includes_linked_names(self):
        db = fresh_db()
        db['H'].append({'id': 5, 'name': 'رضا', 'family': 'احمدی', 'nid': '123'})
        p = RC.new_record(db, SCHEMAS['PR'])
        p['owners'] = [{'id': 1, 'resident': 5}]
        p['plak'] = '12'
        db['PR'].append(p)
        self.assertEqual(len(RC.search(db, SCHEMAS['PR'], 'احمدی')), 1)
        self.assertEqual(len(RC.search(db, SCHEMAS['PR'], '123')), 1)
        self.assertEqual(len(RC.search(db, SCHEMAS['PR'], 'ناموجود')), 0)

    def test_alerts(self):
        db = fresh_db()
        db['A'].append({'id': 1, 'name': 'پمپ'})
        db['AM'].append({'id': 2, 'asset_id': 1, 'receiver': 'اکبر', 'due_date': '1300/01/01', 'returned': False})
        db['CP'].append({'id': 3, 'subject': 'x', 'status': 'ثبت شده', 'due': '1300/01/01', 'no': 'ش-1'})
        db['CP'].append({'id': 4, 'subject': 'y', 'status': 'انجام شد', 'due': '1300/01/01', 'no': 'ش-2'})
        texts = ' '.join(a['text'] for a in RC.alerts(db))
        self.assertIn('امانت معوق', texts)
        self.assertEqual(texts.count('مهلت رسیدگی گذشته'), 1)


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.dehyar = Repo({'role': 'dehyar', 'name': 'مهدی', 'id': 1}, store=self.store)
        self.dehyar.load()

    def test_changes_are_logged_for_every_list(self):
        r = self.dehyar
        r.db['H'].append({'id': 11, 'name': 'الف', 'family': 'ب'})
        r.save()
        r.db['H'][0]['mobile'] = '0912'
        r.save()
        r.db['H'] = []
        r.save()
        ops = [(e['op'], e['list']) for e in r.db['AU']]
        self.assertEqual(ops, [('add', 'H'), ('edit', 'H'), ('del', 'H')])
        self.assertEqual(r.db['AU'][0]['user'], 'مهدی')

    def test_no_log_without_change(self):
        n = len(self.dehyar.db['AU'])
        self.dehyar.save()
        self.assertEqual(len(self.dehyar.db['AU']), n)

    def test_clerk_cannot_touch_finance_but_is_audited(self):
        d = self.dehyar
        fn = RC.new_record(d.db, SCHEMAS['FN'])
        fn.update(kind='درآمد', category='کمک دولتی', amount='500')
        d.db['FN'].append(fn)
        d.save()
        clerk = Repo({'role': 'clerk', 'name': 'منشی', 'id': 2}, store=self.store)
        clerk.load()
        self.assertEqual(clerk.db['FN'], [])
        self.assertEqual(clerk.db['AU'], [])
        clerk.db['FN'] = [{'id': 99, 'amount': '1'}]      # تلاش برای دست‌کاری
        clerk.db['H'].append({'id': 77, 'name': 'ث', 'family': 'ج'})
        clerk.save()
        d.pull()
        self.assertEqual([x['id'] for x in d.db['FN']], [fn['id']])
        self.assertTrue(any(e['user'] == 'منشی' and e['op'] == 'add' for e in d.db['AU']))

    def test_history_of_record(self):
        d = self.dehyar
        d.db['H'].append({'id': 501, 'name': 'ز', 'family': 'ح'})
        d.save()
        d.db['H'][-1]['name'] = 'زهرا'
        d.save()
        self.assertEqual([e['op'] for e in audit.history_of(d.db, 'H', 501)], ['add', 'edit'])


if __name__ == '__main__':
    unittest.main()
