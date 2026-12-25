"""پنجره‌ی اصلی: هدر بنر آبی با لوگو، ساعت شمسی و کاربر + نوار کناری سمت راست + نوار وضعیت."""
import os

from .. import backends
from ..domain import sms as SMS
from ..domain.jalali import MONTHS, today, weekday_index, parse
from .council_page import CouncilPage
from .cashbox_page import CashboxPage
from .assets_page import AssetsPage
from .helpers import APP_TITLE, button, fit_dialog
from .icons import icon
from .letters_page import LettersHost
from .login import logout
from .personnel_hub import PersonnelHub
from .permit_page import PermitPage
from .crisis_page import CrisisPage
from .qt import (QApplication, QBrush, QColor, QEvent, QFont, QFrame, QHBoxLayout, QKeySequence, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QPainter,
                 QPixmap, QShortcut, QSizePolicy, QSize, QStackedWidget, QThread, QTimer, QVBoxLayout, QWidget, Qt, Signal)
from .qt import QPoint as _QPoint
from .residents_page import ResidentsPage
from ..domain.schemas import SCHEMAS
from .dashboard_page import DashboardPage
from .module_page import ModulePage
from .reports_page import ReportsPage
from .search_dialog import SearchDialog
from .settings_page import SettingsPage
from .social_page import SocialPage
from .templates_page import TemplatesPage
from .users_page import UsersPage
from .budget_page import BudgetPage

ASSET_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'assets')
BANNER = os.path.join(ASSET_DIR, 'banner.jpg')
LOGO = os.path.join(ASSET_DIR, 'logo.png')
SLOGAN = 'همراه توسعه و آیندگی روستا'
SUBTITLE = 'سامانه جامع مدیریت دهیاری'
WEEKDAYS = ['شنبه', 'یکشنبه', 'دوشنبه', 'سه‌شنبه', 'چهارشنبه', 'پنجشنبه', 'جمعه']
from ..domain.textutil import norm_key
from ..version import APP_VERSION_FA as VERSION  # noqa: E402


def _module(key):
    """کارخانه‌ی صفحه‌ی عمومی برای یک ماژول طرح‌واره‌ای."""
    return lambda ctx: ModulePage(ctx, SCHEMAS[key])


TABS = [('dash', 'داشبورد', DashboardPage, 'shield'),
        ('todo', 'برنامه‌ها', _module('TD'), 'calendar'), ('dailylog', 'اقدامات روزانه', _module('DL'), 'clipboard'),
        ('letters', 'نامه‌ها', LettersHost, 'mail'), ('permit', 'پروانه ساخت', PermitPage, 'home'),
        ('properties', 'بانک املاک', _module('PR'), 'pin'),
        ('residents', 'بانک اهالی و خانوارها', ResidentsPage, 'users'),
        ('social', 'انتشار پیام', SocialPage, 'megaphone'),
        ('complaints', 'درخواست‌ها و شکایات', _module('CP'), 'clipboard'), ('projects', 'پروژه‌های عمرانی', _module('PJ'), 'tool'),
        ('contracts', 'قراردادها', _module('CT'), 'file'), ('finance', 'امور مالی', _module('FN'), 'card'),
        ('clearances', 'مفاصاحساب‌ها', _module('MF'), 'file'), ('budget', 'بودجه', BudgetPage, 'chart'),
        ('services', 'خدمات و کارکرد ماشین‌آلات', _module('SV'), 'tool'),
        ('journal', 'تهیه سند جاری', _module('J'), 'card'),
        ('council', 'شورا', CouncilPage, 'briefcase'), ('plans', 'برنامه‌های سال آتی', _module('PL'), 'calendar'),
        ('cashbox', 'تنخواه‌گردان و اسناد هزینه', CashboxPage, 'wallet'), ('parties', 'طرف‌های حساب', _module('PT'), 'card'),
        ('assets', 'اموال و تأسیسات', AssetsPage, 'archive'), ('orgs', 'بانک دستگاه‌ها', _module('OR'), 'briefcase'),
        ('cultural', 'فرهنگی و اجتماعی', _module('CU'), 'calendar'), ('referrals', 'ارجاعات', _module('WF'), 'refresh'),
        ('personnel', 'پرسنل', PersonnelHub, 'users'),
        ('crisis', 'بحران و آتش‌نشانی', CrisisPage, 'shield'),
        ('reports', 'گزارش‌ها', ReportsPage, 'list'), ('tpl', 'نمونه‌ها', TemplatesPage, 'file'),
        ('set', 'تنظیمات', SettingsPage, 'settings'), ('users', 'کاربران', UsersPage, 'user')]

# گروه‌بندی نوار کناری — نسخه ۸٫۲: پرسنل یکپارچه با سربرگ‌های مجزا (بازخورد ۷) + بخش بحران و آتش‌نشانی (بازخورد ۱۳)
GROUPS = [('کارتابل', ('todo', 'dailylog', 'letters', 'referrals', 'complaints')),
          ('ساخت‌وساز و املاک', ('permit', 'properties', 'residents')),
          ('مالی و عمرانی', ('budget', 'projects', 'contracts', 'finance', 'journal', 'services', 'clearances', 'cashbox', 'parties', 'assets')),
          ('پرسنل', ('personnel',)),
          ('شورا و ارتباطات', ('council', 'plans', 'orgs', 'cultural', 'social')),
          ('ایمنی و بحران', ('crisis',)),
          ('سامانه', ('reports', 'tpl', 'set', 'users'))]


class Ctx:
    """اطلاعات مشترک بین صفحه‌ها."""

    def __init__(self, repo, window):
        self.repo, self.window = repo, window

    def go(self, tab, id_=None):
        self.window.go(tab, id_)


class BannerHeader(QFrame):
    """هدر با پس‌زمینه‌ی تصویر روستا، لوگو، عنوان سازمان، ساعت شمسی و چیپ کاربر."""

    def __init__(self, repo, parent=None):
        super().__init__(parent)
        self.setObjectName('banner')
        self.repo = repo
        self._pix = QPixmap(BANNER) if os.path.exists(BANNER) else QPixmap()
        # ماده ۱۵ اصلاحات ۸٫۰: لوگوی بارگذاری‌شده در تنظیمات جایگزین لوگوی پیش‌فرض هدر می‌شود
        self._logo_pm = QPixmap()
        try:
            from ..domain import brand as _BR
            lp = _BR.logo_path(repo.db)
            if lp:
                pm = QPixmap(lp)
                if not pm.isNull():
                    self._logo_pm = pm
        except Exception:
            pass
        self.setFixedHeight(96)
        root = QHBoxLayout(self)
        root.setContentsMargins(14, 8, 14, 8)
        root.setSpacing(10)
        # سمت راست: لوگو + نام دهیاری
        logo_src = self._logo_pm if not self._logo_pm.isNull() else (QPixmap(LOGO) if os.path.exists(LOGO) else QPixmap())
        if not logo_src.isNull():
            lg = QLabel()
            lp = logo_src.scaled(56, 56, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            lg.setPixmap(lp)
            lg.setFixedWidth(60)
            lg.setAlignment(Qt.AlignmentFlag.AlignCenter)
            root.addWidget(lg)
        box = QVBoxLayout()
        box.setSpacing(0)
        self.header = QLabel()
        self.header.setObjectName('headerTitle')
        self.subtitle = QLabel(SUBTITLE + ' — ' + SLOGAN)
        self.subtitle.setObjectName('headerSub')
        box.addWidget(self.header)
        box.addWidget(self.subtitle)
        root.addLayout(box)
        root.addStretch(1)
        # وسط: ساعت شمسی
        self.clock = QLabel()
        self.clock.setObjectName('headerClock')
        root.addWidget(self.clock)
        root.addStretch(1)
        # سمت چپ: چیپ کاربر
        self.user_chip = QLabel()
        self.user_chip.setObjectName('userChip')
        root.addWidget(self.user_chip)
        self.set_user(repo.user)
        self._tick()

    def set_user(self, user):
        role = {'dehyar': 'مدیر سیستم', 'clerk': 'کاربر دهیاری', 'council': 'عضو شورا'}.get(user.get('role'), '')
        self.user_chip.setText('%s  ·  %s' % (user.get('name') or '', role))

    def _tick(self):
        from datetime import datetime
        from ..domain.textutil import fa
        t = today()
        y, m, d = parse(t) or (0, 1, 1)
        wd = WEEKDAYS[weekday_index(int(y), int(m), int(d))] if y else ''
        hhmm = fa(datetime.now().strftime('%H:%M'))
        self.clock.setText('%s %s %s %s  |  ساعت %s' % (wd, fa(d), MONTHS[m - 1] if 1 <= m <= 12 else '', fa(y), hhmm))

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        # لایه‌ی آبی نیمه‌شفاف روی تصویر برای خوانایی متن
        p.fillRect(0, 0, self.width(), self.height(), QColor(18, 54, 94, 170) if not self._pix.isNull() else QColor('#12365e'))
        if not self._pix.isNull():
            # پوشاندن کل هدر با تصویر (cover)
            pm = self._pix
            scale = max(self.width() / pm.width(), self.height() / pm.height())
            tw, th = int(pm.width() * scale) + 1, int(pm.height() * scale) + 1
            x, y = (self.width() - tw) // 2, (self.height() - th) // 2
            p.drawPixmap(x, y, tw, th, pm)
            p.fillRect(0, 0, self.width(), self.height(), QColor(18, 54, 94, 170))
        p.end()
        super().paintEvent(ev)


class _MsgList(QListWidget):
    """فهرست پیام‌ها — نسخه ۸٫۵ (بازخورد ۹): به‌جای پنجره‌ی مستقل Popup که گِرِب موس/کیبورد می‌گرفت
    و تا تعویض فوکوس ویندوز کنترل برنامه برنمی‌گشت، اکنون ویجتِ فرزندِ پنجره‌ی اصلی است؛ هیچ گِرِبی
    وجود ندارد و بسته‌شدن با کلیک بیرون با eventFilter سطح برنامه انجام می‌شود (SysMsgBar)."""

    def __init__(self, owner, parent=None):
        super().__init__(parent)          # فرزند پنجره‌ی اصلی — نه پنجره‌ی مستقل
        self._owner = owner
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setVisible(False)
        self.setStyleSheet('QListWidget{background:#fffdf4;border:1px solid #e6d9a8;border-radius:6px;}'
                           'QListWidget::item{padding:6px 8px;}QListWidget::item:selected{background:#f3e9c8;}')
        self.itemDoubleClicked.connect(self._go)

    def hideEvent(self, ev):
        try:
            self._owner.list_hidden()
        except Exception:
            pass
        super().hideEvent(ev)

    def _go(self, item):
        tab, rid = item.data(Qt.ItemDataRole.UserRole)
        self.hide()
        if tab and self._owner.go_cb:
            self._owner.go_cb(tab, rid)


class SysMsgBar(QFrame):
    """نوار «پیام‌های سیستمی» بالای برنامه: هشدارها، یادآوری‌ها و سررسید مطالبات (یک روز قبل،
    همان روز و هر روز تا تغییر وضعیت). بخش ۲ سند الزامات + بازخوردهای ۹/۱۰/۱۱ نسخه ۸٫۵:
    باز و بسته‌شدن این نوار نباید اندازه/چیدمان پنجره اصلی را تغییر دهد، کنترل برنامه را از بین نبرد
    و فهرست پیام‌ها فقط داخل محدوده‌ی خود پنجره باز می‌شود."""

    def __init__(self, repo, go_cb, parent=None):
        super().__init__(parent)
        self.repo, self.go_cb = repo, go_cb
        self.setObjectName('sysbar')
        self.setStyleSheet('QFrame#sysbar{background:#fff8e1;border-bottom:1px solid #e6d9a8;}'
                           'QFrame#sysbar QLabel{color:#6b5b1e;font-size:9.5pt;border:0;background:transparent;}')
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        root = QVBoxLayout(self)
        root.setContentsMargins(10, 3, 10, 3)
        root.setSpacing(3)
        head = QHBoxLayout()
        head.setSpacing(8)
        self.arrow = QLabel('▸')
        t = QLabel('پیام‌های سیستمی (یادآوری‌ها، هشدارها و سررسید مطالبات)')
        t.setCursor(Qt.CursorShape.PointingHandCursor)
        self.count = QLabel('')
        self.count.setStyleSheet('font-weight:bold;')
        # بازخورد ۱۰: عرض متن این دو برچسب نباید حداقل‌عرض پنجره را بالا ببرد (منبع تغییر عرض پنجره)
        t.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.count.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.count.setMinimumWidth(0)
        head.addWidget(self.arrow)
        head.addWidget(t)
        head.addWidget(self.count)
        head.addStretch(1)
        root.addLayout(head)
        # فهرست پیام‌ها: ویجت فرزند پنجره اصلی — بازشدنش هیچ چیز را جابه‌جا نمی‌کند و گِرِبی ندارد
        self.list = _MsgList(self, parent=self.window())
        for w in (self, self.arrow, t, self.count):
            w.mousePressEvent = lambda ev: self._toggle()
        QApplication.instance().installEventFilter(self)   # کلیک بیرون = جمع شدن فهرست
        self.refresh()

    # ---- بازخورد ۹: کلیک بیرون از فهرست/نوار، فهرست را جمع می‌کند (بدون گِرِب مودال)
    def eventFilter(self, obj, ev):
        try:
            if self.list.isVisible() and ev.type() == QEvent.Type.MouseButtonPress:
                w = obj if isinstance(obj, QWidget) else None
                inside = (w is not None and (w is self.list or self.list.isAncestorOf(w)
                                             or w is self or self.isAncestorOf(w)))
                if not inside:
                    self.list.hide()
        except Exception:
            pass
        return False

    def list_hidden(self):
        """با بسته شدن فهرست (کلیک بیرون، دوبار کلیک روی پیام یا کلیک روی نوار) فلش بازنشانی می‌شود."""
        self.arrow.setText('▸')

    def _toggle(self):
        if self.list.isVisible():
            self.list.hide()
            return
        win = self.window()
        pos = self.mapTo(win, _QPoint(0, self.height()))
        if self.list.parent() is not win:
            self.list.setParent(win)
        h = max(160, min(320, int(win.height() * 0.35)))
        self.list.setGeometry(0, pos.y(), win.width(), h)     # فقط داخل عرض پنجره — بدون تغییر اندازه پنجره
        self.list.show()
        self.list.raise_()
        self.arrow.setText('▾')

    def _go(self, item):
        tab, rid = item.data(Qt.ItemDataRole.UserRole)
        self.list.hide()
        if tab:
            self.go_cb(tab, rid)

    def refresh(self):
        from ..domain import records as RC
        from ..domain.textutil import fa
        try:
            items = RC.alerts(self.repo.db)
        except Exception:
            items = []
        self.count.setText('%s پیام' % fa(len(items)) if items else 'پیام جدیدی نیست')
        # تازه‌سازی فهرست در حالی که باز است نکنیم (بستن/بازکردن وسط کار)
        if self.list.isVisible():
            return
        self.list.clear()
        for a in items[:10]:
            it = QListWidgetItem(('⛔ ' if a['level'] == 'danger' else '⚠ ' if a['level'] == 'warn' else 'ℹ ') + a['text'])
            it.setData(Qt.ItemDataRole.UserRole, (a.get('tab') or '', a.get('id')))
            self.list.addItem(it)


class _GistWorker(QThread):
    """بررسی یادآور ابری در نخ جدا (ماده ۱۳ اصلاحات ۸٫۰) تا رابط هرگز هنگ نکند؛
    اگر دسترسی به گیت‌هاب نبود فقط «ارتباط برقرار نیست» بالای برنامه نوشته می‌شود."""
    done = Signal(bool, int, str)     # (آنلاین؟، تعداد برنامه‌ی تازه، پیام خطا)

    def __init__(self, db, parent=None):
        super().__init__(parent)
        self._db = db

    def run(self):
        try:
            from ..domain import gist as GS
            g = GS.cfg_gist(self._db)
            if not (g['gist_id'] and g['token'] and g['auto']):
                self.done.emit(True, 0, 'off')
                return
            n, err = GS.sync(self._db)
            self.done.emit(not err, n, err or '')
        except Exception as e:  # noqa: BLE001
            self.done.emit(False, 0, str(e)[:120])


class MainWindow(QMainWindow):
    def __init__(self, repo):
        super().__init__()
        self.repo = repo
        self.logout_requested = False
        self._programmatic = False
        fit_dialog(self, 1240, 800)
        # بازخوردهای ۱۰ و ۱۱ (نسخه ۸٫۵): حداقل‌اندازه‌ی صریحِ پنجره، جلوی رشد مداوم عرض/ارتفاع پنجره توسط
        # چیدمان صفحه‌ها را می‌گیرد (تغییر صفحه یا باز و بسته شدن نوار پیام‌ها دیگر اندازه پنجره را تغییر نمی‌دهد؛
        # محتوای پشت‌آمده داخل خود صفحه اسکرول می‌شود). QLayout حداقل‌اندازه‌ی صریح را بازنویسی نمی‌کند.
        self.setMinimumSize(QSize(1000, 620))
        central = QWidget()
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ---- هدر بنر: لوگو، عنوان، ساعت، کاربر + دکمه‌های سریع
        bar = BannerHeader(repo)
        self.header = bar.header
        self.page_label = QLabel()
        self.page_label.setObjectName('headerPage')
        bar.layout().addWidget(self.page_label)
        self.dash_btn = button('داشبورد', 'secondary', lambda: self.go('dash'), 'shield')
        self.dash_btn.setObjectName('dashBtn')
        self.dash_btn.setToolTip('رفتن سریع به داشبورد (Ctrl+D)')
        bar.layout().addWidget(self.dash_btn)
        self.search_btn = button('جستجو (Ctrl+K)', 'secondary', self.open_search, 'search')
        bar.layout().addWidget(self.search_btn)
        bar.layout().addWidget(button('خروج', 'secondary', self.request_logout, 'logout'))
        outer.addWidget(bar)

        # ---- نوار پیام‌های سیستمی (هشدارها، یادآوری‌ها، سررسید اقساط) — جمع‌شدنی
        self.sysbar = SysMsgBar(repo, self.go)
        if repo.user['role'] != 'council':
            outer.addWidget(self.sysbar)

        # ---- وضعیت یادآور ابری: فقط هنگام قطع ارتباط دیده می‌شود (ماده ۱۳ اصلاحات ۸٫۰)
        self.cloud_chip = QLabel('⛔ ارتباط با یادآور ابری (گیت‌هاب) برقرار نیست — برنامه بدون اختلال کار می‌کند؛ بعداً دوباره تلاش می‌شود.')
        self.cloud_chip.setObjectName('sysbar')
        self.cloud_chip.setStyleSheet('QLabel{background:#fdecea;color:#b3341f;border-bottom:1px solid #f2c4bd;padding:4px 10px;font-size:9.5pt;}')
        self.cloud_chip.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)   # بازخورد ۱۰: عرض متن حداقل پنجره را بالا نبرد
        self.cloud_chip.setVisible(False)
        outer.addWidget(self.cloud_chip)

        # ---- بدنه: نوار کناری راست + صفحه‌ها (چیدمان راست‌به‌چپ؛ اولین ویجت سمت راست است)
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        side = QFrame()
        side.setObjectName('sidebar')
        side.setFixedWidth(238)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 6, 0, 6)
        # ماده ۲۶ اصلاحات ۷٫۸: جستجوی کوچک بخش‌ها زیر داشبورد — اسکرول مداوم نوار کنار حذف می‌شود
        self.nav_search = QLineEdit()
        self.nav_search.setPlaceholderText('جستجوی بخش‌ها… (Ctrl+F)')
        self.nav_search.setClearButtonEnabled(True)
        self.nav_search.textChanged.connect(self._filter_nav)
        wrap = QWidget()
        wl = QHBoxLayout(wrap)
        wl.setContentsMargins(8, 2, 8, 2)
        wl.addWidget(self.nav_search)
        sl.addWidget(wrap)
        self.nav = QListWidget()
        self.nav.setObjectName('nav')
        self.nav.setIconSize(QSize(20, 20))
        self.nav.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.nav.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        sl.addWidget(self.nav)
        body.addWidget(side)
        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)
        wrap = QWidget()
        wrap.setLayout(body)
        outer.addWidget(wrap, 1)
        self.setCentralWidget(central)
        self.statusBar().showMessage('%s  ·  %s' % (APP_TITLE, VERSION))
        self.status_bar_date = QLabel()
        self.statusBar().addPermanentWidget(self.status_bar_date)
        self._update_status_date()

        ctx = Ctx(repo, self)
        self.pages, self.index, self._row_of, self._key_at = {}, {}, {}, {}
        factories = {k: (label, cls, ic) for k, label, cls, ic in TABS}
        order = ['dash'] + [k for _, keys in GROUPS for k in keys]
        for key in order:
            if key not in factories or not repo.allowed(key):
                continue
            label, cls, ic = factories[key]
            page = cls(ctx)
            self.pages[key] = page
            self.index[key] = self.stack.addWidget(page)
        # نسخه ۸٫۲ (بازخورد ۱۶): گروه‌های نوار کنار با کلیک روی سرگروه جمع/باز می‌شوند
        self._nav_groups = []          # (ردیف سرگروه، ردیف‌های فرزند، عنوان)
        self._collapsed = set()
        dash_children = []
        for gtitle, keys in [('', ('dash',))] + GROUPS:
            keys = [k for k in keys if k in self.pages]
            if not keys:
                continue
            g_children = dash_children if not gtitle else []
            if gtitle:
                head = QListWidgetItem('▾ ' + gtitle)
                head.setFlags(Qt.ItemFlag.NoItemFlags)   # عنوان گروه: غیرقابل انتخاب
                self.nav.addItem(head)
                self._nav_groups.append((self.nav.count() - 1, g_children, gtitle))
            for k in keys:
                label, _, ic = factories[k]
                it = QListWidgetItem(label)
                icn = icon(ic, '#d7e6f7')
                if icn is not None:
                    it.setIcon(icn)
                it.setData(Qt.ItemDataRole.UserRole, k)
                self.nav.addItem(it)
                g_children.append(self.nav.count() - 1)
                self._row_of[k] = self.nav.count() - 1
                self._key_at[self.nav.count() - 1] = k
        self._dash_rows = dash_children
        self.nav.itemClicked.connect(self._nav_clicked)
        self.nav.currentRowChanged.connect(self._row_changed)
        self._daily_row = self._row_of.get('dailylog')
        self._pulse_on = False
        self._pulse_timer = QTimer(self)
        self._pulse_timer.timeout.connect(self._pulse_tick)
        self._pulse_timer.start(900)
        self.refresh_daily_badge()
        self._nav_search_shortcut = QShortcut(QKeySequence('Ctrl+F'), self)
        self._nav_search_shortcut.activated.connect(self._focus_nav_search)

        if 'dash' not in self.pages:
            self.dash_btn.hide()
        if repo.user['role'] == 'council':
            self.search_btn.hide()
        else:
            self._shortcut = QShortcut(QKeySequence('Ctrl+K'), self)
            self._shortcut.activated.connect(self.open_search)
        self._dash_shortcut = QShortcut(QKeySequence('Ctrl+D'), self)
        self._dash_shortcut.activated.connect(lambda: self.go('dash'))
        self.update_title()
        # ساعت هدر هر ۳۰ ثانیه به‌روز می‌شود
        self._clock_timer = QTimer(self)
        self._clock_timer.timeout.connect(bar._tick)
        self._clock_timer.start(30000)
        # پیام‌های سیستمی هر ۶۰ ثانیه تازه می‌شوند (سررسید اقساط، هشدارها)
        self._sys_timer = QTimer(self)
        self._sys_timer.timeout.connect(self._sys_tick)
        self._sys_timer.start(60000)
        # حالت تک‌کاربره (بدون سرور): ارسال خودکار پیامک‌ها را همین برنامه انجام می‌دهد؛ در حالت شبکه‌ای، سرور
        self._sms_timer = None
        if backends.current().kind == 'local' and repo.user['role'] == 'dehyar':
            self._sms_timer = QTimer(self)
            self._sms_timer.timeout.connect(self._sms_tick)
            self._sms_timer.start(60000)
            QTimer.singleShot(5000, self._sms_tick)
        # یادآور ابری (ماده ۲۵ اصلاحات ۷٫۸ + ماده ۱۳ اصلاحات ۸٫۰): بررسی خودکار هر ۱۰ دقیقه
        # در نخ جدا؛ اگر گیت‌هاب در دسترس نبود هیچ خللی ایجاد نمی‌شود و فقط بالای برنامه
        # «ارتباط برقرار نیست» نوشته می‌شود.
        if backends.current().kind == 'local' and repo.user['role'] == 'dehyar':
            self._gist_timer = QTimer(self)
            self._gist_timer.timeout.connect(self._gist_tick)
            self._gist_timer.start(600000)
            QTimer.singleShot(9000, self._gist_tick)
        first = 'council' if repo.user['role'] == 'council' else 'dash'
        if first not in self.pages:
            first = next(iter(self.pages), None)
        if first:
            self._select(first)

    # ---------------------------------------------------------------- هدر
    def _focus_nav_search(self):
        if not self.nav_search.isHidden():
            self.nav_search.setFocus()
            self.nav_search.selectAll()

    def _nav_clicked(self, item):
        """کلیک روی سرگروه = جمع/باز کردن عناوین همان گروه (بازخورد ۱۶)."""
        if self.nav_search.text().strip():
            return
        if item.data(Qt.ItemDataRole.UserRole) is not None:
            return
        for g_row, children, gtitle in self._nav_groups:
            if self.nav.item(g_row) is item:
                self._toggle_group(g_row, children, gtitle)
                return

    def _toggle_group(self, g_row, children, gtitle):
        if g_row in self._collapsed:
            self._collapsed.discard(g_row)
        else:
            self._collapsed.add(g_row)
        self.nav.item(g_row).setText(('▸ ' if g_row in self._collapsed else '▾ ') + gtitle)
        for r in children:
            self.nav.setRowHidden(r, g_row in self._collapsed)

    def _filter_nav(self, text):
        """فیلتر زنده‌ی گزینه‌های نوار کنار (ماده ۲۶): عنوان گروه فقط وقتی می‌ماند که یکی از فرزندانش منطبق باشد.
        Enter = رفتن به اولین بخش منطبق. بدون جستجو، وضعیت جمع‌شده‌ی گروه‌ها اعمال می‌شود (بازخورد ۱۶)."""
        q = norm_key(text or '')
        first_match = None
        if q:
            for g_row, children, _t in self._nav_groups:
                any_vis = False
                for r in children:
                    it = self.nav.item(r)
                    match = q in norm_key(it.text())
                    self.nav.setRowHidden(r, not match)
                    if match:
                        any_vis = True
                        if first_match is None:
                            first_match = r
                self.nav.setRowHidden(g_row, not any_vis)
        else:
            for g_row, children, gtitle in self._nav_groups:
                collapsed = g_row in self._collapsed
                self.nav.item(g_row).setText(('▸ ' if collapsed else '▾ ') + gtitle)
                for r in children:
                    self.nav.setRowHidden(r, collapsed)
                self.nav.setRowHidden(g_row, False)
        for r in self._dash_rows:
            it = self.nav.item(r)
            match = (not q) or q in norm_key(it.text())
            self.nav.setRowHidden(r, not match)
            if match and first_match is None:
                first_match = r
        self._nav_first_match = first_match

    def keyPressEvent(self, e):
        # Enter در کادر جستجوی نوار کنار = پرش به اولین بخش منطبق
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.nav_search.hasFocus() and getattr(self, '_nav_first_match', None) is not None:
            self.nav.setCurrentRow(self._nav_first_match)
            self.nav_search.clear()
            self.nav.setFocus()
            return
        super().keyPressEvent(e)

    def _pulse_tick(self):
        """ماده ۱۲ اصلاحات ۷٫۸: تا وقتی اقدامی برای امروز ثبت نشده، کارت اقدامات روزانه و
        گزینه‌ی نوار کنار حالت ضربان‌دار (چشمک ملایم رنگ) دارند."""
        missing = self._daily_missing()
        if missing:
            self._pulse_on = not self._pulse_on
        elif self._pulse_on:
            self._pulse_on = False
        self.refresh_daily_badge()
        page = self.pages.get('dash')
        if page is not None and hasattr(page, 'pulse_daily'):
            page.pulse_daily(missing and self._pulse_on)

    def _daily_missing(self):
        try:
            return not sum(1 for x in self.repo.db.get('DL') or [] if str(x.get('date') or '') == today())
        except Exception:
            return False

    def _gist_tick(self):
        """یادآور ابری (ماده ۱۳ اصلاحات ۸٫۰): هر ۱۰ دقیقه در نخِ جدا بررسی می‌شود تا رابط بیوقفه بماند؛
        نتیجه با سیگنال به رابط می‌آید و خطا فقط به شکل نوار «ارتباط برقرار نیست» بالای برنامه دیده می‌شود."""
        if getattr(self, '_gist_running', False):
            return
        self._gist_running = True
        self._gist_worker = _GistWorker(self.repo.db, self)
        self._gist_worker.done.connect(self._gist_done)
        self._gist_worker.finished.connect(lambda: setattr(self, '_gist_running', False))
        self._gist_worker.start()

    def _gist_done(self, online, n, err):
        self.cloud_chip.setVisible(not online)
        if n:
            try:
                self.repo.save()
                if hasattr(self, 'sysbar'):
                    self.sysbar.refresh()
            except Exception:
                pass

    def refresh_daily_badge(self):
        """نشان «اقدام نشده» کنار گزینه‌ی اقدامات روزانه در نوار کنار (ماده ۱۱):
        هر روز وقتی برنامه باز می‌شود، تا وقتی حداقل یک اقدام امروز ثبت نشده، علامت می‌خورد."""
        row = self._row_of.get('dailylog')
        if row is None:
            return
        it = self.nav.item(row)
        if it is None:
            return
        try:
            n_today = sum(1 for x in self.repo.db.get('DL') or [] if str(x.get('date') or '') == today())
        except Exception:
            n_today = 1
        label = next((lb for k, lb, _, _ in TABS if k == 'dailylog'), 'اقدامات روزانه')
        if not n_today:
            it.setText(label + '  ● ثبت نشده')
            # ضربان: رنگ متناوب روشن/ملایم (ماده ۱۲)
            it.setForeground(QBrush(QColor('#e8503a' if self._pulse_on else '#ff9d7a')))
        else:
            it.setText(label)
            it.setForeground(QBrush(QColor('#d7e6f7')))

    def _update_status_date(self):
        y, m, d = parse(today()) or (0, 1, 1)
        from ..domain.textutil import fa
        self.status_bar_date.setText('%s %s %s %s' % (WEEKDAYS[weekday_index(int(y), int(m), int(d))] if y else '',
                                                      fa(d), MONTHS[m - 1] if 1 <= m <= 12 else '', fa(y)))

    def update_title(self):
        org = self.repo.cfg.get('org', '')
        text = org if org else APP_TITLE
        self.header.setText(text)
        self.setWindowTitle(text + ' — ' + SUBTITLE)

    # ---------------------------------------------------------------- ناوبری
    def current_key(self):
        i = self.stack.currentIndex()
        return next((k for k, ix in self.index.items() if ix == i), None)

    def _select(self, key):
        """انتخاب صفحه (و تازه‌سازی آن) از طریق نوار کناری."""
        row = self._row_of.get(key)
        if row is None:
            return
        if self.nav.currentRow() == row:
            self._show(key)
        else:
            self.nav.setCurrentRow(row)     # سیگنال، _row_changed را صدا می‌زند

    def _row_changed(self, row):
        key = self._key_at.get(row)
        if key:
            self._flush_current()
            self._show(key)

    def _flush_current(self):
        """ماده ۱۹: بخش‌هایی که ذخیره‌ی خودکار دارند (مثل بودجه) هنگام ترک صفحه ذخیره می‌شوند."""
        try:
            cur = self.stack.currentWidget()
            if cur is not None and hasattr(cur, 'flush_save'):
                cur.flush_save()
        except Exception:
            pass

    def changeEvent(self, e):
        super().changeEvent(e)
        # ماده ۱۸: با تغییر اندازه/حالت پنجره، چیدمان صفحه‌ی فعلی یک‌بار تثبیت می‌شود تا دکمه‌های زیر صفحه گم نشوند
        if e.type() in (QEvent.Type.WindowStateChange, QEvent.Type.Resize):
            if e.type() == QEvent.Type.WindowStateChange and (self.windowState() & Qt.WindowState.WindowMaximized):
                QTimer.singleShot(0, self._fit_maximized)   # بازخورد ۱۱
            QTimer.singleShot(0, self._settle_layout)

    def _fit_maximized(self):
        """بازخورد ۱۱: اگر به هر دلیل پنجره‌ی ماکزیمایز از کادر مانیتور بیرون زده باشد
        (مثلاً میراث حداقل‌اندازه‌ی بزرگ‌تر از پیش)، یک‌بار به داخل کادر برمی‌گردد."""
        try:
            scr = self.screen()
            if scr is None:
                return
            avail = scr.availableGeometry()
            if self.width() > avail.width() or self.height() > avail.height():
                if getattr(self, '_refitting', False):
                    return
                self._refitting = True
                try:
                    self.showNormal()
                    self.setGeometry(0, 0, min(self.width(), avail.width()), min(self.height(), avail.height()))
                    self.showMaximized()
                finally:
                    self._refitting = False
        except Exception:
            pass

    def _settle_layout(self):
        try:
            self.stack.updateGeometry()
            w = self.stack.currentWidget()
            if w is not None:
                w.updateGeometry()
        except Exception:
            pass

    def _show(self, key):
        self.stack.setCurrentIndex(self.index[key])
        label = next((lb for k, lb, _, _ in TABS if k == key), '')
        self.page_label.setText('· ' + label if key != 'dash' else '')
        page = self.pages[key]
        self.repo.pull()
        self.refresh_daily_badge()
        if hasattr(self, 'sysbar'):
            self.sysbar.refresh()
        if key == 'letters' and not self._programmatic:
            page.show_list()       # با کلیک روی نوار کناری، همیشه فهرست نامه‌ها نمایش داده می‌شود
            return
        page.refresh()

    def go(self, tab, id_=None):
        open_form = tab == 'new'
        if open_form:
            tab = 'letters'
        if tab == 'households':          # سازگاری با کلیدهای قدیمی: خانوارها داخل بانک اهالی است
            tab = 'residents'
        # نسخه ۸٫۲: حضور و غیاب و حقوق داخل هاب پرسنل هستند (بازخورد ۷)
        if tab in ('attendance', 'payroll', 'leaves') and 'personnel' in self.pages and tab not in self.pages:
            hub = self.pages['personnel']
            self._programmatic = True
            try:
                self._select('personnel')
            finally:
                self._programmatic = False
            if hasattr(hub, 'select_sub'):
                hub.select_sub(tab)
            if id_ is not None and hasattr(hub, 'open_record'):
                hub.open_record(id_)
            return
        if tab not in self.pages:
            return
        self._programmatic = True
        try:
            self._select(tab)
        finally:
            self._programmatic = False
        if tab == 'letters':
            host = self.pages['letters']
            if open_form or id_ is not None:
                host.show_form(id_)
            else:
                host.show_list()
            return
        # باز کردن مستقیم رکورد (از جستجوی سراسری یا هشدارهای داشبورد)
        if id_ is not None:
            page = self.pages[tab]
            if hasattr(page, 'open_record'):
                page.open_record(id_)

    def _sys_tick(self):
        try:
            self.repo.pull()
            if hasattr(self, 'sysbar'):
                self.sysbar.refresh()
        except Exception as e:  # noqa: BLE001
            print('sysbar tick error:', e)

    def _sms_tick(self):
        from datetime import datetime
        try:
            repo = self.repo
            repo.pull()
            if not SMS.conf(repo.db)['enabled']:
                return
            good, bad = SMS.run_due(repo.db, today(), datetime.now().strftime('%H:%M'))
            if good or bad:
                repo.save()
        except Exception as e:  # noqa: BLE001 - خطای شبکه نباید برنامه را مختل کند
            print('SMS tick error:', e)

    def open_search(self):
        SearchDialog(Ctx(self.repo, self), self).exec()

    def request_logout(self):
        self.logout_requested = True
        self.close()
