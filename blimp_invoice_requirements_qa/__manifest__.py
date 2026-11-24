{
    'name': 'BLIMP Invoice Requirements Completion (Phase 4C)',
    'version': '19.0.1.0.0',
    'summary': 'Display paid amounts on invoice lists without changing financial records',
    'author': 'BLIMP',
    'license': 'LGPL-3',
    'category': 'Human Resources',
    'depends': [
        'hr_invoice_management',
        'blimp_invoice_payment_management',
        'blimp_invoice_overdue_dashboard',
        'blimp_financial_integrity',
    ],
    'data': ['views/invoice_paid_column.xml'],
    'installable': True,
    'application': False,
    'auto_install': False,
}
