(function () {
    'use strict';
    function init() {
        const root = document.getElementById('blimpQuoteForm');
        if (!root) return;
        const tbody = document.getElementById('blimpQuoteLines');
        const add = document.getElementById('blimpQuoteAddItem');
        const discountEnabled = document.getElementById('blimpQuoteDiscountEnabled');
        const discountMode = document.getElementById('blimpQuoteDiscountMode');
        const discountControls = document.getElementById('blimpQuoteDiscountControls');
        const parse = (v) => { const n = Number(String(v || '0').replace(/,/g, '')); return Number.isFinite(n) ? n : 0; };
        const money = (v) => 'Rs. ' + Math.max(0, v).toLocaleString('en-US', {minimumFractionDigits:2, maximumFractionDigits:2});
        function rename() {
            tbody.querySelectorAll('.blimp-quote-line').forEach((row, idx) => {
                const i = idx+1;
                for (const [cls, field] of [['.blimp-item-type','line_item_type_'],['.blimp-description','line_description_'],['.blimp-qty','line_quantity_'],['.blimp-price','line_unit_price_']]) {
                    const el = row.querySelector(cls); if (el) el.name = field+i;
                }
            });
        }
        function recalc() {
            let gross = 0;
            tbody.querySelectorAll('.blimp-quote-line').forEach(row => {
                const qty = parse(row.querySelector('.blimp-qty')?.value);
                const price = parse(row.querySelector('.blimp-price')?.value);
                const amount = Math.max(qty*price,0);
                gross += amount;
                const target = row.querySelector('.blimp-line-amount');
                if (target) target.textContent = money(amount);
            });
            const apply = !!discountEnabled?.checked;
            discountControls.style.display = apply ? '' : 'none';
            const percentage = discountMode?.value === 'percentage';
            root.querySelectorAll('.blimp-manual-discount').forEach(n => { n.style.display = percentage ? 'none' : ''; });
            root.querySelectorAll('.blimp-percentage-discount').forEach(n => { n.style.display = percentage ? '' : 'none'; });
            let off = 0;
            if (apply) {
                off = percentage ? gross * Math.max(0,Math.min(100,parse(root.querySelector('[name="discount_percentage"]')?.value))) / 100
                    : parse(root.querySelector('[name="discount_manual_amount"]')?.value);
            }
            off = Math.max(0, Math.min(gross,off));
            const tax = (gross-off) * Math.max(0,parse(root.querySelector('[name="sales_tax_percent"]')?.value)) / 100;
            document.getElementById('blimpQuoteGross').textContent = money(gross);
            document.getElementById('blimpQuoteDiscount').textContent = money(off);
            document.getElementById('blimpQuoteTax').textContent = money(tax);
            document.getElementById('blimpQuoteTotal').textContent = money(gross-off+tax);
        }
        tbody.addEventListener('input', recalc);
        root.addEventListener('input', recalc);
        root.addEventListener('change', recalc);
        tbody.addEventListener('click', ev => {
            const btn = ev.target.closest('.blimp-remove-line');
            if (!btn) return;
            const row = btn.closest('.blimp-quote-line');
            if (tbody.children.length > 1) row.remove();
            else {row.querySelector('.blimp-description').value = ''; row.querySelector('.blimp-price').value = '';}
            rename(); recalc();
        });
        add?.addEventListener('click', () => {
            if (tbody.children.length >= 30) { window.alert('Maximum 30 quotation items.'); return; }
            const row = tbody.querySelector('.blimp-quote-line').cloneNode(true);
            row.querySelector('.blimp-item-type').value='service';
            row.querySelector('.blimp-description').value='';
            row.querySelector('.blimp-qty').value='1';
            row.querySelector('.blimp-price').value='';
            tbody.append(row); rename(); recalc();
        });
        rename(); recalc();
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
    else init();
})();
