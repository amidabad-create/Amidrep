import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['DABIR_DATA'] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qt_stub
qt_stub.install(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dabirkhane'))

from dabirkhane.config import ensure_dirs
ensure_dirs()
from dabirkhane.domain import records as RC
from dabirkhane.domain.repository import Repo
from dabirkhane.domain.schemas import SCHEMAS
from dabirkhane.store import Store


from dabirkhane.ui import module_page, reports_page, council_extras, helpers
for _m in (module_page, reports_page, council_extras, helpers):
    if hasattr(_m, 'save_bytes'):
        _m.save_bytes = lambda *a, **k: True
    if hasattr(_m, 'fit_dialog'):
        _m.fit_dialog = lambda *a, **k: None


class FakeWindow:
    def __init__(self):
        self.pages = {k: object() for k in ('residents', 'properties', 'permit', 'letters', 'complaints', 'projects', 'contracts', 'referrals', 'assets', 'finance')}

    def go(self, *a):
        pass


class Ctx:
    def __init__(self, repo):
        self.repo, self.window = repo, FakeWindow()

    def go(self, *a):
        pass


class Smoke(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo = Repo({'role': 'dehyar', 'name': 'مهدی', 'id': 1}, store=Store())
        cls.repo.load()
        db = cls.repo.db
        db['H'].append({'id': 10, 'name': 'رضا', 'family': 'احمدی', 'nid': '1', 'fullName': 'رضا احمدی'})
        samples = {
            'PR': {'plak': '5', 'owners': [{'id': 1, 'resident': 10, 'share': 'شش‌دانگ'}]},
            'FN': {'kind': 'هزینه', 'category': 'عمرانی', 'amount': '1000', 'date': '1405/01/01'},
            'PJ': {'title': 'آسفالت', 'amount': '1000', 'statements': [{'id': 1, 'amount': '10', 'paid': '5'}], 'progress': [{'id': 1, 'date': '1405/01/02', 'physical': '30'}]},
            'CP': {'subject': 'چراغ', 'due': '1300/01/01', 'applicant': 10},
            'CT': {'title': 'قرارداد', 'end': '1300/01/01', 'amount': '5'},
            'OR': {'name': 'بخشداری', 'contacts': [{'id': 1, 'name': 'محمدی', 'salutation': 'جناب آقای', 'position': 'بخشدار', 'active': '1'}]},
            'CU': {'title': 'جشن', 'expenses': [{'id': 1, 'amount': '7'}]},
            'WF': {'subject': 'پیگیری', 'to': 'منشی', 'due': '1300/01/01'},
        }
        for k, extra in samples.items():
            r = RC.new_record(db, SCHEMAS[k])
            r.update(extra)
            db[k].append(r)
        db['A'].append({'id': 33, 'name': 'پمپ', 'code': 'A1', 'maint': [{'id': 1, 'date': '1405/01/01', 'cost': '4', 'next_due': '1300/01/01'}], 'atts': []})
        cls.repo.save()      # نمونه‌ها حتماً در store ذخیره شوند تا pull() در تست‌های بعدی آن‌ها را پاک نکند
        cls.ctx = Ctx(cls.repo)

    def test_module_pages_fill_and_export(self):
        from dabirkhane.ui.module_page import ModulePage
        for k in ('PR', 'FN', 'PJ', 'CP', 'CT', 'OR', 'CU', 'WF'):
            page = ModulePage(self.ctx, SCHEMAS[k])
            page.status = None
            page.fill()
            page.export_xlsx()

    def test_record_dialogs_new_and_existing(self):
        from dabirkhane.ui.module_page import RecordDialog
        for k in ('PR', 'FN', 'PJ', 'CP', 'CT', 'OR', 'CU', 'WF', 'A'):
            RecordDialog(self.ctx, SCHEMAS[k], None)
            rec = self.repo.db[k][0]
            d = RecordDialog(self.ctx, SCHEMAS[k], rec)
            d.collect()
            d._update_summary()

    def test_dashboard_reports_search(self):
        from dabirkhane.ui.dashboard_page import DashboardPage
        from dabirkhane.ui.reports_page import ReportsPage
        from dabirkhane.ui.search_dialog import SearchDialog
        DashboardPage(self.ctx).refresh()
        rp = ReportsPage(self.ctx)
        rp.refresh()
        rp.combo = type('C', (), {'currentData': lambda s: 'projects'})()
        rp.run()
        rp.to_xlsx()
        sd = SearchDialog(self.ctx)
        sd.edit = type('E', (), {'text': lambda s: 'احمدی'})()
        sd._run()

    def test_assets_page_and_council_extras(self):
        from dabirkhane.ui.assets_page import AssetsPage
        a = AssetsPage(self.ctx)
        a.refresh()
        from dabirkhane.ui.council_extras import ResolutionsDialog
        ResolutionsDialog(self.repo)

    def test_main_window_class_exists_and_builds_for_every_role(self):
        # خطای نسخه‌ی ۶٫۱: کلاس MainWindow از فایل حذف شده بود و آزمون‌ها فقط TABS را می‌دیدند
        from dabirkhane.ui import app, main_window
        import inspect
        self.assertTrue(inspect.isclass(main_window.MainWindow))
        self.assertIn('__init__', main_window.MainWindow.__dict__)
        self.assertEqual(list(inspect.signature(main_window.MainWindow.__init__).parameters), ['self', 'repo'])
        self.assertIs(app.MainWindow, main_window.MainWindow)
        for role in ('dehyar', 'clerk', 'council'):
            repo = Repo({'role': role, 'name': 'x', 'id': 1}, store=Store())
            repo.load()
            w = main_window.MainWindow(repo)
            self.assertIn('letters' if role != 'council' else 'council', w.pages)
            self.assertNotIn('new', w.pages)
            if role != 'council':
                w.go('new'); w.go('letters'); w.go('dash')

    def test_main_window_tab_factory(self):
        from dabirkhane.ui import main_window
        for key, label, cls, icon in main_window.TABS:
            if key in ('dash', 'properties', 'complaints', 'projects', 'contracts', 'finance', 'orgs', 'cultural', 'referrals', 'reports'):
                cls(self.ctx)

    def test_new_v7_widgets_build(self):
        """دودآزمون ویجت‌های تازه: فقط خطاهای پایتونی (نام ناشناخته، کلید غلط) را پیدا می‌کند."""
        from dabirkhane.ui.payroll_page import PayrollPage, PersonnelPage
        from dabirkhane.ui.settings_extra import PayrollParamsBox, SignersEditor, SmsBox, SignerDialog
        from dabirkhane.ui.settings_page import SettingsPage
        from dabirkhane.ui.users_page import UserDialog, UsersPage
        from dabirkhane.ui.jdate import TimeEdit
        p = PayrollPage(self.ctx)
        p.refresh()
        PersonnelPage(self.ctx).refresh()
        p._ym()
        se = SignersEditor(self.ctx)
        se.refresh()
        SignerDialog({'name': 'x', 'title': 'y'})
        sb = SmsBox(self.ctx)
        sb.load(self.repo.db)
        self.assertEqual(sb.collect()['send_time'], '09:00')
        pb = PayrollParamsBox(self.ctx)
        pb.load(self.repo.db)
        self.assertIn('ins_employee_pct', pb.collect())
        SettingsPage(self.ctx)   # refresh() در دودآزمون حلقه‌ی بی‌پایان می‌شود (takeAt جعلی)؛ فقط ساخت
        self.assertIsNotNone(TimeEdit('14:30'))
        UsersPage(self.ctx)

    def test_letters_form_with_signer(self):
        from dabirkhane.domain import letters as LT, signers as SG
        db = self.repo.db
        SG.upsert(db, {'name': 'دهیار', 'title': 'دهیار عمیدآباد', 'default': True})
        x = LT.new_letter_defaults(db, 'out')
        self.assertTrue(x['signer'])
        x.update(no='1', date='1405/01/01', who='ا', sub='ب', body='ج')
        name, spec = LT.letter_doc_spec(db, x)
        self.assertEqual(spec['docs'][0]['signer_id'], x['signer'])
        x['signer'] = 'none'
        self.assertEqual(LT.letter_doc_spec(db, x)[1]['docs'][0]['signer_id'], '')


if __name__ == '__main__':
    unittest.main()
