"""فهرست اموال دهیاری و ثبت/پیگیری امانت‌ها."""
from ..domain import assets as A
from ..domain.jalali import today
from ..domain.textutil import fa
from .helpers import button, confirm, info, warn, hint
from .qt import QDialog,QHBoxLayout,QLineEdit,QComboBox,QTableWidget,QTableWidgetItem,QHeaderView,QAbstractItemView,QVBoxLayout,QWidget
from .jdate import JalaliDateEdit
from ..domain import records as RC
from ..domain.schemas import SCHEMAS
from .module_page import RecordDialog, flag_of
from .charts import ChartCard
from .widgets import FlowGrid,SectionBox

class AssetDialog(QDialog):
 def __init__(self,parent=None):
  super().__init__(parent); self.setWindowTitle('ثبت مال دهیاری'); self.asset=None; self.resize(520,360); root=QVBoxLayout(self); g=FlowGrid()
  self.name=QLineEdit(); self.code=QLineEdit(); self.cat=QComboBox(); self.cat.addItems(['تجهیزات اداری','ابزار و ماشین‌آلات','وسایل نقلیه','اثاثیه','سایر']); self.loc=QLineEdit(); self.cond=QLineEdit(); self.note=QLineEdit()
  for l,w in [('نام مال',self.name),('کد اموال',self.code),('گروه',self.cat),('محل استقرار',self.loc),('وضعیت فعلی',self.cond),('توضیحات',self.note)]: g.add_field(l,w)
  root.addWidget(g); r=QHBoxLayout(); r.addWidget(button('ذخیره',on_click=self.save)); r.addWidget(button('انصراف','secondary',self.reject)); root.addLayout(r)
 def save(self):
  try:self.asset=A.new_asset(self.name.text(),self.code.text(),self.cat.currentText(),self.loc.text(),self.cond.text(),self.note.text())
  except Exception as e:warn(self,str(e));return
  self.accept()

class LoanDialog(QDialog):
 def __init__(self,assets,parent=None):
  super().__init__(parent); self.setWindowTitle('تحویل امانت'); self.loan=None; self.resize(560,420); root=QVBoxLayout(self); g=FlowGrid()
  self.asset=QComboBox()
  for x in assets:self.asset.addItem('%s (%s)'%(x.get('name'),x.get('code') or 'بدون کد'),x['id'])
  self.receiver=QLineEdit(); self.rtype=QComboBox(); self.rtype.addItems(['شخص حقیقی','دستگاه/سازمان']); self.hand=JalaliDateEdit(today()); self.due=JalaliDateEdit(today()); self.cond=QLineEdit(); self.note=QLineEdit()
  for l,w in [('مال موردنظر',self.asset),('تحویل‌گیرنده',self.receiver),('نوع تحویل‌گیرنده',self.rtype),('تاریخ تحویل',self.hand),('موعد بازگشت',self.due),('وضعیت هنگام تحویل',self.cond),('توضیحات',self.note)]:g.add_field(l,w)
  root.addWidget(g); r=QHBoxLayout(); r.addWidget(button('ثبت امانت',on_click=self.save));r.addWidget(button('انصراف','secondary',self.reject));root.addLayout(r)
 def save(self):
  try:self.loan=A.new_loan(self.asset.currentData(),self.receiver.text(),self.hand.value(),self.due.value(),self.cond.text(),self.note.text(),self.rtype.currentText())
  except Exception as e:warn(self,str(e));return
  self.accept()

class ReturnDialog(QDialog):
 def __init__(self,parent=None):
  super().__init__(parent);self.setWindowTitle('ثبت بازگشت مال');self.data=None;root=QVBoxLayout(self);g=FlowGrid();self.date=JalaliDateEdit(today());self.cond=QLineEdit();self.note=QLineEdit();g.add_field('تاریخ بازگشت',self.date);g.add_field('وضعیت هنگام بازگشت',self.cond);g.add_field('توضیحات/خسارت',self.note);root.addWidget(g);r=QHBoxLayout();r.addWidget(button('ثبت بازگشت',on_click=self.save));r.addWidget(button('انصراف','secondary',self.reject));root.addLayout(r)
 def save(self):self.data=(self.date.value(),self.cond.text(),self.note.text());self.accept()

class AssetsPage(QWidget):
 def __init__(self,ctx):
  super().__init__();self.ctx=ctx;root=QVBoxLayout(self)
  from .widgets import ChartPanel
  self.charts=ChartPanel('نمودارهای اموال')
  self.loc_chart=ChartCard('اموال بر اساس محل استقرار','chart'); self.loc_chart.setMinimumHeight(200)
  self.charts.body_layout.addWidget(self.loc_chart,1); root.addWidget(self.charts)
  box=SectionBox('اموال و امانت‌های دهیاری','briefcase');box.body.addWidget(hint('امانت دادن باعث حذف مال از فهرست دارایی‌ها نمی‌شود؛ سوابق هر نوبت تحویل و بازگشت نگهداری می‌شود.'))
  r=QHBoxLayout();r.addWidget(button('+ ثبت مال جدید',on_click=self.add_asset));r.addWidget(button('+ خرید کالا (سند هزینه + ثبت اموال)','secondary',self.new_purchase,'box'));r.addWidget(button('تحویل امانت',on_click=self.add_loan));r.addWidget(button('ثبت بازگشت','secondary',self.return_loan));r.addWidget(button('شناسنامه، تعمیرات و پیوست‌ها','secondary',self.details));r.addStretch(1);box.body.addLayout(r);root.addWidget(box)
  self.table=QTableWidget(0,8);self.table.setHorizontalHeaderLabels(['مال','کد','تحویل‌گیرنده','تاریخ تحویل','موعد بازگشت','وضعیت امانت','وضعیت فنی','هشدار سرویس']);self.table.itemDoubleClicked.connect(lambda it:self.details(it.row()));self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch);self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers);self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows);root.addWidget(self.table,1)
 def refresh(self):
  db=self.ctx.repo.db; assets=db.get('A',[]); loans=db.get('AM',[]); self._loan_ids=[]; self._asset_ids=[a['id'] for a in assets]; self.table.setRowCount(len(assets))
  try:
   from ..domain import chartdata as CD
   self.loc_chart.set_data(CD.asset_location(db))
  except Exception: pass
  for i,a in enumerate(assets):
   loan=next((x for x in reversed(loans) if str(x.get('asset_id'))==str(a['id']) and not x.get('returned')),None);self._loan_ids.append(loan.get('id') if loan else None)
   vals=[a.get('name',''),a.get('code',''),loan.get('receiver','') if loan else '—',fa(loan.get('handover_date','')) if loan else '—',fa(loan.get('due_date','')) if loan else '—',('امانت معوق' if loan and loan.get('due_date','')<today() else 'امانت داده‌شده') if loan else 'نزد دهیاری',a.get('tech_status') or '—',flag_of(SCHEMAS['A'],a)]
   for j,v in enumerate(vals):self.table.setItem(i,j,QTableWidgetItem(str(v)))
 def add_asset(self):
  d=AssetDialog(self)
  if d.exec():self.ctx.repo.pull();self.ctx.repo.db.setdefault('A',[]).append(d.asset);self.ctx.repo.save();self.refresh()
 def new_purchase(self):
  """خرید کالا: ثبت همزمان سند هزینه در امور مالی + مال در اموال (نسخه ۷٫۶)."""
  from .purchase_dialog import PurchaseDialog
  d=PurchaseDialog(self.ctx,self)
  if d.exec() and d.saved:self.refresh()
 def details(self,row=None):
  row=self.table.currentRow() if row in (None,False) else row
  if row<0 or row>=len(getattr(self,'_asset_ids',[])):info(self,'ابتدا یک مال را از فهرست انتخاب کنید.');return
  self.ctx.repo.pull(); a=RC.find(self.ctx.repo.db.get('A'),self._asset_ids[row]) if hasattr(RC,'find') else None
  if a is None:warn(self,'این مال دیگر وجود ندارد.');self.refresh();return
  if RecordDialog(self.ctx,SCHEMAS['A'],a,self).exec():self.refresh()
 def open_record(self,rid):
  self.refresh()
  if rid in getattr(self,'_asset_ids',[]):self.details(self._asset_ids.index(rid))
 def add_loan(self):
  assets=self.ctx.repo.db.get('A',[]); available=[a for a in assets if not any(str(x.get('asset_id'))==str(a['id']) and not x.get('returned') for x in self.ctx.repo.db.get('AM',[]))]
  if not available:info(self,'مال آزادی برای امانت دادن وجود ندارد. ابتدا مال جدید ثبت کنید یا امانت قبلی را برگشت بزنید.');return
  d=LoanDialog(available,self)
  if d.exec():self.ctx.repo.pull();self.ctx.repo.db.setdefault('AM',[]).append(d.loan);self.ctx.repo.save();self.refresh()
 def return_loan(self):
  row=self.table.currentRow()
  if row<0 or row>=len(self._loan_ids) or not self._loan_ids[row]:info(self,'برای این مال امانت فعالی ثبت نشده است.');return
  loan=next((x for x in self.ctx.repo.db.get('AM',[]) if str(x.get('id'))==str(self._loan_ids[row])),None)
  d=ReturnDialog(self)
  if d.exec():
   try:A.mark_return(loan,*d.data)
   except Exception as e:warn(self,str(e));return
   self.ctx.repo.save();self.refresh()
