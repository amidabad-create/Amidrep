import os, sys, unittest, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dabirkhane.domain import settings_io as S


class SettingsIO(unittest.TestCase):
    def test_roundtrip_excludes_private(self):
        cfg = {'org': 'دهیاری الف', 'cn': {'in': 5}, 'seq': {'a': 1}, 'signers': [{'id': 1}], 'map_image_id': 9, 'payroll': {'ins_employee_pct': 7},
               'sms': {'api_key': 'SECRET', 'enabled': True, 'log': [1], 'sender': '1000'}}
        raw = S.dumps(cfg)
        j = json.loads(raw)
        self.assertNotIn('cn', j['settings'])
        self.assertNotIn('signers', j['settings'])
        self.assertNotIn('SECRET', raw.decode())
        self.assertNotIn('log', j['settings']['sms'])
        other = {'org': 'x', 'cn': {'in': 77}, 'payroll': {'daily_hours': 8}}
        ch = S.import_settings(other, raw)
        self.assertEqual(other['org'], 'دهیاری الف')
        self.assertEqual(other['cn'], {'in': 77})
        self.assertEqual(other['payroll'], {'daily_hours': 8, 'ins_employee_pct': 7})
        self.assertEqual(other['sms']['sender'], '1000')
        self.assertIn('org', ch)
        self.assertEqual(S.import_settings(other, raw), [])

    def test_invalid(self):
        for bad in (b'xx', b'{}', json.dumps({'format': 'z', 'settings': {}}).encode()):
            with self.assertRaises(ValueError):
                S.import_settings({}, bad)


if __name__ == '__main__':
    unittest.main()
