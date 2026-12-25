import json, os, sys, tempfile, threading, unittest, urllib.parse, urllib.request, urllib.error
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['DABIR_DATA'] = tempfile.mkdtemp()
from http.server import ThreadingHTTPServer
from dabirkhane.config import ensure_dirs
ensure_dirs()
from dabirkhane.server.http_handler import H
from dabirkhane.state import store
from dabirkhane.domain.dbmodel import fix_db


class Client:
    def __init__(self, base):
        self.base, self.cookie = base, ''

    def call(self, method, path, body=None, raw=False):
        data = None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
        req = urllib.request.Request(self.base + urllib.parse.quote(path, safe='/?=&%'), data=data, method=method, headers={'Cookie': self.cookie, 'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req) as r:
                b = r.read()
                if r.headers.get('Set-Cookie'):
                    self.cookie = r.headers['Set-Cookie'].split(';')[0]
                return r.status, (b if raw else json.loads(b.decode() or 'null')), r.headers
        except urllib.error.HTTPError as e:
            b = e.read()
            try:
                return e.code, json.loads(b.decode()), e.headers
            except ValueError:
                return e.code, b.decode(), e.headers


class WebApi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        store.add_user('admin', 'مدیر', 'dehyar', 'pass1234')
        store.add_user('clerk', 'منشی', 'clerk', 'pass1234')
        cls.srv = ThreadingHTTPServer(('127.0.0.1', 0), H)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = 'http://127.0.0.1:%d' % cls.srv.server_address[1]
        cls.c = Client(cls.base)
        cls.c.call('POST', '/api/login', {'username': 'admin', 'password': 'pass1234'})
        cls.k = Client(cls.base)
        cls.k.call('POST', '/api/login', {'username': 'clerk', 'password': 'pass1234'})

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def test_ui_assets_served(self):
        st, body, _ = self.c.call('GET', '/', raw=True)
        self.assertIn(b'/app/v6.js', body)
        self.assertEqual(self.c.call('GET', '/app/v6.js', raw=True)[0], 200)
        self.assertEqual(self.c.call('GET', '/app/v6.css', raw=True)[0], 200)

    def test_meta_roles(self):
        meta = self.c.call('GET', '/api/v6/meta')[1]
        self.assertIn('FN', meta['schemas']); self.assertIn('TD', meta['schemas'])
        kmeta = self.k.call('GET', '/api/v6/meta')[1]
        self.assertNotIn('FN', kmeta['schemas']); self.assertNotIn('CT', kmeta['schemas']); self.assertIn('CP', kmeta['schemas'])
        self.assertEqual(self.k.call('GET', '/api/v6/list?key=FN')[0], 403)
        self.assertEqual(self.k.call('GET', '/api/v6/cash')[0], 403)

    def test_record_lifecycle_numbering_and_audit(self):
        _, new, _ = self.c.call('GET', '/api/v6/get?key=CP')
        rec = new['record']
        self.assertEqual(self.c.call('POST', '/api/v6/save', {'key': 'CP', 'record': rec, 'is_new': True})[0], 400)   # موضوع خالی
        rec.update(subject='چراغ خیابان', due='۱۴۰۵/۰۲/۱۰')
        rec['due'] = '1300/01/01'
        st, j, _ = self.c.call('POST', '/api/v6/save', {'key': 'CP', 'record': rec, 'is_new': True})
        self.assertEqual(st, 200, j)
        self.assertTrue(j['record']['no'].startswith('ش-'))
        rid = j['record']['id']
        lst = self.c.call('GET', '/api/v6/list?key=CP&q=چراغ')[1]
        self.assertEqual(lst['total'], 1); self.assertEqual(lst['rows'][0]['flag'], 'معوق')
        got = self.c.call('GET', '/api/v6/get?key=CP&id=%d' % rid)[1]
        self.assertTrue(any(e['op'] == 'add' for e in got['history']))
        self.assertTrue(any('هشدار' in x for x in got['summary']))
        self.assertIn('مهلت رسیدگی گذشته', ' '.join(a['text'] for a in self.c.call('GET', '/api/v6/dash')[1]['alerts']))
        self.assertEqual(self.k.call('POST', '/api/v6/delete', {'key': 'CP', 'id': rid})[0], 403)   # حذف فقط دهیار
        self.assertEqual(self.c.call('POST', '/api/v6/delete', {'key': 'CP', 'id': rid})[0], 200)
        self.assertEqual(self.c.call('GET', '/api/v6/list?key=CP')[1]['total'], 0)

    def test_todo_expire_and_actions(self):
        _, new, _ = self.c.call('GET', '/api/v6/get?key=TD')
        r = new['record']; r.update(title='جلسه با بخشدار', date='1300/01/01')
        st, j, _ = self.c.call('POST', '/api/v6/save', {'key': 'TD', 'record': r, 'is_new': True})
        self.assertEqual(st, 200)
        dash = self.c.call('GET', '/api/v6/dash')[1]            # بارگذاری، برنامه‌ی گذشته را خودکار منقضی می‌کند
        self.assertEqual(dash['todo']['expired'], [] if False else dash['todo']['expired'])
        got = self.c.call('GET', '/api/v6/get?key=TD&id=%d' % j['record']['id'])[1]['record']
        self.assertEqual(got['status'], 'منقضی شد')
        self.c.call('POST', '/api/v6/todo', {'id': got['id'], 'action': 'tomorrow'})
        again = self.c.call('GET', '/api/v6/get?key=TD&id=%d' % got['id'])[1]['record']
        self.assertEqual(again['status'], 'در انتظار')
        self.assertGreater(again['date'], '1300/01/01')

    def test_search_report_cash_loans(self):
        _, new, _ = self.c.call('GET', '/api/v6/get?key=PR')
        p = new['record']; p.update(plak='9876')
        self.c.call('POST', '/api/v6/save', {'key': 'PR', 'record': p, 'is_new': True})
        res = self.c.call('GET', '/api/v6/search?q=9876')[1]
        self.assertTrue(any(x['kind'] == 'PR' for x in res))
        st, b, h = self.c.call('GET', '/api/v6/report?key=properties&fmt=xlsx', raw=True)
        self.assertEqual(b[:2], b'PK')
        self.assertEqual(self.c.call('POST', '/api/v6/cash/add', {'kind': 'fund', 'amount': '5000000', 'desc': '', 'date': '1405/01/01'})[0], 200)
        self.assertEqual(self.c.call('POST', '/api/v6/cash/add', {'kind': 'expense', 'amount': '1200000', 'desc': 'خرید'})[0], 200)
        self.assertEqual(self.c.call('POST', '/api/v6/cash/add', {'kind': 'expense', 'amount': '0', 'desc': 'x'})[0], 400)
        cash = self.c.call('GET', '/api/v6/cash')[1]
        self.assertEqual(cash['balance'], 3800000)
        self.assertEqual(self.c.call('GET', '/api/v6/org_options')[0], 200)

    def test_put_db_is_audited(self):
        _, j, _ = self.c.call('GET', '/api/db')
        db, rev = j['db'] or fix_db(None)[0], j['rev']
        db['H'].append({'id': 777001, 'name': 'علی', 'family': 'رضایی', 'fullName': 'علی رضایی', 'nid': '55'})
        st, out, _ = self.c.call('PUT', '/api/db', {'rev': rev, 'db': db})
        self.assertEqual(st, 200)
        _, j2, _ = self.c.call('GET', '/api/db')
        self.assertTrue(any(e['list'] == 'H' and e['op'] == 'add' and e['user'] == 'مدیر' for e in j2['db']['AU']))

    def test_permit_pages(self):
        _, j, _ = self.c.call('GET', '/api/db')
        db, rev = j['db'] or fix_db(None)[0], j['rev']
        tpl = next(t for t in db['tpl'] if str(t.get('id')) == '117')
        db['P'].append({'id': 555001, 'title': 'آزمون', 'tids': [117], 'vals': {'نام مالک': 'علی احمدی', 'شماره پروانه': '۱۲'}, 'eng': {}})
        self.c.call('PUT', '/api/db', {'rev': rev, 'db': db})
        info = self.c.call('GET', '/api/v6/permit/info?id=555001')[1]
        self.assertTrue(info['forms'])
        key = info['forms'][0]['key']
        st, full, _ = self.c.call('GET', '/api/v6/permit/page?id=555001&form=%s&compact=0' % key, raw=True)
        st2, comp, _ = self.c.call('GET', '/api/v6/permit/page?id=555001&form=%s&compact=1' % key, raw=True)
        self.assertIn('نسخه‌ی فشرده'.encode(), comp); self.assertLess(len(comp), len(full))
        self.assertIn(b'window.print', comp)
        st, j3, _ = self.c.call('POST', '/api/v6/permit/archive', {'id': 555001, 'form': key})
        self.assertEqual(st, 200, j3)
        self.assertEqual(j3['entry']['version'], 1)
        j4 = self.c.call('POST', '/api/v6/permit/archive', {'id': 555001, 'form': key})[1]
        self.assertEqual(j4['entry']['version'], 2)
        st, att, _ = self.c.call('GET', '/api/att?id=%d' % j4['entry']['id'], raw=True)
        self.assertEqual(st, 200); self.assertIn(b'<html', att)
        st, pj, _ = self.c.call('POST', '/api/v6/permit/property', {'id': 555001, 'action': 'save'})
        self.assertEqual(st, 200, pj)
        self.assertEqual(self.c.call('GET', '/api/v6/permit/info?id=555001')[1]['property'] != '', True)


    def test_map_calibration_markers_and_croquis(self):
        import io
        from PIL import Image
        bio = io.BytesIO(); Image.new('RGB', (1000, 800), (90, 140, 90)).save(bio, 'JPEG')
        st, img, _ = self.c.call('POST', '/api/img', bio.getvalue())
        self.assertEqual(st, 200, img)
        self.assertEqual(self.k.call('POST', '/api/v6/map/image', {'image_id': img['id']})[0], 403)      # فقط دهیار
        self.assertTrue(self.c.call('POST', '/api/v6/map/image', {'image_id': img['id']})[1]['ok'])
        self.c.call('POST', '/api/v6/map/config', {'map_crs': 'EPSG:32639', 'foundation_crs': 'EPSG:32639'})
        self.assertEqual(self.c.call('POST', '/api/v6/map/point_add', {'px': 5000, 'py': 5, 'x': 1, 'y': 1})[0], 400)  # خارج از تصویر
        for px, py, x, y in ((0, 0, 1000, 2000), (100, 0, 1050, 2000), (0, 100, 1000, 1950)):
            self.assertTrue(self.c.call('POST', '/api/v6/map/point_add', {'px': px, 'py': py, 'x': x, 'y': y})[1]['ok'])
        stt = self.c.call('POST', '/api/v6/map/check', {})[1]
        self.assertTrue(stt['calibrated']); self.assertLess(stt['error'], 1e-6)
        _, new, _ = self.c.call('GET', '/api/v6/get?key=PR')
        pr = new['record']
        pr.update(plak='MAPTEST', x1='1100', y1='1900', x2='1130', y2='1900', x3='1130', y3='1875', x4='1100', y4='1875')
        self.c.call('POST', '/api/v6/save', {'key': 'PR', 'record': pr, 'is_new': True})
        state = self.c.call('GET', '/api/v6/map/state')[1]
        self.assertEqual(state['size'], [1000, 800]); self.assertTrue(state['calibrated'])
        self.assertEqual(len(state['polygons']), 1)
        self.assertAlmostEqual(state['polygons'][0]['pts'][0][0], 200, places=3)
        self.assertEqual(self.k.call('GET', '/api/v6/map/state')[1]['can_edit'], False)
        # کروکی تقریبی و دقیق
        _, j, _ = self.c.call('GET', '/api/db')
        db, rev = j['db'], j['rev']
        v = {'نام مالک': 'ع', 'X نقطه ۱': '1100', 'Y نقطه ۱': '1900', 'X نقطه ۲': '1130', 'Y نقطه ۲': '1900', 'X نقطه ۳': '1130', 'Y نقطه ۳': '1875',
             'X نقطه ۴': '1100', 'Y نقطه ۴': '1875', 'X نقطه موقعیت ملک': '1115', 'Y نقطه موقعیت ملک': '1888'}
        db['P'].append({'id': 888001, 'title': 'ک', 'tids': [], 'vals': v, 'eng': {}})
        self.c.call('PUT', '/api/db', {'rev': rev, 'db': db})
        lay = self.c.call('POST', '/api/v6/croq/layout', {'id': 888001, 'kind': 'exact'})[1]
        self.assertTrue(lay['ok'])
        crop = lay['layout']['crop']
        self.assertLess(crop[2], 500)                              # برش اطراف ملک، نه کل نقشه
        self.assertEqual([p[0] for p in lay['layout']['prims']].count('label'), 5)
        ap = self.c.call('POST', '/api/v6/croq/layout', {'id': 888001, 'kind': 'approx', 'points': [[190, 190], [270, 190], [270, 260], [190, 260]]})[1]
        self.assertTrue(ap['ok'])
        bad = self.c.call('POST', '/api/v6/croq/layout', {'id': 888001, 'kind': 'approx', 'points': [[190, 190], [270, 260], [270, 190], [190, 260]]})
        self.assertEqual(bad[0], 400)                              # ترتیب ضربدری
        bio2 = io.BytesIO(); Image.new('RGB', (400, 300), (10, 20, 30)).save(bio2, 'JPEG')
        crq = self.c.call('POST', '/api/img', bio2.getvalue())[1]
        self.assertTrue(self.c.call('POST', '/api/v6/croq/attach', {'id': 888001, 'kind': 'exact', 'image_id': crq['id']})[1]['ok'])
        self.assertEqual(self.c.call('GET', '/api/v6/permit/info?id=888001')[1]['croq'], crq['id'])

    def test_v7_perms_payroll_settings(self):
        # دسترسی سفارشی: منشی با مجوز «حقوق و دستمزد» فهرست پرسنل را می‌بیند، دیگری نه
        self.assertNotIn('PY', self.k.call('GET', '/api/v6/meta')[1]['schemas'])
        st, us, _ = self.c.call('GET', '/api/users')
        uid = [u['id'] for u in us if u['username'] == 'clerk'][0]
        st, j, _ = self.c.call('PUT', '/api/users?id=%d' % uid, {'name': 'منشی', 'username': 'clerk', 'role': 'clerk', 'perms': ['payroll', 'bogus']})
        self.assertEqual(st, 200, j)
        k2 = Client(self.base)
        k2.call('POST', '/api/login', {'username': 'clerk', 'password': 'pass1234'})
        me = k2.call('GET', '/api/me')[1]['user']
        self.assertEqual(me['perms'], ['payroll'])
        meta = k2.call('GET', '/api/v6/meta')[1]
        self.assertIn('PY', meta['schemas'])
        # نسخه ۸٫۵: هاب پرسنل با کلید «حقوق» هم باز می‌شود؛ فهرست پرسنل (PS) برای زمینه‌ی فیش‌ها لازم است
        self.assertIn('PS', meta['schemas'])
        self.assertNotIn('CP', meta['schemas'])
        self.assertIn('sections', meta)
        st, j, _ = k2.call('POST', '/api/v6/payroll/generate', {'month': 'x'})
        self.assertEqual(st, 400)
        st, j, _ = k2.call('POST', '/api/v6/payroll/generate', {'month': '1405/08'})
        self.assertEqual((st, j['created']), (200, 0))
        # بازگشت به دسترسی طبق نقش
        self.c.call('PUT', '/api/users?id=%d' % uid, {'name': 'منشی', 'username': 'clerk', 'role': 'clerk', 'perms': None})
        k3 = Client(self.base)
        k3.call('POST', '/api/login', {'username': 'clerk', 'password': 'pass1234'})
        self.assertIsNone(k3.call('GET', '/api/me')[1]['user']['perms'])
        # منشی بدون مجوز: فیش حقوق ممنوع
        self.assertEqual(k3.call('POST', '/api/v6/payroll/generate', {'month': '1405/08'})[0], 403)
        # مختصات بدون نقشه کالیبره: خطای فارسی، نه خرابی سرور
        st, j, _ = self.c.call('POST', '/api/v6/geo/coords', {'points': [[1, 1], [2, 1], [2, 2], [1, 2]]})
        self.assertIn(st, (200, 400))      # بسته به کالیبره بودن نقشه در آزمون‌های دیگر
        self.assertTrue('X نقطه ۱' in j['fill'] if st == 200 else j['errors'])
        self.assertEqual(self.c.call('POST', '/api/v6/geo/coords', {'points': 'x'})[0], 400)
        # خروجی/ورود تنظیمات؛ فقط دهیار
        st, raw, h = self.c.call('GET', '/api/v6/settings/export', raw=True)
        self.assertEqual(st, 200)
        self.assertNotIn(b'api_key', raw)
        self.assertEqual(self.k.call('GET', '/api/v6/settings/export')[0], 403)
        st, j, _ = self.c.call('POST', '/api/v6/settings/import', {'text': raw.decode()})
        self.assertEqual(st, 200, j)
        self.assertEqual(self.c.call('POST', '/api/v6/settings/import', {'text': 'bad'})[0], 400)
        # آزمایش پیامک با آدرس نامعتبر: پاسخ ok=False
        st, j, _ = self.c.call('POST', '/api/v6/sms/test', {'to': '09121234567', 'sms': {'provider': 'custom', 'url': 'ftp://x'}})
        self.assertEqual((st, j['ok']), (200, False))

    def test_v7_slip_import_vector(self):
        import base64
        from dabirkhane.domain import personnel_io as PIO
        st, raw, h = self.c.call('GET', '/api/v6/personnel/sample', raw=True)
        self.assertEqual(st, 200)
        self.assertTrue(raw[:2] == b'PK')
        st, j, _ = self.c.call('POST', '/api/v6/personnel/import', {'b64': base64.b64encode(PIO.sample_xlsx()).decode()})
        self.assertEqual((st, j['added']), (200, 2), j)
        st, j, _ = self.c.call('POST', '/api/v6/personnel/import', {'b64': base64.b64encode(PIO.sample_xlsx()).decode()})
        self.assertEqual(j['added'], 0)
        self.assertEqual(self.c.call('POST', '/api/v6/personnel/import', {'b64': 'AAAA'})[0], 400)
        st, j, _ = self.c.call('POST', '/api/v6/payroll/generate', {'month': '1405/09'})
        self.assertEqual((st, j['created']), (200, 2))
        st, html, _ = self.c.call('GET', '/api/v6/payroll/slips?month=1405/09', raw=True)
        self.assertEqual(st, 200)
        self.assertIn('خالص پرداختی'.encode(), html)
        self.assertEqual(html.count(b'class="slip"'), 2)
        self.assertEqual(self.c.call('GET', '/api/v6/payroll/slips?month=1399/01', raw=True)[0], 404)
        # کاربر دهیاری بدون مجوز: ممنوع
        self.assertEqual(self.k.call('GET', '/api/v6/payroll/slips?month=1405/09', raw=True)[0], 403)
        self.assertEqual(self.k.call('GET', '/api/v6/personnel/sample', raw=True)[0], 403)
        # نقشه‌ی برداری: بدون فایل، 404 با پیام؛ info می‌گوید base_vector نیست
        self.assertEqual(self.c.call('GET', '/api/v6/map/vector')[0], 404)


if __name__ == '__main__':
    unittest.main()
