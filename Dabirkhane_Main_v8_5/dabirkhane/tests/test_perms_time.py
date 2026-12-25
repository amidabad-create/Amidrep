import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dabirkhane.domain import jalali as J
from dabirkhane.domain.repository import tab_allowed
from dabirkhane.store import filter_for, hidden_lists


class TimeMask(unittest.TestCase):
    def test_mask(self):
        self.assertEqual(J.mask_time('1'), '1')
        self.assertEqual(J.mask_time('14'), '14')
        self.assertEqual(J.mask_time('143'), '14:3')
        self.assertEqual(J.mask_time('۱۴۳۰'), '14:30')
        self.assertEqual(J.mask_time('14:30:55'), '14:30')

    def test_norm(self):
        self.assertEqual(J.norm_time('9:5'), '09:05')
        self.assertEqual(J.norm_time('930'), '09:30')
        self.assertEqual(J.norm_time('۲۵:۰۰'), '')
        self.assertEqual(J.norm_time('12:60'), '')
        self.assertEqual(J.norm_time(''), '')


class Perms(unittest.TestCase):
    def test_tab_allowed(self):
        self.assertTrue(tab_allowed('dehyar', 'users'))
        self.assertFalse(tab_allowed('clerk', 'finance'))
        self.assertFalse(tab_allowed('clerk', 'personnel'))
        self.assertTrue(tab_allowed('clerk', 'letters'))
        self.assertTrue(tab_allowed('clerk', 'finance', ['finance']))
        self.assertFalse(tab_allowed('clerk', 'letters', ['finance']))
        self.assertTrue(tab_allowed('clerk', 'dash', ['finance']))
        self.assertFalse(tab_allowed('clerk', 'users', ['users']))

    def test_filter(self):
        db = {'FN': [1], 'PS': [1], 'S': [1], 'CT': [1], 'AU': [1], 'cfg': {}}
        out = filter_for('clerk', db)
        self.assertEqual((out['FN'], out['PS'], out['S']), ([], [], []))
        out = filter_for('clerk', db, ['finance', 'personnel'])
        self.assertEqual((out['FN'], out['PS'], out['CT'], out['AU']), ([1], [1], [], []))
        self.assertIn('PY', hidden_lists(['finance']))


class StoreUsers(unittest.TestCase):
    def test_users_perms(self):
        d = tempfile.mkdtemp()
        import dabirkhane.store as S
        from dabirkhane.store import Store
        S.DATA = d
        st = Store()
        uid = st.add_user('a', 'A', 'clerk', 'pass1', ['finance', 'bogus'])
        u = st.check_login('a', 'pass1')
        self.assertEqual(u['perms'], ['finance'])
        st.update_user(uid, name='A2')
        self.assertEqual(st.list_users()[0]['perms'], ['finance'])
        st.update_user(uid, perms=None)
        self.assertIsNone(st.list_users()[0]['perms'])
        st.update_user(uid, role='council', perms=['finance'])
        self.assertIsNone(st.list_users()[0]['perms'])
        many = [st.add_user('u%d' % i, 'n', 'clerk', 'pass1') for i in range(60)]
        self.assertEqual(len(st.list_users()), 61)


if __name__ == '__main__':
    unittest.main()
