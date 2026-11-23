"""Validated, private supporting-file uploads for BLIMP quotations and invoices."""
import base64
import os

from odoo.exceptions import ValidationError
from odoo.http import request, content_disposition

MAX_FILES = 5
MAX_BYTES_EACH = 10 * 1024 * 1024
MAX_BYTES_TOTAL = 25 * 1024 * 1024
MIME_TYPES = {'.pdf': 'application/pdf', '.png': 'image/png',
              '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp'}


def _verify_signature(suffix, content):
    if suffix == '.pdf':
        return content.startswith(b'%PDF-')
    if suffix == '.png':
        return content.startswith(b'\x89PNG\r\n\x1a\n')
    if suffix in ('.jpg', '.jpeg'):
        return content.startswith(b'\xff\xd8\xff')
    if suffix == '.webp':
        return content[:4] == b'RIFF' and content[8:12] == b'WEBP'
    return False


def read_uploads():
    """Read in-memory only after native form validation; no write on failure.

    Upload limits are defense in depth; production reverse proxy must independently
    enforce a request-body limit. Private documents are not made public by this code.
    """
    files = request.httprequest.files.getlist('blimp_supporting_files')
    files = [obj for obj in files if obj and obj.filename]
    if len(files) > MAX_FILES:
        raise ValidationError('Upload at most 5 supporting files at a time.')
    result = []
    combined = 0
    for obj in files:
        name = str(obj.filename).replace('\\', '/').split('/')[-1].strip()
        name = ''.join(ch for ch in name if 31 < ord(ch) < 127)
        if not name or len(name) > 180 or name in ('.', '..'):
            raise ValidationError('Invalid supporting file name.')
        suffix = os.path.splitext(name)[1].lower()
        if suffix not in MIME_TYPES:
            raise ValidationError('Only PDF, PNG, JPG/JPEG and WebP files are supported.')
        data = obj.stream.read(MAX_BYTES_EACH + 1)
        if not data or len(data) > MAX_BYTES_EACH:
            raise ValidationError('Supporting file must be 10 MB or less and non-empty.')
        if not _verify_signature(suffix, data):
            raise ValidationError('The uploaded file content does not match its extension.')
        combined += len(data)
        if combined > MAX_BYTES_TOTAL:
            raise ValidationError('Supporting files must total no more than 25 MB per submission.')
        result.append((name, MIME_TYPES[suffix], base64.b64encode(data).decode('ascii')))
    return result


def save_uploads(record, upload_list):
    """Attach private ir.attachment records to the correct Odoo document."""
    for name, mimetype, encoded in upload_list:
        att = request.env['ir.attachment'].sudo().create({
            'name': name,
            'type': 'binary',
            'datas': encoded,
            'res_model': record._name,
            'res_id': record.id,
            'mimetype': mimetype,
            'public': False,
        })
        # A sudo call is necessary for controlled portal HR manager access.
        record.sudo().with_context(skip_invoice_history=True, skip_quotation_history=True).write({
            'attachment_ids': [(4, att.id)],
        })


def private_file_response(record, attachment_id):
    """Require membership in the document's attachment set on every download."""
    try:
        doc_id = int(attachment_id)
    except (TypeError, ValueError):
        return request.not_found()
    matches = record.sudo().attachment_ids.filtered(lambda a: a.id == doc_id and a.type == 'binary')
    if not matches:
        return request.not_found()
    att = matches[0]
    filename = (att.name or 'attachment').replace('\r', '').replace('\n', '')
    mime = att.mimetype if att.mimetype in MIME_TYPES.values() else 'application/octet-stream'
    return request.make_response(base64.b64decode(att.datas or ''), headers=[
        ('Content-Type', mime),
        ('Content-Disposition', content_disposition(filename)),
        ('Cache-Control', 'private, no-store'),
        ('X-Content-Type-Options', 'nosniff'),
    ])
