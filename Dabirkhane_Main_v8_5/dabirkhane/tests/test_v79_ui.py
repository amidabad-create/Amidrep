# -*- coding: utf-8 -*-
"""دودآزمون رابط نسخه ۷٫۹: ویرایشگر پروانه با فرم‌های ۵/۶/۷/۱۴/۱۶/۱۷، تنظیمات، بودجه، پیام‌رسان‌ها.

clear_layout با Qt جعلی حلقه‌ی بی‌پایان می‌شود (محدودیت شناخته‌شده‌ی دودآزمون)؛ برای همین آزمون
خنثی می‌شود — هدف فقط پیدا کردن خطاهای پایتونی و چیدمان است.
"""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['DABIR_DATA'] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qt_stub
qt_stub.install(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dabirkhane'))

from dabirkhane.config import ensure_dirs
ensure_dirs()
from dabirkhane.domain.repository import Repo
from dabirkhane.domain import permit as PM
from dabirkhane.store import Store


class FakeWindow:
    def go(self, *a):
        pass


class Ctx:
    def __init__(self, repo):
        self.repo, self.window = repo, FakeWindow()


class V79UI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import dabirkhane.ui.helpers as H
        _noop = lambda lay, *a, **k: None     # خنثی‌سازی برای Qt جعلی
        H.clear_layout = _noop
        # ماژول‌هایی که ممکن است از قبل (توسط آزمون‌های دیگر) clear_layout را bind کرده باشند
        for name in ('permit_editor', 'budget_picker', 'geo_dialog', 'purchase_dialog',
                     'settings_page', 'settings_extra', 'social_page', 'module_page'):
            mod = sys.modules.get('dabirkhane.ui.' + name)
            if mod is not None and hasattr(mod, 'clear_layout'):
                mod.clear_layout = _noop
        cls.repo = Repo({'role': 'dehyar', 'name': 'مهدی', 'id': 1}, store=Store())
        cls.repo.load()
        cls.ctx = Ctx(cls.repo)

    def _editor(self, orders):
        """نسخه ۸٫۳ (بخش ۴ سند الزامات): ویرایشگر مرحله‌ای است — بعد از تیک فرم‌ها، به مرحله‌ی
        اولین فرمِ درخواستی می‌رود تا فیلدهای همان فرم در e.fields باشند."""
        from dabirkhane.ui.permit_editor import PermitEditor, _stage_of_form
        e = PermitEditor(self.ctx, lambda: None)
        e.load()
        stage = 'request'
        for k, _lbl in PM.form_choices(self.repo.db):
            oname = PM.order_name((PM.pk(self.repo.db, k) or {}).get('n') or '')
            if oname in orders:
                if k not in e.p['tids']:
                    e._toggle_form(k, True)
                stage = _stage_of_form(oname)
        e._show_stage(stage)
        return e

    def test_editor_engineer_fields_visible(self):
        """ماده ۲: زیر فرم ۵ فیلدهای معمار چیده می‌شود (نه گم شدن آن‌ها) — مرحله‌ی تعهدات و گواهی‌ها."""
        from dabirkhane.domain.seeds import ROLES
        e = self._editor((5, 6, 7))
        arch = ROLES['معمار']
        self.assertTrue(any(k in e.fields for k in arch), 'فیلدهای معمار باید در ویرایشگر باشند')

    def test_editor_violations_after_form14(self):
        """نسخه ۸٫۳ — بخش ۴ سند الزامات: کادر تخلف در مرحله‌ی ششم (تخلفات) نمایش داده می‌شود
        و برای فرم ۱۴/۱۵/۱۶ فیلدها در همان مرحله حاضرند."""
        e = self._editor((14,))
        self.assertEqual(e.stage_key, 'violation')
        src = open('dabirkhane/ui/permit_editor.py', encoding='utf-8').read()
        self.assertIn("if stage == 'violation'", src)
        self.assertIn('self.sections.addWidget(self._violations_ui())', src)

    def test_editor_endwork_flat_layout(self):
        """ماده ۷: برای فرم پایان ساخت، _form_groups بدون گروه‌بندی اضافه رندر می‌شود — مرحله‌ی پایان ساخت."""
        e = self._editor((17,))
        self.assertEqual(e.stage_key, 'finish')
        src = open('dabirkhane/ui/permit_editor.py', encoding='utf-8').read()
        self.assertIn('if oname == 17:', src)

    def test_editor_form16_fields(self):
        """ماده ۵: کادرهای فرم ۱۶ در ویرایشگر حاضرند — مرحله‌ی تخلفات."""
        e = self._editor((16,))
        self.assertEqual(e.stage_key, 'violation')
        for n in ('کاربری زمین ماده ۹۹', 'موضوع الف تخلف', 'موضوع ب تخلف', 'موضوع ب ۱ تخلف',
                  'تقاضای صدور حکم', 'دریافت‌کننده اخطار'):
            self.assertIn(n, e.fields)

    def test_settings_page_builds_with_social_and_data_dir(self):
        from dabirkhane.ui.settings_page import SettingsPage
        p = SettingsPage(self.ctx)
        self.assertTrue(hasattr(p, 'social_box'))
        self.assertTrue(hasattr(p, 'open_data_dir'))

    def test_budget_editor_and_rollup(self):
        from dabirkhane.ui.budget_page import BudgetEditor
        b = BudgetEditor(self.ctx)
        b._live_rollup()

    def test_social_page_slim(self):
        from dabirkhane.ui.social_page import SocialPage
        sp = SocialPage(self.ctx)
        # توکن‌ها به تنظیمات منتقل شده‌اند؛ در کد صفحه هیچ QLineEdit توکنی ساخته نمی‌شود
        src = open('dabirkhane/ui/social_page.py', encoding='utf-8').read()
        self.assertNotIn('self.tokens = {}', src)
        self.assertIn('تنظیمات ← پیام‌رسان‌ها', src)

    def test_budget_tree_widget_builds(self):
        from dabirkhane.ui.budget_picker import BudgetTreeDialog, BudgetPicker
        d = BudgetTreeDialog(self.repo.db, kind='هزینه')   # فقط ساخت؛ رفتار با Qt جعلی آزمون نمی‌شود
        bp = BudgetPicker(self.repo.db, kind='هزینه')
        self.assertTrue(hasattr(bp, 'resolve'))

    def test_geo_dialog_builds(self):
        from dabirkhane.ui.geo_dialog import GeoBankDialog
        g = GeoBankDialog(self.ctx)
        g.fill()

    def test_purchase_dialog_uses_tree(self):
        from dabirkhane.ui.purchase_dialog import PurchaseDialog
        d = PurchaseDialog(self.ctx)
        self.assertTrue(hasattr(d.category, 'resolve'))


if __name__ == '__main__':
    unittest.main()
