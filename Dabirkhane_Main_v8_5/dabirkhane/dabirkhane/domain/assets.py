"""منطق دارایی‌ها و گردش امانت."""
import time
from .ids import new_id


def new_asset(name, code='', category='', location='', condition='', notes=''):
    if not str(name).strip():
        raise ValueError('نام کالا الزامی است.')
    return {'id': new_id(), 'name': str(name).strip(), 'code': str(code).strip(),
            'category': str(category).strip(), 'location': str(location).strip(),
            'condition': str(condition).strip(), 'notes': str(notes).strip(), 'active': True}


def new_loan(asset_id, receiver, handover_date, due_date, condition='', notes='', receiver_type='شخص حقیقی'):
    if not asset_id or not str(receiver).strip() or not str(handover_date).strip() or not str(due_date).strip():
        raise ValueError('کالا، تحویل‌گیرنده، تاریخ تحویل و موعد بازگشت الزامی است.')
    return {'id': new_id(), 'asset_id': asset_id, 'receiver': str(receiver).strip(),
            'receiver_type': receiver_type, 'handover_date': str(handover_date), 'due_date': str(due_date),
            'condition_out': str(condition), 'notes': str(notes), 'returned': False,
            'return_date': '', 'condition_in': '', 'return_notes': ''}


def mark_return(loan, return_date, condition_in='', notes=''):
    if loan.get('returned'):
        raise ValueError('این امانت قبلاً برگشت خورده است.')
    if not str(return_date).strip():
        raise ValueError('تاریخ بازگشت الزامی است.')
    loan.update(returned=True, return_date=str(return_date), condition_in=str(condition_in), return_notes=str(notes))
    return loan


def outstanding(loans):
    return [x for x in loans or [] if not x.get('returned')]
