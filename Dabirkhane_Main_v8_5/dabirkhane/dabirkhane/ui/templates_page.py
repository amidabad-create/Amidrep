# -*- coding: utf-8 -*-
"""نمونه‌ها — نسخه ۸٫۲ (بازخورد ۱۱): سامانه‌ی سازمان‌یافته‌ی قالب‌ها با سربرگ‌های مجزا:
  ۱) قالب‌های Word: بارگذاری چند قالب برای هر فرم + تعیین قالب پیش‌فرض (به‌جای متغیرهای تنظیمات)
  ۲) نمونه‌های فرم رسمی: برای هر فرم/گزارش، «دریافت نمونه‌ی آماده» (برای آشنایی با مارکرها) + «بارگذاری قالب»
  ۳) متن‌های نمونه: نامه‌های آماده و متن‌های ثابت
پیش‌فرض‌ها در domain/templates.py مدیریت می‌شوند و کلیدهای قدیمی تنظیمات (dtd/dtm/dts/lhd) هم پذیرفته می‌شوند.
"""
from ..domain import council as C
from ..domain import crisis as CR
from ..domain import letters as LT
from ..domain import lm_forms as LM
from ..domain import payroll as PAY
from ..domain import templates as TP
from ..domain.dbmodel import find, tomb
from ..domain.ids import new_id
from ..backends import files
from .helpers import button, confirm, fit_dialog, hint, info, pick_open, save_docx, warn
from .qt import (QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit,
                 QScrollArea, QTabWidget, QVBoxLayout, QWidget, Qt)
from .widgets import FlowGrid, SectionBox

MINUTES_VARS = '{{شماره جلسه}} {{نام شورا}} {{تاریخ}} {{ساعت}} {{محل}} {{حاضرین}} {{غائبین}} {{دستور کار}} {{مصوبات}} {{امضا}}'

# متغیرهای پشتیبانی‌شده در قالب Word هر فرم رسمی (برای راهنمای بارگذاری قالب)
TPL_VARS = {
    'leave': '{{نام و نام خانوادگی}} {{سمت}} {{نوع مرخصی}} {{از تاریخ}} {{تا تاریخ}} {{مدت}} {{مدارک پیوست}} {{توضیح}} {{دهیاری}} {{امضا}}',
    'mission': '{{نام و نام خانوادگی}} {{سمت}} {{نوع درخواست}} {{موضوع ماموریت}} {{محل ماموریت}} {{از تاریخ}} {{تا تاریخ}} {{مدت}} {{توضیح}} {{دهیاری}} {{امضا}}',
    'incident': '{{تاریخ وقوع}} {{ساعت وقوع}} {{نوع حادثه}} {{محل حادثه}} {{گزارش‌دهنده}} {{تعداد نیروها}} {{خسارت}} {{مصدوم}} {{جان‌باخته}} {{علت}} {{شرح اقدامات}} {{وضعیت}} {{دهیاری}}',
    'crisis_team': '{{ردیف}} {{نام و نام خانوادگی}} {{نقش}} {{تماس}} {{سازمان}} {{تخصص}}',
}

# فرم‌های رسمی که نمونه‌ی آماده دارند (ردیف‌های سربرگ «نمونه‌های فرم رسمی»)
SAMPLE_FORMS = [
    ('letter', 'نامه اداری با سربرگ', 'letter'),
    ('minutes', 'صورتجلسه جلسه شورا', 'minutes'),
    ('slip', 'فیش حقوقی ماهانه', 'slip'),
    ('leave', 'فرم مرخصی روزانه (کارکنان)', 'leave'),
    ('mission', 'فرم ماموریت روزانه (کارکنان)', 'mission'),
    ('incident', 'گزارش حادثه آتش‌نشانی / بحران', 'incident'),
    ('crisis_team', 'فهرست اعضای هسته بحران', 'crisis_team'),
]


def _sample_spec(db, cat):
    """ساخت نمونه‌ی Word هر فرم رسمی (برای آشنایی با ظاهر و مارکرها)."""
    if cat == 'letter':
        return LT.starter_template_spec(db)
    if cat == 'minutes':
        return C.starter_minutes_spec(db)
    if cat == 'slip':
        return PAY.starter_slip_spec(db)
    if cat == 'leave':
        row = {'type': 'استحقاقی', 'from': '1405/04/10', 'to': '1405/04/12', 'days': '3', 'docs': '', 'note': 'نمونه'}
        person = {'name': 'نمونه', 'family': 'کارمند', 'position': 'نگهبان'}
        return 'نمونه-فرم-مرخصی.docx', LM.output(db, 'leave_staff', person, row, mode='docx')
    if cat == 'mission':
        row = {'request': 'صدور حکم ماموریت', 'mkind': 'انفرادی', 'subject': 'نمونه ماموریت', 'place': 'بخشداری',
               'from': '1405/05/01', 'to': '1405/05/02', 'days': '2'}
        person = {'name': 'نمونه', 'family': 'کارمند', 'position': 'نگهبان'}
        return 'نمونه-فرم-ماموریت.docx', LM.output(db, 'mission_staff', person, row, mode='docx')
    if cat == 'incident':
        row = {'date': '1405/06/15', 'time': '14:30', 'kind': 'آتش‌سوزی مسکونی', 'place': 'نمونه',
               'reporter': 'نمونه', 'units': '2', 'damage': '10000000', 'injured': '0', 'deaths': '0',
               'cause': 'نمونه', 'action': 'نمونه شرح اقدامات', 'status': 'ختم حادثه'}
        return 'نمونه-گزارش-حادثه.docx', CR.output(db, 'incident', row, mode='docx')
    if cat == 'crisis_team':
        return 'نمونه-فهرست-هسته-بحران.docx', CR.output(db, 'team', mode='docx')
    raise ValueError(cat)


class TextTemplateDialog(QDialog):
    def __init__(self, repo, tpl=None, parent=None):
        super().__init__(parent)
        self.repo, self.tpl = repo, tpl
        self.setWindowTitle('نمونه متنی')
        fit_dialog(self, 680, 560)
        t = tpl or {'n': '', 'cat': 'letter', 'who': '', 'sub': '', 'txt': ''}
        root = QVBoxLayout(self)
        grid = FlowGrid()
        self.n = QLineEdit(t['n'])
        self.cat = QComboBox()
        for k, label in (('letter', 'نامه'), ('permit', 'پروانه ساخت'), ('minutes', 'صورتجلسه شورا')):
            self.cat.addItem(label, k)
        self.cat.setCurrentIndex(max(self.cat.findData(t['cat']), 0))
        self.who = QLineEdit(t.get('who') or '')
        self.sub = QLineEdit(t.get('sub') or '')
        self.txt = QPlainTextEdit(t.get('txt') or '')
        self.txt.setMinimumHeight(200)
        grid.add_field('نام نمونه', self.n, 300)
        grid.add_field('دسته', self.cat, 180)
        self.who_cell = grid.add_field('گیرنده (برای نامه، اختیاری)', self.who, 300)
        self.sub_cell = grid.add_field('موضوع (اختیاری)', self.sub, 300)
        grid.add_field('متن', self.txt, None)
        root.addWidget(grid, 1)
        self.help = hint('')
        root.addWidget(self.help)
        self.cat.currentIndexChanged.connect(self._cat_changed)
        self._cat_changed()
        row = QHBoxLayout()
        row.addWidget(button('ذخیره', on_click=self._save))
        row.addWidget(button('بازگشت', 'secondary', self.reject))
        if tpl:
            row.addWidget(button('حذف', 'danger', self._delete))
        row.addStretch(1)
        root.addLayout(row)

    def _cat_changed(self):
        minutes = self.cat.currentData() == 'minutes'
        self.who_cell.setVisible(not minutes)
        self.sub_cell.setVisible(not minutes)
        self.help.setText('این متن، پاراگراف ابتدای صورتجلسه است. متغیرهای قابل استفاده: ' + MINUTES_VARS
                          if minutes else 'متن ثابت با {{متغیر}}؛ مثل گواهی سکونت بانک.')

    def _save(self):
        if not self.n.text().strip():
            warn(self, 'نام نمونه را وارد کنید.')
            return
        db = self.repo.db
        o = {'id': self.tpl['id'] if self.tpl else new_id(), 'n': self.n.text().strip(),
             'cat': self.cat.currentData(), 'who': self.who.text().strip(),
             'sub': self.sub.text().strip(), 'txt': self.txt.toPlainText()}
        if self.tpl:
            db['tpl'] = [o if t['id'] == o['id'] else t for t in db['tpl']]
        else:
            db['tpl'].append(o)
        self.repo.save()
        self.accept()

    def _delete(self):
        if confirm(self, 'این نمونه حذف شود؟'):
            tomb(self.repo.db, self.tpl['id'])
            self.repo.db['tpl'] = [t for t in self.repo.db['tpl'] if t['id'] != self.tpl['id']]
            self.repo.save()
            self.accept()


class TemplatesPage(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        outer.addWidget(self.tabs, 1)
        self.tabs.addTab(self._build_word_tab(), 'قالب‌های Word')
        self.tabs.addTab(self._build_samples_tab(), 'نمونه‌های فرم رسمی')
        self.tabs.addTab(self._build_text_tab(), 'متن‌های نمونه')

    # ------------------------------------------------ سربرگ ۱: قالب‌های Word
    def _build_word_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        c1 = SectionBox('قالب‌های Word شما — چند قالب برای هر فرم، یک قالب پیش‌فرض', 'file')
        c1.body.addWidget(hint('فایل Word خود را با سربرگ و قالب دلخواه بسازید و در محل پرشدن {{متغیر}} بنویسید؛ '
                               'فهرست کامل متغیرها و مارکرها: تنظیمات ← راهنما. قالب پیش‌فرض هر فرم همین‌جا انتخاب می‌شود '
                               'و دیگر نیازی به متغیر جدا در تنظیمات نیست.'))
        g = FlowGrid()
        self.cat_filter = QComboBox()
        self.cat_filter.addItem('همه دسته‌ها', '')
        for k, lbl in TP.CATS:
            self.cat_filter.addItem(lbl, k)
        self.cat_filter.currentIndexChanged.connect(self.refresh)
        g.add_field('دسته‌بندی', self.cat_filter, 200)
        # رفع خطای مشابه جلسه شورا (بخش ۱۳): FlowGrid ویجت است → addWidget
        c1.body.addWidget(g)
        row = QHBoxLayout()
        row.addWidget(button('+ بارگذاری قالب Word', on_click=self.add_word))
        row.addWidget(button('تعیین به‌عنوان قالب پیش‌فرض این فرم', 'secondary', self.set_default, 'check'))
        row.addWidget(button('برداشتن پیش‌فرض (قالب داخلی برنامه)', 'secondary', self.clear_default, 'refresh'))
        row.addWidget(button('دریافت نمونه‌ی آماده‌ی این دسته', 'secondary', self.starter, 'download'))
        row.addWidget(button('حذف قالب انتخاب‌شده', 'danger', self.del_word, 'trash'))
        row.addStretch(1)
        c1.body.addLayout(row)
        self.word_status = QLabel('')
        self.word_status.setObjectName('hint')
        c1.body.addWidget(self.word_status)
        self.word_list = QListWidget()
        self.word_list.setMinimumHeight(300)
        self.word_list.itemDoubleClicked.connect(lambda it: self.set_default_tid(it.data(Qt.ItemDataRole.UserRole)))
        c1.body.addWidget(self.word_list)
        c1.body.addWidget(hint('راهنما: دابل‌کلیک روی هر قالب = تبدیل آن به پیش‌فرض همان دسته.'))
        v.addWidget(c1)
        v.addStretch(1)
        return w

    # ------------------------------------------------ سربرگ ۲: نمونه‌های فرم رسمی
    def _build_samples_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        box = SectionBox('نمونه‌های فرم رسمی — برای هر فرم و گزارش برنامه', 'form')
        box.body.addWidget(hint('برای هر فرم: «دریافت نمونه» یک نسخه‌ی پرشده‌ی نمونه می‌دهد تا با ظاهر فرم و مارکرهای {{متغیر}} آشنا شوید؛ '
                                '«بارگذاری قالب» فایل Word خودتان را به‌عنوان قالب همان فرم ثبت می‌کند؛ '
                                '«تعیین پیش‌فرض» آن را برای چاپ‌های بعدی انتخاب می‌کند (چند قالب می‌توانید داشته باشید).'))
        self.sample_rows = {}
        for cat, title, _kind in SAMPLE_FORMS:
            rb = QHBoxLayout()
            name = QLabel('■ ' + title)
            name.setMinimumWidth(250)
            rb.addWidget(name)
            rb.addWidget(button('دریافت نمونه (Word)', 'secondary', lambda _=False, c=cat: self.sample_form(c), 'download'))
            rb.addWidget(button('بارگذاری قالب این فرم', 'secondary', lambda _=False, c=cat: self.add_word(cat=c), 'upload'))
            rb.addWidget(button('تعیین پیش‌فرض', 'secondary', lambda _=False, c=cat: self.set_default_cat(c), 'check'))
            status = QLabel('')
            status.setObjectName('hint')
            rb.addWidget(status, 1)
            box.body.addLayout(rb)
            self.sample_rows[cat] = status
        v.addWidget(box)
        v.addStretch(1)
        return w

    # ------------------------------------------------ سربرگ ۳: متن‌های نمونه
    def _build_text_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        c2 = SectionBox('متن‌های نمونه (نامه، پروانه، صورتجلسه شورا)', 'edit')
        row = QHBoxLayout()
        row.addWidget(button('+ نمونه جدید', on_click=lambda: self.edit_text(None)))
        row.addStretch(1)
        c2.body.addLayout(row)
        self.text_list = QListWidget()
        self.text_list.setMinimumHeight(300)
        self.text_list.itemDoubleClicked.connect(lambda it: self.edit_text(it.data(Qt.ItemDataRole.UserRole)))
        c2.body.addWidget(self.text_list)
        c2.body.addWidget(hint('برای ویرایش، روی نمونه دابل‌کلیک کنید. اگر چند نمونه‌ی «صورتجلسه شورا» دارید، قالب پیش‌فرض صورتجلسه از سربرگ «قالب‌های Word» انتخاب می‌شود.'))
        v.addWidget(c2)
        v.addStretch(1)
        return w

    # ------------------------------------------------------------ refresh
    def refresh(self):
        db = self.ctx.repo.db
        fcat = str(self.cat_filter.currentData() or '')
        self.word_list.clear()
        for t in sorted(db['dt'], key=lambda x: (TP.CAT_LABEL.get(x.get('cat'), 'سایر'), x.get('n') or '')):
            if fcat and t.get('cat') != fcat:
                continue
            is_def = str(TP.default_tpl(db, t.get('cat'))) == str(t.get('id'))
            mark = '★ پیش‌فرض — ' if is_def else ''
            it = QListWidgetItem('%s[%s] %s — %s' % (mark, TP.CAT_LABEL.get(t.get('cat'), 'نامه'), t['n'],
                                                     '، '.join(t.get('vars') or []) or 'بدون متغیر'))
            it.setData(Qt.ItemDataRole.UserRole, str(t.get('id')))
            self.word_list.addItem(it)
        self.word_status.setText('پیش‌فرض فعلی هر دسته: ' + ' · '.join(
            '%s: %s' % (lbl, TP.default_label(db, k)) for k, lbl in TP.CATS[:5]))
        for cat, _title, _kind in SAMPLE_FORMS:
            lab = self.sample_rows.get(cat)
            if lab is not None:
                lab.setText('پیش‌فرض فعلی: %s' % TP.default_label(db, cat))
        self.text_list.clear()
        for t in db['tpl']:
            it = QListWidgetItem('[%s] %s' % (TP.CAT_LABEL.get(t.get('cat'), 'نامه'), t['n']))
            it.setData(Qt.ItemDataRole.UserRole, t['id'])
            self.text_list.addItem(it)

    # ------------------------------------------------------------ قالب‌های Word
    def _selected_tid(self):
        it = self.word_list.currentItem()
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def _pick_cat(self, default=''):
        if default:
            return default
        k, ok = self._ask_cat()
        return k if ok else None

    def _ask_cat(self):
        from .qt import QInputDialog
        labels = [lbl for _k, lbl in TP.CATS]
        lbl, ok = QInputDialog.getItem(self, 'دسته‌ی قالب', 'این قالب برای کدام فرم است؟', labels, 0, False)
        if not ok:
            return None, False
        return dict((lbl2, k) for k, lbl2 in TP.CATS).get(lbl, 'letter'), True

    def add_word(self, cat=None):
        if callable(cat):
            cat = None
        cat = cat or self.cat_filter.currentData() or None
        if not cat:
            cat, ok = self._ask_cat()
            if not ok:
                return
        path = pick_open(self, 'انتخاب فایل Word', 'Word (*.docx)')
        if not path:
            return
        try:
            with open(path, 'rb') as f:
                entry = files.add_word_template(f.read(), path.replace('\\', '/').split('/')[-1], cat)
        except Exception as e:
            warn(self, str(e) or 'بارگذاری فایل Word ممکن نشد. فقط فایل docx پشتیبانی می‌شود.')
            return
        self.ctx.repo.pull()
        self.ctx.repo.db['dt'].append(entry)
        self.ctx.repo.save()
        info(self, 'قالب بارگذاری شد؛ با «تعیین پیش‌فرض» برای چاپ‌های بعدی انتخابش کنید.')
        self.refresh()

    def set_default(self):
        tid = self._selected_tid()
        if not tid:
            warn(self, 'یک قالب را از فهرست انتخاب کنید.')
            return
        self.set_default_tid(tid)

    def set_default_tid(self, tid):
        t = find(self.ctx.repo.db['dt'], tid)
        if not t:
            warn(self, 'قالب پیدا نشد.')
            return
        self.ctx.repo.pull()
        TP.set_default(self.ctx.repo.db, t.get('cat'), tid)
        self.ctx.repo.save()
        info(self, '«%s» به‌عنوان پیش‌فرض فرم «%s» انتخاب شد.' % (t.get('n'), TP.CAT_LABEL.get(t.get('cat'), t.get('cat'))))
        self.refresh()

    def set_default_cat(self, cat):
        tid = self._selected_tid()
        db = self.ctx.repo.db
        if tid:
            t = find(db['dt'], tid)
            if t and t.get('cat') != cat:
                tid = None
        if not tid:
            # از همان دسته انتخاب کن
            cands = [t for t in db.get('dt') or [] if t.get('cat') == cat]
            if not cands:
                warn(self, 'هنوز قالبی برای «%s» بارگذاری نشده؛ اول «بارگذاری قالب این فرم» را بزنید.'
                     % TP.CAT_LABEL.get(cat, cat))
                return
            tid = str(cands[0]['id'])
        self.set_default_tid(tid)

    def clear_default(self):
        tid = self._selected_tid()
        db = self.ctx.repo.db
        t = find(db['dt'], tid) if tid else None
        cat = t.get('cat') if t else (self.cat_filter.currentData() or 'letter')
        self.ctx.repo.pull()
        TP.set_default(self.ctx.repo.db, cat, TP.INTERNAL)
        self.ctx.repo.save()
        info(self, 'پیش‌فرض «%s» برداشته شد؛ چاپ با قالب داخلی برنامه انجام می‌شود.' % TP.CAT_LABEL.get(cat, cat))
        self.refresh()

    def del_word(self):
        it = self.word_list.currentItem()
        if not it or not confirm(self, 'این قالب Word حذف شود؟'):
            return
        tid = it.data(Qt.ItemDataRole.UserRole)
        files.delete_word_template(tid)
        db = self.ctx.repo.db
        tomb(db, tid)
        db['dt'] = [t for t in db['dt'] if str(t['id']) != str(tid)]
        self.ctx.repo.save()
        self.refresh()

    # ------------------------------------------------------------ نمونه‌های فرم رسمی
    def sample_form(self, cat):
        try:
            name, spec = _sample_spec(self.ctx.repo.db, cat)
        except Exception as e:
            warn(self, 'ساخت نمونه ممکن نشد: %s' % e)
            return
        save_docx(self, name, spec)

    def starter(self):
        """نمونه‌ی آماده‌ی دسته‌ی انتخاب‌شده در فیلتر (یا نامه اگر «همه»)."""
        cat = str(self.cat_filter.currentData() or 'letter')
        if cat not in dict(TP.CATS):
            cat = 'letter'
        self.sample_form(cat)

    # ------------------------------------------------------------ متن‌های نمونه
    def edit_text(self, id_):
        t = find(self.ctx.repo.db['tpl'], id_) if id_ else None
        if TextTemplateDialog(self.ctx.repo, t, self).exec():
            self.refresh()
