import unittest

from dabirkhane.domain import residents as R
from dabirkhane.importers import parse_resident_import


class ResidentHouseholdTests(unittest.TestCase):
    def setUp(self):
        self.db = {'H': [
            R.make(nid='0012345678', name='علی', family='رضایی', father='حسن', household_no='120'),
            R.make(nid='0098765432', name='مریم', family='رضایی', father='علی', household_no='120'),
            R.make(nid='0011122233', name='حسین', family='محمدی', household_no='121'),
        ]}

    def test_search_by_household_number_returns_all_members(self):
        self.assertEqual(len(R.search(self.db, '120')), 2)

    def test_household_number_is_available_to_document_fields(self):
        self.assertEqual(R.to_values(self.db['H'][0])['شماره خانوار'], '120')

    def test_excel_import_recognizes_household_number(self):
        rows = parse_resident_import('نام,نام خانوادگی,شماره خانوار\nسارا,رضایی,120'.encode('utf-8'))
        self.assertEqual(rows[0]['household_no'], '120')


if __name__ == '__main__':
    unittest.main()
