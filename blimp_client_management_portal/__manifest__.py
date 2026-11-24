{
    'name': 'BLIMP Client Management Portal (Phase 4C)',
    'summary': 'Manager-only directory, edit and archive for invoice and quotation clients',
    'version': '19.0.1.0.0',
    'category': 'Human Resources',
    'license': 'LGPL-3',
    'depends': ['hr_invoice_management', 'blimp_quotation_management', 'hr_employee_portal'],
    'data': ['views/client_portal.xml'],
    'installable': True,
    'application': False,
}
