/** @odoo-module **/

// BLIMP sortable finance lists. Sorting happens server-side via the model addon;
// this frontend adds accessible header controls and preserves query parameters.
(function () {
    'use strict';
    const path = window.location.pathname.replace(/\/$/, '');
    const type = path === '/my/hr/admin/invoices' ? 'invoice'
        : path === '/my/hr/admin/quotations' ? 'quotation' : null;
    if (!type) return;

    const names = type === 'invoice'
        ? {'Invoice #': 'number', 'Issue Date': 'date', 'Due Date': 'due'}
        : {'Quotation #': 'number', 'Date': 'date', 'Quotation Date': 'date'};
    const params = new URLSearchParams(window.location.search);
    const selected = params.get('sort');
    const selectedDir = params.get('dir');
    const sortValid = Object.values(names).includes(selected) &&
        ['asc', 'desc'].includes(selectedDir);

    function start() {
        const tables = Array.from(document.querySelectorAll('table'));
        const table = type === 'invoice'
            ? document.querySelector('table.hr-invoice-list-table') || tables.find(t =>
                t.tHead && Array.from(t.tHead.querySelectorAll('th')).some(th => th.textContent.trim() === 'Invoice #'))
            : tables.find(t => t.tHead &&
                Array.from(t.tHead.querySelectorAll('th')).some(th => th.textContent.trim() === 'Quotation #'));
        if (!table || !table.tHead) return;

        for (const th of table.tHead.querySelectorAll('th')) {
            const label = th.textContent.trim().replace(/\s+/g, ' ');
            const key = names[label];
            if (!key || th.querySelector('.blimp-sort-trigger')) continue;
            const active = sortValid && selected === key;
            const trigger = document.createElement('button');
            trigger.type = 'button';
            trigger.className = 'blimp-sort-trigger' + (active ? ' is-active' : '');
            trigger.setAttribute('aria-label', 'Sort by ' + label +
                (active && selectedDir === 'desc' ? ' ascending' : ' descending'));
            trigger.title = 'Click to sort by ' + label;

            const caption = document.createElement('span');
            caption.textContent = label;
            const arrow = document.createElement('span');
            arrow.className = 'blimp-sort-arrow';
            arrow.setAttribute('aria-hidden', 'true');
            arrow.textContent = active ? (selectedDir === 'desc' ? '▼' : '▲') : '↕';
            trigger.append(caption, arrow);
            th.textContent = '';
            th.appendChild(trigger);
            if (active) th.setAttribute('aria-sort', selectedDir === 'desc' ? 'descending' : 'ascending');
            trigger.addEventListener('click', () => {
                const next = new URL(window.location.href);
                const direction = active && selectedDir === 'desc' ? 'asc' : 'desc';
                next.searchParams.set('sort', key);
                next.searchParams.set('dir', direction);
                next.searchParams.delete('page');
                window.location.assign(next.toString());
            });
        }

        if (sortValid) {
            // Existing server-generated pagination lacks sorting parameters.
            // Carry them forward without changing filters or route destinations.
            for (const link of document.querySelectorAll('a[href]')) {
                const url = new URL(link.getAttribute('href'), window.location.href);
                if (url.origin !== window.location.origin || url.pathname.replace(/\/$/, '') !== path) continue;
                url.searchParams.set('sort', selected);
                url.searchParams.set('dir', selectedDir);
                link.href = url.pathname + url.search + url.hash;
            }
            // Preserve sort choice when a user applies a new filter.
            for (const form of document.querySelectorAll('form[method="get"], form[method="GET"]')) {
                const action = new URL(form.getAttribute('action') || window.location.href, window.location.href);
                if (action.pathname.replace(/\/$/, '') !== path) continue;
                for (const [name, value] of [['sort', selected], ['dir', selectedDir]]) {
                    let hidden = form.querySelector('input[type="hidden"][name="' + name + '"]');
                    if (!hidden) {
                        hidden = document.createElement('input');
                        hidden.type = 'hidden';
                        hidden.name = name;
                        form.appendChild(hidden);
                    }
                    hidden.value = value;
                }
            }
        }
    }
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', start, {once: true});
    } else {
        start();
    }
})();
