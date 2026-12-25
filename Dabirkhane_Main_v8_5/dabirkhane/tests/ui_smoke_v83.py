"""دودآزمون واقعی رابط (PySide6 offscreen): همه‌ی پنجره‌ها و فرم‌های تازه بدون خطا ساخته می‌شوند."""
import os, sys, tempfile
os.environ['DABIR_DATA'] = tempfile.mkdtemp()
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])

from dabirkhane.config import ensure_dirs
ensure_dirs()
from dabirkhane.domain.jalali import today
from dabirkhane.domain.repository import Repo
from dabirkhane.domain.schemas import SCHEMAS
from dabirkhane.state import store
from dabirkhane import version
print('version:', version.APP_VERSION)

repo = Repo({'name': 'دهیار تست', 'role': 'dehyar', 'perms': None}, store=store)
repo.load()

# ---- MainWindow کامل
from dabirkhane.ui.main_window import MainWindow
from dabirkhane.ui.helpers import fit_dialog
w = MainWindow(repo)
fit_dialog(w, 1240, 800)
print('MainWindow OK, tabs:', len(w.pages))

# ---- همه‌ی صفحه‌ها refresh می‌شوند
for key, page in w.pages.items():
    try:
        page.refresh()
    except Exception as e:
        print('REFRESH FAIL', key, type(e).__name__, e)
        raise
print('all pages refreshed OK')

# ---- فرم‌های تازه: اقدام جدید (DL) / ارجاع جدید (WF) / سند مالی (FN) / سند جاری (J) / طرف حساب (PT) / برنامه سال آتی (PL)
from dabirkhane.ui.module_page import RecordDialog

class Ctx:
    def __init__(self, repo, window):
        self.repo, self.window = repo, window

ctx = Ctx(repo, w)
for key in ('DL', 'WF', 'FN', 'J', 'PT', 'PL'):
    d = RecordDialog(ctx, SCHEMAS[key], None, None)
    d.deleteLater()
    print('form OK:', key)

# ---- ویرایش فرم‌های موجود (بدون رکورد قبلی)
from dabirkhane.ui.council_page import SessionDialog, RequestDialog
sd = SessionDialog(repo, None, None)   # قبلاً همان‌جا FlowGrid crash می‌کرد
sd.deleteLater()
print('SessionDialog OK')

# ---- تنخواه / بودجه / معابر
from dabirkhane.ui.cashbox_page import TxDialog
t = TxDialog(None)
t.deleteLater()
print('TxDialog OK')

from dabirkhane.ui.geo_dialog import GeoBankDialog
g = GeoBankDialog(ctx, None)
g.fill()
print('GeoBankDialog OK — ریشه items:', g.al_list.count())

from dabirkhane.ui.budget_item_dialog import BudgetItemDialog
bi = BudgetItemDialog(repo.db, None, None)
bi.deleteLater()
print('BudgetItemDialog OK')

from dabirkhane.ui.personnel_hub import AttendanceTab
at = AttendanceTab(ctx)
at.load_day()
print('AttendanceTab OK')

from dabirkhane.ui.social_page import SocialPage
sp = SocialPage(ctx)
print('SocialPage OK (slim)')

from dabirkhane.ui.crisis_page import CrisisPage
cp = CrisisPage(ctx)
print('CrisisPage OK')

from dabirkhane.ui.templates_page import TemplatesPage
tp = TemplatesPage(ctx)
print('TemplatesPage OK')

# ---- پرونده‌محور و مرحله‌ای (بخش ۴): باز شدن ویرایشگر + جابه‌جایی بین همه‌ی مراحل
from dabirkhane.ui.permit_editor import PermitEditor, PERMIT_STAGES
ed = PermitEditor(ctx, lambda: None)
ed.load(None)
for k, _l, _ic, _d in PERMIT_STAGES:
    ed._show_stage(k)
print('PermitEditor OK — مراحل:', len(PERMIT_STAGES), '| آخرین مرحله:', ed.stage_key)

# ---- گزارش تنخواه و گزارش حضور
from dabirkhane.ui.cashbox_page import TurnoverReportDialog
tr = TurnoverReportDialog(ctx)
tr.refresh()
print('TurnoverReportDialog OK')

from dabirkhane.ui.personnel_hub import AttendanceReportDialog
ar = AttendanceReportDialog(ctx)
ar.refresh()
print('AttendanceReportDialog OK')

# ---- بخش ۸: تطبیق دقیق کد = انتخاب خودکار + فیلتر نوع (رفتار واقعی کادر)
from dabirkhane.ui.budget_picker import BudgetPicker
from dabirkhane.domain import budget as BG
code = BG.personnel_code(repo.db)
bp = BudgetPicker(repo.db, kind='هزینه')
bp.setText(str(code))
resolved = bp.resolve()
assert resolved == BG.label(BG.by_code(repo.db, code)), 'auto-select by full code failed'
inc = next(x for x in BG.items(repo.db) if x.get('kind') == BG.INCOME and BG.is_leaf(repo.db, x))
bp2 = BudgetPicker(repo.db, kind='هزینه')
bp2.setText(str(inc.get('code')))
assert bp2.resolve() == str(inc.get('code')).strip(), 'hard kind filter violated (بخش ۸)'
print('BudgetPicker auto-select + kind filter OK')

# ---- بخش ۳: RefLinkCombo وابسته به نوع مرجع با شناسه یکتا
from dabirkhane.ui.module_page import RefLinkCombo
repo.db.setdefault('DL', []).append({'id': 9001, 'title': 'اقدام آزمایشی', 'date': today()})
rl = RefLinkCombo(repo.db, on_pick=lambda t: None)
rl.set_kind('اقدام')
rl.set_id(9001)
assert rl.current_id() == '9001', 'referral link by unique id failed'
rl.set_kind('سایر')
assert not rl.combo.isEnabled(), 'ref_kind dependency failed'
print('RefLinkCombo OK')

# ---- بخش ۷: پنجره مستقل سرفصل — کد تکراری رد می‌شود
from dabirkhane.ui.budget_item_dialog import BudgetItemDialog
rec = BG.by_code(repo.db, code)
bid = BudgetItemDialog(repo.db, rec)
bid.code.setText(str(code))
bid.title_e.setText(str(rec.get('title') or 'x'))
assert bid.record(rec)['code'] == str(code), 'BudgetItemDialog record failed'
print('BudgetItemDialog OK')

print('ALL UI SMOKE OK')
