{
    'name': 'BLIMP Quotation / Estimate Management',
    'version': '19.0.1.0.0',
    'summary': 'Phase 2A: quotations and approval history for BLIMP invoice clients',
    'category': 'Human Resources',
    'author': 'BLIMP',
    'license': 'LGPL-3',
    'depends': ['hr_invoice_management', 'hr_employee_portal'],
    'data': [
        'security/ir.model.access.csv',
        'data/quotation_sequence.xml',
        'views/quotation_views.xml',
        'views/quotation_portal.xml',
        'report/quotation_report.xml',
    ],
    'installable': True,
    'application': False,
}
