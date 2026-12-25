# -*- coding: utf-8 -*-
"""صفحه‌ی بحران و آتش‌نشانی — نسخه ۸٫۲ (بازخورد ۱۳):
سربرگ «اعضای هسته بحران» + سربرگ «حوادث و آتش‌نشانی» + چاپ فرم گزارش حادثه و فهرست هسته
با همان موتور فرم‌های رسمی (DSL → چاپ/PDF/Word).
"""
from ..domain import crisis as CR
from ..domain.dbmodel import find
from ..domain.jalali import today
from ..domain.textutil import fa
from .helpers import button, hint, info, open_html, save_bytes, save_docx, warn
from .module_page import ModulePage
from .pdf_output import html_to_pdf_bytes, preview_html
from .qt import QHBoxLayout, QTabWidget, QVBoxLayout, QWidget, Qt
from .widgets import SectionBox


def _dsl_html(dsl):
    from ..docx.html_form import render_html
    html, _imgs = render_html(dsl)
    return html


class CrisisPage(QWidget):
    """یک گزینه در نوار کنار؛ دو سربرگ مجزا (مثل هاب پرسنل). بخش ۱۶ سند الزامات:
    آتش‌نشان‌ها از بانک پرسنل (سمت = آتش‌نشان) شناسایی و در همه‌ی فهرست‌ها/فرم‌ها فراخوانی می‌شوند."""

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        from ..domain.schemas import SCHEMAS
        self.team_page = ModulePage(ctx, SCHEMAS['CF'])
        self.fire_page = FireIncidentPage(ctx)
        self.tabs.addTab(self.team_page, 'اعضای هسته بحران')
        self.tabs.addTab(self.fire_page, 'حوادث و آتش‌نشانی')
        root.addWidget(self.tabs, 1)

    def refresh(self):
        self.team_page.refresh()
        self.fire_page.refresh()

    def flush_save(self):
        pass

    def open_record(self, id_):
        """از جستجوی سراسری: اگر شناسه عضو هسته بود سربرگ اعضا، وگرنه سربرگ حوادث باز می‌شود."""
        db = self.ctx.repo.db
        if any(str(x.get('id')) == str(id_) for x in db.get('CF') or []):
            self.tabs.setCurrentWidget(self.team_page)
            if hasattr(self.team_page, 'open_record'):
                try:
                    self.team_page.open_record(id_)
                except Exception:
                    pass
            return
        self.fire_page.open_record(id_)
        self.tabs.setCurrentWidget(self.fire_page)

    def edit(self, *a, **kw):
        pg = self.fire_page if self.tabs.currentIndex() == 1 else self.team_page
        if hasattr(pg, 'edit'):
            try:
                pg.edit(*a, **kw)
            except TypeError:
                pg.edit()


class FireIncidentPage(ModulePage):
    """فهرست حوادث + خروجی فرم گزارش حادثه و فهرست هسته + خلاصه آمار سال.
    بخش ۱۶ سند الزامات: نیروهای آتش‌نشان از بانک پرسنل فراخوانی می‌شوند (بدون ثبت مجدد)
    و افزودن عضو هسته از آتش‌نشان‌های بانک پرسنل انجام می‌شود."""

    def __init__(self, ctx):
        from ..domain.schemas import SCHEMAS
        super().__init__(ctx, SCHEMAS['FI'])
        row = QHBoxLayout()
        row.addWidget(button('چاپ گزارش حادثه انتخاب‌شده', 'secondary', self.print_incident, 'printer'))
        row.addWidget(button('ذخیره Word گزارش حادثه', 'secondary', self.word_incident, 'file'))
        row.addWidget(button('چاپ فهرست هسته بحران', 'secondary', self.print_team, 'users'))
        row.addWidget(button('ذخیره Word فهرست هسته', 'secondary', self.word_team, 'file'))
        row.addWidget(button('نیروهای آتش‌نشان (از بانک پرسنل)', 'secondary', self.show_firefighters, 'users'))
        row.addWidget(button('+ عضو هسته از آتش‌نشان‌های پرسنل', 'secondary', self.add_firefighter_member, 'plus'))
        row.addStretch(1)
        self.layout().insertLayout(1, row)
        self.stat_lab = hint('')
        self.layout().insertWidget(2, self.stat_lab)

    # ------------------------------------------------ بخش ۱۶: آتش‌نشان‌ها از بانک پرسنل
    def _firefighters(self):
        from ..domain.crisis import firefighters
        return firefighters(self.ctx.repo.db)

    def show_firefighters(self):
        from .qt import (QDialog, QVBoxLayout as _QV, QTableWidgetItem, QTableWidget, QHeaderView, QAbstractItemView)
        db = self.ctx.repo.db
        ffs = self._firefighters()
        d = QDialog(self)
        d.setWindowTitle('نیروهای آتش‌نشان (از بانک پرسنل)')
        d.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        d.resize(680, 460)
        v = _QV(d)
        v.addWidget(hint('این فهرست از بانک پرسنل (افراد با سمت «آتش‌نشان») فراخوانی می‌شود؛ '
                         'برای ویرایش مشخصات، از سربرگ «پرسنل» استفاده کنید تا ثبت مجدد اطلاعات جلوگیری شود.'))
        t = QTableWidget(len(ffs), 5)
        t.setHorizontalHeaderLabels(['نام و نام خانوادگی', 'سمت', 'شماره همراه', 'نوع استخدام', 'در حال خدمت'])
        t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        t.setAlternatingRowColors(True)
        for i, p in enumerate(ffs):
            name = ' '.join(x for x in (p.get('name') or '', p.get('family') or '') if x)
            for j, v in enumerate([name, p.get('position') or '', fa(p.get('phone') or ''), p.get('emp') or '',
                                   'بله' if str(p.get('active') or '1') in ('1', 'True', 'true') else 'خیر']):
                t.setItem(i, j, QTableWidgetItem(str(v)))
        v.addWidget(t, 1)
        if not ffs:
            v.addWidget(hint('هنوز پرسنلی با سمت «آتش‌نشان» در بانک پرسنل ثبت نشده است.'))
        v.addWidget(button('بستن', 'secondary', d.accept))
        d.exec()

    def add_firefighter_member(self):
        """بخش ۱۶ سند الزامات: ثبت عضو هسته از آتش‌نشان‌های بانک پرسنل — بدون ثبت مجدد اطلاعات."""
        from ..domain.schemas import SCHEMAS
        from ..domain.crisis import firefighters
        from ..domain.ids import new_id
        from .qt import QDialog, QVBoxLayout as _QV, QListWidget, QListWidgetItem, QAbstractItemView
        db = self.ctx.repo.db
        ffs = firefighters(db)
        if not ffs:
            info(self, 'هنوز پرسنلی با سمت «آتش‌نشان» در بانک پرسنل ثبت نشده است؛ اول در بخش «پرسنل» سمت او را آتش‌نشان ثبت کنید.')
            return
        d = QDialog(self)
        d.setWindowTitle('افزودن عضو هسته بحران از آتش‌نشان‌ها')
        d.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        d.resize(520, 440)
        v = _QV(d)
        v.addWidget(hint('از فهرست آتش‌نشان‌های بانک پرسنل انتخاب کنید؛ نام و کد ملی از پرسنل برمی‌گردد '
                         'و اگر قبلاً عضو هسته شده باشد، دوباره ثبت نمی‌شود.'))
        lst = QListWidget()
        lst.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        for p in ffs:
            name = ' '.join(x for x in (p.get('name') or '', p.get('family') or '') if x)
            it = QListWidgetItem('%s — %s' % (name, fa(p.get('phone') or '')))
            it.setData(Qt.ItemDataRole.UserRole, str(p.get('id')))
            lst.addItem(it)
        v.addWidget(lst, 1)
        hrow = QHBoxLayout()
        hrow.addWidget(button('افزودن به هسته بحران', 'primary', d.accept))
        hrow.addWidget(button('انصراف', 'secondary', d.reject))
        hrow.addStretch(1)
        v.addLayout(hrow)
        if not d.exec():
            return
        picked = [it.data(Qt.ItemDataRole.UserRole) for it in lst.selectedItems()]
        if not picked:
            return
        self.ctx.repo.pull()
        db = self.ctx.repo.db
        added = skipped = 0
        for pid in picked:
            p = find(db.get('PS') or [], pid)
            if p is None:
                continue
            name = ' '.join(x for x in (p.get('name') or '', p.get('family') or '') if x).strip()
            nid = str(p.get('nid') or '')
            same = [(str(x.get('nid') or '') == nid and bool(nid)) or
                    (str(x.get('name') or '') == name and str(x.get('family') or '') == str(p.get('family') or ''))
                    for x in (db.get('CF') or [])]
            if any(same):
                skipped += 1
                continue
            db.setdefault('CF', []).append({'id': new_id(),
                                            'name': p.get('name') or '', 'family': p.get('family') or '',
                                            'nid': nid, 'phone': str(p.get('phone') or ''),
                                            'role': 'عضو', 'org': '', 'org_text': 'آتش‌نشانی دهیاری',
                                            'skill': 'آتش‌نشان (از بانک پرسنل — سمت)', 'ready': '1',
                                            'notes': 'از بانک پرسنل فراخوانی شد', 'by': (self.ctx.repo.user or {}).get('name', '')})
            added += 1
        self.ctx.repo.save()
        self.refresh()
        info(self, '%s عضو تازه از آتش‌نشان‌های بانک پرسنل اضافه شد؛ %s مورد قبلاً عضو بود و رد شد.' % (fa(added), fa(skipped)))

    def _selected(self):
        r = self.table.currentRow()
        if r < 0:
            warn(self, 'یک حادثه را از فهرست انتخاب کنید.')
            return None
        it = self.table.item(r, 0)
        rid = it.data(Qt.ItemDataRole.UserRole) if it else None
        return find(self.ctx.repo.db.get('FI'), rid)

    def _emit(self, kind, row=None):
        """چاپ فرم؛ اگر قالب Word پیش‌فرض باشد همان ذخیره می‌شود؛ اگر پیش‌نمایش چاپگر در دسترس نبود، فایل PDF ذخیره می‌شود."""
        # نسخه ۸٫۲ (بازخورد ۱۱): قالب Word پیش‌فرض این فرم (اگر بارگذاری شده)
        from ..domain import templates as TP
        tid = TP.default_tpl(self.ctx.repo.db, 'incident' if kind == 'incident' else 'crisis_team')
        if tid:
            if kind == 'incident':
                name, spec = CR.incident_doc_spec(self.ctx.repo.db, row or {}, tid)
            else:
                name, spec = CR.team_doc_spec(self.ctx.repo.db, tid)
            save_docx(self, name, spec)
            info(self, 'با قالب Word پیش‌فرض ذخیره شد. برای چاپ با فرم داخلی، در «نمونه‌ها» پیش‌فرض را بردارید.')
            return
        dsl = CR.output(self.ctx.repo.db, kind, row, mode='dsl')
        html = _dsl_html(dsl)
        if preview_html(self, html, landscape=False):
            return
        try:
            data = html_to_pdf_bytes(html)
            name = 'گزارش-حادثه.pdf' if kind == 'incident' else 'فهرست-هسته-بحران.pdf'
            save_bytes(self, data, name, 'PDF (*.pdf)')
        except Exception:
            open_html(html, 'crisis_' + kind)

    def print_incident(self):
        r = self._selected()
        if r:
            self._emit('incident', r)

    def word_incident(self):
        r = self._selected()
        if not r:
            return
        from ..domain import templates as TP
        tid = TP.default_tpl(self.ctx.repo.db, 'incident')
        if tid:
            name, spec = CR.incident_doc_spec(self.ctx.repo.db, r, tid)
        else:
            spec = CR.output(self.ctx.repo.db, 'incident', r, mode='docx')
        save_docx(self, name if tid else 'گزارش-حادثه-%s.docx' % str(r.get('date') or '').replace('/', '-'), spec)

    def print_team(self):
        self._emit('team')

    def word_team(self):
        from ..domain import templates as TP
        tid = TP.default_tpl(self.ctx.repo.db, 'crisis_team')
        if tid:
            name, spec = CR.team_doc_spec(self.ctx.repo.db, tid)
        else:
            spec = CR.output(self.ctx.repo.db, 'team', mode='docx')
            name = 'فهرست-هسته-بحران.docx'
        save_docx(self, name, spec)

    def refresh(self):
        super().refresh()
        try:
            y = str(today())[:4]
            s = CR.incident_stats(self.ctx.repo.db, y)
            self.stat_lab.setText('آمار سال %s: %s حادثه · خسارت %s ریال · %s مصدوم · %s جان‌باخته — '
                                  'فرم‌ها با موتور رسمی چاپ می‌شوند و قالب Word سفارشی از «نمونه‌ها» قابل بارگذاری است.'
                                  % (fa(y), fa(s['count']), fa('{:,}'.format(s['damage'])), fa(s['injured']), fa(s['deaths'])))
        except Exception:
            pass
