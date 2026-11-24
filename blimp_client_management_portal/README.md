# BLIMP Client Management Portal — LOCAL Phase 4C

A new portal-only Odoo 19 addon; it changes no source file in existing modules.

Admin (HR Manager) portal paths:
- `/my/hr/admin/clients` — directory, search, active/archived filters and linked-record counts.
- `/my/hr/admin/clients/create` — create client, preventing accidental same-name duplicates.
- `/my/hr/admin/clients/<id>` — client details and linked quotation/invoice lists.
- `/my/hr/admin/clients/<id>/edit` — update name, contact person, address, NTN, email, phone.
- `/my/hr/admin/clients/<id>/toggle-active` — archive/reactivate without deleting records.

Client editing does not overwrite historical invoice client_name snapshots: existing invoice links (client_id) stay intact. Quotation links stay intact. The portal uses manager authorization, POST+CSRF for changes, and field allowlists. It does not delete client or finance records. `sudo` is only used after verifying the manager group.

Installation: copy addon, restart LOCAL Odoo, Update Apps List, install `blimp_client_management_portal`. No existing addon upgrade required. Test on a disposable QA client, not a real client.
