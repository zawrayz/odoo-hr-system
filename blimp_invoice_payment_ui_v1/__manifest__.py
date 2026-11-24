{
    'name': 'BLIMP Invoice Payment UI — Bank / Cash & Cheque Details',
    'version': '19.0.1.0.0',
    'category': 'Human Resources',
    'summary': 'Two-stage Bank/Cash selection with cheque bank-details dialog',
    'license': 'LGPL-3',
    'depends': ['hr_invoice_management', 'blimp_invoice_payment_management'],
    'assets': {
        'web.assets_frontend': [
            'blimp_invoice_payment_ui_v1/static/src/css/payment_ui.css',
            'blimp_invoice_payment_ui_v1/static/src/js/payment_ui.js',
        ],
    },
    'installable': True,
    'application': False,
    'auto_install': False,
}
