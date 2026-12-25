"""داشبورد مطابق تصاویر هدف: کارت‌های آماری پاستلی، نمودار میله‌ای درآمد/هزینه، دونات وضعیت پروژه‌ها،
پنل اطلاعیه‌ها و هشدارها، برنامه‌های امروز و میانبرهای ثبت سریع."""
from ..domain import chartdata as CD
from ..domain import records as RC
from ..domain import todo as TODO
from ..domain.dbmodel import find
from ..domain.jalali import parse, today
from ..domain.schemas import SCHEMAS
from ..domain.textutil import fa
from .charts import ChartCard
from .helpers import button, hint, warn
from .qt import (QAbstractItemView, QBrush, QColor, QFrame, QGridLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                 QScrollArea, QVBoxLayout, QWidget, Qt)
from .icons import icon
from .theme import KPI_COLORS
from .widgets import SectionBox

KPI_CARDS = [
    ('balance', 'موجودی حساب‌ها', 'wallet', 'finance', 'ریال (درآمد − هزینه)', 'money'),
    ('month_income', 'درآمد ماه جاری', 'chart', 'finance', 'ریال', 'money'),
    ('month_expense', 'هزینه ماه جاری', 'expense', 'finance', 'ریال', 'money'),
    ('daily_today', 'اقدامات روزانه', 'clipboard', 'dailylog', 'مورد ثبت‌شده امروز', 'int'),
    ('active_projects', 'پروژه‌های فعال', 'tool', 'projects', 'مورد', 'int'),
    ('open_requests', 'درخواست‌های مردمی', 'users', 'complaints', 'مورد باز', 'int'),
    ('residents', 'اهالی ثبت‌شده', 'users', 'residents', 'نفر', 'int'),
    ('households', 'خانوارها', 'home', 'households', 'خانوار', 'int'),
    ('permits', 'پرونده‌های پروانه', 'home', 'permit', 'پرونده', 'int'),
    ('letters', 'نامه‌ها', 'mail', 'letters', 'نامه', 'int'),
    ('active_contracts', 'قراردادهای فعال', 'file', 'contracts', 'قرارداد', 'int'),
    ('present_today', 'حاضران امروز', 'clipboard', 'personnel', 'نفر حاضر (حضور و غیاب)', 'int'),
]
KPI_COLS = 6          # بازخورد ۱۵: کارت‌ها در ۶ ستون × ۲ ردیف، کوچک و مینیمال
LEVEL_BG = {'danger': '#fdeaea', 'warn': '#fdf1df', 'info': '#e3effc'}


def money_txt(v):
    """مبلغ با جداکننده‌ی هزارگان فارسی."""
    try:
        return fa('{:,}'.format(int(round(float(v or 0)))).replace(',', '٬'))
    except Exception:
        return fa(0)


def _kpi_card(bg, fg, title, value, unit, icon_name, on_click=None, warn_badge=False):
    """کارت آماری مینیمال (نسخه ۸٫۲ — بازخورد ۱۵): کوچک، تخت، آیکون خطی و عدد یک‌خطی؛ با کلیک به بخش مربوط می‌رود.
    warn_badge: نشان «اقدام نشده» — کارت با رنگ هشدار مشخص و ضربان‌دار می‌شود (ماده ۱۱ و ۱۲)."""
    card = _ClickableCard(on_click)
    card.setObjectName('card')
    if warn_badge:
        bg = '#fbeaea'
        fg = '#b91c1c'
        # ماده ۱۲: دو حالت رنگ برای ضربان
        card._base_colors = (bg, fg)
        card._pulse_colors = ('#f6b1a0', '#a03020')
    card.setStyleSheet('QFrame#card { background: %s; border: 1px solid %s; border-radius: 9px; }' % (bg, bg))
    lay = QHBoxLayout(card)
    lay.setContentsMargins(9, 7, 9, 7)
    lay.setSpacing(7)
    box = QVBoxLayout()
    box.setSpacing(0)
    lab = QLabel(title + (' — ثبت نشده!' if warn_badge else ''))
    lab.setObjectName('kpiLab')
    lab.setStyleSheet('color: %s;' % fg)
    box.addWidget(lab)
    row = QHBoxLayout()
    row.setSpacing(4)
    num = QLabel(value)
    num.setObjectName('kpiNum')
    num.setStyleSheet('color: %s;' % fg)
    row.addWidget(num)
    un = QLabel(unit)
    un.setObjectName('kpiUnit')
    un.setAlignment(Qt.AlignmentFlag.AlignBottom)
    row.addWidget(un)
    row.addStretch(1)
    box.addLayout(row)
    lay.addLayout(box, 1)
    if icon_name:
        ic = icon(icon_name, fg)
        if ic is not None:
            il = QLabel()
            il.setPixmap(ic.pixmap(22, 22))
            il.setFixedSize(30, 30)
            il.setAlignment(Qt.AlignmentFlag.AlignCenter)
            il.setStyleSheet('background: rgba(255,255,255,0.72); border-radius: 15px;')
            lay.addWidget(il)
    return card


class _ClickableCard(QFrame):
    """کارت قابل کلیک برای رفتن به بخش مربوط."""

    def set_pulse(self, on):
        """ضربان کارت هشدار (ماده ۱۲): تعویض ملایم پس‌زمینه/حاشیه تا زمان ثبت اقدام امروز."""
        if not getattr(self, '_pulse_colors', None):
            return
        bg, fg = self._pulse_colors if on else self._base_colors
        self.setStyleSheet('QFrame#card { background: %s; border: 2px solid %s; border-radius: 12px; }' % (bg, fg))

    def __init__(self, on_click=None):
        super().__init__()
        self._on_click = on_click
        self.setCursor(Qt.CursorShape.PointingHandCursor) if on_click else None

    def mousePressEvent(self, ev):
        if self._on_click:
            self._on_click()
        super().mousePressEvent(ev)


class DashboardPage(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        root = QWidget()
        self.root_lay = QVBoxLayout(root)
        self.root_lay.setContentsMargins(12, 10, 12, 12)
        self.root_lay.setSpacing(10)
        scroll.setWidget(root)
        outer.addWidget(scroll, 1)

        # ---- ردیف کارت‌های آماری: شبکه ۶ ستون × ۲ ردیف (بازخورد ۱۵)
        self.kpi_grid = QGridLayout()
        self.kpi_grid.setSpacing(8)
        self.kpi_host = QWidget()
        self.kpi_host.setLayout(self.kpi_grid)
        self.root_lay.addWidget(self.kpi_host)

        # ---- هشدارها و برنامه‌ها بالای نمودارها (مطابق درخواست: برنامه‌ها و هشدارها در دید)
        toprow = QHBoxLayout()
        toprow.setSpacing(10)
        self.alerts_panel = SectionBox('اطلاعیه‌ها و هشدارها', 'shield')
        self.alerts_panel.setMinimumWidth(300)
        self.alert_hint = hint('')
        self.alerts_panel.body.addWidget(self.alert_hint)
        self.alerts = QListWidget()
        self.alerts.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.alerts.setMinimumHeight(260)
        self.alerts.itemDoubleClicked.connect(self._go)
        self.alerts_panel.body.addWidget(self.alerts)
        toprow.addWidget(self.alerts_panel, 4)
        self.todos_panel = SectionBox('برنامه‌ها و یادآورها', 'calendar')
        self.todos_panel.setMinimumWidth(340)
        self.todo_hint = hint('')
        self.todos_panel.body.addWidget(self.todo_hint)
        self.todos = QListWidget()
        self.todos.setMinimumHeight(260)
        self.todos.itemDoubleClicked.connect(lambda it: self._todo_edit())
        self.todos_panel.body.addWidget(self.todos)
        trow = QHBoxLayout()
        trow.addWidget(button('+ برنامه جدید', on_click=lambda: self._todo_new()))
        trow.addWidget(button('انجام شد', 'secondary', lambda: self._todo_act('done')))
        trow.addWidget(button('موکول به فردا', 'secondary', lambda: self._todo_act('tomorrow')))
        trow.addWidget(button('موکول به هفتهٔ بعد', 'secondary', lambda: self._todo_act('week')))
        trow.addWidget(button('لغو برنامه', 'secondary', lambda: self._todo_act('cancel')))
        trow.addWidget(button('ویرایش', 'secondary', lambda: self._todo_edit()))
        trow.addStretch(1)
        self.todos_panel.body.addLayout(trow)
        toprow.addWidget(self.todos_panel, 5)
        self.root_lay.addLayout(toprow)

        # ---- نمودارهای داشبورد (زیر هشدارها و برنامه‌ها؛ جمع‌شدنی با فلش)
        from .widgets import ChartPanel
        self.charts = ChartPanel('نمودارهای داشبورد', vertical=True)
        row1 = QWidget()
        self.mid = QHBoxLayout(row1)
        self.mid.setContentsMargins(0, 0, 0, 0)
        self.mid.setSpacing(10)
        self.finance_chart = ChartCard('نمودار درآمد و هزینه', 'chart')
        self.finance_chart.setMinimumWidth(420)
        self.project_chart = ChartCard('وضعیت پروژه‌ها', 'tool')
        self.project_chart.setMinimumWidth(330)
        self.mid.addWidget(self.finance_chart, 4)
        self.mid.addWidget(self.project_chart, 3)
        row2 = QWidget()
        self.mid2 = QHBoxLayout(row2)
        self.mid2.setContentsMargins(0, 0, 0, 0)
        self.mid2.setSpacing(10)
        self.letters_chart = ChartCard('روند نامه‌ها', 'mail')
        self.cat_chart = ChartCard('ترکیب هزینه‌ها', 'wallet')
        self.mid2.addWidget(self.letters_chart, 5)
        self.mid2.addWidget(self.cat_chart, 4)
        self.charts.body_layout.addWidget(row1)
        self.charts.body_layout.addWidget(row2)
        self.root_lay.addWidget(self.charts)
        self.root_lay.addStretch(1)

        # ---- میانبرهای ثبت سریع
        quick = QHBoxLayout()
        for label, tab, ic in (('نامه جدید', 'new', 'mail'), ('پروانه جدید', 'permit', 'home'),
                               ('درخواست/شکایت جدید', 'complaints', 'clipboard'), ('ثبت سند مالی', 'finance', 'card')):
            qb = button(label, 'secondary', lambda _=False, t=tab: self._quick(t), ic)
            quick.addWidget(qb)
        quick.addStretch(1)
        self.root_lay.addLayout(quick)

    def _quick(self, tab, key=''):
        if tab == 'new':
            self.ctx.go('new')
            return
        if tab in self.ctx.window.pages:
            # بخش ۱۲–۱ سند الزامات + بازخورد حضور و غیاب ۸٫۴: کارت «حاضران امروز» مستقیم مودال
            # ویرایش همان روز را باز می‌کند (کلیک روی کارت حاضران ← همان مودال ویرایش)
            if key == 'present_today':
                self.ctx.go('personnel')
                hub = self.ctx.window.pages.get('personnel')
                if hub is not None and hasattr(hub, 'select_sub'):
                    hub.select_sub('attendance')
                    att = getattr(hub, '_pages', {}).get('attendance')
                    if att is not None and hasattr(att, 'open_day_sheet'):
                        att.open_day_sheet(today())
                return
            self.ctx.go(tab)
            page = self.ctx.window.pages[tab]
            if hasattr(page, 'edit') and tab in ('complaints', 'finance'):
                page.edit(None)

    # --------------------------------------------------------------- تازه‌سازی
    def pulse_daily(self, on):
        """ضربان کارت «اقدامات روزانه» تا ثبت اولین اقدام امروز (ماده ۱۲ اصلاحات ۷٫۸)."""
        card = getattr(self, 'daily_card', None)
        if card is not None and hasattr(card, 'set_pulse'):
            card.set_pulse(bool(on))

    def refresh(self):
        db = self.ctx.repo.db
        kpi = CD.kpi(db)
        counts = RC.counts(db)
        # کارت‌های آماری (بازساخت شبکه) — نسخه ۸٫۲: ۱۲ کارت در ۶ ستون × ۲ ردیف
        for _ in range(self.kpi_grid.count()):
            it = self.kpi_grid.takeAt(0)
            w = it.widget() if it is not None else None
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        vals = {'balance': money_txt(kpi['balance']), 'month_income': money_txt(kpi['month_income']),
                'month_expense': money_txt(kpi['month_expense']), 'daily_today': fa(counts.get('daily_today', 0)),
                'active_projects': fa(kpi['active_projects']), 'open_requests': fa(kpi['open_requests']), 'residents': fa(counts['residents']),
                'households': fa(counts['households']), 'permits': fa(counts['permits']),
                'letters': fa(counts['letters']), 'active_contracts': fa(counts['active_contracts'])}
        try:
            d = str(today())
            vals['present_today'] = fa(sum(1 for x in db.get('AT') or []
                                           if str(x.get('date') or '') == d and str(x.get('status') or '') == 'حاضر'))
        except Exception:
            vals['present_today'] = fa(0)
        i = 0
        pos = 0
        for key, label, ic, tab, unit, _kind in KPI_CARDS:
            if tab not in self.ctx.window.pages:
                continue
            bg, fg = KPI_COLORS[i % len(KPI_COLORS)]
            i += 1
            badge = key == 'daily_today' and not counts.get('daily_today', 0)
            card = _kpi_card(bg, fg, label, vals[key], unit, ic, lambda t=tab, k=key: self._quick(t, k), warn_badge=badge)
            if key == 'daily_today':
                self.daily_card = card
            self.kpi_grid.addWidget(card, pos // KPI_COLS, pos % KPI_COLS)
            pos += 1
        for c in range(KPI_COLS):
            self.kpi_grid.setColumnStretch(c, 1)
        # نمودارها
        y, m, d = parse(today()) or (0, 1, 1)
        self.finance_chart.set_data(CD.finance_month(db, y))
        self.project_chart.set_data(CD.project_status(db))
        self.letters_chart.set_data(CD.letters_month(db, y))
        self.cat_chart.set_data(CD.finance_category(db))
        # اطلاعیه‌ها و هشدارها
        self.alerts.clear()
        items = [a for a in RC.alerts(db) if a['tab'] in self.ctx.window.pages]
        self.alert_hint.setText('هشداری وجود ندارد؛ همه‌چیز مرتب است.' if not items else 'برای رفتن به مورد، روی هشدار دوبار کلیک کنید.')
        for a in items:
            it = QListWidgetItem(('⛔ ' if a['level'] == 'danger' else '⚠ ') + a['text'])
            it.setData(Qt.ItemDataRole.UserRole, (a['tab'], a.get('id')))
            it.setBackground(QBrush(QColor(LEVEL_BG.get(a['level'], '#eef4fb'))))
            self.alerts.addItem(it)
        self._fill_todos(db)

    def _go(self, item):
        tab, rid = item.data(Qt.ItemDataRole.UserRole)
        self.ctx.go(tab, rid)

    # ---------------------------------------------------------------- برنامه‌ها
    def _fill_todos(self, db):
        self.todos.clear()
        v = TODO.view(db)
        groups = (('امروز', v['today']), ('پیش‌رو (۷ روز آینده)', v['soon']), ('منقضی‌شده و انجام‌نشده (۱۴ روز اخیر)', v['expired']))
        n = 0
        for title, rows in groups:
            for r in rows:
                it = QListWidgetItem('%s%s  %s  %s%s' % (('⛔ ' if title.startswith('منقضی') else '• '), fa(r.get('date')),
                                                       ('ساعت ' + fa(r['time'])) if r.get('time') else '', r.get('title') or '',
                                                       ('  [%s]' % title.split(' (')[0]) if title != 'امروز' else '  [امروز]'))
                it.setData(Qt.ItemDataRole.UserRole, str(r['id']))
                self.todos.addItem(it)
                n += 1
        self.todo_hint.setText('برنامه‌ای برای امروز و هفتهٔ پیش‌رو ثبت نشده است.' if not n else
                               'برنامه‌هایی که تاریخشان گذشته و اقدامی روی آن‌ها ثبت نشده، خودکار «منقضی» می‌شوند؛ از همین‌جا می‌توانید دوباره موکول کنید.')

    def _selected_todo(self):
        it = self.todos.currentItem()
        if not it:
            warn(self, 'ابتدا یک برنامه را از فهرست انتخاب کنید.')
            return None
        self.ctx.repo.pull()
        return find(self.ctx.repo.db.get('TD'), it.data(Qt.ItemDataRole.UserRole))

    def _todo_new(self):
        from .module_page import RecordDialog
        self.ctx.repo.pull()
        if RecordDialog(self.ctx, SCHEMAS['TD'], None, self).exec():
            self.refresh()

    def _todo_edit(self):
        from .module_page import RecordDialog
        r = self._selected_todo()
        if r and RecordDialog(self.ctx, SCHEMAS['TD'], r, self).exec():
            self.refresh()

    def _todo_act(self, act):
        r = self._selected_todo()
        if not r:
            return
        db = self.ctx.repo.db
        if act == 'done':
            TODO.complete(db, r)
        elif act == 'tomorrow':
            TODO.postpone(r, 1)
        elif act == 'week':
            TODO.postpone(r, 7)
        elif act == 'cancel':
            TODO.cancel(r)
        self.ctx.repo.save()
        self.refresh()
