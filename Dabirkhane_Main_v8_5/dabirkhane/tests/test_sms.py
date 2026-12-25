import os, sys, unittest, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dabirkhane.domain import sms, jalali as J


class FakeResp:
    def __init__(self, body, status=200):
        self._b, self.status = body.encode(), status
    def read(self): return self._b
    def __enter__(self): return self
    def __exit__(self, *a): return False


class Sms(unittest.TestCase):
    def db(self, **s):
        t = J.today(); y, m, d = J.parse(t)
        return {'cfg': {'village': 'عمیدآباد', 'sms': dict({'enabled': True, 'birthday': True, 'reminder': True, 'send_time': '09:00'}, **s)},
                'H': [{'id': 1, 'name': 'علی', 'family': 'رضایی', 'birth': '%d/%02d/%02d' % (y - 30, m, d), 'mobile': '۰۹۱۲۳۴۵۶۷۸۹'},
                      {'id': 2, 'name': 'ب', 'birth': '%d/%02d/%02d' % (y - 5, m % 12 + 1, 1), 'mobile': '09120000000'},
                      {'id': 3, 'name': 'ج', 'birth': '%d/%02d/%02d' % (y - 9, m, d), 'mobile': '123'}],
                'TD': [{'id': 9, 'date': J.add_days(t, 1), 'title': 'جلسه', 'status': 'در انتظار', 'sms': '1', 'executor_phone': '9121111111', 'time': '10:00'},
                       {'id': 10, 'date': J.add_days(t, 5), 'title': 'دور', 'status': 'در انتظار', 'sms': '1', 'executor_phone': '09121111111'},
                       {'id': 11, 'date': t, 'title': 'بدون پیامک', 'status': 'در انتظار', 'executor_phone': '09121111111'}]}

    def test_phone(self):
        self.assertEqual(sms.phone('+98 912 345 6789'), '09123456789')
        self.assertEqual(sms.phone('9123456789'), '09123456789')
        self.assertEqual(sms.phone('0212222'), '')

    def test_plan_and_dedupe(self):
        db = self.db()
        sent = []
        ok = lambda c, to, text: (sent.append((to, text)) or (True, 'ok'))  # noqa: E731
        self.assertEqual(sms.run_due(db, sender=ok), (2, 0))
        self.assertTrue(any('علی رضایی' in t for _, t in sent))
        self.assertTrue(any('جلسه' in t and 'ساعت' in t for _, t in sent))
        self.assertEqual(sms.run_due(db, sender=ok), (0, 0))   # تکراری نمی‌رود
        self.assertEqual(len(db['cfg']['sms']['log']), 2)

    def test_failed_retried_and_time_gate(self):
        db = self.db()
        self.assertEqual(sms.run_due(db, sender=lambda c, t, x: (False, 'err')), (0, 2))
        self.assertEqual(sms.run_due(db, sender=lambda c, t, x: (True, '')), (2, 0))
        db2 = self.db(send_time='23:00')
        self.assertEqual(sms.plan(db2, now_hm='10:00'), [])
        self.assertEqual(len(sms.plan(db2, now_hm='23:30')), 2)
        self.assertEqual(sms.plan(self.db(enabled=False)), [])

    def test_send_kavenegar(self):
        seen = {}
        def op(req, timeout=0):
            seen['u'] = req.full_url
            return FakeResp(json.dumps({'return': {'status': 200}}))
        c = sms.conf({'cfg': {'sms': {'api_key': 'K/1', 'sender': '1000'}}})
        self.assertEqual(sms.send(c, '09121234567', 'سلام', opener=op)[0], True)
        self.assertIn('/v1/K%2F1/sms/send.json', seen['u'])
        self.assertIn('receptor=09121234567', seen['u'])
        bad = lambda r, timeout=0: FakeResp(json.dumps({'return': {'status': 401}}))  # noqa: E731
        self.assertFalse(sms.send(c, '09121234567', 'x', opener=bad)[0])
        self.assertFalse(sms.send(c, 'abc', 'x', opener=op)[0])

    def test_send_custom(self):
        seen = {}
        def op(req, timeout=0):
            seen['u'], seen['d'], seen['m'] = req.full_url, req.data, req.get_method()
            return FakeResp('ok')
        c = sms.conf({'cfg': {'sms': {'provider': 'custom', 'url': 'https://x.ir/send?k={apikey}', 'method': 'POST',
                                      'body': 'to={to}&msg={text}', 'api_key': 'a b'}}})
        self.assertTrue(sms.send(c, '09121234567', 'سلام دنیا', opener=op)[0])
        self.assertEqual(seen['m'], 'POST')
        self.assertIn('k=a%20b', seen['u'])
        self.assertIn(b'to=09121234567', seen['d'])
        c2 = sms.conf({'cfg': {'sms': {'provider': 'custom', 'url': 'https://x.ir/s', 'method': 'POST', 'content_type': 'json',
                                       'body': '{"to":"{to}","msg":{"t":"{text}"}}'}}})
        self.assertTrue(sms.send(c2, '09121234567', 'a"b', opener=op)[0])
        self.assertEqual(json.loads(seen['d'])['msg']['t'], 'a"b')
        c3 = sms.conf({'cfg': {'sms': {'provider': 'custom', 'url': 'ftp://x'}}})
        self.assertFalse(sms.send(c3, '09121234567', 'x', opener=op)[0])


if __name__ == '__main__':
    unittest.main()
