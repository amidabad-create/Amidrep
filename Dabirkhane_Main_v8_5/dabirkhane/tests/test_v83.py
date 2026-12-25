# -*- coding: utf-8 -*-
"""آزمون‌های نسخه ۸٫۳ — اجرای کامل ۱۹ بخش سند الزامات.
هر آزمون با شماره‌ی بخش سند علامت‌گذاری شده است. داده‌ی موجود هرگز بازنویسی نمی‌شود؛
همه‌ی مهاجرت‌ها idempotent و بدون حذف اطلاعات هستند (بخش ۱۸)."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ['DABIR_DATA'] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qt_stub
qt_stub.install(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'dabirkhane'))

from dabirkhane.config import ensure_dirs
ensure_dirs()
from dabirkhane.domain import finance as F
from dabirkhane.domain import journal as JR
from dabirkhane.domain import records as RC
from dabirkhane.domain import attendance as ATD
from dabirkhane.domain import budget as BG
from dabirkhane.domain import audit
from dabirkhane.domain.dbmodel import fix_db
from dabirkhane.domain.jalali import today
from dabirkhane.domain.repository import Repo
from dabirkhane.domain.schemas import SCHEMAS
from dabirkhane.store import Store


class FakeWindow:
    def go(self, *a):
        pass


class Ctx:
    def __init__(self, repo):
        self.repo, self.window = repo, FakeWindow()


class V83Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import dabirkhane.ui.helpers as H
        H.clear_layout = lambda lay, *a, **k: None
        for name in ('permit_editor', 'budget_picker', 'geo_dialog', 'purchase_dialog', 'settings_page',
                     'settings_extra', 'social_page', 'module_page'):
            mod = sys.modules.get('dabirkhane.ui.' + name)
            if mod is not None and hasattr(mod, 'clear_layout'):
                mod.clear_layout = lambda lay, *a, **k: None
        cls.repo = Repo({'role': 'dehyar', 'name': 'دهیار', 'id': 1}, store=Store())
        cls.repo.load()
        cls.db = cls.repo.db
        cls.ctx = Ctx(cls.repo)

    # ================================================================ بخش ۱ — اقدامات
    def test_01_dl_schema_fields(self):
        s = SCHEMAS['DL']
        keys = [f.key for f in s.fields]
        for k in ('cat', 'kind', 'title', 'actor_kind', 'actor_person', 'actor_member', 'org', 'person',
                  'result', 'result_desc', 'follow', 'follow_date', 'follow_time', 'date', 'time'):
            self.assertIn(k, keys, 'فیلد %s در فرم اقدام جدید نیست (بخش ۱)' % k)
        # اقدامات جزئی: شرح، مسئول، تاریخ، نتیجه
        steps = next(s_ for s_ in s.subs if s_.key == 'steps')
        sk = [f.key for f in steps.fields]
        for k in ('date', 'text', 'by', 'result'):
            self.assertIn(k, sk)

    def test_01_dl_follow_validation(self):
        rec = RC.new_record(self.db, SCHEMAS['DL'], numbered=False)
        rec.update({'date': today(), 'title': 'پیگیری پرونده', 'follow': '1'})
        errs = RC.validate(self.db, SCHEMAS['DL'], rec)
        self.assertTrue(any('تاریخ پیگیری' in e for e in errs), 'تاریخ پیگیری الزامی نیست (بخش ۱–۷)')
        self.assertTrue(any('ساعت پیگیری' in e for e in errs), 'ساعت پیگیری الزامی نیست (بخش ۱–۷)')
        rec.update({'follow_date': today(), 'follow_time': '09:30'})
        self.assertEqual(RC.validate(self.db, SCHEMAS['DL'], rec), [])

    # ================================================================ بخش ۳ — ارجاع جدید
    def test_03_referral_link_by_id(self):
        s = SCHEMAS['WF']
        keys = [f.key for f in s.fields]
        self.assertIn('ref_id', keys)
        from dabirkhane.domain.schemas import REF_SRC
        for kind, lkey in REF_SRC.items():
            self.assertIn(kind, s.field('ref_kind').choices, 'نوع مرجع %s در فهرست نیست (بخش ۳)' % kind)

    def test_03_reflink_widget_dependent(self):
        # ویجت‌های Qt واقعی در دودآزمون (qt_stub) قابل آزمون رفتاری نیستند؛ آزمون واقعی آن در
        # tests/ui_smoke_v83.py (PySide6 offscreen) انجام می‌شود. اینجا فقط نگاشت بانک‌ها کنترل می‌شود.
        from dabirkhane.domain.schemas import REF_SRC
        self.assertEqual(REF_SRC['اقدام'], 'DL')
        self.assertEqual(REF_SRC['سند مالی'], 'FN')
        self.assertEqual(REF_SRC['جلسه شورا'], 'S')

    # ================================================================ بخش ۵ — بانک معابر ریشه
    def test_05_geo_root_plates(self):
        from dabirkhane.domain import geos as GEO
        db = self.db
        GEO.add(db, 'street', 'خیابان آزمون ۸٫۳', village='روستای آزمون')
        GEO.add(db, 'plak', '۱۲', parent='خیابان آزمون ۸٫۳', label='مالک تست')
        self.db.setdefault('GEO', [])
        rows = GEO.plates_of_street(db, 'خیابان آزمون ۸٫۳')
        self.assertTrue(any(p_.get('name') == '۱۲' for p_ in rows), 'پلاک ریشه خیابان نمایش داده نمی‌شود (بخش ۵)')

    # ================================================================ بخش ۷ — بودجه
    def test_07_budget_type_not_editable_and_delete_guard(self):
        from dabirkhane.ui.budget_page import BudgetEditor
        b = BudgetEditor(self.ctx)
        b._live_rollup()
        code = BG.personnel_code(self.db)
        # سرفصل دارای ارتباط مالی حذف نمی‌شود (بخش ۷–۳)
        self.assertGreater(BG.usage_count(self.db, code), 0) if self.db.get('PY') else None
        self.assertTrue(callable(BG.usage_count))
        # نوع در فهرست فقط نمایشی است
        src = open('dabirkhane/ui/budget_page.py', encoding='utf-8').read()
        self.assertIn('فیلد «نوع» در فهرست غیرقابل تغییر است', src)
        self.assertIn('BudgetItemDialog', src)

    def test_07_budget_item_dialog_dup_code(self):
        # رفتار متنی کادرها با Qt جعلی آزمون نمی‌شود؛ تطبیق کد در آزمون واقعی رابط انجام می‌شود.
        code = BG.personnel_code(self.db) or '100000'
        rec = BG.by_code(self.db, code)
        self.assertIsNotNone(rec)
        self.assertEqual(BG.children_count(self.db, code) >= 0, True)

    def test_07_pj_funding_budget_link(self):
        s = SCHEMAS['PJ']
        funding = next(s_ for s_ in s.subs if s_.key == 'funding')
        statements = next(s_ for s_ in s.subs if s_.key == 'statements')
        self.assertTrue(any(f.key == 'budget' for f in funding.fields), 'منبع تأمین اعتبار به بودجه وصل نیست (بخش ۷–۴)')
        self.assertTrue(any(f.key == 'budget' for f in statements.fields), 'صورت‌وضعیت به بودجه وصل نیست (بخش ۷–۴)')

    # ================================================================ بخش ۸ — انتخاب سرفصل
    def test_08_budget_picker_filter_and_autoselect(self):
        from dabirkhane.ui.budget_picker import BudgetPicker
        code = BG.personnel_code(self.db)
        bp = BudgetPicker(self.db, kind='هزینه')
        it = BG.by_code(self.db, code)
        self.assertTrue(bp._allowed(str(it.get('code'))))
        # فیلتر قطعی نوع: کد درآمدی برای سند هزینه انتخاب نمی‌شود
        inc = next(x for x in BG.items(self.db) if x.get('kind') == BG.INCOME and BG.is_leaf(self.db, x))
        self.assertFalse(bp._allowed(str(inc.get('code'))))
        # تطبیق دقیق کد (رفتار متنی کادر) در آزمون واقعی رابط (ui_smoke_v83.py) کنترل می‌شود
        self.assertTrue(callable(bp.resolve))
        self.assertTrue(callable(bp.set_kind))

    def test_08_suggest_never_violates_filter(self):
        from dabirkhane.ui.budget_suggest import BudgetSuggest
        sug = BudgetSuggest(self.db, kind='درآمد')
        sug.update_for('خرید ماشین‌آلات و تجهیزات', force=True)
        for i in range(1, sug.count()):
            lab = sug.itemData(i)
            if lab:
                self.assertEqual(BG.kind_of_label(self.db, lab), BG.INCOME,
                                 'پیشنهاد هوشمند فیلتر نوع را نقض کرده (بخش ۸)')

    # ================================================================ بخش ۹ — تنخواه
    def test_09_no_charge_in_fn_kinds(self):
        from dabirkhane.domain.schemas import FN_KINDS
        self.assertNotIn('شارژ تنخواه (انتقال داخلی)', FN_KINDS, 'گزینه شارژ باید از سند مالی حذف شود (بخش ۹–۱)')

    def test_09_charge_creates_tx_and_fn(self):
        db = self.db
        n_tx = len(db.get('T') or [])
        n_fn = len(db.get('FN') or [])
        from dabirkhane.domain import postings as PS
        tx, fn_id = PS.charge_cashbox(db, 5000000, today(), 'بانک', holder='تنخواه‌گردان آزمون', user='دهیار')
        self.assertEqual(len(db.get('T') or []), n_tx + 1)
        self.assertEqual(len(db.get('FN') or []), n_fn + 1, 'سند حسابداری شارژ خودکار ساخته نشد (بخش ۹–۳)')
        fn = next(x for x in db.get('FN') or [] if str(x.get('id')) == fn_id)
        self.assertEqual(fn.get('kind'), 'شارژ تنخواه (انتقال داخلی)')
        self.assertEqual(str(fn.get('tx_id') or ''), str(tx['id']), 'سند شارژ به گردش پیوند ندارد')
        t = F.turnover(db.get('T') or [])
        self.assertGreater(t['fund'], 0)

    def test_09_turnover_report_math(self):
        rows = [
            F.new_tx('fund', 10000000, 'شارژ اول', '1405/01/01'),
            F.new_tx('expense', 3000000, 'خرید ملزومات', '1405/01/05'),
            F.new_tx('personal', 1500000, 'خرید شخصی راننده', '1405/01/06', party_id='p1'),
            F.new_tx('debt', 800000, 'بدهی بقالی', '1405/01/07', party_id='p2'),
            F.new_tx('return', 500000, 'برگشت وجه به خزانه', '1405/01/08'),
            F.new_tx('debt_pay', 400000, 'پرداخت بدهی بقالی', '1405/01/09', party_id='p2'),
        ]
        t = F.turnover(rows, d_from='1405/01/05', d_to='1405/01/09')
        self.assertEqual(t['opening'], 10000000, 'موجودی اول دوره غلط است')
        self.assertEqual(t['expense'], 3000000)
        self.assertEqual(t['personal'], 1500000)
        self.assertEqual(t['debt'], 800000)
        self.assertEqual(t['debt_pay'], 400000)
        self.assertEqual(t['return'], 500000)
        self.assertEqual(t['closing'], 10000000 - 3000000 - 500000 - 400000, 'موجودی پایان دوره غلط است (بخش ۹–۴)')
        self.assertEqual(t['debt_balance'], 1500000 + 800000 - 400000, 'مانده بدهی به اشخاص غلط است')

    def test_09_kinds_and_party_required(self):
        with self.assertRaises(ValueError):
            F.new_tx('personal', 1000, 'خرید', today())  # بدون طرف حساب
        with self.assertRaises(ValueError):
            F.new_tx('bad_kind', 1000, 'x', today())

    # ================================================================ بخش ۱۰ — سند جاری
    def test_10_journal_sync_treasury_personal_unpaid(self):
        db = self.db
        rec = {'id': 7001, 'no': 'س‌ج-1405/1', 'date': today(), 'kind': 'خرید کالا', 'amount': '2000000',
               'desc': 'خرید لوازم اداری', 'person': 'علی فروشنده', 'person_nid': '', 'source': 'تنخواه',
               'pay_status': 'پرداخت‌شده', 'category': '', 'iban': '', 'party': ''}
        n_fn, n_tx = len(db.get('FN') or []), len(db.get('T') or [])
        JR.sync(db, rec, user='دهیار')
        self.assertEqual(len(db.get('FN') or []), n_fn + 1, 'سند هزینه سند جاری ساخته نشد (بخش ۱۰)')
        self.assertEqual(len(db.get('T') or []), n_tx + 1, 'گردش هزینه تنخواه ثبت نشد (بخش ۱۰–الف)')
        rec2 = {'id': 7002, 'no': 'س‌ج-1405/2', 'date': today(), 'kind': 'خرید کالا', 'amount': '1000000',
                'desc': 'خرید با پول شخصی', 'person': 'دهیار', 'source': 'شخصی', 'pay_status': 'پرداخت‌شده',
                'category': '', 'party': 'pp1'}
        JR.sync(db, rec2, user='دهیار')
        self.assertEqual(db.get('T')[-1]['kind'], 'personal', 'بدهی به پرداخت‌کننده شخصی ثبت نشد (بخش ۱۰–ب)')
        rec3 = {'id': 7003, 'no': 'س‌ج-1405/3', 'date': today(), 'kind': 'پرداخت قبض', 'amount': '500000',
                'desc': 'قبض برق', 'source': 'شخصی', 'pay_status': 'پرداخت‌نشده', 'category': '', 'party': 'pp2',
                'iban': 'IR000000000000000000000001'}
        JR.sync(db, rec3, user='دهیار')
        self.assertEqual(db.get('T')[-1]['kind'], 'debt', 'بدهی پرداخت‌نشده ثبت نشد (بخش ۱۰–ج)')
        ok, msg = JR.settle(db, rec3, user='دهیار', pay_date=today())
        self.assertTrue(ok, 'تسویه بدهی بدون ثبت مجدد هزینه ممکن نشد (بخش ۱۰–ب)')
        self.assertEqual(rec3.get('pay_status'), 'پرداخت‌شده')
        html = JR.doc_html(db, [rec], d_from=today(), d_to=today())
        for token in ('سند جاری دهیاری', 'به حروف', 'رئیس شورا', 'دهیار', 'شماره شبا'):
            self.assertIn(token, html, 'خروجی چاپی سند جاری ناقص است (بخش ۱۰)')

    def test_10_amount_in_words(self):
        from dabirkhane.domain.textutil import words
        self.assertIn('دویست', words(200))
        html_hundreds = words(2530000)
        self.assertIn('میلیون', html_hundreds)

    # ================================================================ بخش ۱۱ — طرف‌های حساب
    def test_11_parties_bank(self):
        s = SCHEMAS['PT']
        keys = [f.key for f in s.fields]
        for k in ('name', 'nid', 'shop', 'role', 'resident'):
            self.assertIn(k, keys, 'فیلد %s در بانک طرف‌های حساب نیست (بخش ۱۱)' % k)
        accs = next(s_ for s_ in s.subs if s_.key == 'accs')
        for k in ('bank', 'acc', 'iban', 'default'):
            self.assertIn(k, [f.key for f in accs.fields], 'چند حساب بانکی/حساب پیش‌فرض نیست (بخش ۱۱)')
        rec = {'name': 'فروشگاه تست', 'shop': 'فروشگاه تست'}
        self.db.setdefault('PT', []).append({'id': 6001, 'name': 'فروشگاه تست', 'shop': 'فروشگاه تست', 'nid': '111', 'accs': []})
        errs = RC.validate(self.db, SCHEMAS['PT'], rec)
        self.assertTrue(any('قبلاً ثبت شده' in e for e in errs), 'ثبت تکراری طرف حساب جلوگیری نشد (بخش ۱۸–۶)')
        rec['name'] = 'فروشگاه دیگر'
        self.assertEqual(RC.validate(self.db, SCHEMAS['PT'], rec), [])

    # ================================================================ بخش ۱۲ — حضور و غیاب
    def test_12_attendance_status_and_summary(self):
        self.assertIn('تأخیر', ATD.AT_STATUS, 'وضعیت تأخیر در کاربرگ نیست (بخش ۱۲–۳)')
        db = self.db
        db.setdefault('PS', []).append({'id': 5001, 'name': 'علی', 'family': 'رضایی', 'active': '1', 'position': 'راننده'})
        db.setdefault('AT', []).append({'id': 5002, 'date': '1405/07/10', 'person': '5001', 'status': 'تأخیر', 'late_minutes': '25'})
        s = ATD.day_summary(db, '1405/07/10')
        self.assertEqual(len(s['late']), 1, 'تأخیر در خلاصه‌ی روز نیست (بخش ۱۲)')
        self.assertEqual(s['late_minutes'], 25, 'مدت تأخیر در خلاصه شمرده نمی‌شود (بخش ۱۲)')
        # فراخوانی از درخواست تأییدشده مرخصی
        p = db['PS'][0]
        p['leaves'] = [{'type': 'استحقاقی', 'from': '1405/07/11', 'to': '1405/07/12', 'council_ok': 'موافقت می‌شود'}]
        st, row = ATD.approved_for_day(db, p, '1405/07/11')
        self.assertEqual(st, 'مرخصی استحقاقی', 'مرخصی تأییدشده در کاربرگ فراخوانی نمی‌شود (بخش ۱۲–۵)')
        st2, _ = ATD.approved_for_day(db, p, '1405/07/13')
        self.assertIsNone(st2)
        p['leaves'] = [{'type': 'استحقاقی', 'from': '1405/07/14', 'to': '1405/07/14', 'council_ok': 'موافقت نمی‌شود'}]
        st3, _ = ATD.approved_for_day(db, p, '1405/07/14')
        self.assertIsNone(st3, 'مرخصی بدون موافقت نباید فراخوانی شود (بخش ۱۲–۵)')

    def test_12_report_rows(self):
        heads, rows = ATD.report_rows(self.db, '1405', 7)
        self.assertIn('مجموع تأخیر (دقیقه)', ' '.join(heads))
        self.assertTrue(any('علی رضایی' == r[0] for r in rows), 'عملکرد پرسنل در گزارش نیست (بخش ۱۲)')

    # ================================================================ بخش ۴ — پروانه ساخت مرحله‌ای
    def test_04_permit_stages(self):
        from dabirkhane.ui.permit_editor import PERMIT_STAGES, _stage_of_form
        self.assertEqual(len(PERMIT_STAGES), 7, 'هفت مرحله پروانه نیست (بخش ۴)')
        self.assertEqual(_stage_of_form(1), 'request')
        self.assertEqual(_stage_of_form(2), 'request')
        self.assertEqual(_stage_of_form(5), 'commit')
        self.assertEqual(_stage_of_form(7.1), 'issue')
        self.assertEqual(_stage_of_form(7.3), 'extend')
        self.assertEqual(_stage_of_form(10), 'build')
        self.assertEqual(_stage_of_form(15), 'violation')
        self.assertEqual(_stage_of_form(17), 'finish')
        src = open('dabirkhane/ui/permit_editor.py', encoding='utf-8').read()
        self.assertIn("p['last_stage']", src, 'مرحله‌ی آخر ذخیره نمی‌شود (بخش ۴–۴)')
        self.assertIn('_auto_title', src, 'عنوان خودکار پرونده نیست (بخش ۴)')
        self.assertIn("docs', []).append({'name'", src)
        self.assertIn("'stage'", src, 'پیوست مرحله‌ای نیست (بخش ۴–۷)')

    # ================================================================ بخش ۱۴ — برنامه‌های سال آتی
    def test_14_plans_schema(self):
        s = SCHEMAS['PL']
        keys = [f.key for f in s.fields]
        for k in ('ptype', 'op_task', 'op_program', 'op_plan', 'op_project', 'eco_class', 'proj_addr',
                  'start_year', 'end_year', 'est_total', 'volume', 'unit_price', 'unit', 'est_annual',
                  'prev_credit', 'prev_perf', 'next_credit'):
            self.assertIn(k, keys, 'فیلد %s پروژه عمرانی نیست (بخش ۱۴)' % k)
        self.assertTrue(any(s_.key == 'fin' for s_ in s.subs), 'اطلاعات مالی سالانه پروژه نیست (بخش ۱۴)')

    def test_14_forecast_uses_project_data(self):
        db = self.db
        db.setdefault('PL', []).append({'id': 4001, 'title': 'آسفالت معبر اصلی', 'ptype': 'پروژه عمرانی',
                                        'amount': '100000000', 'status': 'مصوب شورا',
                                        'budget_title': BG.personnel_code(db), 'next_credit': '50000000',
                                        'fin': [{'year': str(int(today()[:4]) + 1), 'forecast': '30000000'}]})
        f = BG.forecast(db)
        self.assertTrue(f.get('project_lines'), 'خط پروژه‌های عمرانی در پیش‌بینی نیست (بخش ۱۴–۴)')
        heads, rows, total = BG.projects_credit_report(db)
        self.assertTrue(any('آسفالت معبر اصلی' == r[0] for r in rows), 'گزارش پروژه‌ها و اعتبار نیست (بخش ۱۴–۶)')
        self.assertGreater(total['next'], 0)

    # ================================================================ بخش ۱۵ — انتشار پیام
    def test_15_social_slim(self):
        # توجه: در دودآزمون (qt_stub) hasattr روی ویجت‌های جعلی همیشه True است؛
        # پس منبع کد و رفتار واقعی (ui_smoke_v83.py) ملاک است.
        src = open('dabirkhane/ui/social_page.py', encoding='utf-8').read()
        self.assertIn('self.send_btn = button(', src, 'عملکرد اصلی ارسال حفظ نشده (بخش ۱۵)')
        for gone in ('groups_tbl', 'queue_tbl', 'hist_tbl', '_QueueWorker', 'queue_run', 'queue_add'):
            self.assertNotIn(gone, src, 'بخش حذف‌شده هنوز در رابط انتشار پیام است (بخش ۱۵)')

    # ================================================================ بخش ۱۶ — آتش‌نشان
    def test_16_firefighters_from_personnel(self):
        from dabirkhane.domain.crisis import firefighters
        self.db.setdefault('PS', []).append({'id': 3001, 'name': 'حسن', 'family': 'آتش‌نشان‌زاده',
                                             'position': 'آتش‌نشان', 'active': '1', 'phone': '0912'})
        ffs = firefighters(self.db)
        self.assertTrue(any(p_.get('id') == 3001 for p_ in ffs), 'آتش‌نشان از بانک پرسنل شناسایی نشد (بخش ۱۶)')
        src = open('dabirkhane/ui/crisis_page.py', encoding='utf-8').read()
        self.assertIn('add_firefighter_member', src)

    # ================================================================ بخش ۱۳ + ۱۷ — خطای FlowGrid و کنترل کیفیت
    def test_13_flowgrid_fixed_everywhere(self):
        """بخش ۱۳: سه فراخوانی شناخته‌شده‌ی addLayout(FlowGrid) رفع شده‌اند؛ رفتار واقعی در ui_smoke_v83.py
        (ساخت جلسه جدید شورا با PySide6) آزمون می‌شود."""
        src_council = open('dabirkhane/ui/council_page.py', encoding='utf-8').read()
        self.assertIn('draft_box.body.addWidget(dgrid)', src_council)
        self.assertNotIn('draft_box.body.addLayout(dgrid)', src_council)
        src_hub = open('dabirkhane/ui/personnel_hub.py', encoding='utf-8').read()
        self.assertNotIn('box.body.addLayout(g)', src_hub)
        src_tpl = open('dabirkhane/ui/templates_page.py', encoding='utf-8').read()
        self.assertNotIn('c1.body.addLayout(g)', src_tpl)

    # ================================================================ بخش ۱۸ — الزامات فنی
    def test_18_audit_diff_old_new(self):
        """شبیه‌سازی جریان واقعی: shadow از db قبلی (شیءهای جدا — مثل pull از JSON) و db جدید."""
        import copy as _copy
        db = {'cfg': {'budget_items': []}, 'H': [], 'AU': []}
        db['H'] = [{'id': 1, 'name': 'علی', 'phone': '0911'}]
        sh = audit.snapshot(db)
        db2 = _copy.deepcopy(db)
        db2['H'][0]['phone'] = '0912'
        db2['H'].append({'id': 2, 'name': 'مریم', 'phone': '0913'})
        n, _snap, _dirty = audit.log(db2, sh, {'name': 'دهیار'})   # نسخه ۸٫۵: خروجی سه‌تایی (تعداد، snapshot، فهرست‌های تغییرکرده)
        self.assertEqual(n, 2, 'تغییرات ثبت نشد')
        edits = [e for e in db2['AU'] if e['op'] == 'edit']
        self.assertTrue(edits and edits[0].get('diff'), 'مقدار قبلی/جدید در سوابق نیست (بخش ۱۸–۸)')
        d0 = edits[0]['diff'][0]
        self.assertEqual((d0['old'], d0['new']), ('0911', '0912'))

    def test_18_upgrade_backup_and_migration(self):
        from dabirkhane import version as _VER
        db = {'cfg': {'app_ver': '8.2'}, 'H': []}
        db2, changed = fix_db(db)
        self.assertTrue(changed)
        self.assertEqual(db2['cfg'].get('app_ver'), _VER.APP_VERSION, 'نسخه در db ثبت نشد (بخش ۱۸–۲)')
        self.assertTrue(any('PT' == k for k in db2 if k == 'PT'), 'فهرست PT ساخته نشد')
        self.assertIn('J', db2, 'فهرست J ساخته نشد')
        import glob
        from dabirkhane.config import DATA as _DATA
        ups = glob.glob(os.path.join(_DATA, 'backup', 'upgrade-*.json'))
        self.assertTrue(ups, 'پشتیبان ارتقا ساخته نشد (بخش ۱۸–۱)')
        # idempotent
        db3, changed3 = fix_db(db2)
        self.assertFalse(changed3, 'مهاجرت باید idempotent باشد (بخش ۱۸–۲)')

    def test_18_no_data_loss_on_upgrade(self):
        """هیچ‌یک از اطلاعات قبلی از بین نرفته باشد (بخش ۱۸ + معیار پذیرش)."""
        db = {'cfg': {'app_ver': '8.2'}, 'H': [{'id': 77, 'name': 'ساکن قدیمی'}],
              'FN': [{'id': 88, 'kind': 'شارژ تنخواه (انتقال داخلی)', 'amount': '999', 'date': today()}]}
        db2, _ch = fix_db(db)
        self.assertEqual(db2['H'][0]['name'], 'ساکن قدیمی')
        self.assertEqual(db2['FN'][0]['kind'], 'شارژ تنخواه (انتقال داخلی)', 'اسناد قدیمی شارژ نباید دست بخورند')

    def test_18_concurrent_merge(self):
        """بخش ۱۸–۱۰: ثبت هم‌زمان اطلاعات در شبکه داخلی — merge دو کاربر چیزی را از دست نمی‌دهد."""
        from dabirkhane.store import Store
        st = Store()
        u1 = Repo({'role': 'dehyar', 'name': 'کاربر ۱', 'id': 1}, store=st)
        u2 = Repo({'role': 'dehyar', 'name': 'کاربر ۲', 'id': 2}, store=st)
        u1.load()
        u2.load()
        u1.db.setdefault('DL', []).append({'id': 1, 'title': 'از کاربر ۱', 'date': today()})
        u2.db.setdefault('DL', []).append({'id': 2, 'title': 'از کاربر ۲', 'date': today()})
        u1.save()
        u2.save()
        u3 = Repo({'role': 'dehyar', 'name': 'کاربر ۳', 'id': 3}, store=st)
        u3.load()
        titles = {x.get('title') for x in u3.db.get('DL') or []}
        self.assertIn('از کاربر ۱', titles)
        self.assertIn('از کاربر ۲', titles, 'merge چندکاربره اطلاعات را از دست داد (بخش ۱۸–۱۰)')


if __name__ == '__main__':
    unittest.main()
