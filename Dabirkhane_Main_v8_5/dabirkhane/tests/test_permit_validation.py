import unittest

from dabirkhane.domain.permit_validation import valid_national_id, validate_permit
from dabirkhane.domain.permit import build_values


class PermitValidationTests(unittest.TestCase):
    def test_empty_national_id_is_not_a_format_error(self):
        self.assertTrue(valid_national_id(''))

    def test_repeated_digits_are_invalid(self):
        self.assertFalse(valid_national_id('1111111111'))

    def test_invalid_length_is_rejected(self):
        self.assertFalse(valid_national_id('12345'))

    def test_negative_areas_are_reported(self):
        result = validate_permit({'vals': {'مساحت زمین': '-20'}}, {})
        self.assertTrue(any('مساحت زمین' in x for x in result['errors']))

    def test_incomplete_received_inquiry_is_a_warning(self):
        result = validate_permit({'vals': {}, 'inquiries': [{'status': 'دریافت شده'}]}, {})
        self.assertEqual(result['errors'], [])
        self.assertTrue(result['warnings'])

    def test_floor_row_without_use_is_a_warning(self):
        p = {'vals': {}, 'fl': {'1': {'rows': [{'area': '80', 'units': '1', 'use': ''}]}}}
        result = validate_permit(p, {})
        self.assertEqual(result['errors'], [])
        self.assertTrue(any('کاربری' in x for x in result['warnings']))

    def test_inquiry_text_is_available_to_word_templates(self):
        p = {
            'vals': {}, 'tids': [], 'eng': {},
            'inquiries': [{
                'status': 'دریافت شده', 'number': '۱۲۳۴', 'date': '۱۴۰۵/۰۹/۱۰',
                'authority': 'بنیاد مسکن انقلاب اسلامی شهرستان ابهر',
            }],
            'notes': 'با رعایت اصلاحی معبر',
        }
        values = build_values(p, {'cfg': {}})
        self.assertIn('۱۲۳۴', values['ملاحظات'])
        self.assertIn('بنیاد مسکن', values['استعلام‌ها'])
        self.assertIn('با رعایت اصلاحی معبر', values['ملاحظات'])


if __name__ == '__main__':
    unittest.main()
