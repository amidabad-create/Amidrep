# -*- coding: utf-8 -*-
"""خرید کالا و تجهیزات: با یک اقدام، هم سند هزینه در امور مالی ثبت می‌شود و هم مال در اموال و تأسیسات.

مطابق بند ۲۵ فصل سوم بخشنامه بودجه ۱۴۰۵، اموال منقول به ارزش حداقل ۳۰٬۰۰۰٬۰۰۰ ریال باید در دفاتر اموال
ثبت شود؛ این ماژول ثبت همزمان دو سو را خودکار می‌کند تا هزینه و دارایی همیشه با هم و بدون کار تکراری ثبت شوند.
"""
from . import records as RC
from .schemas import SCHEMAS
from .textutil import num


def create_purchase(db, data, user=None):
    """ثبت همزمان خرید کالا: سند هزینه (FN) + مال (A). خروجی: (سند مالی، مال).

    data: {'name', 'amount', 'date', 'category', 'asset_kind', 'location', 'custodian',
           'serial', 'party', 'method', 'doc_no', 'notes'}
    """
    name = str(data.get('name') or '').strip()
    if not name:
        raise ValueError('نام کالا / تجهیزات را وارد کنید.')
    amount = int(num(data.get('amount')))
    if amount <= 0:
        raise ValueError('مبلغ خرید باید بیشتر از صفر باشد.')
    date = str(data.get('date') or '').strip()
    if not date:
        raise ValueError('تاریخ خرید را وارد کنید.')

    # ---- سند هزینه در امور مالی
    fn = RC.new_record(db, SCHEMAS['FN'], user, numbered=True)
    fn.update(date=date, kind='هزینه', category=str(data.get('category') or ''),
              party=str(data.get('party') or 'فروشنده کالا'), amount=str(amount),
              method=str(data.get('method') or 'نقد'), doc_no=str(data.get('doc_no') or ''),
              desc='خرید کالا و تجهیزات: %s (ثبت خودکار مال در بخش اموال)' % name)
    RC.upsert(db, SCHEMAS['FN'], fn)

    # ---- ثبت مال در اموال و تأسیسات
    asset = RC.new_record(db, SCHEMAS['A'], user, numbered=False)
    asset.update(name=name, asset_kind=str(data.get('asset_kind') or 'اموال و تجهیزات'),
                 category=str(data.get('category') or ''), location=str(data.get('location') or ''),
                 custodian=str(data.get('custodian') or ''), serial=str(data.get('serial') or ''),
                 purchase_date=date, purchase_price=str(amount), tech_status='سالم',
                 notes='ثبت همزمان با سند مالی شماره %s مورخ %s (خرید کالا)'
                       % (fn.get('no') or '—', date))
    RC.upsert(db, SCHEMAS['A'], asset)
    return fn, asset
