{
    'name': 'BLIMP Invoice Payment Management (Phase 3A)',
    'version': '19.0.1.0.0',
    'summary': 'Record partial/full invoice payments with immutable ledger and audit history',
    'category': 'Human Resources',
    'author': 'BLIMP',
    'license': 'LGPL-3',
    'depends': ['hr_invoice_management', 'blimp_quotation_invoice_bridge'],
    'data': [
        'security/ir.model.access.csv',
        'views/payment_invoice_portal.xml',
        'views/payment_backend.xml',
    ],
    'installable': True,
    'application': False,
}
