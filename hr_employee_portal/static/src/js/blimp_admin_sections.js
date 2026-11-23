/** BLIMP ADMIN SECTIONS V1 — navigation-only; no RPCs, backend, or data changes. */
(function () {
  'use strict';

  function categoryFor(link) {
    var raw = link.getAttribute('href') || '';
    var url;
    try { url = new URL(raw, window.location.href); }
    catch (_) { return null; }
    if (url.origin !== window.location.origin) return null;
    var path = url.pathname.replace(/\/$/, '') || '/';
    if (path === '/my/hr/admin') return 'dashboard';
    // Payroll is HR even though the existing payroll URL contains /finance/.
    if (/\/finance\/hr\/payroll(?:\/|$)/.test(path) || /\/payslips(?:\/|$)/.test(path) || /\/(?:tax-calculator|tax-rates)(?:\/|$)/.test(path)) return 'hr';
    if (/\/assets?(?:\/|$)|\/inventory(?:\/|$)|\/asset-audit(?:\/|$)/.test(path)) return 'assets';
    if (/\/finance(?:\/|$)|\/clients?(?:\/|$)|\/quotations?(?:\/|$)|\/invoices?(?:\/|$)|\/petty-cash(?:\/|$)/.test(path)) return 'finance';
    if (path.startsWith('/my/hr/admin/')) return 'hr';
    return null;
  }

  function currentCategory() {
    var p = window.location.pathname.replace(/\/$/, '');
    var params = new URLSearchParams(window.location.search);
    if (p === '/my/hr/admin') {
      var requested = params.get('section');
      return ['finance', 'hr', 'assets'].includes(requested) ? requested : '';
    }
    if (/\/finance\/hr\/payroll(?:\/|$)/.test(p) || /\/payslips(?:\/|$)/.test(p)) return 'hr';
    if (/\/assets?(?:\/|$)/.test(p)) return 'assets';
    if (/\/finance(?:\/|$)|\/clients?(?:\/|$)|\/quotations?(?:\/|$)|\/invoices?(?:\/|$)/.test(p)) return 'finance';
    if (p.startsWith('/my/hr/admin/')) return 'hr';
    return '';
  }

  function makeSection(kind, icon, label, expanded) {
    var trigger = document.createElement('a');
    trigger.href = '/my/hr/admin?section=' + kind;
    trigger.className = 'hr-sidebar-link blimp-admin-section-trigger' + (expanded ? ' active' : '');
    trigger.setAttribute('aria-expanded', expanded ? 'true' : 'false');
    trigger.setAttribute('aria-controls', 'blimp-admin-tree-' + kind);
    trigger.setAttribute('data-section', kind);
    var i = document.createElement('i'); i.className = 'fa fa-' + icon;
    var title = document.createElement('span'); title.textContent = label;
    var arrow = document.createElement('i'); arrow.className = 'fa fa-chevron-' + (expanded ? 'down' : 'right') + ' blimp-section-chevron';
    trigger.append(i, title, arrow);
    var tree = document.createElement('div');
    tree.id = 'blimp-admin-tree-' + kind;
    tree.className = 'blimp-admin-section-tree';
    tree.hidden = !expanded;
    return { trigger: trigger, tree: tree };
  }

  function install() {
    var sidebar = document.querySelector('.hr-sidebar-menu[data-blimp-role="admin"]');
    if (!sidebar || sidebar.dataset.blimpSectionsReady) return;

    // Work with what Odoo actually renders, including QWeb-inherited menus.
    // Inherited permissions are unchanged; links not rendered cannot be moved.
    var links = Array.from(sidebar.querySelectorAll('a[href]'));
    var home = links.find(function (a) { return categoryFor(a) === 'dashboard'; });
    if (!home) return; // fail open, leaving the original menu intact
    var selected = currentCategory();
    var sets = {
      finance: makeSection('finance', 'money', 'Finance', selected === 'finance'),
      hr: makeSection('hr', 'users', 'HR', selected === 'hr'),
      assets: makeSection('assets', 'cubes', 'Assets', selected === 'assets')
    };
    var counts = { finance: 0, hr: 0, assets: 0 };
    var leftovers = [];
    links.forEach(function (a) {
      if (a === home) return;
      var group = categoryFor(a);
      if (!group || !sets[group]) { leftovers.push(a); return; }
      if (a.getAttribute('href') === '/my/hr/admin/finance') {
        var label = a.querySelector('span');
        if (label) label.textContent = 'Petty Cash Overheads';
      }
      a.classList.add('blimp-admin-leaf');
      sets[group].tree.appendChild(a);
      counts[group]++;
    });
    // Keep unrecognized links reachable instead of silently dropping them.
    // They appear under HR until mapped in a future source-compatible update.
    leftovers.forEach(function (a) {
      a.classList.add('blimp-admin-leaf');
      sets.hr.tree.appendChild(a);
      counts.hr++;
    });

    // BLIMP FINANCE INVOICES TREE V2: nest existing permitted finance links.
    // Match exact index routes to avoid moving detail/create/edit action links.
    // No new Odoo routes, permissions, or server calls are introduced.
    var invoiceItems = [
      { path: '/my/hr/admin/clients', label: 'Clients' },
      { path: '/my/hr/admin/invoices', label: 'Invoices' },
      { path: '/my/hr/admin/quotations', label: 'Quotations' }
    ];
    var invoiceLinks = [];
    invoiceItems.forEach(function (item) {
      var anchor = Array.from(sets.finance.tree.querySelectorAll('a[href]')).find(function (a) {
        try {
          var u = new URL(a.getAttribute('href'), window.location.href);
          return u.origin === window.location.origin && u.pathname.replace(/\/$/, '') === item.path;
        } catch (_) { return false; }
      });
      if (anchor) invoiceLinks.push({ item: item, anchor: anchor });
    });
    if (invoiceLinks.length) {
      var invoiceGroup = document.createElement('div');
      invoiceGroup.className = 'blimp-admin-invoices-group';
      var invoiceToggle = document.createElement('button');
      invoiceToggle.type = 'button';
      invoiceToggle.className = 'blimp-admin-invoices-trigger';
      invoiceToggle.setAttribute('aria-controls', 'blimp-admin-invoices-children');
      var invoiceIcon = document.createElement('i');
      invoiceIcon.className = 'fa fa-file-text-o';
      invoiceIcon.setAttribute('aria-hidden', 'true');
      var invoiceLabel = document.createElement('span');
      invoiceLabel.textContent = 'Invoices';
      var invoiceChevron = document.createElement('i');
      invoiceChevron.className = 'fa fa-chevron-down blimp-admin-invoices-chevron';
      invoiceChevron.setAttribute('aria-hidden', 'true');
      invoiceToggle.append(invoiceIcon, invoiceLabel, invoiceChevron);
      var invoiceChildren = document.createElement('div');
      invoiceChildren.id = 'blimp-admin-invoices-children';
      invoiceChildren.className = 'blimp-admin-invoices-children';
      invoiceLinks.forEach(function (entry) {
        var labelSpan = entry.anchor.querySelector('span');
        if (labelSpan) labelSpan.textContent = entry.item.label;
        entry.anchor.classList.add('blimp-admin-invoice-child');
        invoiceChildren.appendChild(entry.anchor);
      });
      var expanded = selected === 'finance';
      invoiceToggle.setAttribute('aria-expanded', expanded ? 'true' : 'false');
      invoiceChildren.hidden = !expanded;
      invoiceChevron.className = 'fa fa-chevron-' + (expanded ? 'down' : 'right') + ' blimp-admin-invoices-chevron';
      invoiceToggle.addEventListener('click', function () {
        var open = invoiceToggle.getAttribute('aria-expanded') !== 'true';
        invoiceToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
        invoiceChildren.hidden = !open;
        invoiceChevron.className = 'fa fa-chevron-' + (open ? 'down' : 'right') + ' blimp-admin-invoices-chevron';
      });
      invoiceGroup.append(invoiceToggle, invoiceChildren);
      sets.finance.tree.prepend(invoiceGroup);
    }

    // BLIMP NESTED FINANCE / HR TREES V3.
    // Group only links already rendered by Odoo; never create permissions/routes.
    // The original parent link remains clickable; its chevron expands children.
    function linkPath(anchor) {
      try {
        var u = new URL(anchor.getAttribute('href'), window.location.href);
        return u.origin === window.location.origin ? u.pathname.replace(/\/$/, '') : null;
      } catch (_) { return null; }
    }

    function nestExistingLinks(tree, parentPath, childPaths, branchKey) {
      // Scope to original direct leaf anchors to keep this pass idempotent.
      var direct = Array.from(tree.children).filter(function (node) {
        return node.tagName === 'A' && node.hasAttribute('href');
      });
      var parent = direct.find(function (a) { return linkPath(a) === parentPath; });
      if (!parent) return;
      var children = direct.filter(function (a) {
        return a !== parent && childPaths.includes(linkPath(a));
      });
      if (!children.length) return;

      var wrapper = document.createElement('div');
      wrapper.className = 'blimp-admin-branch';
      wrapper.setAttribute('data-blimp-branch', branchKey);
      var row = document.createElement('div');
      row.className = 'blimp-admin-branch-row';
      var toggle = document.createElement('button');
      toggle.type = 'button';
      toggle.className = 'blimp-admin-branch-toggle';
      toggle.setAttribute('aria-label', 'Toggle ' + parent.textContent.trim() + ' submenu');
      var childId = 'blimp-admin-branch-' + branchKey;
      toggle.setAttribute('aria-controls', childId);
      var chev = document.createElement('i');
      chev.setAttribute('aria-hidden', 'true');
      toggle.appendChild(chev);
      var inner = document.createElement('div');
      inner.id = childId;
      inner.className = 'blimp-admin-branch-children';

      // Insert before the parent to keep the original menu location.
      tree.insertBefore(wrapper, parent);
      parent.classList.add('blimp-admin-branch-parent');
      row.append(parent, toggle);
      children.forEach(function (child) {
        child.classList.add('blimp-admin-branch-child');
        inner.appendChild(child);
      });
      wrapper.append(row, inner);

      // Expand the currently selected section and any active/current submenu.
      var selectedSection = branchKey === 'finance-overview' ? 'finance' : 'hr';
      var hasCurrentChild = children.some(function (a) {
        if (a.classList.contains('active')) return true;
        var p = window.location.pathname.replace(/\/$/, '');
        return linkPath(a) === p;
      });
      var expanded = selected === selectedSection || hasCurrentChild;
      function setExpanded(open) {
        toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
        inner.hidden = !open;
        chev.className = 'fa fa-chevron-' + (open ? 'down' : 'right');
        toggle.setAttribute('aria-label', (open ? 'Collapse ' : 'Expand ') + parent.textContent.trim() + ' submenu');
      }
      setExpanded(expanded);
      toggle.addEventListener('click', function () {
        setExpanded(toggle.getAttribute('aria-expanded') !== 'true');
      });
    }

    // Finance: Petty Cash Overheads remains a link; its subitems are the petty cash accounts.
    nestExistingLinks(sets.finance.tree,
      '/my/hr/admin/finance',
      ['/my/hr/admin/finance/petty-cash'],
      'finance-overview');

    // HR: Task Reports remains a link; Late Report Access becomes its child.
    nestExistingLinks(sets.hr.tree,
      '/my/hr/admin/task-reports',
      ['/my/hr/admin/late-access'],
      'task-reports');

    // HR: consolidate both existing Payroll pages and tax tools under one tree.
    nestExistingLinks(sets.hr.tree,
      '/my/hr/admin/payslips',
      ['/my/hr/admin/finance/hr/payroll',
       '/my/hr/admin/payslips/tax-calculator',
       '/my/hr/admin/payslips/tax-rates'],
      'payroll-management');

    sidebar.replaceChildren(home);
    home.classList.add('blimp-admin-root-link');
    ['finance', 'hr', 'assets'].forEach(function (key) {
      sidebar.append(sets[key].trigger, sets[key].tree);
      if (!counts[key]) {
        var note = document.createElement('div');
        note.className = 'blimp-admin-no-links';
        note.textContent = 'No permitted ' + (key === 'hr' ? 'HR' : key) + ' pages available';
        sets[key].tree.appendChild(note);
      }
    });

    sidebar.dataset.blimpSectionsReady = '1';
    document.querySelectorAll('.blimp-admin-category-card[data-section]').forEach(function (card) {
      card.classList.toggle('blimp-admin-category-active', card.dataset.section === selected);
    });

    // The root dashboard retains its existing widgets. Selecting a category
    // shows only that category's links in the main area, not HR-only widgets
    // while the manager is browsing Finance or Assets.
    var cardRow = document.querySelector('.blimp-admin-category-cards');
    if (selected && cardRow && sets[selected]) {
      var sibling = cardRow.nextElementSibling;
      while (sibling) {
        sibling.hidden = true;
        sibling = sibling.nextElementSibling;
      }
      var panel = document.createElement('section');
      panel.className = 'blimp-admin-category-panel';
      var heading = document.createElement('h3');
      heading.textContent = selected === 'hr' ? 'HR' : selected === 'assets' ? 'Assets' : 'Finance';
      panel.appendChild(heading);
      var descr = document.createElement('p');
      descr.textContent = 'Choose a module to open its management page.';
      panel.appendChild(descr);
      var actionRow = document.createElement('div');
      actionRow.className = 'blimp-admin-category-quicklinks';
      Array.from(sets[selected].tree.querySelectorAll('a[href]')).forEach(function (anchor) {
        var quick = document.createElement('a');
        quick.href = anchor.href;
        quick.textContent = anchor.textContent.trim();
        quick.className = 'blimp-admin-category-quicklink';
        actionRow.appendChild(quick);
      });
      if (!actionRow.children.length) {
        var none = document.createElement('span');
        none.textContent = 'No permitted modules are available in this section.';
        actionRow.appendChild(none);
      }
      panel.appendChild(actionRow);
      cardRow.insertAdjacentElement('afterend', panel);
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', install, { once: true });
  else install();
})();
