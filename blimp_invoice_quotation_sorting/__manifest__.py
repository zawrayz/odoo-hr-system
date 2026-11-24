{
    'name': 'BLIMP Invoice & Quotation Sortable Lists',
    'version': '19.0.1.0.0',
    'summary': 'Toggle chronological and number sorting across paginated admin lists',
    'author': 'BLIMP',
    'license': 'LGPL-3',
    'category': 'Human Resources',
    'depends': [
        'hr_invoice_management',
        'blimp_quotation_management',
        'blimp_invoice_overdue_dashboard',
    ],
    'data': [],
    'assets': {
        'web.assets_frontend': [
            'blimp_invoice_quotation_sorting/static/src/css/sorting.css',
            'blimp_invoice_quotation_sorting/static/src/js/sorting.js',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}
