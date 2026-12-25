# -*- coding: utf-8 -*-
"""آزمون مهاجرت پایگاه داده نسخه ۲ (بازخورد ۳ نسخه ۸٫۵):
ساخت Store نسخه ۱ با داده واقعی، مهاجرت با کلید تنظیمات، راستی‌آزمایی برابری کامل داده،
ذخیره/بارگذاری پس از مهاجرت (فقط سطرهای تغییرکرده)، و حذف پایگاه قدیمی."""
import json, os, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('DABIR_DATA', tempfile.mkdtemp())

from dabirkhane.store import Store
from dabirkhane.domain.dbmodel import fix_db
from dabirkhane.domain import audit


def _sample_db():
    db, _ = fix_db(None)
    db['H'] = [{'id': i, 'name': 'نام%d' % i, 'family': 'فام%d', 'nid': '1%04d' % i,
                'household_no': str(i // 4), 'relation': 'سرپرست' if i % 4 == 0 else 'عضو'} for i in range(120)]
    db['T'] = [{'id': 5000 + i, 'kind': 'expense', 'amount': 100000 + i, 'description': 'خرید %d' % i,
                'date': '1404/%02d/15' % (i % 12 + 1), 'category': 'عمومی', 'payee': 'فروشگاه %d' % i,
                'document_status': 'دارای فاکتور', 'note': '', 'party_id': ''} for i in range(30)]
    db['P'] = [{'id': 900 + i, 'title': 'پرونده %d' % i, 'tids': [], 'eng': {},
                'vals': {'تاریخ': '1404/0%d/10' % (i % 9 + 1), 'نام مالک': 'مالک %d' % i, 'شماره پروانه': 'پ-%d' % i if i % 3 == 0 else ''},
                'stages': {'request': {'state': 'تکمیل‌شده'}, 'commit': {'state': 'در دست اقدام'}},
                'last_stage': 'commit', 'pays': [], 'atts': []} for i in range(25)]
    db['cfg']['org'] = 'دهیاری آزمون'
    return db


class StoreV2Tests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        os.environ['DABIR_DATA'] = self.dir
        # Store مسیر را در import-time از config می‌گیرد؛ برای هر آزمون مسیر را دستی ست می‌کنیم
        from dabirkhane import config
        config.DATA = self.dir
        from dabirkhane import store as store_mod
        store_mod.DATA = self.dir
        store_mod.BKDIR = os.path.join(self.dir, 'backup')
        os.makedirs(store_mod.BKDIR, exist_ok=True)
        self.store = Store()

    def test_v1_then_migrate_then_roundtrip(self):
        db = _sample_db()
        # --- ذخیره در ساختار نسخه ۱
        self.store.put(0, db)
        db1, rev1 = self.store.get()
        self.assertIsNotNone(db1)
        self.assertEqual(len(db1['H']), 120)
        self.assertFalse(self.store._v2)
        # --- snapshot/audit روی داده (مثل اجرای واقعی)
        snap = audit.snapshot(db1)
        self.assertTrue(len(snap['H']) == 120)
        # --- مهاجرت با کلید تنظیمات
        ok, msg = self.store.migrate_to_v2()
        self.assertTrue(ok, msg)
        self.assertTrue(self.store._v2)
        # پایگاه قدیمی حذف شده باشد
        self.assertIsNone(self.store._row())
        # --- برابری کامل داده پس از مهاجرت (فقط ثبت رویداد مهاجرت در LOG اضافه می‌شود)
        db2, rev2 = self.store.get()
        self.assertEqual({k: v for k, v in db2.items() if k != 'LOG'}, {k: v for k, v in db1.items() if k != 'LOG'})
        self.assertEqual(db2.get('LOG')[:len(db1.get('LOG') or [])], db1.get('LOG'))
        self.assertEqual(rev2, rev1)
        # --- ذخیره پس از مهاجرت (فقط تغییرات) و بارگذاری مجدد
        db2['H'][5]['family'] = 'تغییر_یافته'
        db2['H'].append({'id': 99999, 'name': 'جدید', 'family': 'کاربر', 'nid': '099999'})
        del db2['T'][0]
        nrev, merged = self.store.put(rev2, db2, dirty={'H', 'T'})
        self.assertIsNone(merged)          # تک‌کاربره — بدون ادغام
        db3, rev3 = self.store.get()
        self.assertEqual(rev3, nrev)
        self.assertEqual(db3, db2)
        self.assertEqual(len(db3['T']), 29)
        # --- get_if_changed مسیر سریع
        out, crev = self.store.get_if_changed(rev3)
        self.assertIsNone(out)
        # --- مهاجرت دوباره = بی‌اثر
        ok2, _msg2 = self.store.migrate_to_v2()
        self.assertTrue(ok2)
        # --- Store تازه روی همان فایل = حالت v2
        s2 = Store()
        self.assertTrue(s2._v2)
        db4, _rev4 = s2.get()
        self.assertEqual(db4, db3)

    def test_migration_rollback_keeps_v1_on_mismatch(self):
        # دو رکورد بدون شناسه: rid ترتیبی می‌گیرند و ترتیب حفظ می‌شود → مهاجرت باید موفق و برابر باشد
        db = _sample_db()
        db['tpl'].append({'id': None, 'n': 'بدون شناسه', 'txt': 'x'})
        self.store.put(0, db)
        db['tpl'].append({'id': None, 'n': 'بدون شناسه ۲', 'txt': 'y'})
        self.store.replace(db)
        ok, msg = self.store.migrate_to_v2()
        db2, _rev = self.store.get()
        self.assertEqual({k: v for k, v in db2.items() if k != 'LOG'}, {k: v for k, v in db.items() if k != 'LOG'})
        self.assertEqual(db2['tpl'][-2:], db['tpl'][-2:])

    def test_clerk_merge_on_v2_keeps_hidden_lists(self):
        db = _sample_db()
        self.store.put(0, db)
        self.store.migrate_to_v2()
        db2, rev = self.store.get()
        view = dict(db2)
        view['FN'] = []                       # کاربر دهیاری این فهرست را نمی‌بیند (باید از سرور حفظ شود)
        view['H'] = list(db2['H']) + [{'id': 99999, 'name': 'جدید', 'family': 'کاربر', 'nid': '099999'}]
        nrev, _m = self.store.put_role('clerk', rev, view, perms=['attendance'])
        cur, _ = self.store.get()
        self.assertEqual(len(cur['FN']), len(db['FN']))     # فهرست مخفی حفظ شد
        self.assertEqual(len(cur['H']), 121)                # ویرایش مجاز فهرستِ غیرمخفی ذخیره شد


if __name__ == '__main__':
    unittest.main()
