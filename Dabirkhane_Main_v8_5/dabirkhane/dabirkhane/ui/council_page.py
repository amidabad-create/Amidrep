"""شورا: جلسات و درخواست‌های اهالی."""
from ..domain import council as C
from ..domain.dbmodel import find
from ..domain.textutil import fa
from .helpers import button, confirm, fit_dialog, hint, info, save_docx, warn
from .jdate import JalaliDateEdit
from .qt import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QHBoxLayout, QHeaderView,
                 QLabel, QLineEdit, QPlainTextEdit, QScrollArea, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout,
                 QWidget)
from .widgets import AutoHeightTextEdit, FlowGrid, SectionBox


def _table(headers):
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setAlternatingRowColors(True)
    return t


class SessionDialog(QDialog):
    def __init__(self, repo, session=None, parent=None):
        super().__init__(parent)
        self.repo, self.session, self.agenda_ids = repo, session, []
        self.setWindowTitle('جلسه شورا')
        fit_dialog(self, 940, 780)
        db = repo.db
        s = session or C.new_session(db)
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        v = QVBoxLayout(body)

        info_box = SectionBox('مشخصات جلسه', 'calendar')
        grid = FlowGrid()
        self.no = QLineEdit(fa(s['no']))
        self.date = JalaliDateEdit(s['date'])
        self.time = QLineEdit(s.get('time') or '')
        self.place = QLineEdit(s.get('place') or '')
        grid.add_field('شماره جلسه', self.no, 110)
        grid.add_field('تاریخ', self.date, 150)
        grid.add_field('ساعت', self.time, 100)
        grid.add_field('محل تشکیل جلسه', self.place, 340)
        info_box.body.addWidget(grid)
        v.addWidget(info_box)

        # ---- حضور و غیاب
        att_box = SectionBox('حضور و غیاب', 'users')
        al = att_box.body
        mem = C.members(db)
        self.member_cbs = []
        self.att = self.abs = self.guests = None
        if mem:
            absent = set(s['absent']) if 'absent' in s else set(C.lines(s.get('abs')))
            al.addWidget(hint('همه‌ی اعضای شورا حاضر در نظر گرفته شده‌اند؛ فقط تیک افراد غایب را بردارید.'))
            cbs = FlowGrid()
            for m in mem:
                cb = QCheckBox(C.member_label(m))
                cb.setChecked(m['n'].strip() not in absent)
                self.member_cbs.append((m['n'].strip(), cb))
                cbs.add_field('', cb, 250)
            al.addWidget(cbs)
            self.guests = AutoHeightTextEdit(s.get('guests') or '', 1, 4)
            g = FlowGrid()
            g.add_field('سایر حاضرین (مهمان، اختیاری — هر نفر یک خط)', self.guests, None)
            al.addWidget(g)
        else:
            al.addWidget(hint('اعضای شورا را یک بار در «تنظیمات» ثبت کنید تا در هر جلسه همه به‌صورت خودکار حاضر باشند. '
                              'تا آن زمان حاضرین را اینجا بنویسید (هر نفر یک خط، مثل: علی رضایی - رئیس شورا).'))
            self.att = AutoHeightTextEdit(s.get('att') or '', 3, 8)
            self.abs = AutoHeightTextEdit(s.get('abs') or '', 1, 4)
            g = FlowGrid()
            g.add_field('حاضرین', self.att, None)
            g.add_field('غائبین', self.abs, None)
            al.addWidget(g)
        v.addWidget(att_box)

        # ---- دستور کار (یک خط؛ با اضافه شدن سطر بلندتر می‌شود)
        ag_box = SectionBox('دستور جلسه', 'list')
        self.ag = AutoHeightTextEdit('\n'.join(C.items_of(s, 'ag')), 1, 5)
        self.ag.setPlaceholderText('موضوع جلسه را بنویسید (برای چند مورد، هر مورد در یک سطر)')
        ag_box.body.addWidget(self.ag)
        row = QHBoxLayout()
        row.addWidget(button('+ درج درخواست‌های اهالی برای جلسه شورا', 'secondary', lambda: self._agenda(0)))
        row.addWidget(button('+ درخواست‌های برنامه سال آتی', 'secondary', lambda: self._agenda(1)))
        row.addStretch(1)
        ag_box.body.addLayout(row)
        v.addWidget(ag_box)

        # ---- پیش‌نویس سریع دهیار (بازخورد ۱۹): ماه و ساعت را می‌گیرد و متن را سریع
        # در دستور جلسه و مصوبات می‌ریزد؛ متن پیش‌نویس هم بین دو فراخوانی حفظ می‌شود.
        draft_box = SectionBox('پیش‌نویس سریع دهیار — ورود سریع ماه، ساعت، دستور جلسه و مصوبات', 'edit')
        dgrid = FlowGrid()
        from ..domain.jalali import MONTHS as _MONTHS
        self.draft_month = QComboBox()
        self.draft_month.addItems(_MONTHS)
        from ..domain.jalali import today as _today
        self.draft_year = QLineEdit(_today()[:4])
        self.draft_time = QLineEdit('')
        self.draft_time.setPlaceholderText('مثل ۱۸:۳۰')
        dgrid.add_field('ماه جلسه', self.draft_month, 150)
        dgrid.add_field('سال', self.draft_year, 100)
        dgrid.add_field('ساعت جلسه', self.draft_time, 130)
        # رفع خطای جلسه جدید شورا (بخش ۱۳ سند الزامات): FlowGrid یک ویجت است، نه QLayout؛
        # addLayout(TypeError) → addWidget
        draft_box.body.addWidget(dgrid)
        self.draft_text = QPlainTextEdit('')
        self.draft_text.setPlaceholderText('هر مورد را در یک سطر بنویسید (موضوع، تصمیم، تعهد و …)؛ '
                                           'با دکمه‌های زیر همین متن به دستور جلسه و مصوبات اضافه می‌شود.')
        self.draft_text.setMinimumHeight(90)
        draft_box.body.addWidget(self.draft_text)
        drow = QHBoxLayout()
        drow.addWidget(button('اعمال ماه و ساعت روی جلسه', 'secondary', self._draft_apply_time, 'calendar'))
        drow.addWidget(button('موارد ← دستور جلسه', 'secondary', lambda: self._draft_to('ag')))
        drow.addWidget(button('موارد ← مصوبات', 'secondary', lambda: self._draft_to('res')))
        drow.addWidget(button('مورد اول ← دستور جلسه، بقیه ← مصوبات', 'secondary', self._draft_both))
        drow.addStretch(1)
        drow.addWidget(button('ذخیره پیش‌نویس', 'secondary', self._draft_save, 'save'))
        drow.addWidget(button('بازیابی پیش‌نویس', 'secondary', self._draft_restore, 'refresh'))
        draft_box.body.addLayout(drow)
        draft_box.body.addWidget(hint('پیش‌نویسِ ذخیره‌شده برای همه‌ی جلسه‌های بعدی همین‌جا باز می‌شود تا صورتجلسه با عجله و وسط جلسه تایپ نشود.'))
        v.addWidget(draft_box)

        # ---- مصوبات
        res_box = SectionBox('مصوبات جلسه', 'clipboard')
        res_box.body.addWidget(hint('هر سطر یک مصوبه است؛ هنگام ساخت صورتجلسه، شماره هر مصوبه خودکار داده می‌شود.'))
        self.res = QPlainTextEdit('\n'.join(C.items_of(s, 'res')))
        self.res.setMinimumHeight(300)
        res_box.body.addWidget(self.res, 1)
        v.addWidget(res_box, 1)

        row = QHBoxLayout()
        row.addWidget(button('ذخیره', on_click=self._save))
        row.addWidget(button('دعوتنامه Word', 'secondary', lambda: self._word(C.invitation_spec)))
        row.addWidget(button('صورتجلسه Word', 'secondary', lambda: self._word(C.minutes_spec)))
        row.addWidget(button('بازگشت', 'secondary', self.reject))
        if session:
            row.addWidget(button('مذاکرات، رأی‌گیری و پیوست‌ها', 'secondary', self._extras))
            row.addWidget(button('حذف', 'danger', self._delete))
        row.addStretch(1)
        outer.addLayout(row)
        # بازیابی خودکار پیش‌نویس ذخیره‌شده برای جلسه‌ی جدید (بازخورد ۱۹)
        if session is None and (repo.db.get('cfg') or {}).get('council_draft'):
            self._draft_restore(silent=True)

    def _data(self):
        db = self.repo.db
        if self.member_cbs:
            absent = [n for n, cb in self.member_cbs if not cb.isChecked()]
            guests = self.guests.toPlainText()
            att, abs_ = C.attendance_texts(db, absent, guests)
        else:
            absent, guests = [], ''
            att, abs_ = self.att.toPlainText(), self.abs.toPlainText()
        return {'no': self.no.text().strip(), 'date': self.date.value(), 'time': self.time.text().strip(),
                'place': self.place.text().strip(), 'ag': '\n'.join(C.lines(self.ag.toPlainText())), 'att': att,
                'abs': abs_, 'absent': absent, 'guests': guests, 'res': '\n'.join(C.lines(self.res.toPlainText()))}

    def _agenda(self, g):
        texts, ids = C.agenda_items_from_requests(self.repo.db, g, self.agenda_ids)
        if not texts:
            info(self, 'درخواست جدیدی با این هدف در انتظار نیست.')
            return
        self.agenda_ids += ids
        self.ag.setPlainText('\n'.join(C.lines(self.ag.toPlainText()) + texts))

    # ------------------------------------------------------------ پیش‌نویس سریع دهیار (بازخورد ۱۹)
    def _draft_lines(self):
        return [ln.strip() for ln in self.draft_text.toPlainText().splitlines() if ln.strip()]

    def _draft_apply_time(self):
        """ماه/سال/ساعت پیش‌نویس را روی مشخصات جلسه اعمال می‌کند (روز از تاریخ فعلی جلسه یا امروز)."""
        from ..domain.jalali import today, parse
        from ..domain.textutil import en
        y = en(self.draft_year.text()).strip()
        if not (y.isdigit() and len(y) == 4):
            warn(self, 'سال را به شکل ۱۴۰۵ وارد کنید.')
            return
        m = self.draft_month.currentIndex() + 1
        cur = parse(self.date.value()) or parse(today()) or (int(y), m, 1)
        day = max(1, min(int(cur[2]), 31))
        self.date.setText(fa('%04d/%02d/%02d' % (int(y), m, day)))
        if self.draft_time.text().strip():
            self.time.setText(self.draft_time.text().strip())
        info(self, 'ماه، سال و ساعت روی جلسه اعمال شد.')

    def _draft_to(self, target):
        lines = self._draft_lines()
        if not lines:
            warn(self, 'اول موارد پیش‌نویس را بنویسید.')
            return
        if target == 'ag':
            self.ag.setPlainText('\n'.join(C.lines(self.ag.toPlainText()) + lines))
        else:
            self.res.setPlainText('\n'.join(C.lines(self.res.toPlainText()) + lines))
        info(self, '%s مورد به «%s» اضافه شد.' % (fa(len(lines)), 'دستور جلسه' if target == 'ag' else 'مصوبات'))

    def _draft_both(self):
        """مورد اول = دستور جلسه؛ بقیه = مصوبات (ریت سریع صورتجلسه)."""
        lines = self._draft_lines()
        if not lines:
            warn(self, 'اول موارد پیش‌نویس را بنویسید.')
            return
        self.ag.setPlainText('\n'.join(C.lines(self.ag.toPlainText()) + lines[:1]))
        if len(lines) > 1:
            self.res.setPlainText('\n'.join(C.lines(self.res.toPlainText()) + lines[1:]))
        info(self, 'مورد اول در دستور جلسه و %s مورد در مصوبات قرار گرفت.' % fa(max(0, len(lines) - 1)))

    def _draft_save(self):
        self.repo.pull()
        self.repo.db.setdefault('cfg', {})['council_draft'] = {
            'month': self.draft_month.currentIndex() + 1, 'year': self.draft_year.text().strip(),
            'time': self.draft_time.text().strip(), 'text': self.draft_text.toPlainText()}
        self.repo.save()
        info(self, 'پیش‌نویس ذخیره شد؛ در جلسه‌های بعدی با «بازیابی پیش‌نویس» در دسترس است.')

    def _draft_restore(self, silent=False):
        d = (self.repo.db.get('cfg') or {}).get('council_draft') or {}
        if not d:
            if not silent:
                info(self, 'پیش‌نویس ذخیره‌شده‌ای نیست؛ متن را بنویسید و «ذخیره پیش‌نویس» را بزنید.')
            return
        try:
            self.draft_month.setCurrentIndex(max(0, min(11, int(d.get('month') or 1) - 1)))
        except (TypeError, ValueError):
            pass
        self.draft_year.setText(str(d.get('year') or ''))
        self.draft_time.setText(str(d.get('time') or ''))
        self.draft_text.setPlainText(str(d.get('text') or ''))
        if not silent:
            info(self, 'پیش‌نویس بازیابی شد.')

    def _word(self, fn):
        from ..domain.textutil import en
        d = self._data()
        d['no'], d['date'] = en(d['no']), en(d['date'])
        name, spec = fn(self.repo.db, d)
        save_docx(self, name, spec)

    def _extras(self):
        from .council_extras import SessionExtrasDialog
        self.repo.pull()
        s = find(self.repo.db['S'], self.session['id'])
        if s:
            SessionExtrasDialog(self.repo, s, self).exec()

    def _save(self):
        self.repo.pull()
        C.save_session(self.repo, self._data(), self.session['id'] if self.session else None, self.agenda_ids)
        self.accept()

    def _delete(self):
        if confirm(self, 'این جلسه حذف شود؟'):
            C.delete_session(self.repo, self.session['id'])
            self.accept()


class RequestDialog(QDialog):
    def __init__(self, repo, req=None, parent=None):
        super().__init__(parent)
        self.repo, self.req = repo, req
        self.setWindowTitle('درخواست اهالی')
        fit_dialog(self, 760, 620)
        x = req or C.new_request(repo.db)
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        scroll.setWidget(body)
        outer.addWidget(scroll, 1)
        v = QVBoxLayout(body)
        box = SectionBox('مشخصات درخواست', 'mail')
        grid = FlowGrid()
        self.no = QLineEdit(fa(x['no']))
        self.date = JalaliDateEdit(x['date'])
        self.title_ = QLineEdit(x['title'])
        self.who = QLineEdit(x['who'])
        self.phone = QLineEdit(x['phone'])
        self.subject = AutoHeightTextEdit(x['subject'], 3, 8)
        self.goal = QComboBox()
        self.goal.addItems(C.GOALS)
        self.goal.setCurrentText(x['goal'])
        self.status = QComboBox()
        self.status.addItems(C.STATUSES)
        self.status.setCurrentText(x['status'])
        self.sid = QComboBox()
        self.sid.addItem('— هنوز در جلسه‌ای مطرح نشده —', '')
        for s in repo.db['S']:
            self.sid.addItem('جلسه شماره %s - %s' % (fa(s['no']), fa(s['date'])), s['id'])
        self.sid.setCurrentIndex(max(self.sid.findData(x.get('sid') or ''), 0))
        self.outcome = AutoHeightTextEdit(x['outcome'], 2, 6)
        grid.add_field('شماره ثبت (خودکار)', self.no, 150)
        grid.add_field('تاریخ ثبت', self.date, 150)
        grid.add_field('تلفن تماس', self.phone, 160)
        grid.add_field('عنوان درخواست', self.title_, 360)
        grid.add_field('ارائه‌دهنده (نام درخواست‌کننده)', self.who, 260)
        grid.add_field('موضوع و شرح درخواست', self.subject, None)
        grid.add_field('هدف از ثبت', self.goal, 280)
        grid.add_field('وضعیت', self.status, 160)
        grid.add_field('جلسه‌ای که در آن مطرح شد', self.sid, 260)
        grid.add_field('نتیجه / مصوبه / اقدام انجام‌شده', self.outcome, None)
        box.body.addWidget(grid)
        v.addWidget(box)
        v.addStretch(1)
        row = QHBoxLayout()
        row.addWidget(button('ذخیره', on_click=self._save))
        if req:
            row.addWidget(button('رسید Word', 'secondary', self._receipt))
        row.addWidget(button('بازگشت', 'secondary', self.reject))
        if req:
            row.addWidget(button('حذف', 'danger', self._delete))
        row.addStretch(1)
        outer.addLayout(row)

    def _save(self):
        if not self.title_.text().strip():
            warn(self, 'عنوان درخواست را وارد کنید.')
            return
        data = {'no': self.no.text(), 'date': self.date.value(), 'title': self.title_.text().strip(),
                'who': self.who.text().strip(), 'phone': self.phone.text().strip(),
                'subject': self.subject.toPlainText(), 'goal': self.goal.currentText(),
                'status': self.status.currentText(), 'sid': self.sid.currentData(), 'outcome': self.outcome.toPlainText()}
        _, notice = C.save_request(self.repo, data, self.req['id'] if self.req else None)
        if notice:
            info(self, notice)
        self.accept()

    def _receipt(self):
        name, spec = C.request_receipt_spec(self.repo.db, self.req)
        save_docx(self, name, spec)

    def _delete(self):
        if confirm(self, 'این درخواست حذف شود؟'):
            C.delete_request(self.repo, self.req['id'])
            self.accept()


class CouncilPage(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        root = QVBoxLayout(self)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs)

        sw = QWidget()
        sl = QVBoxLayout(sw)
        top = QHBoxLayout()
        top.addWidget(button('+ جلسه جدید', on_click=lambda: self.edit_session(None)))
        top.addWidget(button('جستجو و گزارش مصوبات', 'secondary', self._resolutions))
        top.addStretch(1)
        sl.addLayout(top)
        self.s_table = _table(['شماره', 'تاریخ', 'محل', 'تعداد مصوبات'])
        self.s_table.cellDoubleClicked.connect(lambda r, c: self.edit_session(self._sids[r]))
        sl.addWidget(self.s_table)
        sl.addWidget(hint('برای ویرایش، روی جلسه دابل‌کلیک کنید.'))
        self.tabs.addTab(sw, 'جلسات شورا')

        rw = QWidget()
        rl = QVBoxLayout(rw)
        row = QHBoxLayout()
        row.addWidget(button('+ درخواست جدید', on_click=lambda: self.edit_request(None)))
        row.addWidget(button('خروجی Word لیست', 'secondary', self.word_list))
        self.search = QLineEdit()
        self.search.setPlaceholderText('جستجو در عنوان، ارائه‌دهنده، موضوع...')
        self.search.textChanged.connect(self.fill_requests)
        self.status = QComboBox()
        self.status.addItem('همه وضعیت‌ها', '')
        for s in C.STATUSES:
            self.status.addItem(s, s)
        self.status.currentIndexChanged.connect(self.fill_requests)
        row.addWidget(self.search, 1)
        row.addWidget(self.status)
        rl.addLayout(row)
        self.counts = QLabel()
        self.counts.setObjectName('hint')
        rl.addWidget(self.counts)
        self.r_table = _table(['وضعیت', 'شماره', 'تاریخ', 'عنوان', 'ارائه‌دهنده', 'هدف'])
        self.r_table.cellDoubleClicked.connect(lambda r, c: self.edit_request(self._rids[r]))
        rl.addWidget(self.r_table)
        self.tabs.addTab(rw, 'درخواست‌های اهالی')

    def refresh(self):
        db = self.ctx.repo.db
        items = list(reversed(db['S']))
        self._sids = [s['id'] for s in items]
        self.s_table.setRowCount(len(items))
        for i, s in enumerate(items):
            vals = [fa(s['no']), fa(s['date']), s.get('place') or '', fa(len(C.items_of(s, 'res')))]
            for j, v in enumerate(vals):
                self.s_table.setItem(i, j, QTableWidgetItem(v))
        self.fill_requests()

    def fill_requests(self):
        db = self.ctx.repo.db
        items = C.filter_requests(db, self.search.text(), self.status.currentData() or '')
        self._rids = [x['id'] for x in items]
        self._items = items
        self.r_table.setRowCount(len(items))
        for i, x in enumerate(items):
            vals = [x.get('status'), fa(x.get('no')), fa(x.get('date')), x.get('title'), x.get('who'), x.get('goal')]
            for j, v in enumerate(vals):
                self.r_table.setItem(i, j, QTableWidgetItem(v or ''))
        c = {}
        for x in db['R']:
            c[x.get('status')] = c.get(x.get('status'), 0) + 1
        self.counts.setText(' · '.join('%s: %s' % (s, fa(c[s])) for s in C.STATUSES if c.get(s)))

    def _resolutions(self):
        from .council_extras import ResolutionsDialog
        ResolutionsDialog(self.ctx.repo, self).exec()

    def open_record(self, rid):
        if find(self.ctx.repo.db.get('S'), rid):
            self.edit_session(rid)
        else:
            self.edit_request(rid)

    def edit_session(self, id_):
        s = find(self.ctx.repo.db['S'], id_) if id_ else None
        if SessionDialog(self.ctx.repo, s, self).exec():
            self.refresh()

    def edit_request(self, id_):
        self.ctx.repo.pull()
        x = find(self.ctx.repo.db['R'], id_) if id_ else None
        if RequestDialog(self.ctx.repo, x, self).exec():
            self.refresh()

    def word_list(self):
        items = list(reversed(self._items))
        name, spec = C.requests_list_spec(self.ctx.repo.db, items, self.status.currentData() or '')
        save_docx(self, name, spec)
