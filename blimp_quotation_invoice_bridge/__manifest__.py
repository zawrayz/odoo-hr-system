{
    'name': 'BLIMP Approved Quotation to Invoice',
    'version': '19.0.1.0.0',
    'summary': 'Phase 2B: create a linked invoice from an approved quotation',
    'category': 'Human Resources',
    'author': 'BLIMP',
    'license': 'LGPL-3',
    'depends': ['blimp_quotation_management', 'hr_invoice_management'],
    'data': [
        'views/bridge_quotation_portal.xml',
        'views/bridge_invoice_portal.xml',
        'views/bridge_backend.xml',
        'report/bridge_invoice_report.xml',
    ],
    'installable': True,
    'application': False,
}
