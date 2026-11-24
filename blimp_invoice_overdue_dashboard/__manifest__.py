{
    'name': 'BLIMP Invoice Overdue & Dashboard (Phase 3B)',
    'version': '19.0.1.0.0',
    'summary': 'Safely identify late issued invoices and improve invoice dashboard filtering',
    'author': 'BLIMP',
    'category': 'Human Resources',
    'license': 'LGPL-3',
    'depends': ['hr_invoice_management', 'blimp_invoice_payment_management'],
    'data': [
        'data/overdue_cron.xml',
        'views/overdue_portal.xml',
        'views/overdue_backend.xml',
    ],
    'installable': True,
    'application': False,
}
