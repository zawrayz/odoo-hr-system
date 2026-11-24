/** BLIMP Local Invoice Payment UI V1 — no server-side write until existing form submit. */
(function () {
    'use strict';

    const MODULE_TAG = 'blimpPaymentUiV1';
    const toText = (s) => (s || '').trim();

    function addElement(parent, tag, opts = {}) {
        const el = document.createElement(tag);
        if (opts.className) el.className = opts.className;
        if (opts.text != null) el.textContent = opts.text;
        if (opts.type) el.type = opts.type;
        if (opts.name) el.name = opts.name;
        if (opts.placeholder) el.placeholder = opts.placeholder;
        if (opts.required) el.required = true;
        if (opts.maxLength) el.maxLength = opts.maxLength;
        parent.appendChild(el);
        return el;
    }
    function option(select, value, label) {
        const o = document.createElement('option');
        o.value = value; o.textContent = label;
        select.add(o);
        return o;
    }
    function locateFields(form) {
        // Do not attach to invoice creation or any unrelated form.
        const selects = Array.from(form.querySelectorAll('select'));
        const method = selects.find((sel) => {
            const labels = Array.from(sel.options).map(o => toText(o.textContent).toLowerCase());
            return ['bank transfer', 'cash', 'cheque'].every(v => labels.includes(v));
        });
        if (!method) return null;
        const reference = form.querySelector('[name="reference"]');
        const amount = form.querySelector('[name="amount"]');
        const paymentDate = form.querySelector('[name="payment_date"]');
        // Strict matching means a future template change fails visibly, not silently.
        if (!reference || !amount || !paymentDate) return null;
        if (!method.closest('form') || method.closest('form') !== form) return null;
        const getValue = (title) => {
            const entry = Array.from(method.options).find(o => toText(o.textContent).toLowerCase() === title);
            return entry ? entry.value : null;
        };
        return {method, reference, amount, paymentDate,
                bankValue:getValue('bank transfer'), cashValue:getValue('cash'), chequeValue:getValue('cheque')};
    }
    function findLabel(select) {
        if (select.id) {
            const matching = select.closest('form').querySelector('label[for="' + CSS.escape(select.id) + '"]');
            if (matching) return matching;
        }
        const parent = select.parentElement;
        return parent ? parent.querySelector('label') : null;
    }
    function makeDialog() {
        const dialog = document.createElement('dialog');
        dialog.className = 'blimp-chq-modal';
        const header = addElement(dialog,'div',{className:'blimp-chq-modal__header'});
        addElement(header,'h2',{text:'Cheque Bank Details'});
        const close = addElement(header,'button',{className:'blimp-chq-modal__close',type:'button',text:'×'});
        close.setAttribute('aria-label','Close bank details');
        const body = addElement(dialog,'div',{className:'blimp-chq-modal__body'});
        const fields = addElement(body,'div',{className:'blimp-chq-modal__fields'});
        const definitions = [
            ['bank', 'Bank Name', 'text', true, 90],
            ['account', 'Account Title', 'text', true, 90],
            ['number', 'Cheque Number', 'text', true, 55],
            ['date', 'Cheque Date', 'date', true, 0],
            ['branch', 'Branch (Optional)', 'text', false, 90],
        ];
        const inputs = {};
        definitions.forEach(([name,label,type,required,maxLength]) => {
            const wrapper = addElement(fields,'div',{className:'blimp-chq-modal__field' + (name === 'branch' ? ' wide' : '')});
            const lab = addElement(wrapper,'label',{text:label+(required?' *':'')});
            const input = addElement(wrapper,'input',{type,required,maxLength});
            const id = 'blimp-chq-' + name;
            input.id = id;
            lab.htmlFor = id;
            inputs[name] = input;
        });
        const error = addElement(body,'div',{className:'blimp-chq-modal__error'});
        error.setAttribute('role','alert');
        const foot = addElement(dialog,'div',{className:'blimp-chq-modal__footer'});
        const cancel = addElement(foot,'button',{className:'blimp-chq-modal__cancel',type:'button',text:'Cancel'});
        const save = addElement(foot,'button',{className:'blimp-chq-modal__save',type:'button',text:'Save Cheque Details'});
        document.body.appendChild(dialog);
        return {dialog, close, cancel, save, inputs, error};
    }
    function enhance(form, fields) {
        if (form.dataset[MODULE_TAG]) return;
        const {method, reference, bankValue, cashValue, chequeValue} = fields;
        if ([bankValue,cashValue,chequeValue].some(v => v == null)) return;
        if (typeof HTMLDialogElement === 'undefined') return;
        const parent = method.parentElement;
        if (!parent) return;

        form.dataset[MODULE_TAG] = 'yes';
        form.classList.add('blimp-pay-ui');
        const originalLabel = findLabel(method);
        if (originalLabel) originalLabel.textContent = 'Payment Type *';
        method.classList.add('blimp-pay-original-hidden');
        method.setAttribute('aria-hidden','true');
        method.tabIndex = -1;

        const primary = addElement(parent,'select',{className:'form-select blimp-pay-primary'});
        primary.setAttribute('aria-label','Payment Type');
        option(primary,'bank','Bank');
        option(primary,'cash','Cash');
        const secondaryWrap = addElement(parent,'div',{className:'blimp-pay-submethod'});
        const secondaryLabel = addElement(secondaryWrap,'label',{text:'Bank Payment Method *'});
        secondaryLabel.className = 'form-label fw-bold';
        const secondary = addElement(secondaryWrap,'select',{className:'form-select blimp-pay-secondary'});
        secondary.setAttribute('aria-label','Bank Payment Method');
        option(secondary,'transfer','Bank Transfer');
        option(secondary,'cheque','Cheque');
        const summary = addElement(secondaryWrap,'div',{className:'blimp-pay-caption'});
        const edit = addElement(secondaryWrap,'button',{className:'blimp-pay-editchq',text:'Edit Cheque Details',type:'button'});
        edit.hidden = true;

        // No reference field shown: retain the backend field solely for cheque audit text.
        const referenceContainer = reference.closest('.col-md-3, .col-lg-3, .col-sm-6, .col-md-4, .col-lg-4') || reference.parentElement;
        if (referenceContainer) referenceContainer.classList.add('blimp-pay-original-hidden');
        const referenceLabel = reference.labels && reference.labels[0];
        if (referenceLabel) referenceLabel.classList.add('blimp-pay-original-hidden');
        reference.tabIndex = -1;
        reference.value = '';

        const ui = makeDialog();
        let chequeData = null;
        let previousMethod = 'transfer';
        let saveComplete = false;
        const encode = (details) => {
            const escaped = (s) => toText(s).replace(/[|\r\n]+/g, ' ').slice(0,95);
            return ['Cheque', 'Bank: ' + escaped(details.bank),
                    'Account Title: ' + escaped(details.account),
                    'Cheque #: ' + escaped(details.number),
                    'Cheque Date: ' + details.date,
                    ...(details.branch ? ['Branch: ' + escaped(details.branch)] : [])].join(' | ');
        };
        function applyMethod() {
            const bank = primary.value === 'bank';
            secondaryWrap.hidden = !bank;
            if (!bank) {method.value = cashValue; reference.value = '';}
            else if (secondary.value === 'cheque') {
                method.value = chequeValue;
                reference.value = chequeData ? encode(chequeData) : '';
            } else {method.value = bankValue; reference.value = '';}
            edit.hidden = !(bank && secondary.value === 'cheque' && !!chequeData);
            summary.textContent = bank && secondary.value === 'cheque'
                ? (chequeData ? 'Cheque details saved: ' + chequeData.bank + ' — ' + chequeData.number : 'Enter bank details before recording payment.')
                : '';
        }
        function openDialog() {
            const d = chequeData || {};
            Object.keys(ui.inputs).forEach(key => ui.inputs[key].value = d[key] || '');
            ui.error.textContent = '';
            saveComplete = false;
            ui.dialog.showModal();
            ui.inputs.bank.focus();
        }
        function cancelDialog() {
            ui.dialog.close();
        }
        function saveDialog() {
            const values = {};
            for (const [key,input] of Object.entries(ui.inputs)) {
                if (!input.reportValidity()) return;
                values[key] = toText(input.value);
            }
            if (!values.bank || !values.account || !values.number || !values.date) {
                ui.error.textContent = 'Complete the required bank and cheque fields.';
                return;
            }
            const summaryText = encode(values);
            if (reference.maxLength > 0 && summaryText.length > reference.maxLength) {
                ui.error.textContent = 'Cheque details are too long. Shorten bank, account title or branch.';
                return;
            }
            chequeData = values;
            saveComplete = true;
            secondary.value = 'cheque';
            ui.dialog.close();
            applyMethod();
        }
        ui.close.addEventListener('click',cancelDialog);
        ui.cancel.addEventListener('click',cancelDialog);
        ui.save.addEventListener('click',saveDialog);
        // The browser 'cancel' event fires on Escape; default closes the dialog.
        ui.dialog.addEventListener('close',() => {
            if (!saveComplete && !chequeData && secondary.value === 'cheque') {
                secondary.value = previousMethod === 'cheque' ? 'transfer' : previousMethod;
                applyMethod();
            }
        });
        primary.addEventListener('change',() => {
            if (primary.value === 'cash') {
                chequeData = null;
                secondary.value = 'transfer';
            }
            applyMethod();
        });
        secondary.addEventListener('change',() => {
            if (secondary.value === 'cheque') {
                previousMethod = 'transfer';
                applyMethod();
                openDialog();
            } else {
                chequeData = null;
                applyMethod();
            }
        });
        edit.addEventListener('click',openDialog);
        // Existing POST form + csrf + controller route remain unchanged.
        form.addEventListener('submit',(ev) => {
            applyMethod();
            if (primary.value === 'bank' && secondary.value === 'cheque' && !chequeData) {
                ev.preventDefault();
                openDialog();
            }
        });
        // Initial visible choice matches the original method's default.
        const originalValue = method.value;
        if (originalValue === cashValue) primary.value = 'cash';
        else {
            primary.value = 'bank';
            secondary.value = originalValue === chequeValue ? 'cheque' : 'transfer';
            if (originalValue === chequeValue) secondary.value = 'transfer';
        }
        applyMethod();
    }
    function scan() {
        document.querySelectorAll('form:not([data-blimp-payment-ui-v1])').forEach(form => {
            const fields = locateFields(form);
            if (fields) enhance(form,fields);
        });
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded',scan);
    else scan();
    // Works if Odoo replaces the invoice detail content dynamically.
    let scheduled = false;
    const observer = new MutationObserver(() => {
        if (scheduled) return;
        scheduled = true;
        window.setTimeout(() => { scheduled = false; scan(); }, 100);
    });
    observer.observe(document.documentElement,{childList:true,subtree:true});
})();
