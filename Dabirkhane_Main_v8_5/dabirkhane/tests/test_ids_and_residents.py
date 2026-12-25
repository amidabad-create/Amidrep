import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DABIR_DATA', tempfile.mkdtemp())

from dabirkhane.domain import residents as R
from dabirkhane.domain.dbmodel import fix_db, find
from dabirkhane.domain.ids import dedupe_ids, new_id


class IdTests(unittest.TestCase):
    def test_new_id_unique_and_increasing(self):
        ids = [new_id() for _ in range(5000)]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(ids, sorted(ids))

    def test_bulk_import_gives_unique_ids(self):
        db = {'H': []}
        rows = [{'nid': str(1000 + i), 'name': 'نام%d' % i, 'family': 'خانوادگی'} for i in range(3000)]
        R.import_rows(db, rows)
        ids = [str(x['id']) for x in db['H']]
        self.assertEqual(len(ids), len(set(ids)))

    def test_every_row_opens_its_own_person(self):
        db = {'H': []}
        R.import_rows(db, [{'nid': str(i), 'name': 'n%d' % i, 'family': 'f', 'household_no': str(i // 3)} for i in range(300)])
        for r in db['H']:
            self.assertIs(R.find_by_id(db, r['id']), r)
            self.assertIs(R.find_by_id(db, str(r['id'])), r)

    def test_legacy_duplicate_ids_are_repaired(self):
        db = {'H': [{'id': 7, 'nid': '1', 'name': 'الف'}, {'id': 7, 'nid': '2', 'name': 'ب'}, {'id': 7, 'nid': '3', 'name': 'پ'},
                    {'nid': '4', 'name': 'ت'}], 'cfg': {'x': 1}}
        fixed, changed = fix_db(db)
        self.assertTrue(changed)
        ids = [str(x['id']) for x in fixed['H']]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(fixed['H'][0]['id'], 7)       # اولین رکورد شناسه‌اش را نگه می‌دارد
        self.assertEqual(find(fixed['H'], fixed['H'][2]['id'])['name'], 'پ')

    def test_dedupe_is_idempotent(self):
        items = [{'id': 1}, {'id': 1}, {'id': 2}]
        self.assertEqual(dedupe_ids(items), 1)
        self.assertEqual(dedupe_ids(items), 0)


if __name__ == '__main__':
    unittest.main()
